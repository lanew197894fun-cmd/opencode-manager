from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    location: Path
    content: str


def _frontmatter(text: str) -> tuple[dict[str, str], str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() in {"---", "..."})
    except StopIteration:
        return None
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        fields[key.strip()] = value
    body = "\n".join(lines[end + 1 :])
    if text.endswith("\n"):
        body += "\n"
    return fields, body


def _read_skill(path: Path) -> Skill | None:
    try:
        parsed = _frontmatter(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return None
    if parsed is None:
        return None
    metadata, body = parsed
    name = metadata.get("name", "").strip()
    description = metadata.get("description", "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", name) or not description:
        return None
    return Skill(name=name, description=description, location=path.resolve(), content=body)


def _skill_files(directory: Path):
    """Yield SKILL.md files, without recursively following symlinked directories."""
    if not directory.is_dir():
        return
    for current, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(current) / d).is_symlink())
        if "SKILL.md" in files:
            yield Path(current) / "SKILL.md"


def discover_skills(
    directory: str | Path | None = None,
    *,
    home: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[Skill]:
    """Discover OpenCode/Claude/Agents compatible SKILL.md files.

    Later entries override earlier entries with the same name. Roots are
    visited global first, then project ancestors from outermost to nearest.
    """
    project = Path(directory or Path.cwd()).resolve()
    user_home = Path(home or Path.home()).expanduser().resolve()
    cfg = config or {}
    roots: list[Path] = [
        user_home / ".config/opencode/skill",
        user_home / ".config/opencode/skills",
        user_home / ".claude/skills",
        user_home / ".agents/skills",
    ]
    ancestors = list(reversed([project, *project.parents]))
    for parent in ancestors:
        roots.extend(
            [
                parent / ".opencode/skill",
                parent / ".opencode/skills",
                parent / ".claude/skills",
                parent / ".agents/skills",
            ]
        )
    for item in (cfg.get("skills") or {}).get("paths", []):
        path = Path(str(item)).expanduser()
        roots.append(path if path.is_absolute() else project / path)

    found: dict[str, Skill] = {}
    seen_paths: set[Path] = set()
    for root in roots:
        for path in _skill_files(root):
            resolved = path.resolve()
            if resolved in seen_paths:
                continue
            seen_paths.add(resolved)
            skill = _read_skill(path)
            if skill:
                found[skill.name] = skill
    return sorted(found.values(), key=lambda skill: skill.name.casefold())


def get_skill(
    name: str,
    directory: str | Path | None = None,
    *,
    home: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> Skill | None:
    return next((skill for skill in discover_skills(directory, home=home, config=config) if skill.name == name), None)
