from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path

from . import VERSION, __version__
from .client import (
    chat_once,
    chat_with_tools,
    extract_reasoning,
    extract_text,
    list_remote_models,
)
from .config import (
    DEFAULT_CONFIG_TEMPLATE,
    ConfigError,
    config_path,
    env_file_path,
    load_last_model,
    load_models,
    load_settings,
    normalize_permissions,
    portable_root,
    resolve_model,
    resolve_model_info,
    resolve_permission,
    save_last_model,
    state_path,
    validate_config,
)
from .banner import print_banner
from .icons import (
    format_all,
    get_display_width,
    get_tool_icon,
    resolve as resolve_icon,
    resolve_tool_icon,
)
from .skin import list_skins, load_named_skin, load_skin
from .skills import discover_skills, get_skill
from . import conversation, errors, evaluate, knowledge, lesson


def _print(msg: str = "") -> None:
    sys.stdout.write(msg + "\n")


def cmd_skills(args: argparse.Namespace) -> int:
    try:
        config, _ = load_settings()
    except (OSError, ValueError) as exc:
        _print(f"[ERROR] 無法讀取設定：{exc}")
        return 2
    if args.name:
        skill = get_skill(args.name, portable_root(), config=config)
        if skill is None:
            _print(f"找不到技能：{args.name}")
            return 1
        _print(f"# {skill.name} — {skill.description}\n來源：{skill.location}\n")
        _print(skill.content.rstrip())
        return 0
    skills = discover_skills(portable_root(), config=config)
    if not skills:
        _print(
            "目前沒有發現技能。可將 SKILL.md 放到 .opencode/skills/<name>/，或在設定的 skills.paths 指定目錄。"
        )
        return 0
    for skill in skills:
        _print(f"- {skill.name}: {skill.description}  [{skill.location}]")
    return 0


def _knowledge_usage() -> int:
    root = knowledge.knowledge_dir()
    _print(f"知識根：{root}")
    _print(
        f"索引：{knowledge.index_path(root)}（存在：{knowledge.index_path(root).is_file()}）"
    )
    _print(
        "用法：knowledge search <關鍵詞> | ask <問題> | related <id> | read <id／標題> | list | save | changelog"
    )
    return 0


def cmd_knowledge_search(args: argparse.Namespace) -> int:
    hits = knowledge.search(
        " ".join(args.query), limit=args.limit, project=args.project
    )
    if not hits:
        _print(f"查無符合的知識條目（根：{knowledge.knowledge_dir()}）")
        return 1
    for entry in hits:
        _print(knowledge.format_entry(entry))
        _print()
    return 0


def cmd_knowledge_read(args: argparse.Namespace) -> int:
    found = knowledge.read(args.title, max_chars=args.max_chars)
    if found is None:
        _print(f"找不到條目：{args.title}")
        return 1
    entry, text = found
    _print(knowledge.format_entry(entry))
    _print()
    _print(text or "（檔案不存在或為空）")
    return 0


def cmd_knowledge_list(args: argparse.Namespace) -> int:
    hits = knowledge.list_entries(
        project=args.project, category=args.category, limit=args.limit
    )
    for entry in hits:
        _print(knowledge.format_entry(entry))
    if hits:
        _print()
    _print(f"共 {len(hits)} 筆（根：{knowledge.knowledge_dir()}）")
    return 0


def _content_from(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def cmd_knowledge_save(args: argparse.Namespace) -> int:
    try:
        content = _content_from(args.file)
    except OSError as exc:
        _print(f"[ERROR] 讀取內容失敗：{exc}")
        return 1
    tags = [tag.strip() for tag in (args.tags or "").split(",") if tag.strip()]
    targets = [
        target.strip() for target in (args.targets or "").split(",") if target.strip()
    ]
    try:
        if args.type == "lesson":
            entry = knowledge.save_lesson(
                args.title,
                content,
                project=args.project,
                tags=tags,
                summary=args.summary,
                targets=targets,
            )
        else:
            entry = knowledge.save_wiki(
                args.title,
                content,
                category=args.category,
                project=args.project,
                tags=tags,
                summary=args.summary,
                targets=targets,
            )
    except (ValueError, FileExistsError) as exc:
        _print(f"[ERROR] {exc}")
        return 1
    _print(f"已建立 {entry['id']} → {entry['path']}")
    return 0


def cmd_knowledge_ask(args: argparse.Namespace) -> int:
    hits = knowledge.ask(
        " ".join(args.question), limit=args.limit, project=args.project
    )
    if not hits:
        _print("查無相關知識。")
        return 1
    for entry in hits:
        _print(knowledge.format_entry(entry))
        _print("")
    return 0


def cmd_knowledge_related(args: argparse.Namespace) -> int:
    hits = knowledge.related(args.title, limit=args.limit)
    if not hits:
        _print("查無關聯條目（或目標不存在）。")
        return 1
    for entry in hits:
        _print(knowledge.format_entry(entry))
        _print("")
    return 0


def cmd_knowledge_changelog(args: argparse.Namespace) -> int:
    _print(f"已追加至 {knowledge.append_changelog(args.line, section=args.section)}")
    return 0


def cmd_models(_: argparse.Namespace) -> int:
    refs, default_model = load_models()
    if not refs:
        _print(f"找不到模型設定：{config_path()}")
        return 1
    last = load_last_model()
    for ref in refs:
        marks = []
        if ref.full_id == default_model or ref.model_id == default_model:
            marks.append("default")
        if last and last in (ref.full_id, ref.model_id):
            marks.append("last")
        mark = "*" if marks else " "
        suffix = f"  [{' ,'.join(marks).replace(' ,', ',')}]" if marks else ""
        _print(
            f"{mark} {ref.full_id}  ({ref.name})  ctx={ref.context} out={ref.output}  {ref.base_url}{suffix}"
        )
    return 0


def cmd_model(args: argparse.Namespace) -> int:
    requested = (getattr(args, "model", None) or "").strip()
    if requested:
        try:
            model = resolve_model(requested)
        except Exception as exc:
            _print(f"[ERROR] {exc}")
            return 1
        save_last_model(model.full_id)
        _print(f"已切換：{model.full_id}（下次啟動預設使用）")
        _print(f"state: {state_path()}")
        return 0
    try:
        model, source = resolve_model_info(None, use_last=True)
    except Exception as exc:
        _print(f"[ERROR] {exc}")
        return 1
    refs, default_model = load_models()
    last = load_last_model()
    env_model = (os.environ.get("OPENCODE_MODEL") or "").strip()
    _print(f"目前模型：{model.full_id}")
    _print(f"來源：{source}")
    _print(f"預設模型：{default_model}")
    _print(f"上次模型：{last or '(無)'}")
    _print(f"OPENCODE_MODEL：{env_model or '(未設定)'}")
    _print(f"可用模型：{len(refs)}")
    _print("提示：opencode-python model <id> 可切換並記住模型。")
    return 0


def _print_issues(issues) -> int:
    for issue in issues:
        _print(f"[{issue.level}] {issue.message}")
    errors = sum(1 for issue in issues if issue.level == "ERROR")
    warns = sum(1 for issue in issues if issue.level == "WARN")
    if not issues:
        _print("[OK] 設定結構檢查通過")
    else:
        _print(f"共 {errors} 個 ERROR、{warns} 個 WARN")
    return 1 if errors else 0


def _init_config() -> int:
    path = config_path()
    if path.exists():
        _print(f"[SKIP] 設定檔已存在，不覆蓋：{path}")
        return 0
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_CONFIG_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        _print(f"[ERROR] 無法寫入 {path}：{exc}")
        return 2
    _print(f"[OK] 已建立設定檔：{path}")
    env_path = env_file_path()
    if not env_path.exists():
        example = env_path.parent / ".env.example"
        hint = (
            f"cp {example} {env_path} && chmod 600 {env_path}"
            if example.exists()
            else f"建立 {env_path} 並填入金鑰（權限 600）"
        )
        _print(f"提示：{hint}")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    if getattr(args, "init", False):
        return _init_config()
    try:
        data, sources = load_settings()
    except (OSError, ValueError) as exc:
        _print(f"[ERROR] 無法讀取設定：{exc}")
        return 2
    if getattr(args, "validate", False):
        return _print_issues(validate_config(data, check_keys=True))
    refs, default_model = load_models(data)
    selected = resolve_model(args.model) if (args.model or default_model) else None
    permissions = normalize_permissions(data)
    env_path = env_file_path()
    if getattr(args, "json", False):
        payload = {
            "version": VERSION,
            "version_core": __version__,
            "portable_root": str(portable_root()),
            "config_path": str(config_path()),
            "config_sources": sources,
            "env_file": str(env_path),
            "env_file_exists": env_path.exists(),
            "disabled_providers": data.get("disabled_providers") or [],
            "permission": permissions,
            "skills_paths": (data.get("skills") or {}).get("paths") or [],
            "xdg": {
                "XDG_CONFIG_HOME": os.environ.get("XDG_CONFIG_HOME"),
                "XDG_DATA_HOME": os.environ.get("XDG_DATA_HOME"),
                "XDG_CACHE_HOME": os.environ.get("XDG_CACHE_HOME"),
                "XDG_STATE_HOME": os.environ.get("XDG_STATE_HOME"),
            },
            "default_model": default_model,
            "selected_model": selected.full_id if selected else None,
            "model_count": len(refs),
            "api_key_present": bool(selected and selected.api_key),
            "api_key_env": bool(
                os.environ.get("OPENCODE_PROXY_KEY")
                or os.environ.get("QWEN2API_KEY")
                or os.environ.get("OPENCODE_API_KEY")
                or os.environ.get("OPENCODE_ZEN_API_KEY")
            ),
        }
        _print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    _print(f"[config] {config_path()}")
    for source in sources:
        _print(f"  來源：{source}")
    _print(f"[.env] {env_path}（{'存在' if env_path.exists() else '不存在'}）")
    _print(
        f"[模型] 預設={default_model}  可用={len(refs)}"
        + (f"  選定={selected.full_id}" if selected else "")
    )
    for ref in refs:
        mark = "*" if selected and ref.full_id == selected.full_id else " "
        key_state = "有" if ref.api_key else "無"
        _print(
            f" {mark} {ref.full_id}  ({ref.name})  ctx={ref.context} out={ref.output}  key={key_state}"
        )
    disabled = data.get("disabled_providers") or []
    if disabled:
        _print(f"[停用 provider] {', '.join(str(item) for item in disabled)}")
    if permissions:
        rendered = []
        for tool, rule in permissions.items():
            value = (
                rule if isinstance(rule, str) else json.dumps(rule, ensure_ascii=False)
            )
            rendered.append(f"{tool}={value}")
        _print(f"[permission] {'  '.join(rendered)}（已套用於寫入類工具與 bash）")
    skills_paths = (data.get("skills") or {}).get("paths") or []
    if skills_paths:
        _print(f"[skills.paths] {', '.join(str(item) for item in skills_paths)}")
    _print("提示：執行 `config --validate` 做離線結構檢查。")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    try:
        data, _ = load_settings()
    except (OSError, ValueError) as exc:
        _print(f"[FAIL] 無法讀取設定：{exc}")
        return 2
    refs, _ = load_models(data)
    if not refs:
        _print(f"[FAIL] 找不到模型設定：{config_path()}")
        return 1
    _print(f"[OK] config: {config_path()}")
    _print(f"[OK] models: {len(refs)}")
    for issue in validate_config(data, check_keys=False):
        _print(f"[{issue.level}] {issue.message}")
    missing = [ref.full_id for ref in refs if not ref.api_key]
    if missing:
        _print("[WARN] 以下模型未設定金鑰（將以無授權方式測試）：")
        for model_id in missing:
            _print(f"  - {model_id}")
        _print(
            "  提示：請在 .opencode/.env 設定 OPENCODE_ZEN_API_KEY / OPENCODE_PROXY_KEY（或 QWEN2API_KEY）。"
        )
    # group by base_url
    seen: set[str] = set()
    for ref in refs:
        if ref.base_url in seen:
            continue
        seen.add(ref.base_url)
        extra = (
            {"HTTP-Referer": "https://opencode.ai/", "X-Title": "opencode"}
            if "opencode.ai" in ref.base_url
            else None
        )
        res = list_remote_models(ref.base_url, ref.api_key, extra)
        if res.ok:
            ids = []
            data = res.data if isinstance(res.data, dict) else {}
            for item in (data.get("data") or [])[:8]:
                if isinstance(item, dict) and item.get("id"):
                    ids.append(str(item["id"]))
            suffix = f" ids={','.join(ids)}" if ids else ""
            _print(f"[OK] {ref.base_url}/models status={res.status}{suffix}")
        else:
            err = ""
            if isinstance(res.data, dict):
                err = str(
                    (res.data.get("error") or {}).get("message")
                    or res.data.get("message")
                    or ""
                )
            err = err or res.error or "unknown"
            level = (
                "WARN"
                if "waf" in err.lower() or res.status in (401, 403, 429)
                else "FAIL"
            )
            hint = (
                "（可能缺少或金鑰無效）"
                if res.status in (401, 403) and not ref.api_key
                else ""
            )
            _print(
                f"[{level}] {ref.base_url}/models status={res.status} err={err}{hint}"
            )
    # quick chat probe
    model = resolve_model(args.model)
    probe = chat_once(model, "請只回覆：pong", timeout=45)
    if probe.ok:
        text = extract_text(probe.data).strip().replace("\n", " ")[:80]
        _print(f"[OK] chat probe model={model.full_id} reply={text!r}")
        return 0
    err = ""
    if isinstance(probe.data, dict):
        err = str(
            (probe.data.get("error") or {}).get("message")
            or probe.data.get("message")
            or ""
        )
    err = err or probe.error or "unknown"
    level = (
        "WARN"
        if "waf" in err.lower() or "繁忙" in err or probe.status in (401, 403, 429, 503)
        else "FAIL"
    )
    hint = (
        "（請確認 .opencode/.env 的金鑰是否正確）" if probe.status in (401, 403) else ""
    )
    _print(
        f"[{level}] chat probe model={model.full_id} status={probe.status} err={err}{hint}"
    )
    return 0 if level == "WARN" else 2


def _permission_policy():
    try:
        data, _ = load_settings()
    except (OSError, ValueError):
        return None
    permissions = normalize_permissions(data)
    if not permissions:
        return None

    def policy(name: str, subject: str) -> str | None:
        return resolve_permission(permissions, name, subject)

    return policy


def _approve_shell(command: str) -> bool:
    if not sys.stdin.isatty():
        _print("[BLOCKED] 非互動環境不執行 shell 指令。")
        return False
    try:
        return input(
            f"\n允許在工作區執行此命令？\n  {command}\n[y/N] "
        ).strip().lower() in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        return False


def _confirm_tool(subject: str) -> bool:
    if not sys.stdin.isatty():
        _print(f"[BLOCKED] 非互動環境不執行需確認的操作：{subject}")
        return False
    try:
        return input(
            f"\npermission=ask，確認執行？\n  {subject}\n[y/N] "
        ).strip().lower() in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        return False


def _approve_plugin(name: str, args: dict) -> bool:
    if not sys.stdin.isatty():
        _print(f"[BLOCKED] 非互動環境不執行會修改資料的插件操作：{name}")
        return False
    preview = json.dumps(args, ensure_ascii=False)
    try:
        return input(
            f"\n插件將修改外部資料：{name}\n  {preview[:500]}\n確認執行？[y/N] "
        ).strip().lower() in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        return False


class _Working:
    def __init__(
        self,
        label: str,
        frames: list[str] | None = None,
        wings: list[tuple[str, str]] | None = None,
    ):
        self.label = label
        self.frames = list(frames) if frames else list("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏")
        self.wings = list(wings or [])
        self.enabled = sys.stdout.isatty()
        self.stopped = threading.Event()
        self.paused = False
        self.thread: threading.Thread | None = None

    def set_phase(
        self,
        frames: list[str] | None = None,
        label: str | None = None,
        wings: list[tuple[str, str]] | None = None,
    ) -> None:
        if frames:
            self.frames = list(frames)
        if label:
            self.label = label
        if wings is not None:
            self.wings = list(wings)

    def _frame_text(self, index: int) -> str:
        face = self.frames[index % len(self.frames)]
        if not self.wings:
            return f"{self.label} {face}"
        left, right = self.wings[index % len(self.wings)]
        return f"{left} {face} {right} {self.label}"

    def _spin(self) -> None:
        index = 0
        while not self.stopped.wait(0.1):
            if self.paused:
                continue
            sys.stdout.write("\r" + self._frame_text(index))
            sys.stdout.flush()
            index += 1

    def clear(self) -> None:
        if not self.enabled:
            return
        sys.stdout.write("\r" + " " * 120 + "\r")
        sys.stdout.flush()

    def pause(self) -> None:
        self.paused = True
        self.clear()

    def resume(self) -> None:
        self.paused = False

    def __enter__(self) -> "_Working":
        if self.enabled:
            self.thread = threading.Thread(target=self._spin, daemon=True)
            self.thread.start()
        return self

    def __exit__(self, *_exc: object) -> bool:
        self.stopped.set()
        if self.thread:
            self.thread.join(timeout=0.5)
        self.clear()
        return False


def _make_working(skin, label: str) -> _Working:
    return _Working(label, frames=skin.waiting_faces(), wings=skin.wings())


def _thinking_text(skin, counter: int) -> str:
    verbs = skin.thinking_verbs()
    verb = verbs[counter % len(verbs)] if verbs else "思考"
    return f"{skin.thinking} {verb}"


def _make_tool_notice(skin, working: _Working, waiting_label: str):
    def notice(name: str, args: dict) -> None:
        working.pause()
        preview = json.dumps(args, ensure_ascii=False)
        icon = get_tool_icon(name, skin.tool_emojis)
        _print(f"{skin.tool_prefix} {icon} {name} {preview[:200]}")
        working.set_phase(skin.waiting_faces(), waiting_label, skin.wings())
        working.resume()

    return notice


def _make_reasoning_printer(skin, working: _Working, waiting_label: str):
    state = {"count": 0}

    def show(text: str) -> None:
        lines = [line.rstrip() for line in text.strip().splitlines() if line.strip()]
        if not lines:
            return
        working.pause()
        _print(_thinking_text(skin, state["count"]))
        state["count"] += 1
        for line in lines:
            _print(f"  │ {line}")
        working.set_phase(skin.thinking_faces(), waiting_label, skin.wings())
        working.resume()

    return show


def _agent_system(workspace: Path, user_system: str = "") -> str:
    try:
        config, _ = load_settings()
        skills = discover_skills(workspace, config=config)
    except Exception:
        skills = []
    skill_lines = [f"- {skill.name}: {skill.description}" for skill in skills[:80]]
    base = (
        "You are OpenCode Python, an agentic coding assistant. Use tools for workspace work. "
        "The workspace root is {workspace}; file tools are restricted to it. "
        "Ask before shell commands; declined shell calls will return an error. "
        "When a relevant skill is listed, load its full instructions with the skill tool before acting."
    ).format(workspace=workspace)
    if skill_lines:
        base += "\n\nAvailable skills:\n" + "\n".join(skill_lines)
    return base + ("\n\n" + user_system if user_system else "")


def cmd_conversation_save(args: argparse.Namespace) -> int:
    content = (
        sys.stdin.read()
        if args.file == "-"
        else Path(args.file).read_text(encoding="utf-8")
    )
    record = conversation.save(
        content,
        role=args.role,
        project=args.project,
        tags=[tag.strip() for tag in args.tags.split(",") if tag.strip()],
    )
    _print(
        f"已記錄 {record['ts']} [{record['role']}] → {conversation.conversation_dir()}"
    )
    return 0


def cmd_conversation_search(args: argparse.Namespace) -> int:
    hits = conversation.search(
        " ".join(args.query),
        project=args.project,
        limit=args.limit,
        days=args.days,
    )
    if not hits:
        _print(f"查無符合的對話紀錄（根：{conversation.conversation_dir()}）")
        return 1
    for record in hits:
        _print(conversation.format_record(record))
        _print("")
    return 0


def cmd_conversation_read(args: argparse.Namespace) -> int:
    hits = conversation.recent(project=args.project, limit=args.limit, days=args.days)
    if not hits:
        _print(f"尚無對話紀錄（根：{conversation.conversation_dir()}）")
        return 1
    for record in hits:
        _print(conversation.format_record(record))
        _print("")
    return 0


def cmd_conversation_list(args: argparse.Namespace) -> int:
    rows = conversation.list_conversations()
    if not rows:
        _print(f"尚無對話紀錄（根：{conversation.conversation_dir()}）")
        return 1
    for row in rows:
        _print(f"{row['project']}: {row['count']} 筆，最後 {row['last']}")
    return 0


def cmd_session_list(args: argparse.Namespace) -> int:
    rows = conversation.list_conversations()
    limit = int(getattr(args, "limit", 0) or 0)
    if limit > 0:
        rows = rows[:limit]
    if getattr(args, "format", "table") == "json":
        _print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    if not rows:
        _print("No sessions found.")
        return 0
    max_id = max(10, max(len(str(r["project"])) for r in rows))
    header = f"{'Session'.ljust(max_id)}  Count  Last"
    _print(header)
    _print("─" * len(header))
    for row in rows:
        _print(
            f"{str(row['project']).ljust(max_id)}  {str(row['count']).ljust(5)}  {row['last']}"
        )
    return 0


def cmd_session_delete(args: argparse.Namespace) -> int:
    try:
        path = conversation.delete_conversation(args.session_id)
    except FileNotFoundError as exc:
        _print(f"[ERROR] {exc}")
        return 1
    _print(f"Session {args.session_id} deleted ({path})")
    return 0


def cmd_session_export(args: argparse.Namespace) -> int:
    try:
        data = conversation.export_conversation(
            args.session_id or None,
            limit=getattr(args, "limit", 0) or 0,
            days=getattr(args, "days", None),
        )
    except FileNotFoundError as exc:
        _print(f"[ERROR] {exc}")
        return 1
    _print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def cmd_session_read(args: argparse.Namespace) -> int:
    hits = conversation.recent(
        project=args.session_id,
        limit=args.limit,
        days=getattr(args, "days", None),
    )
    if not hits:
        _print(f"找不到 session 或無紀錄：{args.session_id}")
        return 1
    for record in reversed(hits):
        _print(conversation.format_record(record))
        _print("")
    return 0


def cmd_session_search(args: argparse.Namespace) -> int:
    hits = conversation.search(
        " ".join(args.query),
        project=getattr(args, "project", None),
        limit=args.limit,
        days=getattr(args, "days", None),
    )
    if not hits:
        _print(f"查無符合的 session 紀錄（根：{conversation.conversation_dir()}）")
        return 1
    for record in hits:
        _print(conversation.format_record(record))
        _print("")
    return 0


def cmd_error_log(args: argparse.Namespace) -> int:
    record = errors.log(
        args.symptom,
        project=args.project,
        command=args.command,
        result=args.result,
        note=args.note,
    )
    _print(f"已記錄錯誤 {record['ts']} → {errors.errors_file()}")
    return 0


def cmd_error_list(args: argparse.Namespace) -> int:
    hits = errors.list_errors(project=args.project, since=args.since, limit=args.limit)
    if not hits:
        _print(f"查無錯誤紀錄（根：{errors.errors_file()}）")
        return 1
    for record in hits:
        _print(errors.format_record(record))
        _print("")
    return 0


def cmd_lesson_check(args: argparse.Namespace) -> int:
    rows = lesson.check(limit=args.limit)
    if not rows:
        _print(f"找不到 lesson 檔案（根：{lesson.lesson_dir()}）")
        return 1
    for row in rows:
        _print(lesson.format_result(row))
    failed = [row for row in rows if row.get("missing")]
    _print(f"共 {len(rows)} 檔，{len(failed)} 檔待補。")
    return 1 if failed else 0


def cmd_evaluate_knowledge(args: argparse.Namespace) -> int:
    rows = evaluate.evaluate(limit=args.limit, low_only=args.low_only)
    if not rows:
        _print("沒有可評估的條目。")
        return 1
    for row in rows:
        notes = "；".join(row["notes"])
        _print(f"{row['score']:3d} {row['stars']} {row['id']}  {notes}")
    avg = sum(row["score"] for row in rows) / len(rows)
    _print(f"共 {len(rows)} 筆，平均 {avg:.1f} 分。")
    return 0


def cmd_evaluate_dedup(args: argparse.Namespace) -> int:
    pairs = evaluate.dedup(threshold=args.threshold, dry_run=not args.apply)
    if not pairs:
        _print("未發現相似度達門檻的條目。")
        return 0
    for pair in pairs:
        _print(f"{pair['ratio']:.3f} {pair['left']} ↔ {pair['right']}")
        _print(f"  {pair['left_title']}  /  {pair['right_title']}")
    if not args.apply:
        _print("（dry-run，未刪除任何條目；確認後加 --apply 僅標記，不自動刪檔）")
    return 0


def cmd_evaluate_fix(args: argparse.Namespace) -> int:
    missing = evaluate.fix_check(args.path)
    if not missing:
        _print(f"OK：{args.path} 四段齊全（更新前／更新後／實測／[環境]）")
        return 0
    _print(f"FAIL：{args.path}")
    for item in missing:
        _print(f"- {item}")
    return 1


def _repl_logging() -> tuple[bool, str, int | None]:
    enabled = os.environ.get("OPENCODE_PYTHON_REPL_LOG", "1") != "0"
    project = os.environ.get(
        "OPENCODE_CONVERSATION_PROJECT", conversation.DEFAULT_PROJECT
    )
    days_text = os.environ.get("OPENCODE_CONVERSATION_DAYS", "").strip()
    days = int(days_text) if days_text.isdigit() else None
    return enabled, project, days


def _log_turn(enabled: bool, project: str, role: str, content: str) -> None:
    if not enabled:
        return
    try:
        conversation.save(content, role=role, project=project)
    except (OSError, ValueError) as exc:
        _print(f"[WARN] 對話紀錄寫入失敗：{exc}")


def cmd_chat(args: argparse.Namespace) -> int:
    model = resolve_model(args.model)
    msg = " ".join(args.message).strip()
    if not msg:
        _print('缺少訊息。用法：opencode-python chat "你好"')
        return 2
    workspace = Path(
        args.directory or os.environ.get("OPENCODE_WORKSPACE") or Path.cwd()
    ).resolve()
    skin = load_skin()
    permission_policy = _permission_policy()
    log_enabled, log_project, _ = _repl_logging()
    _log_turn(log_enabled, log_project, "user", msg)
    waiting_label = f"{skin.working} 等待 {model.full_id} 回應…"
    working = _make_working(skin, waiting_label)
    res = None
    with working:
        res = chat_with_tools(
            model,
            msg,
            system=_agent_system(workspace, args.system or ""),
            timeout=args.timeout,
            workspace=str(workspace),
            approve=_approve_shell,
            approve_plugin=_approve_plugin,
            permission=permission_policy,
            confirm=_confirm_tool,
            on_tool=_make_tool_notice(skin, working, waiting_label),
            on_reasoning=_make_reasoning_printer(skin, working, waiting_label),
        )
    if res is None:
        return 1
    if not res.ok:
        err = ""
        if isinstance(res.data, dict):
            err = str(
                (res.data.get("error") or {}).get("message")
                or res.data.get("message")
                or ""
            )
        _print(f"[ERROR] status={res.status} {err or res.error}")
        return 1
    text = extract_text(res.data)
    _log_turn(log_enabled, log_project, "assistant", text)
    _print(text.strip() or json.dumps(res.data, ensure_ascii=False, indent=2))
    return 0


def cmd_icons(args: argparse.Namespace) -> int:
    query = str(getattr(args, "key", "") or getattr(args, "query", "") or "").strip()
    skin = load_skin()
    overrides = skin.tool_emojis
    if not query:
        _print(format_all())
        return 0
    kind, icon = resolve_icon(query, overrides)
    if args.json:
        _print(
            json.dumps({"query": query, "kind": kind, "icon": icon}, ensure_ascii=False)
        )
    else:
        _print(f"{icon}\t{kind}\t{query}")
    return 0


def _help_text(skin) -> list[str]:
    header = skin.get_branding("help_header", "可用指令")
    lines = [f"{skin.get_branding('response_label', ' OpenCode ').strip()}／{header}"]
    entries = [
        ("/help", "顯示本說明"),
        ("/models", "列出可用模型"),
        ("/model <id>", "切換模型"),
        ("/icon <情境>", "查詢圖示對應"),
        ("/icons", "列出全部圖示"),
        ("/skin", "顯示目前皮膚"),
        ("/skin list", "列出可用皮膚"),
        ("/skin <名稱>", "切換皮膚並重印啟動畫面"),
        ("/skin reload", "重新讀取 skin.json"),
        ("/exit", "離開"),
    ]
    width = max(get_display_width(cmd) for cmd, _ in entries)
    for cmd, desc in entries:
        padding = " " * max(width - get_display_width(cmd), 0)
        lines.append(f"  {cmd}{padding}  {desc}")
    return lines


def _show_banner(skin, model, workspace) -> None:
    print_banner(
        skin,
        model=model.full_id,
        workspace=workspace,
        version=VERSION,
        knowledge=knowledge.knowledge_dir(),
    )


def cmd_repl(args: argparse.Namespace) -> int:
    model = resolve_model(getattr(args, "model", None), use_last=True)
    system = getattr(args, "system", "") or ""
    workspace = Path(
        getattr(args, "directory", None)
        or os.environ.get("OPENCODE_WORKSPACE")
        or Path.cwd()
    ).resolve()
    skin = load_skin()
    if getattr(args, "no_banner", False):
        _print(f"opencode-python {VERSION}  model={model.full_id}")
        _print(skin.get_branding("welcome", "輸入訊息開始對話。"))
    elif sys.stdout.isatty():
        _show_banner(skin, model, workspace)
    else:
        _print(f"opencode-python {VERSION}  model={model.full_id}")
        _print(skin.get_branding("welcome", "輸入訊息開始對話。"))
    agent_system = _agent_system(workspace, system)
    log_enabled, log_project, log_days = _repl_logging()
    summary = conversation.summary(limit=5, days=log_days)
    if summary:
        agent_system = agent_system + f"\n\n【最近對話摘要（跨專案）】\n{summary}"
        _print("已載入最近對話摘要（跨專案）")
    timeout = int(getattr(args, "timeout", 120) or 120)
    permission_policy = _permission_policy()
    while True:
        try:
            line = input(skin.prompt_symbol)
        except EOFError:
            _print("")
            _print(skin.get_branding("goodbye", "再見。"))
            return 0
        except KeyboardInterrupt:
            _print("")
            _print(skin.get_branding("goodbye", "再見。"))
            return 0
        msg = line.strip()
        if not msg:
            continue
        if msg in ("/exit", "/quit", ":q"):
            _print(skin.get_branding("goodbye", "再見。"))
            return 0
        if msg in ("/help", "/?"):
            for entry in _help_text(skin):
                _print(entry)
            continue
        if msg == "/icons":
            _print(format_all())
            continue
        if msg == "/skin":
            _print(f"skin：{skin.name}（{skin.source}）")
            _print(
                f"  prompt_symbol={skin.prompt_symbol!r} tool_prefix={skin.tool_prefix!r}"
            )
            _print(f"  working={skin.working} thinking={skin.thinking}")
            _print(f"  等待臉譜={' '.join(skin.waiting_faces())}")
            _print(
                f"  思考臉譜={' '.join(skin.thinking_faces())}  動詞={'、'.join(skin.thinking_verbs())}"
            )
            wings = skin.wings()
            if wings:
                sample = " ".join(
                    f"{left}{face}{right}"
                    for (left, right) in wings
                    for face in skin.waiting_faces()[:2]
                )
                _print(f"  翅膀={sample}")
            if skin.tool_emojis:
                for name, icon in sorted(skin.tool_emojis.items()):
                    _print(f"  {icon} {name}")
            _print("用法：/skin list 列清單；/skin <名稱> 切換；/skin reload 重讀")
            continue
        if msg.startswith("/skin"):
            parts = msg.split(None, 1)
            arg = parts[1].strip() if len(parts) > 1 else ""
            if arg == "reload":
                skin = load_skin()
                _print(f"skin 已重載：{skin.name}（{skin.source}）")
                continue
            if arg in ("list", "ls"):
                for item in list_skins():
                    mark = "*" if item["name"] == skin.name else " "
                    _print(
                        f"{mark} {item['name']}  [{item['source']}]  {item['description']}"
                    )
                continue
            if not arg:
                _print(f"目前皮膚：{skin.name}（{skin.source}）")
                continue
            candidate = load_named_skin(arg)
            if candidate.source.startswith("unknown:"):
                _print(f"找不到皮膚：{arg}")
                continue
            skin = candidate
            _print(f"已切換皮膚：{skin.name}（{skin.source}）")
            if sys.stdout.isatty():
                _show_banner(skin, model, workspace)
            continue
        if msg.startswith("/icon"):
            parts = msg.split(None, 1)
            if len(parts) == 1:
                _print("用法：/icon <情境>  例：/icon code review")
                continue
            kind, icon = resolve_icon(parts[1], skin.tool_emojis)
            _print(f"{icon}  {kind}：{parts[1].strip()}")
            continue
        if msg == "/models":
            refs, _ = load_models()
            for ref in refs:
                mark = "*" if ref.full_id == model.full_id else " "
                _print(f"{mark} {ref.full_id}  ({ref.name})")
            continue
        if msg.startswith("/model"):
            parts = msg.split(None, 1)
            if len(parts) == 1:
                _print(f"目前模型：{model.full_id}")
                continue
            try:
                model = resolve_model(parts[1].strip())
                save_last_model(model.full_id)
                _print(f"已切換：{model.full_id}（下次啟動預設使用）")
            except Exception as e:
                _print(f"[ERROR] {e}")
            continue
        _log_turn(log_enabled, log_project, "user", msg)
        waiting_label = f"{skin.working} 等待 {model.full_id} 回應…"
        working = _make_working(skin, waiting_label)
        res = None
        with working:
            res = chat_with_tools(
                model,
                msg,
                system=agent_system,
                timeout=timeout,
                workspace=str(workspace),
                approve=_approve_shell,
                approve_plugin=_approve_plugin,
                permission=permission_policy,
                confirm=_confirm_tool,
                on_tool=_make_tool_notice(skin, working, waiting_label),
                on_reasoning=_make_reasoning_printer(skin, working, waiting_label),
            )
        if res is None:
            continue
        if not res.ok:
            err = ""
            if isinstance(res.data, dict):
                err = str(
                    (res.data.get("error") or {}).get("message")
                    or res.data.get("message")
                    or ""
                )
            _print(f"[ERROR] status={res.status} {err or res.error}")
            continue
        text = extract_text(res.data).strip()
        _log_turn(log_enabled, log_project, "assistant", text)
        _print(text or json.dumps(res.data, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="opencode-python",
        description="Portable Python opencode client for qwen2api",
    )
    p.add_argument("--model", help="模型 ID（provider/model 或 model）")
    sub = p.add_subparsers(dest="cmd")

    s = sub.add_parser("skills", help="列出技能或顯示技能內容")
    s.add_argument("name", nargs="?", help="技能名稱")
    s.set_defaults(func=cmd_skills)

    s = sub.add_parser("models", help="列出可用模型")
    s.set_defaults(func=cmd_models)

    s = sub.add_parser("icons", help="AI 情境圖示對應（本地查表）")
    s.add_argument("key", nargs="?", help="情境／插件／工具名稱；省略則列出全部")
    s.add_argument("--json", action="store_true", help="以 JSON 輸出")
    s.set_defaults(func=cmd_icons)

    s = sub.add_parser("config", help="顯示設定摘要／驗證／初始化")
    s.add_argument("--model", help="模型 ID（provider/model 或 model）")
    s.add_argument("--json", action="store_true", help="以 JSON 輸出完整摘要")
    s.add_argument("--validate", action="store_true", help="離線檢查設定結構與金鑰狀態")
    s.add_argument("--init", action="store_true", help="設定檔不存在時建立預設範本")
    s.set_defaults(func=cmd_config)

    s = sub.add_parser("doctor", help="檢查設定與代理連線")
    s.add_argument("--model", help="模型 ID（provider/model 或 model）")
    s.set_defaults(func=cmd_doctor)

    s = sub.add_parser("knowledge", help="共用知識庫（wiki／lesson／索引）")
    s.set_defaults(func=lambda _a: _knowledge_usage())
    ks = s.add_subparsers(dest="action")

    q = ks.add_parser("search", help="以關鍵詞搜尋索引")
    q.add_argument("query", nargs="+", help="關鍵詞（多個詞為 AND）")
    q.add_argument("--project", help="限定專案分類")
    q.add_argument("--limit", type=int, default=20, help="最多筆數")
    q.set_defaults(func=cmd_knowledge_search)

    r = ks.add_parser("read", help="以 id／標題／路徑讀取條目")
    r.add_argument("title", help="id、標題片段或路徑片段")
    r.add_argument("--max-chars", type=int, default=0, help="限制輸出字數（0＝全部）")
    r.set_defaults(func=cmd_knowledge_read)

    l = ks.add_parser("list", help="列出索引條目")
    l.add_argument("--project", help="限定專案分類")
    l.add_argument("--category", help="限定分類（比對 path 片段）")
    l.add_argument("--limit", type=int, default=30, help="最多筆數")
    l.set_defaults(func=cmd_knowledge_list)

    w = ks.add_parser("save", help="寫入 wiki／lesson（不覆蓋既有檔）")
    w.add_argument("--title", required=True, help="標題")
    w.add_argument(
        "--type", choices=("wiki", "lesson"), default="wiki", help="寫入類型"
    )
    w.add_argument("--category", default="00-未歸類-SOP", help="wiki 分類")
    w.add_argument("--project", default=knowledge.DEFAULT_PROJECT, help="專案分類")
    w.add_argument("--tags", default="", help="標籤（逗號分隔）")
    w.add_argument("--summary", default="", help="短摘要（預設取首行）")
    w.add_argument("--targets", default="", help="關聯條目 id（逗號分隔）")
    w.add_argument("--file", default="-", help="內容檔路徑，- 表示 stdin")
    w.set_defaults(func=cmd_knowledge_save)

    a = ks.add_parser("ask", help="以自然問題查找知識（部分命中計分）")
    a.add_argument("question", nargs="+", help="問題或關鍵詞")
    a.add_argument("--project", help="限定專案分類")
    a.add_argument("--limit", type=int, default=5, help="最多筆數")
    a.set_defaults(func=cmd_knowledge_ask)

    rl = ks.add_parser("related", help="以標籤／專案／目錄找關聯條目")
    rl.add_argument("title", help="id、標題片段或路徑片段")
    rl.add_argument("--limit", type=int, default=10, help="最多筆數")
    rl.set_defaults(func=cmd_knowledge_related)

    c = ks.add_parser("changelog", help="於今日 CHANGELOG 區塊追加一行")
    c.add_argument("line", help="追加內容（不含開頭的 - ）")
    c.add_argument("--section", default="Fixed", help="小節名稱")
    c.set_defaults(func=cmd_knowledge_changelog)

    s = sub.add_parser("conversation", help="共用對話紀錄（JSONL）")
    s.set_defaults(
        func=lambda _a: _print("用法：conversation save|search|read|list") or 1
    )
    cs = s.add_subparsers(dest="action")

    cw = cs.add_parser("save", help="追加一則對話紀錄")
    cw.add_argument("--role", default="user", help="角色（user／assistant）")
    cw.add_argument("--project", default=conversation.DEFAULT_PROJECT, help="專案分類")
    cw.add_argument("--tags", default="", help="標籤（逗號分隔）")
    cw.add_argument("--file", default="-", help="內容檔路徑，- 表示 stdin")
    cw.set_defaults(func=cmd_conversation_save)

    cq = cs.add_parser("search", help="以關鍵詞搜尋對話紀錄")
    cq.add_argument("query", nargs="+", help="關鍵詞（多個詞為 AND）")
    cq.add_argument("--project", help="限定專案")
    cq.add_argument("--days", type=int, help="只查最近 N 天")
    cq.add_argument("--limit", type=int, default=20, help="最多筆數")
    cq.set_defaults(func=cmd_conversation_search)

    cr = cs.add_parser("read", help="讀取最近對話紀錄")
    cr.add_argument("--project", help="限定專案")
    cr.add_argument("--days", type=int, help="只查最近 N 天")
    cr.add_argument("--limit", type=int, default=10, help="最多筆數")
    cr.set_defaults(func=cmd_conversation_read)

    cl = cs.add_parser("list", help="列出對話紀錄檔")
    cl.set_defaults(func=cmd_conversation_list)

    s = sub.add_parser(
        "session", help="對話 session 管理（list／read／search／delete／export）"
    )
    s.set_defaults(
        func=lambda _a: _print("用法：session list|read|search|delete|export") or 1
    )
    ss = s.add_subparsers(dest="action")

    sl = ss.add_parser("list", help="列出 sessions")
    sl.add_argument(
        "--format", choices=("table", "json"), default="table", help="輸出格式"
    )
    sl.add_argument("--limit", type=int, default=0, help="最多筆數（0＝全部）")
    sl.set_defaults(func=cmd_session_list)

    sd = ss.add_parser("delete", help="刪除指定 session")
    sd.add_argument("session_id", help="session/project id")
    sd.set_defaults(func=cmd_session_delete)

    se = ss.add_parser("export", help="匯出 session JSON")
    se.add_argument(
        "session_id", nargs="?", help="session/project id（省略則匯出全部）"
    )
    se.add_argument("--limit", type=int, default=0, help="最多筆數（0＝全部）")
    se.add_argument("--days", type=int, help="只匯出最近 N 天")
    se.set_defaults(func=cmd_session_export)

    sr = ss.add_parser("read", help="讀取指定 session 最近訊息")
    sr.add_argument("session_id", help="session/project id")
    sr.add_argument("--limit", type=int, default=20, help="最多筆數")
    sr.add_argument("--days", type=int, help="只讀最近 N 天")
    sr.set_defaults(func=cmd_session_read)

    sq = ss.add_parser("search", help="搜尋 session 對話紀錄")
    sq.add_argument("query", nargs="+", help="關鍵詞（多個詞為 AND）")
    sq.add_argument("--project", help="限定 session/project")
    sq.add_argument("--limit", type=int, default=20, help="最多筆數")
    sq.add_argument("--days", type=int, help="只查最近 N 天")
    sq.set_defaults(func=cmd_session_search)

    s = sub.add_parser("error", help="共用錯誤紀錄（JSONL）")
    s.set_defaults(func=lambda _a: _print("用法：error log|list") or 1)
    es = s.add_subparsers(dest="action")

    el = es.add_parser("log", help="追加一則錯誤紀錄")
    el.add_argument("symptom", help="症狀描述")
    el.add_argument("--project", default=errors.DEFAULT_PROJECT, help="專案分類")
    el.add_argument("--command", default="", help="重現指令")
    el.add_argument("--result", default="", help="結果或錯誤訊息")
    el.add_argument("--note", default="", help="備註")
    el.set_defaults(func=cmd_error_log)

    ei = es.add_parser("list", help="列出錯誤紀錄")
    ei.add_argument("--project", help="限定專案")
    ei.add_argument("--since", help="起始日期（YYYY-MM-DD）")
    ei.add_argument("--limit", type=int, default=50, help="最多筆數")
    ei.set_defaults(func=cmd_error_list)

    s = sub.add_parser("lesson", help="lesson 檔案檢查")
    s.set_defaults(func=lambda _a: _print("用法：lesson check") or 1)
    ls = s.add_subparsers(dest="action")
    lc = ls.add_parser("check", help="檢查 [環境]／預防／相關 段落")
    lc.add_argument("--limit", type=int, default=0, help="只檢查最近 N 檔（0＝全部）")
    lc.set_defaults(func=cmd_lesson_check)

    s = sub.add_parser("evaluate", help="知識品質評估／去重／修復頁檢查")
    s.set_defaults(func=lambda _a: _print("用法：evaluate knowledge|dedup|fix") or 1)
    vs = s.add_subparsers(dest="action")

    vk = vs.add_parser("knowledge", help="條目品質評分（0-100）")
    vk.add_argument("--limit", type=int, default=0, help="最多筆數（0＝全部）")
    vk.add_argument("--low-only", action="store_true", help="只列低於 60 分")
    vk.set_defaults(func=cmd_evaluate_knowledge)

    vd = vs.add_parser("dedup", help="標題相似度偵測（預設 dry-run）")
    vd.add_argument("--threshold", type=float, default=0.9, help="相似度門檻（0-1）")
    vd.add_argument("--apply", action="store_true", help="僅標記，不自動刪檔")
    vd.set_defaults(func=cmd_evaluate_dedup)

    vf = vs.add_parser("fix", help="檢查修復頁四段（更新前／更新後／實測／[環境]）")
    vf.add_argument("path", help="wiki 頁路徑")
    vf.set_defaults(func=cmd_evaluate_fix)

    s = sub.add_parser("chat", help="單次對話")
    s.add_argument("message", nargs="+", help="訊息內容")
    s.add_argument("--system", default="", help="system prompt")
    s.add_argument("--timeout", type=int, default=120, help="逾時秒數")
    s.add_argument("--model", help="模型 ID（provider/model 或 model）")
    s.add_argument(
        "--directory", help="工作區根目錄（預設 OPENCODE_WORKSPACE 或目前目錄）"
    )
    s.set_defaults(func=cmd_chat)

    s = sub.add_parser("model", help="顯示或切換預設模型")
    s.add_argument("model", nargs="?", help="模型 ID（provider/model 或 model）")
    s.set_defaults(func=cmd_model)

    s = sub.add_parser("version", help="顯示版本")
    s.set_defaults(func=lambda _a: _print(VERSION) or 0)

    s = sub.add_parser("repl", help="進入互動對話")
    s.add_argument("--system", default="", help="system prompt")
    s.add_argument("--timeout", type=int, default=120, help="逾時秒數")
    s.add_argument("--model", help="模型 ID（provider/model 或 model）")
    s.add_argument("--no-banner", action="store_true", help="不印啟動介面")
    s.add_argument(
        "--directory", help="工作區根目錄（預設 OPENCODE_WORKSPACE 或目前目錄）"
    )
    s.set_defaults(func=cmd_repl)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        return cmd_repl(args)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
