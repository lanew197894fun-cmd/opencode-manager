from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import VERSION, __version__
from .config import portable_root


class OpenCodePluginHost:
    """Adapt local OpenCode TypeScript server plugins to OpenAI tool calls via stdio."""

    DEFAULT_PLUGINS = {
        "independent-system": "plugins-system/index.ts",
        "knowledge-wiki": "knowledge-wiki-plugin/src/index.ts",
        "memory-lancedb-pro": "memory-lancedb-pro/dist/index.js",
    }

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()
        self.root = Path(
            os.environ.get("OPENCODE_INDEPENDENT_ROOT")
            or portable_root().parent / "independent"
        ).resolve()
        self.node = shutil.which("node") or shutil.which("nodejs")
        self.bun = shutil.which("bun")
        self.processes: dict[str, subprocess.Popen] = {}
        self.tools: dict[str, dict[str, Any]] = {}
        self._request_id = 0
        self.errors: list[str] = []

    def _runtime_for(self, module: Path) -> list[str] | None:
        if module.suffix in {".ts", ".mts", ".cts"}:
            return [self.bun, "run"] if self.bun else None
        if self.node:
            return [self.node]
        if self.bun:
            return [self.bun, "run"]
        return None

    def start(self) -> list[dict[str, Any]]:
        bridge = Path(__file__).with_name("plugin_bridge.mjs")
        for plugin_id, relative in self.DEFAULT_PLUGINS.items():
            if plugin_id == "memory-lancedb-pro" and not (
                os.environ.get("MEMORY_EMBEDDING_API_KEY")
                or os.environ.get("OPENAI_API_KEY")
            ):
                self.errors.append(
                    "memory-lancedb-pro disabled: set MEMORY_EMBEDDING_API_KEY in .opencode/.env to enable embeddings"
                )
                continue
            module = self.root / relative
            if not module.is_file():
                continue
            runtime = self._runtime_for(module)
            if not runtime:
                need = "Bun 或 Node.js"
                self.errors.append(f"{plugin_id}: 需要 {need} 才能載入 {module.name}")
                continue
            try:
                proc = subprocess.Popen(
                    [
                        *runtime,
                        str(bridge),
                        str(module),
                        plugin_id,
                        str(self.workspace),
                        VERSION,
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    bufsize=1,
                    env={**os.environ, "OPENCODE_WORKSPACE": str(self.workspace)},
                )
                self.processes[plugin_id] = proc
                self._request(
                    plugin_id,
                    "initialize",
                    {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {
                            "name": "opencode-python",
                            "version": VERSION,
                        },
                    },
                )
                self._request(
                    plugin_id, "notifications/initialized", {}, expect_response=False
                )
                result = self._request(plugin_id, "tools/list", {})
                for definition in result.get("tools", []):
                    self.tools[definition["name"]] = {
                        **definition,
                        "plugin_id": plugin_id,
                    }
            except Exception as exc:
                self.errors.append(f"{plugin_id}: {exc}")
                self._stop_one(plugin_id)
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": definition.get("description", ""),
                    "parameters": definition.get("inputSchema")
                    or {"type": "object", "properties": {}},
                },
            }
            for name, definition in self.tools.items()
        ]

    def _request(
        self,
        plugin_id: str,
        method: str,
        params: dict[str, Any],
        *,
        expect_response: bool = True,
    ) -> dict[str, Any]:
        proc = self.processes[plugin_id]
        if proc.poll() is not None or proc.stdin is None or proc.stdout is None:
            raise RuntimeError(f"Plugin process exited: {plugin_id}")
        self._request_id += 1
        request_id = self._request_id
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if expect_response:
            message["id"] = request_id
        proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        if not expect_response:
            return {}
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError(f"Plugin process closed stdout: {plugin_id}")
        response = json.loads(line)
        if response.get("id") != request_id:
            raise RuntimeError(f"Unexpected plugin response: {plugin_id}")
        if "error" in response:
            raise RuntimeError(response["error"].get("message", str(response["error"])))
        return response.get("result") or {}

    def call(self, tool_name: str, arguments: dict[str, Any]) -> str:
        definition = self.tools.get(tool_name)
        if not definition:
            raise KeyError(f"Unknown plugin tool: {tool_name}")
        result = self._request(
            definition["plugin_id"],
            "tools/call",
            {"name": tool_name, "arguments": arguments},
        )
        return "\n".join(
            str(item.get("text", ""))
            for item in result.get("content", [])
            if isinstance(item, dict)
        )

    def close(self) -> None:
        for plugin_id in list(self.processes):
            self._stop_one(plugin_id)

    def _stop_one(self, plugin_id: str) -> None:
        proc = self.processes.pop(plugin_id, None)
        if not proc:
            return
        err = ""
        try:
            if proc.stdin:
                proc.stdin.close()
            if proc.stderr:
                try:
                    err = proc.stderr.read().strip()
                except Exception:
                    err = ""
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        if err:
            tail = err.splitlines()[-1][:300]
            self.errors.append(f"{plugin_id} stderr: {tail}")


def is_plugin_tool(name: str) -> bool:
    return (
        name.startswith("independent-system__")
        or name.startswith("knowledge-wiki__")
        or name.startswith("memory-lancedb-pro__")
    )
