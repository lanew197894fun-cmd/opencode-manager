from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from opencode_python.skin import Skin, list_skins, load_named_skin, load_skin, skin_path


class SkinDefaultTest(unittest.TestCase):
    def test_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            skin = load_skin(Path(tmp) / "nope.json")
        self.assertEqual(skin, Skin())
        self.assertEqual(skin.prompt_symbol, "> ")
        self.assertEqual(skin.tool_prefix, "┊")

    def test_invalid_json_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skin.json"
            path.write_text("{oops", encoding="utf-8")
            skin = load_skin(path)
        self.assertEqual(skin.tool_emojis, {})
        self.assertTrue(skin.source.startswith("invalid:"))


class SkinLoadTest(unittest.TestCase):
    def test_reads_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skin.json"
            path.write_text(
                json.dumps(
                    {
                        "prompt_symbol": "λ ",
                        "tool_prefix": "|",
                        "working": "🔄",
                        "thinking": "💭",
                        "tool_emojis": {"read": "📕", "bash": "🐚"},
                    }
                ),
                encoding="utf-8",
            )
            skin = load_skin(path)
        self.assertEqual(skin.prompt_symbol, "λ ")
        self.assertEqual(skin.tool_prefix, "|")
        self.assertEqual(skin.working, "🔄")
        self.assertEqual(skin.thinking, "💭")
        self.assertEqual(skin.tool_emojis["read"], "📕")
        self.assertEqual(skin.source, str(path))

    def test_env_override_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "custom.json"
            with mock.patch.dict(os.environ, {"OPENCODE_PYTHON_SKIN": str(target)}):
                self.assertEqual(skin_path(), target)

    def test_empty_strings_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skin.json"
            path.write_text(json.dumps({"prompt_symbol": "", "tool_emojis": []}), encoding="utf-8")
            skin = load_skin(path)
        self.assertEqual(skin.prompt_symbol, "> ")
        self.assertEqual(skin.tool_emojis, {})


class SkinBuiltinTest(unittest.TestCase):
    def test_default_builtin(self):
        skin = load_named_skin("default")
        self.assertEqual(skin.source, "builtin:default")
        self.assertEqual(skin.waiting_faces(), list("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"))

    def test_ares_spinner_and_branding(self):
        skin = load_named_skin("ares")
        self.assertEqual(skin.name, "ares")
        self.assertTrue(skin.wings())
        self.assertIn("Ares", skin.get_branding("agent_name"))
        self.assertNotEqual(skin.get_color("banner_border"), Skin().get_color("banner_border"))

    def test_unknown_name_marks_source(self):
        skin = load_named_skin("no-such-skin")
        self.assertTrue(skin.source.startswith("unknown:"))

    def test_user_skin_in_config_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            skins = Path(tmp) / "skins"
            skins.mkdir()
            (skins / "mine.json").write_text(
                json.dumps(
                    {
                        "name": "mine",
                        "description": "自訂",
                        "colors": {"banner_border": "#000000"},
                        "spinner": {"waiting_faces": ["+"]},
                        "branding": {"agent_name": "我的代理"},
                        "tool_emojis": {"read": "📕"},
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch("opencode_python.skin.config_dir", return_value=Path(tmp)):
                skin = load_named_skin("mine")
                listing = [item["name"] for item in list_skins()]
        self.assertEqual(skin.name, "mine")
        self.assertEqual(skin.get_color("banner_border"), "#000000")
        self.assertEqual(skin.waiting_faces(), ["+"])
        self.assertEqual(skin.get_branding("agent_name"), "我的代理")
        self.assertEqual(skin.tool_emojis["read"], "📕")
        self.assertIn("mine", listing)

    def test_default_colors_merge_with_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "skin.json"
            path.write_text(json.dumps({"colors": {"banner_border": "#111111"}}), encoding="utf-8")
            skin = load_skin(path)
        self.assertEqual(skin.get_color("banner_border"), "#111111")
        self.assertEqual(skin.get_color("banner_text"), Skin().get_color("banner_text"))


if __name__ == "__main__":
    unittest.main()
