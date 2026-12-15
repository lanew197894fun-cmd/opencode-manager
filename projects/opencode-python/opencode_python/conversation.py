from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .knowledge import DEFAULT_PROJECT, knowledge_dir

_FILE_PATTERN = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff\-]+")


def conversation_dir(root: Path | None = None) -> Path:
    override = os.environ.get("OPENCODE_CONVERSATION_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return ((root or knowledge_dir()) / "conversations").resolve()


def _project_file(project: str, root: Path | None = None) -> Path:
    name = _FILE_PATTERN.sub("-", project.strip()).strip("-") or "default"
    return conversation_dir(root) / f"{name}.jsonl"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def save(
    content: str,
    *,
    role: str = "user",
    project: str = DEFAULT_PROJECT,
    tags: list[str] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    text = content.strip()
    if not text:
        raise ValueError("內容不可為空")
    record = {
        "ts": _now(),
        "role": role.strip() or "user",
        "project": project.strip() or DEFAULT_PROJECT,
        "content": text,
        "tags": [str(tag) for tag in (tags or [])],
    }
    path = _project_file(record["project"], root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def _load(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            records.append(item)
    return records


def _files(project: str | None, root: Path | None) -> list[Path]:
    if project:
        return [_project_file(project, root)]
    directory = conversation_dir(root)
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.jsonl"))


def _newest(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    records.sort(key=lambda item: str(item.get("ts", "")))
    records.reverse()
    return records


def _within(record: dict[str, Any], days: int | None) -> bool:
    if not days:
        return True
    try:
        stamp = datetime.strptime(str(record.get("ts", "")), "%Y-%m-%d %H:%M")
    except ValueError:
        return False
    return stamp >= datetime.now() - timedelta(days=days)


def search(
    query: str,
    *,
    project: str | None = None,
    limit: int = 20,
    days: int | None = None,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    tokens = [token.lower() for token in query.split() if token.strip()]
    if not tokens:
        return []
    limit = max(0, int(limit))
    hits = []
    for path in _files(project, root):
        for record in _load(path):
            if not _within(record, days):
                continue
            blob = " ".join(
                [str(record.get("content", "")), str(record.get("role", "")), " ".join(record.get("tags") or [])]
            ).lower()
            if all(token in blob for token in tokens):
                hits.append(record)
    return _newest(hits)[:limit]


def recent(
    *,
    project: str | None = None,
    limit: int = 10,
    days: int | None = None,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    limit = max(0, int(limit))
    records = []
    for path in _files(project, root):
        for record in _load(path):
            if _within(record, days):
                records.append(record)
    return _newest(records)[:limit]


def list_conversations(*, root: Path | None = None) -> list[dict[str, Any]]:
    rows = []
    for path in _files(None, root):
        records = _load(path)
        if not records:
            continue
        rows.append(
            {
                "project": path.stem,
                "path": str(path),
                "count": len(records),
                "last": str(records[-1].get("ts", "")),
            }
        )
    rows.sort(key=lambda item: item["last"], reverse=True)
    return rows


def summary(
    *,
    project: str | None = None,
    limit: int = 5,
    max_chars: int = 200,
    days: int | None = None,
    root: Path | None = None,
) -> str:
    records = recent(project=project, limit=limit, days=days, root=root)
    lines = []
    for record in reversed(records):
        content = " ".join(str(record.get("content", "")).split())[:max_chars]
        lines.append(f"- {record.get('ts', '')} [{record.get('role', '')}] {content}")
    return "\n".join(lines)


def format_record(record: dict[str, Any]) -> str:
    lines = [
        f"{record.get('ts', '')} [{record.get('role', '')}] {record.get('project', '')}",
        str(record.get("content", "")),
    ]
    tags = record.get("tags") or []
    if tags:
        lines.append("tags: " + ", ".join(str(tag) for tag in tags))
    return "\n".join(lines)


def delete_conversation(project: str, *, root: Path | None = None) -> Path:
    path = _project_file(project, root)
    if not path.exists():
        raise FileNotFoundError(f"找不到對話紀錄：{project}")
    path.unlink()
    return path


def export_conversation(
    project: str | None = None,
    *,
    limit: int = 0,
    days: int | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    limit = int(limit)
    if project:
        path = _project_file(project, root)
        if not path.exists():
            raise FileNotFoundError(f"找不到對話紀錄：{project}")
    cap = 10**9 if limit <= 0 else limit
    records = recent(project=project, limit=cap, days=days, root=root)
    records = list(reversed(records))
    return {
        "project": project or "all",
        "count": len(records),
        "messages": records,
    }
