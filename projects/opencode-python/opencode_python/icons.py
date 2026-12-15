from __future__ import annotations

import re

from .registry import DEFAULT_EMOJI, TOOL_EMOJIS, base_name, get_emoji

DEFAULT_ICON = DEFAULT_EMOJI
TOOL_ICONS = TOOL_EMOJIS

WORK_ICONS = {
    "site_inspection": "🦺",
    "coffee_run": "☕",
    "data_analysis": "📉",
    "bug_fixing": "🕷️",
    "client_call": "🤙",
    "code_review": "🔍",
    "deployment": "🚀",
    "testing": "🧪",
    "documentation": "📝",
    "planning": "📋",
    "debugging": "🐛",
    "research": "🔬",
    "meeting": "🤝",
    "brainstorm": "💡",
    "thinking": "🧠",
    "writing": "✍️",
    "reading": "📖",
    "learning": "📚",
    "idle": "⏸️",
    "error": "😵",
    "celebrating": "🎉",
}

PLUGIN_ICONS = {
    "memory": "🧠",
    "memory-lancedb-pro": "🧠",
    "ai": "🤖",
    "qwen2api": "🤖",
    "llm": "🤖",
    "system": "⚙️",
    "plugins": "🧩",
    "plugins-system": "🧩",
    "ui": "🎨",
    "knowledge": "📚",
    "dev": "🔧",
    "developer": "🔧",
    "scaffold": "🏗️",
    "security": "🔒",
    "network": "🌐",
    "data": "📊",
    "test": "🧪",
    "autonomous": "🤔",
    "autonomous-decision": "🤔",
    "monitor": "📡",
    "tool": "🛠️",
    "git": "🐙",
    "github": "🐙",
    "chat": "💬",
    "proxy": "🔁",
    "bridge": "🌉",
}

TOOL_PREFIX_ICONS = {
    "knowledge": "📚",
    "memory": "🧠",
    "lesson": "⚠️",
    "error": "🐛",
    "conversation": "💬",
    "debug": "🔧",
    "system": "⚙️",
    "plugin": "🧩",
    "self": "🔄",
    "tool": "🛠️",
}

PLUGIN_KEYWORD_ICONS = {
    "memory": "🧠",
    "lancedb": "🗄️",
    "vector": "📐",
    "qwen": "🤖",
    "ai": "🤖",
    "llm": "🤖",
    "openai": "🤖",
    "claude": "🤖",
    "gemini": "🤖",
    "plugin": "🧩",
    "system": "⚙️",
    "scaffold": "🏗️",
    "knowledge": "📚",
    "wiki": "📖",
    "doc": "📝",
    "test": "🧪",
    "stability": "🛡️",
    "autonomous": "🤔",
    "decision": "⚖️",
    "monitor": "📡",
    "debug": "🔧",
    "repair": "🛠️",
    "chat": "💬",
    "proxy": "🔁",
    "bridge": "🌉",
    "git": "🐙",
    "github": "🐙",
    "security": "🔒",
    "auth": "🔑",
    "data": "📊",
    "analytics": "📈",
    "network": "🌐",
    "api": "🔌",
    "tool": "🛠️",
    "util": "🔧",
}

STATUS_ICONS = {
    "active": "✅",
    "inactive": "⏸️",
    "development": "🔧",
    "installed": "📦",
    "error": "❌",
    "warning": "⚠️",
    "ok": "✅",
    "busy": "⏳",
    "thinking": "🧠",
    "waiting": "⌛",
    "voice": "🎤",
    "recording": "●",
    "stopped": "⏹️",
    "success": "✅",
    "fail": "❌",
}


def normalize_key(context: str) -> str:
    return re.sub(r"[\s_\-]+", "_", context.strip().lower())


def get_display_width(text: str) -> int:
    width = 0
    for ch in text:
        code = ord(ch)
        if 0x1F300 <= code <= 0x1F9FF:
            width += 2
        elif 0x2600 <= code <= 0x26FF:
            width += 2
        elif 0x2700 <= code <= 0x27BF:
            width += 2
        elif 0x1100 <= code <= 0x115F:
            width += 2
        elif 0x2E80 <= code <= 0x303E:
            width += 2
        elif 0x3040 <= code <= 0xA4CF:
            width += 2
        elif 0xAC00 <= code <= 0xD7A3:
            width += 2
        elif 0xFF00 <= code <= 0xFF60:
            width += 2
        else:
            width += 1
    return width


def get_work_icon(context: str) -> str:
    key = normalize_key(context)
    for name, icon in WORK_ICONS.items():
        if name in key:
            return icon
    return DEFAULT_ICON


def get_plugin_icon(name: str) -> str:
    key = name.strip().lower()
    if key in PLUGIN_ICONS:
        return PLUGIN_ICONS[key]
    for candidate, icon in PLUGIN_ICONS.items():
        if candidate in key:
            return icon
    for candidate, icon in PLUGIN_KEYWORD_ICONS.items():
        if candidate in key:
            return icon
    fallbacks = (
        (("記憶",), "🧠"),
        (("系統",), "🧩"),
        (("知識",), "📚"),
        (("測試",), "🧪"),
        (("開發",), "🔧"),
        (("監控",), "📡"),
        (("安全",), "🔒"),
    )
    for words, icon in fallbacks:
        if any(word in key for word in words):
            return icon
    return DEFAULT_ICON


def get_tool_icon(name: str, overrides: dict[str, str] | None = None) -> str:
    key = name.strip().lower()
    base = key.split("__")[-1]
    if overrides:
        for candidate in (key, base):
            if candidate in overrides:
                return overrides[candidate]
    if base in TOOL_ICONS:
        return TOOL_ICONS[base]
    for prefix in (base.split("/")[0], base.split("_")[0]):
        if prefix in TOOL_PREFIX_ICONS:
            return TOOL_PREFIX_ICONS[prefix]
    return DEFAULT_ICON


def get_status_icon(status: str, overrides: dict[str, str] | None = None) -> str:
    key = status.strip().lower()
    if overrides and key in overrides:
        return overrides[key]
    return STATUS_ICONS.get(key, "❓")


def tool_emoji(name: str, skin=None) -> str:
    overrides = getattr(skin, "tool_emojis", None) if skin is not None else None
    return get_tool_icon(name, overrides or None)


def resolve_tool_icon(
    name: str, overrides: dict[str, str] | None = None
) -> tuple[str, str]:
    raw = str(name).strip().lower()
    base = base_name(raw)
    if overrides and (raw in overrides or base in overrides):
        return "工具", get_tool_icon(name, overrides)
    if base in TOOL_ICONS:
        return "工具", TOOL_ICONS[base]
    icon = get_tool_icon(name, overrides)
    if icon != DEFAULT_ICON:
        return "工具前綴", icon
    return "預設", DEFAULT_ICON


def get_icon(kind: str, name: str, overrides: dict[str, str] | None = None) -> str:
    kind_key = normalize_key(kind)
    if kind_key in {"work", "工作", "工作情境"}:
        return get_work_icon(name)
    if kind_key in {"plugin", "插件", "插件類型"}:
        return get_plugin_icon(name)
    if kind_key in {"tool", "工具", "工具前綴"}:
        return get_tool_icon(name, overrides)
    if kind_key in {"status", "狀態"}:
        return get_status_icon(name, overrides)
    return DEFAULT_ICON


def resolve(text: str, overrides: dict[str, str] | None = None) -> tuple[str, str]:
    raw = text.strip().lower()
    if "__" in raw:
        return resolve_tool_icon(text, overrides)
    if raw in TOOL_ICONS or (overrides and raw in overrides):
        return "工具", get_tool_icon(text, overrides)
    key = normalize_key(text)
    if key in WORK_ICONS:
        return "工作情境", WORK_ICONS[key]
    work = get_work_icon(text)
    if work != DEFAULT_ICON:
        return "工作情境", work
    plugin = get_plugin_icon(text)
    if plugin != DEFAULT_ICON:
        return "插件類型", plugin
    tool_kind, tool_icon = resolve_tool_icon(text, overrides)
    if tool_icon != DEFAULT_ICON:
        return tool_kind, tool_icon
    return "預設", DEFAULT_ICON


def format_all() -> str:
    blocks: list[str] = []
    for title, table in (
        ("工作情境", WORK_ICONS),
        ("插件類型", PLUGIN_ICONS),
        ("工具", TOOL_ICONS),
        ("工具前綴", TOOL_PREFIX_ICONS),
        ("狀態", STATUS_ICONS),
    ):
        width = max(get_display_width(name) for name in table)
        rows = [
            f"  {name}{' ' * (width - get_display_width(name))}  {icon}"
            for name, icon in table.items()
        ]
        blocks.append("\n".join([f"{title}（{len(table)}）", *rows]))
    return "\n\n".join(blocks)


__all__ = [
    "DEFAULT_EMOJI",
    "DEFAULT_ICON",
    "PLUGIN_ICONS",
    "STATUS_ICONS",
    "TOOL_EMOJIS",
    "TOOL_ICONS",
    "WORK_ICONS",
    "base_name",
    "format_all",
    "get_emoji",
    "get_icon",
    "get_plugin_icon",
    "get_status_icon",
    "get_tool_icon",
    "get_work_icon",
    "normalize_key",
    "resolve",
    "resolve_tool_icon",
    "tool_emoji",
]
