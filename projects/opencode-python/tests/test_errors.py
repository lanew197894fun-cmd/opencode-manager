import tempfile
import unittest
from pathlib import Path

from opencode_python import errors


class ErrorsTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()


class LogTest(ErrorsTestCase):
    def test_log_appends_record(self):
        record = errors.log("連線逾時", project="系統", command="curl x", result="timeout", root=self.root)
        self.assertEqual(record["symptom"], "連線逾時")
        self.assertTrue(errors.errors_file(self.root).is_file())

    def test_log_rejects_blank(self):
        with self.assertRaises(ValueError):
            errors.log(" ", root=self.root)


class ListTest(ErrorsTestCase):
    def test_list_filters_by_project(self):
        errors.log("A", project="系統", root=self.root)
        errors.log("B", project="千問代理", root=self.root)
        rows = errors.list_errors(project="系統", root=self.root)
        self.assertEqual([row["symptom"] for row in rows], ["A"])

    def test_since_filters_old_records(self):
        errors.log("新", project="系統", root=self.root)
        rows = errors.list_errors(since="2000-01-01", root=self.root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(errors.list_errors(since="2999-01-01", root=self.root), [])

    def test_limit_applies(self):
        for index in range(5):
            errors.log(f"E{index}", project="系統", root=self.root)
        self.assertEqual(len(errors.list_errors(limit=2, root=self.root)), 2)

    def test_format_includes_optional_fields(self):
        record = errors.log("症狀", command="cmd", result="失敗", note="備註", root=self.root)
        text = errors.format_record(record)
        self.assertIn("command: cmd", text)
        self.assertIn("note: 備註", text)


if __name__ == "__main__":
    unittest.main()
