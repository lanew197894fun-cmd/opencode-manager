from __future__ import annotations

import unittest

from opencode_python.icons import (
    DEFAULT_ICON,
    format_all,
    get_display_width,
    get_plugin_icon,
    get_status_icon,
    get_tool_icon,
    get_work_icon,
    normalize_key,
    resolve,
    tool_emoji,
)


class WorkIconTest(unittest.TestCase):
    def test_exact_key(self):
        self.assertEqual(get_work_icon("code_review"), "🔍")

    def test_spaces_and_case(self):
        self.assertEqual(get_work_icon("正在 Code Review"), "🔍")

    def test_partial_match(self):
        self.assertEqual(get_work_icon("bug_fixing-session"), "🕷️")

    def test_unknown_returns_default(self):
        self.assertEqual(get_work_icon("unknown-task"), DEFAULT_ICON)


class PluginIconTest(unittest.TestCase):
    def test_exact_id(self):
        self.assertEqual(get_plugin_icon("memory-lancedb-pro"), "🧠")

    def test_partial_name(self):
        self.assertEqual(get_plugin_icon("my-knowledge-plugin"), "📚")

    def test_keyword_table(self):
        self.assertEqual(get_plugin_icon("wiki-sync"), "📖")

    def test_chinese_keyword(self):
        self.assertEqual(get_plugin_icon("記憶插件"), "🧠")

    def test_unknown_returns_default(self):
        self.assertEqual(get_plugin_icon("zzz"), DEFAULT_ICON)


class ToolAndStatusIconTest(unittest.TestCase):
    def test_tool_prefix(self):
        self.assertEqual(get_tool_icon("knowledge/search"), "📚")

    def test_tool_unknown(self):
        self.assertEqual(get_tool_icon("nope"), DEFAULT_ICON)

    def test_status_known(self):
        self.assertEqual(get_status_icon("active"), "✅")

    def test_status_unknown(self):
        self.assertEqual(get_status_icon("invalid"), "❓")


class ResolveTest(unittest.TestCase):
    def test_work_first(self):
        self.assertEqual(resolve("debugging"), ("工作情境", "🐛"))

    def test_plugin_exact(self):
        self.assertEqual(resolve("plugins-system"), ("插件類型", "🧩"))

    def test_tool_prefix(self):
        self.assertEqual(resolve("lesson/check"), ("工具前綴", "⚠️"))

    def test_fallback(self):
        self.assertEqual(resolve("完全未知"), ("預設", DEFAULT_ICON))


class DisplayTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_key("  Code Review  "), "code_review")

    def test_emoji_width(self):
        self.assertEqual(get_display_width("🦺"), 2)

    def test_ascii_width(self):
        self.assertEqual(get_display_width("ab"), 2)

    def test_cjk_width(self):
        self.assertEqual(get_display_width("中文"), 4)

    def test_format_all_sections(self):
        text = format_all()
        self.assertIn("工作情境（21）", text)
        self.assertIn("插件類型（26）", text)
        self.assertIn("工具（24）", text)
        self.assertIn("工具前綴（10）", text)


class ToolIconTest(unittest.TestCase):
    def test_core_tools(self):
        self.assertEqual(get_tool_icon("read"), "📄")
        self.assertEqual(get_tool_icon("bash"), "🖥️")
        self.assertEqual(get_tool_icon("knowledge_save"), "💾")

    def test_prefixed_plugin_tool(self):
        self.assertEqual(get_tool_icon("independent-system__knowledge_search"), "📚")

    def test_override_wins(self):
        overrides = {"read": "📕"}
        self.assertEqual(get_tool_icon("read", overrides), "📕")
        self.assertEqual(get_tool_icon("bash", overrides), "🖥️")

    def test_resolve_prefixed_tool(self):
        self.assertEqual(resolve("independent-system__knowledge_save"), ("工具", "💾"))
        self.assertEqual(resolve("independent-system__system_dispatch"), ("工具前綴", "⚙️"))

    def test_resolve_accepts_overrides(self):
        self.assertEqual(resolve("read", {"read": "📕"}), ("工具", "📕"))


if __name__ == "__main__":
    unittest.main()


class ToolEmojiTest(unittest.TestCase):
    def test_registry_default(self):
        self.assertEqual(get_tool_icon("read"), "📄")

    def test_skin_override_wins(self):
        from opencode_python.skin import Skin

        skin = Skin(tool_emojis={"read": "📕"})
        self.assertEqual(tool_emoji("read", skin), "📕")
        self.assertEqual(tool_emoji("bash", skin), "🖥️")

    def test_plugin_suffix_resolves(self):
        self.assertEqual(tool_emoji("memory-lancedb-pro__read"), "📄")

    def test_registry_covers_all_tools(self):
        from opencode_python.registry import TOOL_EMOJIS
        from opencode_python.tools import tool_definitions

        names = {item["function"]["name"] for item in tool_definitions()}
        self.assertEqual(names - set(TOOL_EMOJIS), set())
