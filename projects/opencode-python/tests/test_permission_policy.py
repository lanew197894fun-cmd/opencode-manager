import tempfile
import unittest
from pathlib import Path

from opencode_python.config import normalize_permissions, resolve_permission
from opencode_python.tools import execute_tool, guard_action, permission_subject


class ResolvePermissionTest(unittest.TestCase):
    def test_no_rules_returns_none(self):
        self.assertIsNone(resolve_permission({}, "write", "a.txt"))

    def test_string_rule_applies_to_all_subjects(self):
        permissions = normalize_permissions({"permission": {"bash": "deny"}})
        self.assertEqual(resolve_permission(permissions, "bash", "ls"), "deny")

    def test_root_string_rule(self):
        permissions = normalize_permissions({"permission": "allow"})
        self.assertEqual(resolve_permission(permissions, "edit", "x.py"), "allow")

    def test_dict_rule_glob_match(self):
        permissions = {"bash": {"git *": "allow", "rm *": "deny"}}
        self.assertEqual(resolve_permission(permissions, "bash", "git status"), "allow")
        self.assertEqual(resolve_permission(permissions, "bash", "rm -rf x"), "deny")

    def test_dict_rule_no_match_returns_none(self):
        permissions = {"bash": {"git *": "allow"}}
        self.assertIsNone(resolve_permission(permissions, "bash", "ls"))

    def test_write_alias_uses_edit_rule(self):
        permissions = {"edit": {"src/**": "allow"}}
        self.assertEqual(resolve_permission(permissions, "write", "src/a.py"), "allow")

    def test_tool_rule_beats_star(self):
        permissions = {"*": "deny", "bash": "allow"}
        self.assertEqual(resolve_permission(permissions, "bash", "ls"), "allow")
        self.assertEqual(resolve_permission(permissions, "edit", "a.py"), "deny")

    def test_subject_mapping(self):
        self.assertEqual(permission_subject("bash", {"command": "ls"}), "ls")
        self.assertEqual(permission_subject("write", {"file_path": "a.txt"}), "a.txt")
        self.assertEqual(permission_subject("knowledge_save", {"title": "t"}), "")


class GuardActionTest(unittest.TestCase):
    def test_deny_returns_reason(self):
        reason = guard_action(
            "write",
            "a.txt",
            permission=lambda _n, _s: "deny",
            approve=None,
            confirm=None,
        )
        self.assertIn("permission 拒絕", reason)

    def test_allow_skips_confirm(self):
        calls = []
        reason = guard_action(
            "write",
            "a.txt",
            permission=lambda _n, _s: "allow",
            approve=None,
            confirm=lambda _s: calls.append(1) or True,
        )
        self.assertIsNone(reason)
        self.assertEqual(calls, [])

    def test_ask_requires_confirm(self):
        reason = guard_action(
            "write",
            "a.txt",
            permission=lambda _n, _s: "ask",
            approve=None,
            confirm=None,
        )
        self.assertIn("未取得確認", reason)
        self.assertIsNone(
            guard_action(
                "write",
                "a.txt",
                permission=lambda _n, _s: "ask",
                approve=None,
                confirm=lambda _s: True,
            )
        )

    def test_bash_default_requires_approve(self):
        self.assertEqual(
            guard_action(
                "bash", "ls", permission=None, approve=None, confirm=None
            ),
            "Shell command was not approved",
        )
        self.assertIsNone(
            guard_action(
                "bash", "ls", permission=None, approve=lambda _c: True, confirm=None
            )
        )


class ExecuteToolPermissionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def test_write_denied_creates_no_file(self):
        with self.assertRaises(PermissionError):
            execute_tool(
                "write",
                {"file_path": "a.txt", "content": "x"},
                self.root,
                permission=lambda _n, _s: "deny",
            )
        self.assertFalse((self.root / "a.txt").exists())

    def test_write_allowed_ignores_confirm(self):
        output = execute_tool(
            "write",
            {"file_path": "a.txt", "content": "x"},
            self.root,
            permission=lambda _n, _s: "allow",
        )
        self.assertIn("Wrote", output)
        self.assertEqual((self.root / "a.txt").read_text(encoding="utf-8"), "x")

    def test_write_ask_rejected_without_confirm(self):
        with self.assertRaises(PermissionError):
            execute_tool(
                "write",
                {"file_path": "a.txt", "content": "x"},
                self.root,
                permission=lambda _n, _s: "ask",
            )
        self.assertFalse((self.root / "a.txt").exists())

    def test_write_ask_accepted_with_confirm(self):
        output = execute_tool(
            "write",
            {"file_path": "a.txt", "content": "x"},
            self.root,
            permission=lambda _n, _s: "ask",
            confirm=lambda _s: True,
        )
        self.assertIn("Wrote", output)

    def test_read_unaffected_by_permission(self):
        (self.root / "a.txt").write_text("hello\n", encoding="utf-8")
        output = execute_tool(
            "read",
            {"file_path": "a.txt"},
            self.root,
            permission=lambda _n, _s: "deny",
        )
        self.assertIn("hello", output)

    def test_bash_denied(self):
        with self.assertRaises(PermissionError):
            execute_tool(
                "bash",
                {"command": "true"},
                self.root,
                permission=lambda _n, _s: "deny",
                approve=lambda _c: True,
            )

    def test_bash_allowed_runs_without_approve(self):
        output = execute_tool(
            "bash",
            {"command": "echo hi"},
            self.root,
            permission=lambda _n, _s: "allow",
        )
        self.assertIn("hi", output)


if __name__ == "__main__":
    unittest.main()
