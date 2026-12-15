from __future__ import annotations

DEFAULT_EMOJI = "📦"

TOOL_EMOJIS = {
    "read": "📄",
    "write": "✍️",
    "edit": "🩹",
    "glob": "🔎",
    "grep": "🔍",
    "bash": "🖥️",
    "skill": "🧩",
    "knowledge_search": "📚",
    "knowledge_list": "🗂️",
    "knowledge_read": "📖",
    "knowledge_save": "💾",
    "lesson_save": "⚠️",
    "conversation_save": "💬",
    "conversation_search": "🗨️",
    "conversation_read": "📜",
    "conversation_list": "🗃️",
    "error_log": "🚨",
    "error_list": "🐛",
    "lesson_check": "✅",
    "fix_evaluate": "🧪",
    "knowledge_evaluate": "⭐",
    "knowledge_dedup": "🧹",
    "knowledge_ask": "❓",
    "knowledge_related": "🔗",
}


def base_name(name: str) -> str:
    return name.strip().lower().split("__")[-1]


def get_emoji(name: str, default: str = DEFAULT_EMOJI) -> str:
    return TOOL_EMOJIS.get(base_name(name), default)
