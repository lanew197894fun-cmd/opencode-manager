from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .config import config_dir

DEFAULT_COLORS = {
    "banner_border": "#38bdf8",
    "banner_title": "#5ee7ff",
    "banner_accent": "#7dd3fc",
    "banner_dim": "#64748b",
    "banner_text": "#e2e8f0",
    "ui_accent": "#38bdf8",
    "ui_label": "#22d3ee",
    "ui_ok": "#22c55e",
    "ui_error": "#ef4444",
    "ui_warn": "#f59e0b",
    "prompt": "#e2e8f0",
}

DEFAULT_SPINNER = {
    "waiting_faces": list("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"),
    "thinking_faces": ["🧠", "💭", "🌀", "✨"],
    "thinking_verbs": ["思考中", "分析中", "推演中", "整理中"],
    "wings": [],
}

DEFAULT_BRANDING = {
    "agent_name": "OpenCode Python",
    "welcome": "輸入訊息開始對話；/help 查看指令。",
    "goodbye": "再見。",
    "response_label": " OpenCode ",
    "help_header": "可用指令",
    "prompt_symbol": "> ",
}

BUILTIN_SKINS = {
    "default": {
        "description": "青藍色預設皮膚",
    },
    "mono": {
        "description": "灰階單色皮膚",
        "colors": {
            "banner_border": "#9ca3af",
            "banner_title": "#f3f4f6",
            "banner_accent": "#d1d5db",
            "banner_dim": "#6b7280",
            "banner_text": "#e5e7eb",
            "ui_accent": "#d1d5db",
            "ui_label": "#9ca3af",
            "prompt": "#e5e7eb",
        },
        "branding": {"prompt_symbol": "› "},
    },
    "slate": {
        "description": "冷藍開發者皮膚",
        "colors": {
            "banner_border": "#60a5fa",
            "banner_title": "#93c5fd",
            "banner_accent": "#818cf8",
            "banner_dim": "#475569",
            "banner_text": "#dbeafe",
            "ui_accent": "#818cf8",
            "ui_label": "#a5b4fc",
            "prompt": "#dbeafe",
        },
        "spinner": {
            "waiting_faces": ["◐", "◓", "◑", "◒"],
            "thinking_faces": ["◇", "◈", "◆", "◈"],
            "thinking_verbs": ["思考中", "追蹤中", "檢查中", "連線中"],
        },
        "branding": {"prompt_symbol": "λ ", "response_label": " Slate "},
    },
    "ares": {
        "description": "紅銅戰神皮膚",
        "colors": {
            "banner_border": "#9f1c1c",
            "banner_title": "#c7a96b",
            "banner_accent": "#dd4a3a",
            "banner_dim": "#6b1717",
            "banner_text": "#f1e6cf",
            "ui_accent": "#dd4a3a",
            "ui_label": "#c7a96b",
            "prompt": "#f1e6cf",
        },
        "spinner": {
            "waiting_faces": ["(⚔)", "(⛨)", "(▲)", "(<>)"],
            "thinking_faces": ["(⚔)", "(⌁)", "(<>)", "(▲)"],
            "thinking_verbs": ["鍛造中", "行軍中", "佈局中", "堅守戰線"],
            "wings": [["⟪⚔", "⚔⟫"], ["⟪▲", "▲⟫"]],
        },
        "branding": {
            "agent_name": "OpenCode Ares",
            "welcome": "輸入訊息開始對話；/help 查看指令。",
            "goodbye": "後會有期，戰士。⚔",
            "prompt_symbol": "⚔ ❯ ",
            "response_label": " Ares ",
        },
        "tool_prefix": "╎",
    },
    "shuai": {
        "description": "黑底綠字率字皮膚",
        "colors": {
            "banner_border": "#14532d",
            "banner_title": "#4ade80",
            "banner_accent": "#22c55e",
            "banner_dim": "#166534",
            "banner_text": "#bbf7d0",
            "ui_accent": "#22c55e",
            "ui_label": "#4ade80",
            "ui_ok": "#86efac",
            "ui_error": "#f87171",
            "ui_warn": "#fbbf24",
            "prompt": "#4ade80",
        },
        "spinner": {
            "waiting_faces": ["◐", "◓", "◑", "◒"],
            "thinking_faces": ["率", "✦", "率", "✧"],
            "thinking_verbs": ["思考中", "分析中", "推演中", "整理中"],
        },
        "branding": {
            "agent_name": "OpenCode Python",
            "welcome": "輸入訊息開始對話；/help 查看指令。",
            "goodbye": "再見。",
            "prompt_symbol": "率> ",
            "response_label": " 率 ",
            "help_header": "可用指令",
        },
        "banner_hero": "┌───────┐\n│   率   │\n└───────┘",
    },
}


@dataclass
class Skin:
    name: str = "default"
    description: str = ""
    prompt_symbol: str = "> "
    tool_prefix: str = "┊"
    working: str = "⏳"
    thinking: str = "🧠"
    tool_emojis: dict[str, str] = field(default_factory=dict)
    colors: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_COLORS))
    spinner: dict[str, list] = field(
        default_factory=lambda: {
            key: list(value) for key, value in DEFAULT_SPINNER.items()
        }
    )
    branding: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_BRANDING))
    banner_logo: str = ""
    banner_hero: str = ""
    source: str = "default"

    def get_color(self, key: str, fallback: str = "") -> str:
        return self.colors.get(key) or fallback

    def get_branding(self, key: str, fallback: str = "") -> str:
        return self.branding.get(key) or fallback

    def _faces(self, key: str) -> list[str]:
        value = self.spinner.get(key) or DEFAULT_SPINNER[key]
        return [str(item) for item in value]

    def waiting_faces(self) -> list[str]:
        return self._faces("waiting_faces")

    def thinking_faces(self) -> list[str]:
        return self._faces("thinking_faces")

    def thinking_verbs(self) -> list[str]:
        return self._faces("thinking_verbs")

    def wings(self) -> list[tuple[str, str]]:
        pairs = self.spinner.get("wings") or []
        result = []
        for pair in pairs:
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                result.append((str(pair[0]), str(pair[1])))
        return result


def skins_dir() -> Path:
    return config_dir() / "skins"


def skin_path() -> Path:
    override = os.environ.get("OPENCODE_PYTHON_SKIN", "").strip()
    if override:
        return Path(override).expanduser()
    return config_dir() / "skin.json"


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _build(data: dict, *, name: str, source: str) -> Skin:
    colors = dict(DEFAULT_COLORS)
    raw_colors = data.get("colors")
    if isinstance(raw_colors, dict):
        colors.update({str(key): str(value) for key, value in raw_colors.items()})
    spinner = {key: list(value) for key, value in DEFAULT_SPINNER.items()}
    raw_spinner = data.get("spinner")
    if isinstance(raw_spinner, dict):
        for key, value in raw_spinner.items():
            if isinstance(value, list):
                spinner[str(key)] = list(value)
    branding = dict(DEFAULT_BRANDING)
    raw_branding = data.get("branding")
    if isinstance(raw_branding, dict):
        branding.update({str(key): str(value) for key, value in raw_branding.items()})
    emojis = data.get("tool_emojis")
    overrides = (
        {str(key): str(value) for key, value in emojis.items()}
        if isinstance(emojis, dict)
        else {}
    )
    prompt_symbol = str(
        data.get("prompt_symbol")
        or branding.get("prompt_symbol")
        or DEFAULT_BRANDING["prompt_symbol"]
    )
    return Skin(
        name=name,
        description=str(data.get("description") or ""),
        prompt_symbol=prompt_symbol,
        tool_prefix=str(data.get("tool_prefix") or "┊"),
        working=str(data.get("working") or "⏳"),
        thinking=str(data.get("thinking") or "🧠"),
        tool_emojis=overrides,
        colors=colors,
        spinner=spinner,
        branding=branding,
        banner_logo=str(data.get("banner_logo") or ""),
        banner_hero=str(data.get("banner_hero") or ""),
        source=source,
    )


def _load_file(path: Path) -> Skin | None:
    data = _read_json(path)
    if data is None:
        return None
    name = str(data.get("name") or path.stem)
    return _build(data, name=name, source=str(path))


def load_skin(path: str | Path | None = None, name: str | None = None) -> Skin:
    if path is not None:
        target = Path(path).expanduser()
        if not target.is_file():
            return Skin()
        return _load_file(target) or Skin(source=f"invalid:{target}")

    override = os.environ.get("OPENCODE_PYTHON_SKIN", "").strip()
    if override:
        target = Path(override).expanduser()
        if not target.is_file():
            return Skin()
        return _load_file(target) or Skin(source=f"invalid:{target}")

    chosen = (name or os.environ.get("OPENCODE_PYTHON_SKIN_NAME", "")).strip()
    if chosen:
        user_file = skins_dir() / f"{chosen}.json"
        if user_file.is_file():
            loaded = _load_file(user_file)
            if loaded:
                return loaded
        if chosen in BUILTIN_SKINS:
            data = {"name": chosen, **BUILTIN_SKINS[chosen]}
            return _build(data, name=chosen, source=f"builtin:{chosen}")
        return Skin(source=f"unknown:{chosen}")

    default_file = skin_path()
    if default_file.is_file():
        loaded = _load_file(default_file)
        if loaded:
            return loaded
        return Skin(source=f"invalid:{default_file}")
    return Skin()


def load_named_skin(name: str) -> Skin:
    return load_skin(name=name)


def list_skins() -> list[dict[str, str]]:
    result = [
        {
            "name": key,
            "description": str(data.get("description") or ""),
            "source": "builtin",
        }
        for key, data in BUILTIN_SKINS.items()
    ]
    directory = skins_dir()
    if directory.is_dir():
        for file in sorted(directory.glob("*.json")):
            data = _read_json(file)
            if not data:
                continue
            skin_name = str(data.get("name") or file.stem)
            if any(item["name"] == skin_name for item in result):
                continue
            result.append(
                {
                    "name": skin_name,
                    "description": str(data.get("description") or ""),
                    "source": "user",
                }
            )
    return result
