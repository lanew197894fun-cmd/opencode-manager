from __future__ import annotations

import unittest

from opencode_python.client import extract_reasoning


def _payload(message: dict) -> dict:
    return {"choices": [{"message": message}]}


class ExtractReasoningTest(unittest.TestCase):
    def test_reasoning_content(self):
        self.assertEqual(extract_reasoning(_payload({"reasoning_content": "先查檔案"})), "先查檔案")

    def test_reasoning_field(self):
        self.assertEqual(extract_reasoning(_payload({"reasoning": "步驟一"})), "步驟一")

    def test_reasoning_details(self):
        data = _payload({"reasoning_details": [{"text": "甲"}, {"summary": "乙"}]})
        self.assertEqual(extract_reasoning(data), "甲\n乙")

    def test_dedupes_and_joins(self):
        data = _payload({"reasoning_content": "同", "reasoning": "同", "reasoning_details": [{"text": "同"}]})
        self.assertEqual(extract_reasoning(data), "同")

    def test_missing_or_bad_shapes(self):
        self.assertEqual(extract_reasoning(None), "")
        self.assertEqual(extract_reasoning({}), "")
        self.assertEqual(extract_reasoning({"choices": []}), "")
        self.assertEqual(extract_reasoning(_payload({"content": "答案"})), "")
        self.assertEqual(extract_reasoning(_payload({"reasoning_content": "  "})), "")


if __name__ == "__main__":
    unittest.main()
