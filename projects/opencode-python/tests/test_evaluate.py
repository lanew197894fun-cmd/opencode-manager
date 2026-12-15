import json
import tempfile
import unittest
from pathlib import Path

from opencode_python import evaluate


class EvaluateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def _write_index(self, entries, links=None):
        payload = {"entries": entries, "links": links or {}, "projects": {"projectRefs": {}}}
        (self.root / "wiki-index.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def _entry(self, **overrides):
        entry = {
            "id": "x",
            "title": "完整的知識標題範例",
            "summary": "這是一段足夠長的摘要，用來滿足品質門檻所需的二十個字以上。",
            "tags": ["a", "b", "c"],
            "path": "wiki/x.md",
            "project": "系統",
            "date": "2026-01-01",
        }
        entry.update(overrides)
        return entry

    def test_full_score_entry(self):
        (self.root / "wiki").mkdir()
        (self.root / "wiki" / "x.md").write_text("# x", encoding="utf-8")
        self._write_index([self._entry()], links={"x": {"targets": ["y"]}})
        rows = evaluate.evaluate(root=self.root)
        self.assertEqual(rows[0]["score"], 100)
        self.assertEqual(rows[0]["stars"], "★★★★★")
        self.assertEqual(rows[0]["notes"], [])

    def test_empty_entry_scores_low(self):
        self._write_index([{"id": "e", "title": ""}])
        row = evaluate.evaluate(root=self.root)[0]
        self.assertLess(row["score"], 40)
        self.assertTrue(row["notes"])

    def test_missing_file_costs_points(self):
        self._write_index([self._entry()], links={"x": {"targets": ["y"]}})
        row = evaluate.evaluate(root=self.root)[0]
        self.assertEqual(row["score"], 85)
        self.assertTrue(any("檔案不存在" in note for note in row["notes"]))

    def test_low_only_filters(self):
        (self.root / "wiki").mkdir()
        (self.root / "wiki" / "x.md").write_text("# x", encoding="utf-8")
        self._write_index([self._entry(), {"id": "bad", "title": ""}], links={"x": {"targets": ["y"]}})
        rows = evaluate.evaluate(root=self.root, low_only=True)
        self.assertEqual([row["id"] for row in rows], ["bad"])

    def test_dedup_finds_near_duplicates(self):
        entries = [
            {"id": "a", "title": "追蹤鏈搜尋斷點修復"},
            {"id": "b", "title": "追蹤鏈搜尋斷點修復！"},
            {"id": "c", "title": "完全不同主題的條目"},
        ]
        self._write_index(entries)
        pairs = evaluate.dedup(root=self.root)
        self.assertEqual(len(pairs), 1)
        self.assertEqual({pairs[0]["left"], pairs[0]["right"]}, {"a", "b"})
        self.assertTrue(pairs[0]["dry_run"])

    def test_dedup_threshold_respected(self):
        self._write_index([{"id": "a", "title": "修復連線"}, {"id": "b", "title": "修復資料庫"}])
        self.assertEqual(evaluate.dedup(root=self.root, threshold=0.99), [])

    def test_fix_check_complete(self):
        page = self.root / "page.md"
        page.write_text("## 更新前\n## 更新後\n## 實測\n[環境] Linux\n", encoding="utf-8")
        self.assertEqual(evaluate.fix_check(page), [])

    def test_fix_check_reports_missing(self):
        page = self.root / "page.md"
        page.write_text("只有更新前\n", encoding="utf-8")
        missing = evaluate.fix_check(page)
        self.assertIn("缺少「更新後」", missing)
        self.assertIn("缺少「[環境]」", missing)

    def test_fix_check_missing_file(self):
        self.assertEqual(evaluate.fix_check(self.root / "nope.md"), ["檔案不存在"])


if __name__ == "__main__":
    unittest.main()
