from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

CATEGORIES = ("00-未歸類-SOP", "01-環境設定", "02-架構設計", "03-問題修復", "04-工具配置", "05-知識管理")
PROJECTS = ("千問代理", "客戶端", "系統", "知識庫／通用")
DEFAULT_PROJECT = "知識庫／通用"
SLUG_PATTERN = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff\-]+")
REMOTE_KEYS = {"remote", "remoteEntries"}


def knowledge_dir() -> Path:
    override = os.environ.get("OPENCODE_KNOWLEDGE_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    from .config import portable_root

    return (portable_root().parent / ".opencode").resolve()


def index_path(root: Path | None = None) -> Path:
    return (root or knowledge_dir()) / "wiki-index.json"


def _empty_index() -> dict[str, Any]:
    return {
        "entries": [],
        "projects": {"projectRefs": {}},
        "links": {},
        "updated": datetime.now().strftime("%Y-%m-%d"),
    }


def read_index(root: Path | None = None) -> dict[str, Any]:
    path = index_path(root)
    if not path.is_file():
        return _empty_index()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"索引根節點必須是物件：{path}")
    data.setdefault("entries", [])
    data.setdefault("links", {})
    data.setdefault("projects", {}).setdefault("projectRefs", {})
    return data


def write_index(data: dict[str, Any], root: Path | None = None) -> Path:
    path = index_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated"] = datetime.now().strftime("%Y-%m-%d")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def slugify(title: str, fallback: str = "entry") -> str:
    base = SLUG_PATTERN.sub("-", title.strip()).strip("-")
    base = re.sub(r"-{2,}", "-", base)[:60].strip("-")
    return base or fallback


def _entry_text(entry: dict[str, Any]) -> str:
    tags = entry.get("tags") or []
    return " ".join(
        str(part)
        for part in [
            entry.get("title", ""),
            entry.get("id", ""),
            entry.get("path", ""),
            entry.get("summary", ""),
            " ".join(str(tag) for tag in tags),
        ]
    ).lower()


def _score(entry: dict[str, Any], tokens: list[str]) -> int:
    title = str(entry.get("title", "")).lower()
    ids = str(entry.get("id", "")).lower()
    path = str(entry.get("path", "")).lower()
    summary = str(entry.get("summary", "")).lower()
    tags = " ".join(str(tag) for tag in (entry.get("tags") or [])).lower()
    total = 0
    for token in tokens:
        hit = 0
        hit += 5 if token in title else 0
        hit += 3 if token in tags else 0
        hit += 2 if token in ids else 0
        hit += 2 if token in summary else 0
        hit += 1 if token in path else 0
        if not hit:
            return 0
        total += hit
    return total


def search(query: str, *, limit: int = 20, project: str | None = None, root: Path | None = None) -> list[dict[str, Any]]:
    tokens = [token.lower() for token in query.split() if token.strip()]
    if not tokens:
        return []
    entries = read_index(root)["entries"]
    scored = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if project and entry.get("project") != project:
            continue
        score = _score(entry, tokens)
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("date", "")), str(item[1].get("title", ""))))
    return [entry for _, entry in scored[:limit]]


def _tokens(text: str) -> list[str]:
    lowered = text.lower()
    words = re.findall(r"[a-z0-9_\-]{2,}", lowered)
    cjk = "".join(ch for ch in lowered if "\u4e00" <= ch <= "\u9fff")
    grams = [cjk[index : index + 2] for index in range(len(cjk) - 1)]
    return list(dict.fromkeys(words + grams))


def _score_any(entry: dict[str, Any], tokens: list[str]) -> int:
    title = str(entry.get("title", "")).lower()
    ids = str(entry.get("id", "")).lower()
    path = str(entry.get("path", "")).lower()
    summary = str(entry.get("summary", "")).lower()
    tags = " ".join(str(tag) for tag in (entry.get("tags") or [])).lower()
    total = 0
    matched = 0
    for token in tokens:
        hit = 0
        hit += 5 if token in title else 0
        hit += 3 if token in tags else 0
        hit += 2 if token in ids else 0
        hit += 2 if token in summary else 0
        hit += 1 if token in path else 0
        if hit:
            matched += 1
            total += hit
    return total + matched * 3


def ask(question: str, *, limit: int = 5, project: str | None = None, root: Path | None = None) -> list[dict[str, Any]]:
    tokens = _tokens(question)
    if not tokens:
        return []
    scored = []
    for entry in read_index(root)["entries"]:
        if not isinstance(entry, dict):
            continue
        if project and entry.get("project") != project:
            continue
        score = _score_any(entry, tokens)
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("date", "")), str(item[1].get("title", ""))))
    return [entry for _, entry in scored[:limit]]


def related(title_or_id: str, *, limit: int = 10, root: Path | None = None) -> list[dict[str, Any]]:
    data = read_index(root)
    entries = [entry for entry in data["entries"] if isinstance(entry, dict)]
    target = _resolve_entry(entries, title_or_id)
    if target is None:
        return []
    tags = {str(tag).lower() for tag in (target.get("tags") or [])}
    folder = str(Path(str(target.get("path", ""))).parent)
    scored = []
    for entry in entries:
        if entry.get("id") == target.get("id"):
            continue
        score = 0
        score += 3 * len(tags & {str(tag).lower() for tag in (entry.get("tags") or [])})
        score += 2 if entry.get("project") == target.get("project") else 0
        score += 1 if str(Path(str(entry.get("path", ""))).parent) == folder else 0
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda item: (-item[0], str(item[1].get("date", "%s"))))
    return [entry for _, entry in scored[:limit]]


def list_entries(*, project: str | None = None, category: str | None = None, limit: int = 30, root: Path | None = None) -> list[dict[str, Any]]:
    entries = read_index(root)["entries"]
    result = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if project and entry.get("project") != project:
            continue
        if category and category not in str(entry.get("path", "")):
            continue
        result.append(entry)
    result.sort(key=lambda item: (str(item.get("date", "")), str(item.get("title", ""))), reverse=True)
    return result[:limit]


def _resolve_entry(entries: list[dict[str, Any]], target: str) -> dict[str, Any] | None:
    needle = target.strip().lower()
    for entry in entries:
        if str(entry.get("id", "")).lower() == needle:
            return entry
    for entry in entries:
        if needle in str(entry.get("title", "")).lower():
            return entry
    for entry in entries:
        if needle in str(entry.get("path", "")).lower():
            return entry
    return None


def find(title_or_id: str, *, root: Path | None = None) -> dict[str, Any] | None:
    return _resolve_entry(read_index(root)["entries"], title_or_id)


def read(title_or_id: str, *, max_chars: int = 0, root: Path | None = None) -> tuple[dict[str, Any], str] | None:
    base = root or knowledge_dir()
    entry = find(title_or_id, root=base)
    if not entry:
        return None
    path = Path(str(entry.get("path", "")))
    path = path if path.is_absolute() else base / path
    if not path.is_file():
        return entry, ""
    text = path.read_text(encoding="utf-8", errors="replace")
    if max_chars and len(text) > max_chars:
        text = text[:max_chars]
    return entry, text


def preview(title_or_id: str, *, max_chars: int = 320, root: Path | None = None) -> str:
    result = read(title_or_id, max_chars=max_chars, root=root)
    if not result:
        return ""
    return result[1]


def _append_link(data: dict[str, Any], entry_id: str, entry_type: str, targets: list[str] | None) -> None:
    data["links"][entry_id] = {"targets": [t for t in (targets or []) if t], "type": entry_type}


def _append_project_ref(data: dict[str, Any], project: str, entry_id: str) -> None:
    refs = data["projects"]["projectRefs"].setdefault(project, [])
    if entry_id not in refs:
        refs.append(entry_id)


def _ensure_project(data: dict[str, Any], project: str) -> None:
    projects = data["projects"]
    valid = projects.setdefault("validValues", list(PROJECTS))
    if project not in valid:
        raise ValueError(f"project 必須是 {valid} 之一，收到 {project!r}")


def _write_markdown(base: Path, relative: Path, content: str) -> Path:
    path = base / relative
    if path.exists():
        raise FileExistsError(f"檔案已存在，不覆蓋：{path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if content.endswith("\n") else content + "\n", encoding="utf-8")
    return path


def save_wiki(
    title: str,
    content: str,
    *,
    category: str = "00-未歸類-SOP",
    project: str = DEFAULT_PROJECT,
    tags: list[str] | None = None,
    summary: str = "",
    targets: list[str] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    base = root or knowledge_dir()
    if not title.strip():
        raise ValueError("title 不可為空")
    if not content.strip():
        raise ValueError("content 不可為空")
    if category not in CATEGORIES:
        raise ValueError(f"category 必須是 {CATEGORIES} 之一，收到 {category!r}")
    data = read_index(base)
    _ensure_project(data, project)
    date = datetime.now().strftime("%Y-%m-%d")
    slug = slugify(title)
    entry_id = f"wiki-{date}-{slug}"
    if any(isinstance(e, dict) and e.get("id") == entry_id for e in data["entries"]):
        raise FileExistsError(f"索引已存在相同 id，不覆蓋：{entry_id}")
    relative = Path("wiki") / category / f"{date}-{slug}.md"
    _write_markdown(base, relative, content)
    entry = {
        "id": entry_id,
        "type": "wiki",
        "project": project,
        "title": title,
        "path": relative.as_posix(),
        "tags": list(tags or []),
        "date": date,
        "summary": summary.strip() or content.strip().splitlines()[0][:120],
    }
    data["entries"].append(entry)
    _append_link(data, entry_id, "wiki", targets)
    _append_project_ref(data, project, entry_id)
    write_index(data, base)
    return entry


def save_lesson(
    title: str,
    content: str,
    *,
    project: str = DEFAULT_PROJECT,
    tags: list[str] | None = None,
    summary: str = "",
    targets: list[str] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    base = root or knowledge_dir()
    if not title.strip():
        raise ValueError("title 不可為空")
    if not content.strip():
        raise ValueError("content 不可為空")
    data = read_index(base)
    _ensure_project(data, project)
    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    slug = slugify(title)
    entry_id = f"lesson-{now.strftime('%Y-%m-%d-%H%M')}-{slug}"
    if any(isinstance(e, dict) and e.get("id") == entry_id for e in data["entries"]):
        raise FileExistsError(f"索引已存在相同 id，不覆蓋：{entry_id}")
    relative = Path("skill") / "lesson" / f"{now.strftime('%Y-%m-%d-%H%M')}-{slug}.md"
    _write_markdown(base, relative, content)
    entry = {
        "id": entry_id,
        "type": "lesson",
        "project": project,
        "title": title,
        "path": relative.as_posix(),
        "tags": list(tags or []),
        "date": date,
        "summary": summary.strip() or content.strip().splitlines()[0][:120],
    }
    data["entries"].append(entry)
    _append_link(data, entry_id, "lesson", targets)
    _append_project_ref(data, project, entry_id)
    write_index(data, base)
    return entry


def append_changelog(line: str, *, section: str = "Fixed", root: Path | None = None) -> Path:
    base = root or knowledge_dir()
    path = base / "CHANGELOG.md"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    date = datetime.now().strftime("%Y-%m-%d")
    bullet = f"- {line.strip()}\n"
    if not text.strip():
        path.write_text(f"# CHANGELOG\n\n## {date}\n\n### {section}\n{bullet}", encoding="utf-8")
        return path
    day = text.find(f"## {date}")
    if day == -1:
        first = text.find("## ")
        head = f"## {date}\n\n### {section}\n{bullet}\n"
        text = head + text if first == -1 else text[:first] + head + text[first:]
        path.write_text(text, encoding="utf-8")
        return path
    block = text.find(f"### {section}", day)
    if block == -1:
        next_day = text.find("## ", day + 3)
        insert = len(text) if next_day == -1 else next_day
        text = text[:insert] + f"\n### {section}\n{bullet}\n" + text[insert:]
        path.write_text(text, encoding="utf-8")
        return path
    line_start = text.find("\n", block) + 1
    text = text[:line_start] + bullet + text[line_start:]
    path.write_text(text, encoding="utf-8")
    return path


def format_entry(entry: dict[str, Any]) -> str:
    tags = ", ".join(str(tag) for tag in (entry.get("tags") or []))
    lines = [
        f"📄 {entry.get('title', '')} [{entry.get('project', '')}]",
        f"   id: {entry.get('id', '')}",
    ]
    if tags:
        lines.append(f"   tags: {tags}")
    lines.append(f"   path: {entry.get('path', '')}")
    if entry.get("summary"):
        lines.append(f"   {entry['summary']}")
    return "\n".join(lines)
