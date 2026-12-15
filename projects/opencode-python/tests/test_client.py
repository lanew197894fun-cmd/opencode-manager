import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from opencode_python.client import HttpResult, chat_with_tools
from opencode_python.config import ModelRef


class ChatToolLoopTest(unittest.TestCase):
    def test_executes_tool_then_sends_result_and_returns_final_response(self):
        model = ModelRef("p", "m", "M", "http://example.test/v1", "", 1000, 100)
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "hello.txt").write_text("hello", encoding="utf-8")
            responses = [
                HttpResult(True, 200, {"choices": [{"message": {"role": "assistant", "tool_calls": [{"id": "call1", "type": "function", "function": {"name": "read", "arguments": '{"file_path":"hello.txt"}'}}]}}]}),
                HttpResult(True, 200, {"choices": [{"message": {"role": "assistant", "content": "Read complete"}}]}),
            ]
            with patch("opencode_python.client._request", side_effect=responses) as request:
                result = chat_with_tools(model, "Read hello.txt", workspace=td, enable_plugins=False)
            self.assertTrue(result.ok)
            self.assertEqual(result.data["choices"][0]["message"]["content"], "Read complete")
            self.assertEqual(request.call_count, 2)
            sent = request.call_args_list[1].kwargs["payload"]["messages"]
            self.assertEqual(sent[-1]["role"], "tool")
            self.assertIn("hello", sent[-1]["content"])


if __name__ == "__main__":
    unittest.main()
