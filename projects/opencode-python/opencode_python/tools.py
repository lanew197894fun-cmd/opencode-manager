from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

from .skills import get_skill
from . import conversation, errors, evaluate, knowledge, lesson


def _inside_workspace(path: str, workspace: Path) -> Path:
    root = workspace.resolve()
    target = (root / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise PermissionError(f"Path is outside the workspace: {target}") from exc
    return target


MUTATING_TOOLS = {
    "write",
    "edit",
    "bash",
    "knowledge_save",
    "lesson_save",
    "conversation_save",
    "error_log",
}


def permission_subject(name: str, args: dict[str, Any]) -> str:
    if name == "bash":
        return str(args.get("command") or "")
    for key in ("file_path", "path"):
        value = args.get(key)
        if value:
            return str(value)
    return ""


def guard_action(
    name: str,
    subject: str,
    *,
    permission: Callable[[str, str], str | None] | None,
    approve: Callable[[str], bool] | None,
    confirm: Callable[[str], bool] | None,
) -> str | None:
    """依 permission 決策回傳 None（放行）或拒絕原因。"""
    decision = permission(name, subject) if permission else None
    if decision == "allow":
        return None
    if decision == "deny":
        return f"permission 拒絕 {name}：{subject or '(無)'}"
    if decision == "ask":
        confirmer = approve if name == "bash" else confirm
        if confirmer is None or not confirmer(subject):
            return f"{name} 未取得確認：{subject or '(無)'}"
        return None
    if name == "bash" and (approve is None or not approve(subject)):
        return "Shell command was not approved"
    return None


def tool_definitions(plugin_tools: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """OpenAI-compatible schemas for local core and bridged OpenCode tools."""
    defs = [
        ("read", "Read a text file with optional line range", {"file_path": {"type": "string"}, "offset": {"type": "integer"}, "limit": {"type": "integer"}}, ["file_path"]),
        ("write", "Create or overwrite a workspace file", {"file_path": {"type": "string"}, "content": {"type": "string"}}, ["file_path", "content"]),
        ("edit", "Replace an exact text occurrence in a workspace file", {"file_path": {"type": "string"}, "old_string": {"type": "string"}, "new_string": {"type": "string"}}, ["file_path", "old_string", "new_string"]),
        ("glob", "Find workspace files matching a glob pattern", {"pattern": {"type": "string"}}, ["pattern"]),
        ("grep", "Search workspace text files using a regular expression", {"pattern": {"type": "string"}, "path": {"type": "string"}}, ["pattern"]),
        ("bash", "Execute a shell command in the workspace (requires explicit approval)", {"command": {"type": "string"}, "timeout": {"type": "integer"}}, ["command"]),
        ("skill", "Load the complete instructions for an installed SKILL.md", {"name": {"type": "string"}}, ["name"]),
        ("knowledge_search", "Search the shared knowledge wiki index by keywords", {"query": {"type": "string"}, "project": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]),
        ("knowledge_list", "List knowledge entries filtered by project or category", {"project": {"type": "string"}, "category": {"type": "string"}, "limit": {"type": "integer"}}, []),
        ("knowledge_read", "Read a knowledge or wiki entry by id, title, or path", {"title": {"type": "string"}, "max_chars": {"type": "integer"}}, ["title"]),
        ("knowledge_save", "Save a wiki entry and append it to the shared index", {"title": {"type": "string"}, "content": {"type": "string"}, "category": {"type": "string"}, "project": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}, "summary": {"type": "string"}, "targets": {"type": "array", "items": {"type": "string"}}}, ["title", "content"]),
        ("lesson_save", "Save a lesson entry and append it to the shared index", {"title": {"type": "string"}, "content": {"type": "string"}, "project": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}, "summary": {"type": "string"}, "targets": {"type": "array", "items": {"type": "string"}}}, ["title", "content"]),
        ("conversation_save", "Append a message to the shared conversation JSONL log", {"content": {"type": "string"}, "role": {"type": "string"}, "project": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}}, ["content"]),
        ("conversation_search", "Search conversation logs by keywords (all words must match)", {"query": {"type": "string"}, "project": {"type": "string"}, "limit": {"type": "integer"}, "days": {"type": "integer"}}, ["query"]),
        ("conversation_read", "Read the most recent conversation records", {"project": {"type": "string"}, "limit": {"type": "integer"}, "days": {"type": "integer"}}, []),
        ("conversation_list", "List conversation log files with counts and last timestamp", {}, []),
        ("error_log", "Append an error record to the shared error log", {"symptom": {"type": "string"}, "project": {"type": "string"}, "command": {"type": "string"}, "result": {"type": "string"}, "note": {"type": "string"}}, ["symptom"]),
        ("error_list", "List recent error records filtered by project or date", {"project": {"type": "string"}, "since": {"type": "string"}, "limit": {"type": "integer"}}, []),
        ("lesson_check", "Check lesson files for required sections ([環境]/預防/相關)", {"limit": {"type": "integer"}}, []),
        ("fix_evaluate", "Verify a wiki fix page has 更新前/更新後/實測/[環境] sections", {"path": {"type": "string"}}, ["path"]),
        ("knowledge_evaluate", "Score knowledge index entries for quality (0-100, stars)", {"limit": {"type": "integer"}, "low_only": {"type": "boolean"}}, []),
        ("knowledge_dedup", "Find near-duplicate knowledge entries by title similarity", {"threshold": {"type": "number"}, "dry_run": {"type": "boolean"}}, []),
        ("knowledge_ask", "Answer-oriented knowledge lookup with token scoring", {"question": {"type": "string"}, "project": {"type": "string"}, "limit": {"type": "integer"}}, ["question"]),
        ("knowledge_related", "Find entries related by tags, project, or folder", {"title": {"type": "string"}, "limit": {"type": "integer"}}, ["title"]),
    ]
    builtin = [{"type": "function", "function": {"name": name, "description": description, "parameters": {"type": "object", "properties": props, "required": required, "additionalProperties": False}}} for name, description, props, required in defs]
    return builtin + (plugin_tools or [])


def execute_tool(
    name: str,
    args: dict[str, Any],
    workspace: str | Path,
    *,
    approve: Callable[[str], bool] | None = None,
    permission: Callable[[str, str], str | None] | None = None,
    confirm: Callable[[str], bool] | None = None,
) -> str:
    root = Path(workspace).resolve()

    def check() -> None:
        if name not in MUTATING_TOOLS:
            return
        reason = guard_action(
            name,
            permission_subject(name, args),
            permission=permission,
            approve=approve,
            confirm=confirm,
        )
        if reason:
            raise PermissionError(reason)

    if name == "read":
        path = _inside_workspace(str(args["file_path"]), root)
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        offset = max(1, int(args.get("offset", 1)))
        limit = min(2000, max(1, int(args.get("limit", 500))))
        end = min(len(lines), offset + limit - 1)
        return "\n".join(f"{i}|{lines[i - 1]}" for i in range(offset, end + 1))
    if name == "write":
        check()
        path = _inside_workspace(str(args["file_path"]), root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(args["content"]), encoding="utf-8")
        return f"Wrote {path.relative_to(root)}"
    if name == "edit":
        check()
        path = _inside_workspace(str(args["file_path"]), root)
        text = path.read_text(encoding="utf-8")
        old = str(args["old_string"])
        count = text.count(old)
        if count != 1:
            raise ValueError(f"Expected exactly one occurrence of old_string; found {count}")
        path.write_text(text.replace(old, str(args["new_string"]), 1), encoding="utf-8")
        return f"Edited {path.relative_to(root)}"
    if name == "glob":
        matches = sorted(root.glob(str(args["pattern"])))
        return "\n".join(str(p.relative_to(root)) for p in matches[:500]) or "No files matched."
    if name == "grep":
        regex = re.compile(str(args["pattern"]))
        search_root = _inside_workspace(str(args.get("path") or "."), root)
        paths = [search_root] if search_root.is_file() else search_root.rglob("*")
        found = []
        for path in paths:
            if not path.is_file() or path.is_symlink():
                continue
            try:
                if path.stat().st_size > 1_000_000:
                    continue
                for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                    if regex.search(line):
                        found.append(f"{path.relative_to(root)}:{line_no}:{line}")
                        if len(found) >= 500:
                            return "\n".join(found)
            except (OSError, UnicodeError):
                continue
        return "\n".join(found) or "No matches found."
    if name == "skill":
        skill = get_skill(str(args["name"]), root)
        if skill is None:
            raise KeyError(f"Skill not found: {args['name']}")
        return skill.content
    if name == "knowledge_search":
        hits = knowledge.search(
            str(args["query"]),
            limit=max(1, int(args.get("limit", 20))),
            project=str(args["project"]) if args.get("project") else None,
        )
        return "\n\n".join(knowledge.format_entry(entry) for entry in hits) or "查無符合的知識條目。"
    if name == "knowledge_list":
        hits = knowledge.list_entries(
            project=str(args["project"]) if args.get("project") else None,
            category=str(args["category"]) if args.get("category") else None,
            limit=max(1, int(args.get("limit", 30))),
        )
        return "\n\n".join(knowledge.format_entry(entry) for entry in hits) or "索引沒有符合的條目。"
    if name == "knowledge_read":
        found = knowledge.read(str(args["title"]), max_chars=max(0, int(args.get("max_chars", 0))))
        if found is None:
            raise KeyError(f"Knowledge entry not found: {args['title']}")
        entry, text = found
        return knowledge.format_entry(entry) + "\n\n" + (text or "（檔案不存在或為空）")
    if name == "knowledge_save":
        check()
        entry = knowledge.save_wiki(
            str(args["title"]),
            str(args["content"]),
            category=str(args.get("category") or "00-未歸類-SOP"),
            project=str(args.get("project") or knowledge.DEFAULT_PROJECT),
            tags=[str(tag) for tag in (args.get("tags") or [])],
            summary=str(args.get("summary") or ""),
            targets=[str(t) for t in (args.get("targets") or [])],
        )
        return f"已建立 {entry['id']} → {entry['path']}"
    if name == "lesson_save":
        check()
        entry = knowledge.save_lesson(
            str(args["title"]),
            str(args["content"]),
            project=str(args.get("project") or knowledge.DEFAULT_PROJECT),
            tags=[str(tag) for tag in (args.get("tags") or [])],
            summary=str(args.get("summary") or ""),
            targets=[str(t) for t in (args.get("targets") or [])],
        )
        return f"已建立 {entry['id']} → {entry['path']}"
    if name == "conversation_save":
        check()
        record = conversation.save(
            str(args["content"]),
            role=str(args.get("role") or "user"),
            project=str(args.get("project") or conversation.DEFAULT_PROJECT),
            tags=[str(tag) for tag in (args.get("tags") or [])],
        )
        return f"已記錄 {record['ts']} [{record['role']}] → {record['project']}"
    if name == "conversation_search":
        hits = conversation.search(
            str(args["query"]),
            project=str(args["project"]) if args.get("project") else None,
            limit=max(1, int(args.get("limit", 20))),
            days=int(args["days"]) if args.get("days") else None,
        )
        return "\n\n".join(conversation.format_record(record) for record in hits) or "查無符合的對話紀錄。"
    if name == "conversation_read":
        hits = conversation.recent(
            project=str(args["project"]) if args.get("project") else None,
            limit=max(1, int(args.get("limit", 10))),
            days=int(args["days"]) if args.get("days") else None,
        )
        return "\n\n".join(conversation.format_record(record) for record in hits) or "尚無對話紀錄。"
    if name == "conversation_list":
        rows = conversation.list_conversations()
        return "\n".join(f"{row['project']}: {row['count']} 筆，最後 {row['last']}" for row in rows) or "尚無對話紀錄。"
    if name == "error_log":
        check()
        record = errors.log(
            str(args["symptom"]),
            project=str(args.get("project") or errors.DEFAULT_PROJECT),
            command=str(args.get("command") or ""),
            result=str(args.get("result") or ""),
            note=str(args.get("note") or ""),
        )
        return f"已記錄錯誤 {record['ts']} → {errors.errors_file()}"
    if name == "error_list":
        hits = errors.list_errors(
            project=str(args["project"]) if args.get("project") else None,
            since=str(args["since"]) if args.get("since") else None,
            limit=max(1, int(args.get("limit", 50))),
        )
        return "\n\n".join(errors.format_record(record) for record in hits) or "查無錯誤紀錄。"
    if name == "lesson_check":
        rows = lesson.check(limit=max(0, int(args.get("limit", 0))))
        if not rows:
            return "找不到 lesson 檔案。"
        failed = [row for row in rows if row.get("missing")]
        text = "\n".join(lesson.format_result(row) for row in rows)
        return text + f"\n\n共 {len(rows)} 檔，{len(failed)} 檔待補。"
    if name == "fix_evaluate":
        missing = evaluate.fix_check(str(args["path"]))
        return "OK：四段齊全" if not missing else "缺漏：\n" + "\n".join(f"- {item}" for item in missing)
    if name == "knowledge_evaluate":
        rows = evaluate.evaluate(limit=max(0, int(args.get("limit", 0))), low_only=bool(args.get("low_only")))
        if not rows:
            return "沒有可評估的條目。"
        avg = sum(row["score"] for row in rows) / len(rows)
        body = "\n".join(
            f"{row['score']:3d} {row['stars']} {row['id']}  " + ("；".join(row["notes"]) or "")
            for row in rows
        )
        return body + f"\n\n共 {len(rows)} 筆，平均 {avg:.1f} 分。"
    if name == "knowledge_dedup":
        pairs = evaluate.dedup(
            threshold=float(args.get("threshold", 0.9)),
            dry_run=bool(args.get("dry_run", True)),
        )
        if not pairs:
            return "未發現相似度達門檻的條目。"
        body = "\n".join(
            f"{pair['ratio']:.3f} {pair['left']} ↔ {pair['right']}" for pair in pairs
        )
        return body + ("\n\n（dry_run＝true，未刪除任何條目）" if args.get("dry_run", True) else "")
    if name == "knowledge_ask":
        hits = knowledge.ask(
            str(args["question"]),
            limit=max(1, int(args.get("limit", 5))),
            project=str(args["project"]) if args.get("project") else None,
        )
        return "\n\n".join(knowledge.format_entry(entry) for entry in hits) or "查無相關知識。"
    if name == "knowledge_related":
        hits = knowledge.related(
            str(args["title"]),
            limit=max(1, int(args.get("limit", 10))),
        )
        return "\n\n".join(knowledge.format_entry(entry) for entry in hits) or "查無關聯條目。"
    if name == "bash":
        check()
        command = str(args["command"])
        timeout = min(600, max(1, int(args.get("timeout", 120))))
        proc = subprocess.run(command, cwd=root, shell=True, text=True, capture_output=True, timeout=timeout)
        output = (proc.stdout + proc.stderr).strip()
        return f"{output}\n(exit code {proc.returncode})" if output else f"(exit code {proc.returncode})"
    raise KeyError(f"Unknown tool: {name}")


def tool_result(name: str, args: dict[str, Any], workspace: str | Path, *, approve=None) -> str:
    try:
        return execute_tool(name, args, workspace, approve=approve)
    except Exception as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
