from __future__ import annotations

import io
import os
import unittest
from unittest import mock

from opencode_python.banner import MINI, print_banner, render, supports_color
from opencode_python.skin import Skin, load_named_skin


class BannerRenderTest(unittest.TestCase):
    def test_contains_model_and_workspace(self):
        out = render(
            Skin(),
            model="qwen-proxy/qwen3.7-plus",
            workspace="/tmp/work",
            version="1.2.3",
            knowledge="/tmp/work/.opencode",
            width=100,
            color=False,
        )
        self.assertIn("qwen-proxy/qwen3.7-plus", out)
        self.assertIn("/tmp/work", out)
        self.assertIn("v1.2.3", out)

    def test_plain_mode_has_no_escape(self):
        out = render(Skin(), model="m", workspace="/w", version="0", width=100, color=False)
        self.assertNotIn("\x1b[", out)

    def test_color_mode_has_truecolor(self):
        out = render(Skin(), model="m", workspace="/w", version="0", width=100, color=True)
        self.assertIn("\x1b[38;2;", out)

    def test_narrow_terminal_uses_mini_logo(self):
        out = render(Skin(), model="m", workspace="/w", version="0", width=60, color=False)
        self.assertIn(MINI, out)

    def test_wide_terminal_uses_full_logo(self):
        out = render(Skin(), model="m", workspace="/w", version="0", width=100, color=False)
        self.assertIn("██████", out)

    def test_custom_banner_logo(self):
        skin = Skin(banner_logo="MY LOGO")
        out = render(skin, model="m", workspace="/w", version="0", width=100, color=False)
        self.assertIn("MY LOGO", out)

    def test_branding_name_and_welcome(self):
        skin = Skin(branding={**Skin().branding, "agent_name": "測試代理", "welcome": "哈囉"})
        out = render(skin, model="m", workspace="/w", version="9", width=100, color=False)
        self.assertIn("測試代理", out)
        self.assertIn("哈囉", out)

    def test_skin_tool_emoji_override(self):
        skin = Skin(tool_emojis={"read": "📕"})
        out = render(skin, model="m", workspace="/w", version="0", width=100, color=False)
        self.assertIn("📕 read", out)


class BannerPrintTest(unittest.TestCase):
    def test_print_to_stream(self):
        stream = io.StringIO()
        print_banner(
            load_named_skin("slate"),
            model="m",
            workspace="/w",
            version="0",
            stream=stream,
            color=False,
        )
        self.assertIn("OpenCode", stream.getvalue())

    def test_no_color_env(self):
        stream = io.StringIO()
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(supports_color(stream))

    def test_non_tty_disables_color(self):
        self.assertFalse(supports_color(io.StringIO()))


class BannerHeroTest(unittest.TestCase):
    def test_hero_rendered(self):
        skin = Skin(banner_hero="主視覺")
        out = render(skin, model="m", workspace="/w", version="0", width=100, color=False)
        self.assertIn("主視覺", out)
