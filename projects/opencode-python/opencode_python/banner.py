from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .icons import get_display_width, get_tool_icon
from .registry import TOOL_EMOJIS

RESET = "\x1b[0m"

LOGO = (
    " ██████╗ ██████╗ ███████╗███╗   ██╗ ██████╗ ██████╗ ██████╗ ███████╗\n"
    "██╔═══██╗██╔══██╗██╔════╝████╗  ██║██╔════╝██╔═══██╗██╔══██╗██╔════╝\n"
    "██║   ██║██████╔╝█████╗  ██╔██╗ ██║██║     ██║   ██║██║  ██║█████╗  \n"
    "██║   ██║██╔═══╝ ██╔══╝  ██║╚██╗██║██║     ██║   ██║██║  ██║██╔══╝  \n"
    "╚██████╔╝██║     ███████╗██║ ╚████║╚██████╗╚██████╔╝██████╔╝███████╗\n"
    " ╚═════╝ ╚═╝     ╚══════╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚═════╝ ╚══════╝"
)

MINI = "◆ OPENCODE PYTHON"

COMMANDS = "/help  /models  /model <id>  /icon <情境>  /skin <名稱>  /exit"


def supports_color(stream=None) -> bool:
    target = stream or sys.stdout
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    return bool(getattr(target, "isatty", lambda: False)())


def _rgb(color: str, text: str) -> str:
    value = color.lstrip("#")
    if len(value) != 6:
        return text
    try:
        red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    except ValueError:
        return text
    return f"\x1b[38;2;{red};{green};{blue}m{text}{RESET}"


def _fit(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if get_display_width(text) <= width:
        return text
    out = ""
    for char in text:
        if get_display_width(out + char) > width - 1:
            break
        out += char
    return out + "…"


def _pad(text: str, width: int) -> str:
    return text + " " * max(width - get_display_width(text), 0)


def _short_path(value: str | Path) -> str:
    raw = str(value)
    home = str(Path.home())
    if raw == home:
        return "~"
    if raw.startswith(home + os.sep):
        return "~" + raw[len(home) :]
    return raw


def _source_label(skin) -> str:
    source = str(skin.source)
    if source == "default":
        return "內建預設"
    if source.startswith("builtin:"):
        return "內建"
    return _short_path(source)


def _tool_row(skin, limit: int = 8) -> str:
    names = list(TOOL_EMOJIS)[:limit]
    overrides = getattr(skin, "tool_emojis", None) or None
    return "  ".join(f"{get_tool_icon(name, overrides)} {name}" for name in names)


def render(
    skin,
    *,
    model: str,
    workspace: str | Path,
    version: str,
    knowledge: str | Path = "",
    width: int = 80,
    color: bool = True,
) -> str:
    accent = skin.get_color("banner_accent", "#7dd3fc")
    border = skin.get_color("banner_border", "#38bdf8")
    dim = skin.get_color("banner_dim", "#64748b")
    text = skin.get_color("banner_text", "#e2e8f0")
    title = skin.get_color("banner_title", "#5ee7ff")

    def paint(value: str, tone: str) -> str:
        return _rgb(tone, value) if color else value

    box = max(min(width - 1, 72), 40)
    inner = box - 4
    logo = skin.banner_logo or LOGO
    head = logo.splitlines() if width >= 80 else [MINI]
    lines = [paint(line, title) for line in head]

    if skin.banner_hero:
        lines.append("")
        lines.extend(
            paint("  " + line, accent) for line in skin.banner_hero.splitlines()
        )

    heading = f"{skin.get_branding('agent_name', 'OpenCode Python')} v{version}"
    rule = max(box - 5 - get_display_width(heading), 0)
    lines.append("")
    lines.append(paint("╭─ " + heading + " " + "─" * rule + "╮", border))

    rows = [
        ("選定模型", model),
        ("版本", version),
        ("工作區", _short_path(workspace)),
        ("知識庫", _short_path(knowledge) if knowledge else "(未設定)"),
        ("皮膚", f"{skin.name} ({_source_label(skin)})"),
        ("工具", _tool_row(skin)),
    ]
    label_w = max(get_display_width(label) for label, _ in rows)
    for label, value in rows:
        prefix = paint(_pad(label, label_w) + " ", dim)
        lines.append(
            paint("│ ", border)
            + prefix
            + paint(_pad(_fit(value, inner - label_w - 1), inner - label_w - 1), text)
            + paint(" │", border)
        )

    lines.append(paint("├" + "─" * (box - 2) + "┤", border))
    welcome = skin.get_branding("welcome", "輸入訊息開始對話。")
    prompt = skin.prompt_symbol.rstrip() or ">"
    lines.append(
        paint("│ ", border)
        + paint(_pad(_fit(welcome, inner), inner), accent)
        + paint(" │", border)
    )
    lines.append(
        paint("│ ", border)
        + paint(_pad(_fit(COMMANDS, inner), inner), dim)
        + paint(" │", border)
    )
    lines.append(
        paint("│ ", border)
        + paint(_pad(_fit(f"發話欄位  {prompt}", inner), inner), text)
        + paint(" │", border)
    )
    lines.append(paint("╰" + "─" * (box - 2) + "╯", border))
    return "\n".join(lines)


def print_banner(
    skin,
    *,
    model: str,
    workspace: str | Path,
    version: str,
    knowledge: str | Path = "",
    stream=None,
    color: bool | None = None,
) -> None:
    target = stream or sys.stdout
    use_color = supports_color(target) if color is None else color
    width = shutil.get_terminal_size((80, 24)).columns
    target.write(
        render(
            skin,
            model=model,
            workspace=workspace,
            version=version,
            knowledge=knowledge,
            width=width,
            color=use_color,
        )
        + "\n"
    )
    target.flush()
