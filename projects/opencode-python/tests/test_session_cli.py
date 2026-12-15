import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from opencode_python import conversation
from opencode_python.cli import main


class SessionCliTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        conversation.save("hello", project="demo", root=self.root)
        conversation.save("world", role="assistant", project="demo", root=self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, *argv):
        buf = io.StringIO()
        with patch.dict("os.environ", {"OPENCODE_CONVERSATION_DIR": str(self.root / "conversations")}):
            with redirect_stdout(buf):
                code = main(list(argv))
        return code, buf.getvalue()

    def test_session_list_json(self):
        code, out = self._run("session", "list", "--format", "json")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual(rows[0]["project"], "demo")
        self.assertEqual(rows[0]["count"], 2)

    def test_session_export_one(self):
        code, out = self._run("session", "export", "demo")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["project"], "demo")
        self.assertEqual(len(data["messages"]), 2)

    def test_session_delete(self):
        code, out = self._run("session", "delete", "demo")
        self.assertEqual(code, 0)
        self.assertIn("deleted", out.lower())
        code, out = self._run("session", "list", "--format", "json")
        self.assertEqual(json.loads(out), [])

    def test_session_read(self):
        code, out = self._run("session", "read", "demo", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertIn("world", out)
        self.assertNotIn("hello", out)

    def test_session_list_limit(self):
        code, out = self._run("session", "list", "--format", "json", "--limit", "1")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
