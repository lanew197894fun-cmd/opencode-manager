from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .knowledge import DEFAULT_PROJECT, knowledge_dir


def errors_dir(root: Path | None = None) -> Path:
    override = os.environ.get("OPENCODE_ERROR_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return ((root or knowledge_dir()) / "errors").resolve()


def errors_file(root: Path | None = None) -> Path:
    return errors_dir(root) / "errors.jsonl"


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def log(
    symptom: str,
    *,
    project: str = DEFAULT_PROJECT,
    command: str = "",
    result: str = "",
    note: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    text = symptom.strip()
    if not text:
        raise ValueError("症狀不可為空")
    record = {
        "ts": _now(),
        "project": project.strip() or DEFAULT_PROJECT,
        "symptom": text,
        "command": command.strip(),
        "result": result.strip(),
        "note": note.strip(),
    }
    path = errors_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def _load(root: Path | None) -> list[dict[str, Any]]:
    path = errors_file(root)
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


def list_errors(
    *,
    project: str | None = None,
    since: str | None = None,
    limit: int = 50,
    root: Path | None = None,
) -> list[dict[str, Any]]:
    records = _load(root)
    if project:
        records = [item for item in records if item.get("project") == project]
    if since:
        records = [item for item in records if str(item.get("ts", "")) >= since]
    records.sort(key=lambda item: str(item.get("ts", "")))
    records.reverse()
    return records[:limit]


def format_record(record: dict[str, Any]) -> str:
    lines = [f"{record.get('ts', '')} [{record.get('project', '')}] {record.get('symptom', '')}"]
    if record.get("command"):
        lines.append(f"  command: {record['command']}")
    if record.get("result"):
        lines.append(f"  result: {record['result']}")
    if record.get("note"):
        lines.append(f"  note: {record['note']}")
    return "\n".join(lines)
