import tempfile
import unittest
from pathlib import Path

from opencode_python import lesson


class LessonCheckTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.directory = self.root / "skill" / "lesson"
        self.directory.mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name: str, text: str) -> Path:
        path = self.directory / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_complete_lesson_has_no_missing(self):
        path = self._write(
            "2026-01-01-0000-ok.md",
            "# 標題\n\n[環境] Linux\n\n## 預防\n\n## 相關\n\n- 舊紀錄\n",
        )
        result = lesson.check_file(path)
        self.assertEqual(result["missing"], [])

    def test_detects_missing_sections(self):
        path = self._write("bad.md", "沒有標題也沒有段落\n")
        missing = lesson.check_file(path)["missing"]
        self.assertTrue(any("一級標題" in item for item in missing))
        self.assertTrue(any("[環境]" in item for item in missing))
        self.assertTrue(any("預防" in item for item in missing))

    def test_empty_file_is_reported(self):
        path = self._write("empty.md", "  \n")
        self.assertEqual(lesson.check_file(path)["missing"], ["內容為空"])

    def test_missing_file_reports(self):
        result = lesson.check_file(self.directory / "nope.md")
        self.assertEqual(result["missing"], ["檔案不存在"])

    def test_check_scans_directory_and_formats(self):
        self._write("a.md", "# A\n\n[環境] x\n\n預防\n相關\n")
        self._write("b.md", "壞檔\n")
        rows = lesson.check(root=self.root)
        self.assertEqual(len(rows), 2)
        text = "\n".join(lesson.format_result(row) for row in rows)
        self.assertIn("OK   a.md", text)
        self.assertIn("FAIL b.md", text)


if __name__ == "__main__":
    unittest.main()
