import tempfile
import unittest
from pathlib import Path

from opencode_python import conversation


class ConversationTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()


class SaveTest(ConversationTestCase):
    def test_save_appends_jsonl(self):
        record = conversation.save("第一則", project="系統", root=self.root)
        self.assertEqual(record["role"], "user")
        path = self.root / "conversations" / "系統.jsonl"
        self.assertTrue(path.is_file())
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        conversation.save("第二則", role="assistant", project="系統", root=self.root)
        self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 2)

    def test_save_rejects_blank(self):
        with self.assertRaises(ValueError):
            conversation.save("   ", root=self.root)

    def test_project_name_is_sanitized(self):
        conversation.save("x", project="a/b c", root=self.root)
        names = [path.name for path in (self.root / "conversations").glob("*.jsonl")]
        self.assertEqual(names, ["a-b-c.jsonl"])


class SearchTest(ConversationTestCase):
    def test_search_requires_all_tokens(self):
        conversation.save("修復 chat_id 斷點", project="系統", root=self.root)
        conversation.save("無關內容", project="系統", root=self.root)
        hits = conversation.search("chat_id 斷點", project="系統", root=self.root)
        self.assertEqual(len(hits), 1)
        self.assertEqual(conversation.search("chat_id 不存在", project="系統", root=self.root), [])

    def test_search_scans_all_projects_when_unset(self):
        conversation.save("共同關鍵字", project="系統", root=self.root)
        conversation.save("共同關鍵字", project="千問代理", root=self.root)
        self.assertEqual(len(conversation.search("共同關鍵字", root=self.root)), 2)


class RecentAndListTest(ConversationTestCase):
    def test_recent_returns_latest_first(self):
        conversation.save("舊", project="系統", root=self.root)
        conversation.save("新", project="系統", root=self.root)
        hits = conversation.recent(project="系統", limit=1, root=self.root)
        self.assertEqual(hits[0]["content"], "新")

    def test_list_conversations_reports_counts(self):
        conversation.save("a", project="系統", root=self.root)
        conversation.save("b", project="系統", root=self.root)
        rows = conversation.list_conversations(root=self.root)
        self.assertEqual(rows[0]["project"], "系統")
        self.assertEqual(rows[0]["count"], 2)

    def test_summary_contains_roles_and_limits_chars(self):
        conversation.save("x" * 500, role="user", project="系統", root=self.root)
        text = conversation.summary(project="系統", limit=1, max_chars=50, root=self.root)
        self.assertTrue(text.startswith("- "))
        self.assertIn("[user]", text)
        self.assertLess(len(text), 120)

    def test_broken_lines_are_skipped(self):
        path = self.root / "conversations" / "系統.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text('{"ts": "2026-01-01 00:00", "content": "ok"}\nnot-json\n\n', encoding="utf-8")
        self.assertEqual(len(conversation.recent(project="系統", root=self.root)), 1)


if __name__ == "__main__":
    unittest.main()
