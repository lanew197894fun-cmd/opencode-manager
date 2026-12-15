import json
import re
import tempfile
import unittest
from pathlib import Path

from opencode_python import knowledge


class KnowledgeTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def _index(self) -> dict:
        return json.loads((self.root / "wiki-index.json").read_text(encoding="utf-8"))


class IndexIoTest(KnowledgeTestCase):
    def test_missing_index_returns_empty_structure(self):
        data = knowledge.read_index(self.root)
        self.assertEqual(data["entries"], [])
        self.assertEqual(data["links"], {})
        self.assertEqual(data["projects"]["projectRefs"], {})

    def test_write_index_keeps_utf8_and_indent(self):
        data = knowledge.read_index(self.root)
        data["entries"].append({"id": "x", "title": "中文標題"})
        path = knowledge.write_index(data, self.root)
        text = path.read_text(encoding="utf-8")
        self.assertIn('"中文標題"', text)
        self.assertIn('\n  "entries"', text)
        self.assertTrue(text.endswith("\n"))

    def test_existing_projects_block_is_preserved(self):
        (self.root / "wiki-index.json").write_text(
            json.dumps({"entries": [], "projects": {"validValues": ["系統"], "projectRefs": {}}, "links": {}}, ensure_ascii=False),
            encoding="utf-8",
        )
        data = knowledge.read_index(self.root)
        self.assertEqual(data["projects"]["validValues"], ["系統"])


class SaveWikiTest(KnowledgeTestCase):
    def test_save_wiki_creates_file_and_entry(self):
        entry = knowledge.save_wiki(
            "測試條目",
            "# 測試條目\n\n內文第一行\n",
            category="03-問題修復",
            project="系統",
            tags=["標籤甲", "標籤乙"],
            summary="短摘要",
            targets=["lesson-old"],
            root=self.root,
        )
        self.assertTrue(re.fullmatch(r"wiki-\d{4}-\d{2}-\d{2}-測試條目", entry["id"]))
        self.assertEqual(entry["type"], "wiki")
        self.assertEqual(entry["project"], "系統")
        self.assertEqual(entry["tags"], ["標籤甲", "標籤乙"])
        self.assertEqual(entry["summary"], "短摘要")
        self.assertTrue((self.root / entry["path"]).is_file())
        self.assertTrue(entry["path"].startswith("wiki/03-問題修復/"))
        index = self._index()
        self.assertEqual(index["entries"][0]["id"], entry["id"])
        self.assertEqual(index["links"][entry["id"]], {"targets": ["lesson-old"], "type": "wiki"})
        self.assertIn(entry["id"], index["projects"]["projectRefs"]["系統"])

    def test_save_wiki_rejects_duplicate_id(self):
        knowledge.save_wiki("重複標題", "內容", root=self.root)
        with self.assertRaises(FileExistsError):
            knowledge.save_wiki("重複標題", "內容", root=self.root)

    def test_save_wiki_rejects_unknown_category_and_project(self):
        with self.assertRaises(ValueError):
            knowledge.save_wiki("標題", "內容", category="99-不存在", root=self.root)
        with self.assertRaises(ValueError):
            knowledge.save_wiki("標題", "內容", project="不存在專案", root=self.root)

    def test_save_wiki_rejects_empty_fields(self):
        with self.assertRaises(ValueError):
            knowledge.save_wiki("  ", "內容", root=self.root)
        with self.assertRaises(ValueError):
            knowledge.save_wiki("標題", "  ", root=self.root)

    def test_summary_defaults_to_first_line(self):
        entry = knowledge.save_wiki("摘要測試", "第一行內容\n第二行\n", root=self.root)
        self.assertEqual(entry["summary"], "第一行內容")


class SaveLessonTest(KnowledgeTestCase):
    def test_save_lesson_file_name_and_type(self):
        entry = knowledge.save_lesson("教訓標題", "# 教訓\n\n內容\n", project="知識庫／通用", tags=["a"], root=self.root)
        self.assertTrue(re.fullmatch(r"lesson-\d{4}-\d{2}-\d{2}-\d{4}-教訓標題", entry["id"]))
        self.assertEqual(entry["type"], "lesson")
        self.assertTrue(entry["path"].startswith("skill/lesson/"))
        self.assertTrue(re.fullmatch(r"skill/lesson/\d{4}-\d{2}-\d{2}-\d{4}-教訓標題\.md", entry["path"]))
        self.assertTrue((self.root / entry["path"]).is_file())

    def test_save_lesson_rejects_duplicate_id(self):
        knowledge.save_lesson("同時刻", "內容", root=self.root)
        with self.assertRaises(FileExistsError):
            knowledge.save_lesson("同時刻", "內容", root=self.root)


class SearchTest(KnowledgeTestCase):
    def setUp(self):
        super().setUp()
        knowledge.save_wiki("代理金鑰修復", "內容甲", category="03-問題修復", project="千問代理", tags=["qwen2api", "金鑰"], root=self.root)
        knowledge.save_wiki("客戶端啟動", "內容乙", category="01-環境設定", project="客戶端", tags=["bun", "啟動"], root=self.root)
        knowledge.save_wiki("臨時筆記", "內容丙", category="00-未歸類-SOP", project="知識庫／通用", tags=["雜項"], root=self.root)

    def test_search_matches_title_and_tags(self):
        self.assertEqual(len(knowledge.search("代理", root=self.root)), 1)
        self.assertEqual(len(knowledge.search("qwen2api", root=self.root)), 1)

    def test_search_requires_all_tokens(self):
        self.assertEqual(knowledge.search("代理 金鑰", root=self.root)[0]["title"], "代理金鑰修復")
        self.assertEqual(knowledge.search("代理 bun", root=self.root), [])

    def test_search_filters_project(self):
        self.assertEqual([e["title"] for e in knowledge.search("內容", project="客戶端", root=self.root)], ["客戶端啟動"])

    def test_search_ranks_title_above_path(self):
        hits = knowledge.search("啟動", root=self.root)
        self.assertEqual(hits[0]["title"], "客戶端啟動")

    def test_empty_query_returns_nothing(self):
        self.assertEqual(knowledge.search("   ", root=self.root), [])

    def test_list_filters_and_orders(self):
        entries = knowledge.list_entries(category="03-問題修復", root=self.root)
        self.assertEqual(len(entries), 1)
        self.assertEqual(len(knowledge.list_entries(project="客戶端", root=self.root)), 1)
        self.assertEqual(len(knowledge.list_entries(root=self.root)), 3)


class ReadTest(KnowledgeTestCase):
    def setUp(self):
        super().setUp()
        self.entry = knowledge.save_wiki("讀取測試", "# 讀取測試\n\n正文內容\n", project="系統", root=self.root)

    def test_read_by_id_and_title_fragment(self):
        by_id = knowledge.read(self.entry["id"], root=self.root)
        by_title = knowledge.read("讀取", root=self.root)
        self.assertEqual(by_id[1], by_title[1])
        self.assertIn("正文內容", by_id[1])

    def test_read_max_chars(self):
        entry, text = knowledge.read(self.entry["id"], max_chars=5, root=self.root)
        self.assertEqual(len(text), 5)

    def test_read_missing_returns_none(self):
        self.assertIsNone(knowledge.read("不存在", root=self.root))

    def test_preview_returns_snippet(self):
        self.assertIn("讀取測試", knowledge.preview(self.entry["id"], max_chars=20, root=self.root))


class ChangelogTest(KnowledgeTestCase):
    def test_creates_file_when_missing(self):
        path = knowledge.append_changelog("第一行", root=self.root)
        text = path.read_text(encoding="utf-8")
        self.assertIn("```", text + "```")
        self.assertIn("### Fixed", text)
        self.assertIn("- 第一行", text)

    def test_inserts_before_existing_bullets_in_today_section(self):
        import datetime

        today = datetime.datetime.now().strftime("%Y-%m-%d")
        (self.root / "CHANGELOG.md").write_text(
            f"# CHANGELOG\n\n## {today}\n\n### Fixed\n- 舊項目\n\n### Added\n- 新增項目\n",
            encoding="utf-8",
        )
        knowledge.append_changelog("新項目", root=self.root)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertLess(text.index("- 新項目"), text.index("- 舊項目"))
        self.assertIn("- 新增項目", text)

    def test_creates_section_when_missing(self):
        import datetime

        today = datetime.datetime.now().strftime("%Y-%m-%d")
        (self.root / "CHANGELOG.md").write_text(f"# CHANGELOG\n\n## {today}\n\n### Added\n- 項目\n", encoding="utf-8")
        knowledge.append_changelog("修正項目", root=self.root)
        text = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("### Fixed", text)
        self.assertIn("- 修正項目", text)


class ToolsIntegrationTest(KnowledgeTestCase):
    def test_tool_definitions_include_knowledge_tools(self):
        from opencode_python.tools import tool_definitions

        names = [item["function"]["name"] for item in tool_definitions()]
        for name in ("knowledge_search", "knowledge_list", "knowledge_read", "knowledge_save", "lesson_save"):
            self.assertIn(name, names)

    def test_execute_tool_round_trip(self):
        from opencode_python.tools import execute_tool

        import os

        old = os.environ.get("OPENCODE_KNOWLEDGE_DIR")
        os.environ["OPENCODE_KNOWLEDGE_DIR"] = str(self.root)
        try:
            saved = execute_tool(
                "knowledge_save",
                {"title": "工具測試", "content": "工具內文", "project": "系統", "tags": ["工具"]},
                self.root,
            )
            found = execute_tool("knowledge_search", {"query": "工具測試"}, self.root)
            text = execute_tool("knowledge_read", {"title": "工具測試", "max_chars": 10}, self.root)
        finally:
            if old is None:
                os.environ.pop("OPENCODE_KNOWLEDGE_DIR", None)
            else:
                os.environ["OPENCODE_KNOWLEDGE_DIR"] = old
        self.assertIn("已建立", saved)
        self.assertIn("工具測試", found)
        self.assertIn("工具內文", text)


class AskRelatedTest(KnowledgeTestCase):
    def _seed(self):
        data = knowledge.read_index(self.root)
        data["entries"].extend(
            [
                {
                    "id": "skin-entry",
                    "title": "skin 顯示覆寫",
                    "summary": "以 skin.json 覆寫提示符與工具圖示",
                    "tags": ["skin", "顯示"],
                    "path": "wiki/07-功能更新/skin.md",
                    "project": "系統",
                    "date": "2026-12-14",
                },
                {
                    "id": "icons-entry",
                    "title": "圖示工具對照",
                    "summary": "工作情境與工具圖示查表",
                    "tags": ["圖示", "工具"],
                    "path": "wiki/07-功能更新/icons.md",
                    "project": "系統",
                    "date": "2026-12-14",
                },
                {
                    "id": "other-entry",
                    "title": "輸入法切換延遲",
                    "summary": "ibus 新酷音切換延遲排查",
                    "tags": ["輸入法"],
                    "path": "wiki/03-問題修復/ime.md",
                    "project": "系統",
                    "date": "2026-11-23",
                },
            ]
        )
        knowledge.write_index(data, self.root)

    def test_ask_scores_partial_matches(self):
        self._seed()
        hits = knowledge.ask("skin 覆寫怎麼設定", root=self.root)
        self.assertEqual(hits[0]["id"], "skin-entry")

    def test_ask_returns_empty_for_unknown(self):
        self._seed()
        self.assertEqual(knowledge.ask("完全無關的詞", root=self.root), [])

    def test_related_prefers_shared_tags(self):
        self._seed()
        hits = knowledge.related("skin-entry", root=self.root)
        self.assertTrue(hits)
        self.assertNotIn("skin-entry", [entry["id"] for entry in hits])
        self.assertEqual(hits[0]["id"], "icons-entry")

    def test_related_unknown_target(self):
        self._seed()
        self.assertEqual(knowledge.related("不存在", root=self.root), [])


if __name__ == "__main__":
    unittest.main()
