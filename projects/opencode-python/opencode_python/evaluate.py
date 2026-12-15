from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from .knowledge import PROJECTS, knowledge_dir, read_index

FIX_MARKERS = ("更新前", "更新後", "實測", "[環境]")


def _resolves(relative: str, root: Path | None) -> bool:
    base = root or knowledge_dir()
    candidates = (base / relative, base / "wiki" / relative, base.parent / relative)
    return any(candidate.is_file() for candidate in candidates)


def _stars(score: int) -> str:
    if score >= 90:
        return "★★★★★"
    if score >= 75:
        return "★★★★☆"
    if score >= 60:
        return "★★★☆☆"
    if score >= 40:
        return "★★☆☆☆"
    return "★☆☆☆☆"


def score_entry(entry: dict[str, Any], *, root: Path | None = None) -> dict[str, Any]:
    score = 0
    notes: list[str] = []
    title = str(entry.get("title", "")).strip()
    summary = str(entry.get("summary", "")).strip()
    tags = entry.get("tags") or []
    path = str(entry.get("path", "")).strip()
    project = str(entry.get("project", "")).strip()

    if 6 <= len(title) <= 80:
        score += 20
    else:
        notes.append("標題長度不佳（建議 6-80 字）")
    if len(summary) >= 20:
        score += 20
    else:
        notes.append("摘要過短（建議 ≥20 字）")
    if len(tags) >= 3:
        score += 20
    else:
        notes.append("標籤少於 3 個")
    if path and _resolves(path, root):
        score += 15
    else:
        notes.append("對應檔案不存在")
    if project in PROJECTS:
        score += 15
    else:
        notes.append(f"專案分類不在清單：{project or '空'}")
    links = entry.get("links")
    if isinstance(links, list) and links:
        score += 10
    else:
        notes.append("無關聯條目")
    return {"id": entry.get("id", ""), "title": title, "score": score, "stars": _stars(score), "notes": notes}


def evaluate(*, root: Path | None = None, limit: int = 0, low_only: bool = False) -> list[dict[str, Any]]:
    data = read_index(root)
    index_links = data.get("links") or {}
    rows = []
    for entry in data.get("entries", []):
        if not isinstance(entry, dict):
            continue
        enriched = dict(entry)
        if entry.get("id") in index_links:
            enriched["links"] = [index_links[str(entry.get("id"))]]
        row = score_entry(enriched, root=root)
        if low_only and row["score"] >= 60:
            continue
        rows.append(row)
    rows.sort(key=lambda item: item["score"])
    return rows[:limit] if limit else rows


def _name(title: str) -> str:
    return "".join(ch for ch in title.lower() if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")


def _kind(entry: dict[str, Any]) -> str:
    kind = str(entry.get("type", "")).strip()
    if kind:
        return kind
    ident = str(entry.get("id", ""))
    for prefix in ("lesson-", "wiki-"):
        if ident.startswith(prefix):
            return prefix[:-1]
    return ""


def dedup(*, root: Path | None = None, threshold: float = 0.9, dry_run: bool = True) -> list[dict[str, Any]]:
    entries = [entry for entry in read_index(root).get("entries", []) if isinstance(entry, dict)]
    names = [_name(str(entry.get("title", ""))) for entry in entries]
    pairs = []
    for left in range(len(entries)):
        for right in range(left + 1, len(entries)):
            if not names[left] or not names[right]:
                continue
            left_kind, right_kind = _kind(entries[left]), _kind(entries[right])
            if left_kind and right_kind and left_kind != right_kind:
                continue
            ratio = difflib.SequenceMatcher(None, names[left], names[right]).ratio()
            if ratio >= threshold:
                pairs.append(
                    {
                        "left": entries[left].get("id", ""),
                        "right": entries[right].get("id", ""),
                        "left_title": entries[left].get("title", ""),
                        "right_title": entries[right].get("title", ""),
                        "ratio": round(ratio, 3),
                        "dry_run": dry_run,
                    }
                )
    pairs.sort(key=lambda item: item["ratio"], reverse=True)
    return pairs


def fix_check(path: str | Path) -> list[str]:
    target = Path(path).expanduser()
    if not target.is_file():
        return ["檔案不存在"]
    text = target.read_text(encoding="utf-8")
    return [f"缺少「{marker}」" for marker in FIX_MARKERS if marker not in text]
