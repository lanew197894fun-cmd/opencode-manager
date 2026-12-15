from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

from . import __version__
from .plugins import OpenCodePluginHost, is_plugin_tool
from .tools import execute_tool, tool_definitions

from .config import ModelRef


@dataclass
class HttpResult:
    ok: bool
    status: int
    data: Any
    error: str = ""


def _request(
    method: str,
    url: str,
    *,
    api_key: str = "",
    payload: dict[str, Any] | None = None,
    timeout: int = 30,
    extra_headers: dict[str, str] | None = None,
) -> HttpResult:
    body = None
    headers = {"Accept": "application/json", "User-Agent": f"opencode-python/{__version__}"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
            return HttpResult(
                ok=200 <= resp.status < 300, status=resp.status, data=data
            )
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
        except Exception:
            data = {"raw": raw}
        return HttpResult(ok=False, status=e.code, data=data, error=str(e))
    except Exception as e:
        return HttpResult(ok=False, status=0, data={}, error=str(e))


def list_remote_models(
    base_url: str, api_key: str, extra_headers: dict[str, str] | None = None
) -> HttpResult:
    return _request(
        "GET",
        f"{base_url}/models",
        api_key=api_key,
        timeout=15,
        extra_headers=extra_headers,
    )


def chat_once(
    model: ModelRef, message: str, *, system: str = "", timeout: int = 120
) -> HttpResult:
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": message})
    payload = {
        "model": model.model_id,
        "messages": messages,
        "stream": False,
    }
    extra = None
    if "opencode.ai" in model.base_url:
        extra = {"HTTP-Referer": "https://opencode.ai/", "X-Title": "opencode"}
    return _request(
        "POST",
        f"{model.base_url}/chat/completions",
        api_key=model.api_key,
        payload=payload,
        timeout=timeout,
        extra_headers=extra,
    )


def chat_with_tools(
    model: ModelRef,
    message: str,
    *,
    system: str = "",
    timeout: int = 120,
    workspace: str = ".",
    approve: Callable[[str], bool] | None = None,
    approve_plugin: Callable[[str, dict[str, Any]], bool] | None = None,
    permission: Callable[[str, str], str | None] | None = None,
    confirm: Callable[[str], bool] | None = None,
    max_tool_rounds: int = 8,
    on_tool: Callable[[str, dict[str, Any]], None] | None = None,
    on_reasoning: Callable[[str], None] | None = None,
    enable_plugins: bool | None = None,
) -> HttpResult:
    """Run OpenAI-compatible chat with core Python tools. TS plugin bridge is opt-in."""
    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": message})
    if enable_plugins is None:
        enable_plugins = (
            os.environ.get("OPENCODE_PYTHON_ENABLE_TS_PLUGINS", "").strip() == "1"
        )
    host = OpenCodePluginHost(workspace) if enable_plugins else None
    plugin_schemas = host.start() if host else []
    if host and host.errors and on_tool:
        on_tool("plugin_unavailable", {"details": host.errors})
    try:
        for _ in range(max_tool_rounds + 1):
            result = _request(
                "POST",
                f"{model.base_url}/chat/completions",
                api_key=model.api_key,
                payload={
                    "model": model.model_id,
                    "messages": messages,
                    "tools": tool_definitions(plugin_schemas),
                    "stream": False,
                },
                timeout=timeout,
                extra_headers={
                    "HTTP-Referer": "https://opencode.ai/",
                    "X-Title": "opencode",
                }
                if "opencode.ai" in model.base_url
                else None,
            )
            if not result.ok:
                return result
            choices = (
                result.data.get("choices") if isinstance(result.data, dict) else None
            )
            if (
                not choices
                or not isinstance(choices, list)
                or not isinstance(choices[0], dict)
            ):
                return HttpResult(
                    False,
                    result.status,
                    result.data,
                    "Malformed chat completion response",
                )
            assistant = choices[0].get("message") or {}
            reasoning = extract_reasoning(result.data)
            if reasoning and on_reasoning:
                on_reasoning(reasoning)
            calls = assistant.get("tool_calls") or []
            if not calls:
                return result
            messages.append(assistant)
            for call in calls:
                function = call.get("function") or {}
                name = str(function.get("name", "unknown"))
                try:
                    args = json.loads(function.get("arguments") or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("Tool arguments must be a JSON object")
                    if on_tool:
                        on_tool(name, args)
                    if is_plugin_tool(name):
                        mutating = any(
                            token in name
                            for token in (
                                "_save",
                                "_log",
                                "_dispatch",
                                "_install",
                                "_remove",
                                "_delete",
                                "_deduplicate",
                                "_mode",
                                "_open",
                                "_store",
                                "_forget",
                                "_update",
                                "_promote",
                                "_archive",
                                "_compact",
                                "_extract",
                            )
                        )
                        if mutating and (
                            approve_plugin is None or not approve_plugin(name, args)
                        ):
                            raise PermissionError("Plugin operation was not approved")
                        if host is None:
                            raise RuntimeError("Plugin tools are disabled")
                        output = host.call(name, args)
                    else:
                        output = execute_tool(
                            name,
                            args,
                            workspace,
                            approve=approve,
                            permission=permission,
                            confirm=confirm,
                        )
                except Exception as exc:
                    output = json.dumps({"error": str(exc)}, ensure_ascii=False)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "name": name,
                        "content": output,
                    }
                )
        return HttpResult(
            False, 0, {}, f"Tool round limit exceeded ({max_tool_rounds})"
        )
    finally:
        if host:
            host.close()


def extract_reasoning(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    msg = (choices[0] or {}).get("message") or {}
    parts: list[str] = []
    for key in ("reasoning_content", "reasoning"):
        value = msg.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value.strip())
    details = msg.get("reasoning_details")
    if isinstance(details, list):
        for item in details:
            if not isinstance(item, dict):
                continue
            for key in ("text", "summary"):
                value = item.get(key)
                if isinstance(value, str) and value.strip():
                    parts.append(value.strip())
    return "\n".join(dict.fromkeys(parts))


def extract_text(data: Any) -> str:
    if not isinstance(data, dict):
        return ""
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    msg = (choices[0] or {}).get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""
