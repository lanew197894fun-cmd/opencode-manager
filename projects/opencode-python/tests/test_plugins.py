import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from opencode_python.plugins import OpenCodePluginHost, is_plugin_tool


class RuntimeSelectionTest(unittest.TestCase):
    def _host(self, *, node: str | None, bun: str | None) -> OpenCodePluginHost:
        def fake_which(name: str) -> str | None:
            if name in {"node", "nodejs"}:
                return node
            if name == "bun":
                return bun
            return None

        with patch("opencode_python.plugins.shutil.which", side_effect=fake_which):
            return OpenCodePluginHost(tempfile.gettempdir())

    def test_js_prefers_node_and_falls_back_to_bun(self):
        host = self._host(node="/usr/bin/node", bun="/usr/bin/bun")
        self.assertEqual(host._runtime_for(Path("a.js")), ["/usr/bin/node"])
        host = self._host(node=None, bun="/usr/bin/bun")
        self.assertEqual(host._runtime_for(Path("a.js")), ["/usr/bin/bun", "run"])

    def test_missing_runtime_returns_none(self):
        host = self._host(node=None, bun=None)
        self.assertIsNone(host._runtime_for(Path("a.js")))
        self.assertIsNone(host._runtime_for(Path("a.ts")))

    def test_ts_requires_bun_only(self):
        host = self._host(node="/usr/bin/node", bun="/usr/bin/bun")
        self.assertEqual(host._runtime_for(Path("a.ts")), ["/usr/bin/bun", "run"])
        host = self._host(node="/usr/bin/node", bun=None)
        self.assertIsNone(host._runtime_for(Path("a.ts")))


@unittest.skipUnless(
    os.environ.get("OPENCODE_PYTHON_ENABLE_TS_PLUGINS") == "1"
    and (shutil.which("node") or shutil.which("nodejs") or shutil.which("bun")),
    "TS plugin bridge disabled by default; set OPENCODE_PYTHON_ENABLE_TS_PLUGINS=1 to test",
)
class OpenCodePluginBridgeTest(unittest.TestCase):
    def test_loads_existing_independent_plugins_and_executes_read_tool(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch.dict(
                os.environ,
                {
                    "OPENCODE_DIR": os.path.join(td, "shared"),
                    "MEMORY_EMBEDDING_API_KEY": "",
                    "OPENAI_API_KEY": "",
                },
            ),
        ):
            host = OpenCodePluginHost(td)
            try:
                definitions = host.start()
                names = {entry["function"]["name"] for entry in definitions}
                self.assertIn("knowledge-wiki__knowledge_read", names)
                self.assertIn("independent-system__knowledge_search", names)
                self.assertTrue(
                    any("MEMORY_EMBEDDING_API_KEY" in item for item in host.errors)
                )
                result = host.call(
                    "knowledge-wiki__knowledge_read", {"title": "__not_a_real_entry__"}
                )
                self.assertIn("未找到", result)
                self.assertTrue(is_plugin_tool("knowledge-wiki__knowledge_read"))
            finally:
                host.close()


if __name__ == "__main__":
    unittest.main()
