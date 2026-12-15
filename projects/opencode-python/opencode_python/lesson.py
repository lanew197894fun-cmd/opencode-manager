from __future__ import annotations

from pathlib import Path
from typing import Any

from .knowledge import knowledge_dir

REQUIRED_MARKERS = ("[環境]", "預防", "相關")


def lesson_dir(root: Path | None = None) -> Path:
    return ((root or knowledge_dir()) / "skill" / "lesson").resolve()


def check_file(path: Path) -> dict[str, Any]:
    missing: list[str] = []
    text = ""
    if not path.is_file():
        return {"file": str(path), "missing": ["檔案不存在"]}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"file": str(path), "missing": [f"讀取失敗：{exc}"]}
    if not text.strip():
        return {"file": str(path), "missing": ["內容為空"]}
    first_line = text.lstrip().splitlines()[0] if text.strip() else ""
    if not first_line.startswith("# "):
        missing.append("缺少一級標題（# ）")
    for marker in REQUIRED_MARKERS:
        if marker not in text:
            missing.append(f"缺少「{marker}」段落")
    if "](http" in text:
        missing.append("含外部連結（建議改為本機相對路徑）")
    return {"file": str(path), "missing": missing}


def check(*, root: Path | None = None, limit: int = 0) -> list[dict[str, Any]]:
    directory = lesson_dir(root)
    if not directory.is_dir():
        return []
    files = sorted(directory.glob("*.md"))
    if limit:
        files = files[-limit:]
    return [check_file(path) for path in files]


def format_result(result: dict[str, Any]) -> str:
    name = Path(result["file"]).name
    missing = result.get("missing") or []
    if not missing:
        return f"OK   {name}"
    return f"FAIL {name}\n  - " + "\n  - ".join(str(item) for item in missing)
