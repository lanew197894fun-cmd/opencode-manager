from __future__ import annotations

import fnmatch
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:3456/v1"
DEFAULT_MODEL = "qwen-proxy/qwen3.7-plus"
MODEL_ALIASES = {"qwen3.6-plus": "qwen3.7-plus"}

PERMISSION_ACTIONS = {"ask", "allow", "deny"}
KNOWN_PERMISSION_TOOLS = {
    "read",
    "write",
    "edit",
    "glob",
    "grep",
    "list",
    "bash",
    "task",
    "external_directory",
    "todowrite",
    "question",
    "webfetch",
    "websearch",
    "codesearch",
    "lsp",
    "doom_loop",
    "skill",
    "knowledge_save",
    "lesson_save",
    "conversation_save",
    "error_log",
}

DEFAULT_CONFIG_TEMPLATE = """{
  "$schema": "https://opencode.ai/config.json",
  "model": "qwen-proxy/qwen3.7-plus",
  "autoupdate": false,
  "provider": {
    "qwen-proxy": {
      "name": "Qwen2API Proxy",
      "npm": "@ai-sdk/openai-compatible",
      "options": {
        "baseURL": "http://127.0.0.1:3456/v1",
        "apiKey": "",
      },
      "models": {
        "qwen3.7-plus": {
          "id": "qwen3.7-plus",
          "name": "Qwen3.7 Plus (免額)",
          "limit": { "context": 16000, "output": 5120 },
        },
      },
    },
  },
}
"""


class ConfigError(ValueError):
    """設定檔讀取或解析失敗。"""


def _strip_jsonc(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    esc = False
    in_line = False
    in_block = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_line:
            if ch in "\r\n":
                in_line = False
                out.append(ch)
            i += 1
            continue
        if in_block:
            if ch == "*" and nxt == "/":
                in_block = False
                i += 2
            else:
                i += 1
            continue
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block = True
            i += 2
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    no_comments = "".join(out)
    # Remove trailing commas only outside strings; a regex would corrupt values
    # such as "https://host/path,}".
    cleaned: list[str] = []
    in_str = False
    esc = False
    i = 0
    while i < len(no_comments):
        ch = no_comments[i]
        if in_str:
            cleaned.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            cleaned.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < len(no_comments) and no_comments[j].isspace():
                j += 1
            if j < len(no_comments) and no_comments[j] in "}]]":
                i += 1
                continue
        cleaned.append(ch)
        i += 1
    return "".join(cleaned)


def load_jsonc(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"{path}：無法讀取設定檔（{exc.strerror or exc}）") from exc
    try:
        data = json.loads(_strip_jsonc(raw))
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"{path}：JSON 解析失敗（第 {exc.lineno} 行第 {exc.colno} 欄）：{exc.msg}"
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}：設定根節點必須是物件")
    return data


@dataclass
class ModelRef:
    provider: str
    model_id: str
    name: str
    base_url: str
    api_key: str
    context: int
    output: int

    @property
    def full_id(self) -> str:
        return f"{self.provider}/{self.model_id}"


def portable_root() -> Path:
    env = os.environ.get("OPENCODE_PORTABLE_ROOT")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[1]


def config_dir() -> Path:
    cfg_dir = os.environ.get("OPENCODE_CONFIG_DIR")
    if cfg_dir:
        return Path(cfg_dir).expanduser().resolve()
    return portable_root() / ".opencode"


def config_path() -> Path:
    return config_dir() / "opencode.jsonc"


def env_file_path() -> Path:
    return config_dir() / ".env"


def state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME")
    root = (
        Path(base).expanduser().resolve() if base else (config_dir() / "xdg" / "state")
    )
    return root / "model-state.json"


def load_last_model() -> str:
    path = state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    value = data.get("last_model")
    return value.strip() if isinstance(value, str) else ""


def save_last_model(model: str) -> None:
    path = state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"last_model": model}, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        current = merged.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(current, value)
            continue
        merged[key] = value
    return merged


def config_sources() -> list[tuple[str, Path | None]]:
    sources: list[tuple[str, Path | None]] = [("base", config_path())]
    custom = os.environ.get("OPENCODE_CONFIG")
    if custom:
        sources.append(("OPENCODE_CONFIG", Path(custom).expanduser()))
    if os.environ.get("OPENCODE_CONFIG_CONTENT"):
        sources.append(("OPENCODE_CONFIG_CONTENT", None))
    return sources


def load_settings() -> tuple[dict[str, Any], list[str]]:
    """讀取並合併設定，順序：base → OPENCODE_CONFIG → OPENCODE_CONFIG_CONTENT。"""
    loaded: list[str] = []
    data: dict[str, Any] = {}
    base = config_path()
    if base.exists():
        data = load_jsonc(base)
        loaded.append(str(base))
    custom = os.environ.get("OPENCODE_CONFIG")
    if custom:
        custom_path = Path(custom).expanduser()
        data = _deep_merge(data, load_jsonc(custom_path))
        loaded.append(str(custom_path))
    content = os.environ.get("OPENCODE_CONFIG_CONTENT")
    if content:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ConfigError(
                f"OPENCODE_CONFIG_CONTENT：JSON 解析失敗（第 {exc.lineno} 行第 {exc.colno} 欄）：{exc.msg}"
            ) from exc
        if not isinstance(parsed, dict):
            raise ConfigError("OPENCODE_CONFIG_CONTENT：內容必須是 JSON 物件")
        data = _deep_merge(data, parsed)
        loaded.append("OPENCODE_CONFIG_CONTENT")
    return data, loaded


_env_file_state: dict[str, float] = {}
_auth_file_state: dict[str, tuple[float, dict[str, Any]]] = {}


def _load_local_env() -> None:
    """Load supported credentials from the private portable .env file.

    Existing process environment always wins. Only recognized credential keys
    are loaded, and config JSON values are never treated as secrets.
    """
    env_path = env_file_path()
    try:
        mtime = env_path.stat().st_mtime
    except OSError:
        return
    if _env_file_state.get(str(env_path)) == mtime:
        return
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    allowed = {
        "OPENCODE_ZEN_API_KEY",
        "OPENCODE_PROXY_KEY",
        "QWEN2API_KEY",
        "OPENCODE_API_KEY",
        "OPENAI_API_KEY",
        "MEMORY_EMBEDDING_API_KEY",
        "MEMORY_EMBEDDING_BASE_URL",
        "MEMORY_EMBEDDING_MODEL",
        "OPENCODE_MEMORY_DB_PATH",
    }
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or key not in allowed or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ[key] = value
    _env_file_state[str(env_path)] = mtime


def _global_auth_path() -> Path:
    override = os.environ.get("OPENCODE_AUTH_PATH")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".local" / "share" / "opencode" / "auth.json"


def _load_global_auth() -> dict[str, Any]:
    path = _global_auth_path()
    key = str(path)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    cached = _auth_file_state.get(key)
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    _auth_file_state[key] = (mtime, data)
    return data


def _auth_api_key(provider_id: str) -> str:
    entry = _load_global_auth().get(provider_id)
    if not isinstance(entry, dict):
        return ""
    kind = str(entry.get("type") or "")
    if kind in {"api", "wellknown"}:
        key = entry.get("key")
        return key if isinstance(key, str) else ""
    return ""


def _env_api_key(provider_id: str = "") -> str:
    _load_local_env()
    if provider_id == "opencode":
        return (
            os.environ.get("OPENCODE_ZEN_API_KEY")
            or os.environ.get("OPENCODE_API_KEY")
            or _auth_api_key("opencode")
            or ""
        )
    return (
        os.environ.get("OPENCODE_PROXY_KEY")
        or os.environ.get("QWEN2API_KEY")
        or os.environ.get("OPENCODE_API_KEY")
        or _auth_api_key(provider_id)
        or ""
    )


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_models(data: dict[str, Any] | None = None) -> tuple[list[ModelRef], str]:
    settings = load_settings()[0] if data is None else data
    default_model = str(settings.get("model") or DEFAULT_MODEL)
    providers = settings.get("provider") or {}
    if not isinstance(providers, dict):
        providers = {}
    disabled = settings.get("disabled_providers") or []
    disabled_ids = (
        {str(item) for item in disabled} if isinstance(disabled, list) else set()
    )
    refs: list[ModelRef] = []
    for provider_id, provider in providers.items():
        if str(provider_id) in disabled_ids:
            continue
        if not isinstance(provider, dict):
            continue
        options = provider.get("options") or {}
        if not isinstance(options, dict):
            options = {}
        base_url = str(options.get("baseURL") or DEFAULT_BASE_URL).rstrip("/")
        api_key = _env_api_key(str(provider_id))
        models = provider.get("models") or {}
        if not isinstance(models, dict):
            continue
        for model_id, model in models.items():
            if not isinstance(model, dict):
                continue
            limit = model.get("limit") or {}
            if not isinstance(limit, dict):
                limit = {}
            refs.append(
                ModelRef(
                    provider=str(provider_id),
                    model_id=str(model.get("id") or model_id),
                    name=str(model.get("name") or model_id),
                    base_url=base_url,
                    api_key=api_key,
                    context=_as_int(limit.get("context")),
                    output=_as_int(limit.get("output")),
                )
            )
    return refs, default_model


def resolve_model(requested: str | None, *, use_last: bool = False) -> ModelRef:
    return resolve_model_info(requested, use_last=use_last)[0]


def resolve_model_info(requested: str | None, *, use_last: bool = False) -> tuple[ModelRef, str]:
    refs, default_model = load_models()
    if not refs:
        raise RuntimeError(f"找不到模型設定：{config_path()}")
    explicit = (requested or os.environ.get("OPENCODE_MODEL") or "").strip()
    remembered = load_last_model() if use_last and not explicit else ""
    target = (explicit or remembered or default_model).strip() or default_model
    if explicit:
        source = "request/env"
    elif remembered:
        source = "last"
    else:
        source = "default"

    def pick(value: str) -> ModelRef | None:
        for ref in refs:
            if value in (ref.full_id, ref.model_id):
                return ref
        mapped = MODEL_ALIASES.get(value)
        if mapped:
            for ref in refs:
                if ref.model_id == mapped:
                    return ref
        return None

    found = pick(target)
    if found is not None:
        return found, source
    if remembered and target == remembered:
        fallback = pick(default_model)
        if fallback is not None:
            return fallback, "default"
    available = ", ".join(r.full_id for r in refs)
    raise RuntimeError(f"找不到模型 {target}。可用：{available}")


@dataclass(frozen=True)
class Issue:
    level: str
    message: str


def normalize_permissions(data: dict[str, Any]) -> dict[str, Any]:
    raw = data.get("permission")
    if isinstance(raw, str):
        return {"*": raw}
    if isinstance(raw, dict):
        return dict(raw)
    return {}


PERMISSION_ALIASES = {"write": "edit"}


def _rule_decision(rule: Any, subject: str) -> str | None:
    if isinstance(rule, str):
        return rule if rule in PERMISSION_ACTIONS else None
    if isinstance(rule, dict):
        for pattern, action in rule.items():
            if not isinstance(action, str) or action not in PERMISSION_ACTIONS:
                continue
            if fnmatch.fnmatchcase(subject, str(pattern)):
                return action
    return None


def resolve_permission(
    permissions: dict[str, Any], tool: str, subject: str = ""
) -> str | None:
    """回傳 allow/ask/deny；沒有任何規則符合時回 None（沿用預設行為）。"""
    keys = [tool]
    alias = PERMISSION_ALIASES.get(tool)
    if alias:
        keys.append(alias)
    keys.append("*")
    for key in keys:
        rule = permissions.get(key)
        if rule is None:
            continue
        decision = _rule_decision(rule, subject)
        if decision:
            return decision
    return None


def _permission_rule_issue(rule: Any) -> str:
    if isinstance(rule, str):
        if rule in PERMISSION_ACTIONS:
            return ""
        return f"須為 ask/allow/deny，收到 {rule!r}"
    if isinstance(rule, dict):
        for pattern, action in rule.items():
            if not isinstance(action, str) or action not in PERMISSION_ACTIONS:
                return f"{pattern} 的動作須為 ask/allow/deny，收到 {action!r}"
        return ""
    return f"須為字串或物件，收到 {type(rule).__name__}"


def validate_config(data: dict[str, Any], *, check_keys: bool = False) -> list[Issue]:
    """離線檢查設定結構，不發出網路請求、不輸出任何金鑰內容。"""
    if not isinstance(data, dict):
        return [Issue("ERROR", "設定根節點必須是物件")]
    issues: list[Issue] = []

    model = data.get("model")
    if model is not None and (not isinstance(model, str) or not model.strip()):
        issues.append(Issue("ERROR", "model 必須是非空字串"))

    disabled = data.get("disabled_providers")
    disabled_ids: set[str] = set()
    if disabled is not None:
        if not isinstance(disabled, list) or any(
            not isinstance(item, str) for item in disabled
        ):
            issues.append(Issue("ERROR", "disabled_providers 必須是字串陣列"))
        else:
            disabled_ids = {item for item in disabled}

    providers = data.get("provider")
    if providers is not None and not isinstance(providers, dict):
        issues.append(Issue("ERROR", "provider 必須是物件"))
        providers = {}

    for provider_id, provider in (providers or {}).items():
        if not isinstance(provider, dict):
            issues.append(Issue("ERROR", f"provider.{provider_id} 必須是物件"))
            continue
        options = provider.get("options")
        if options is not None and not isinstance(options, dict):
            issues.append(
                Issue("WARN", f"provider.{provider_id}.options 不是物件，已忽略")
            )
        base_url = (options or {}).get("baseURL") if isinstance(options, dict) else None
        if base_url is not None:
            if not isinstance(base_url, str) or not base_url.startswith(
                ("http://", "https://")
            ):
                issues.append(
                    Issue(
                        "ERROR",
                        f"provider.{provider_id}.options.baseURL 必須是 http(s) URL",
                    )
                )
        models = provider.get("models")
        if not isinstance(models, dict) or not models:
            issues.append(
                Issue("ERROR", f"provider.{provider_id}.models 必須是非空物件")
            )
            continue
        for model_id, model_data in models.items():
            if not isinstance(model_data, dict):
                issues.append(
                    Issue(
                        "ERROR", f"provider.{provider_id}.models.{model_id} 必須是物件"
                    )
                )
                continue
            limit = model_data.get("limit")
            if limit is not None and not isinstance(limit, dict):
                issues.append(
                    Issue(
                        "WARN",
                        f"provider.{provider_id}.models.{model_id}.limit 不是物件，已忽略",
                    )
                )
                continue
            for field in ("context", "output"):
                value = (limit or {}).get(field)
                if value is not None and (not isinstance(value, int) or value <= 0):
                    issues.append(
                        Issue(
                            "WARN",
                            f"provider.{provider_id}.models.{model_id}.limit.{field} 必須是正整數",
                        )
                    )

    refs, default_model = load_models(data)
    known = {ref.full_id for ref in refs} | {ref.model_id for ref in refs}
    target = str(model or default_model)
    if target:
        provider_prefix = target.split("/", 1)[0]
        if provider_prefix in disabled_ids:
            issues.append(
                Issue(
                    "WARN",
                    f"預設模型 {target} 所屬 provider 已被 disabled_providers 停用",
                )
            )
        elif target not in known and MODEL_ALIASES.get(target) not in {
            ref.model_id for ref in refs
        }:
            issues.append(Issue("WARN", f"預設模型 {target} 不在已載入的模型中"))

    skills = data.get("skills")
    if skills is not None and not isinstance(skills, dict):
        issues.append(Issue("WARN", "skills 必須是物件，已忽略"))
    else:
        paths = (skills or {}).get("paths") or []
        if not isinstance(paths, list):
            issues.append(Issue("WARN", "skills.paths 必須是字串陣列"))
        else:
            root = portable_root()
            for item in paths:
                path = Path(str(item)).expanduser()
                resolved = path if path.is_absolute() else root / path
                if not resolved.is_dir():
                    issues.append(Issue("WARN", f"skills.paths 不存在：{resolved}"))

    permission = data.get("permission")
    permissions = normalize_permissions(data)
    if permission is not None and not isinstance(permission, (str, dict)):
        issues.append(Issue("ERROR", "permission 必須是字串或物件"))
    for tool, rule in permissions.items():
        if tool != "*" and tool not in KNOWN_PERMISSION_TOOLS:
            issues.append(Issue("WARN", f"permission 含未知工具：{tool}"))
        problem = _permission_rule_issue(rule)
        if problem:
            issues.append(Issue("ERROR", f"permission.{tool} {problem}"))

    compaction = data.get("compaction")
    if compaction is not None:
        if not isinstance(compaction, dict):
            issues.append(Issue("WARN", "compaction 必須是物件，已忽略"))
        else:
            for field in ("max_tokens", "reserved"):
                value = compaction.get(field)
                if value is not None and (not isinstance(value, int) or value < 0):
                    issues.append(Issue("WARN", f"compaction.{field} 必須是非負整數"))

    if check_keys:
        missing = sorted({ref.provider for ref in refs if not ref.api_key})
        for provider_id in missing:
            issues.append(
                Issue(
                    "WARN",
                    f"provider.{provider_id} 未設定金鑰（請在 .opencode/.env 設定）",
                )
            )

    return issues
