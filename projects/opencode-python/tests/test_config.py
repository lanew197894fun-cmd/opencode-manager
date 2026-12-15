import io
import json
import os
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

from opencode_python.config import (
    ConfigError,
    _strip_jsonc,
    load_jsonc,
    load_models,
    load_settings,
    resolve_model,
    resolve_model_info,
    validate_config,
)


@contextmanager
def env_vars(**values):
    old = {key: os.environ.get(key) for key in values}
    try:
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ConfigTest(unittest.TestCase):
    def test_strip_jsonc_removes_comments_and_trailing_comma(self):
        raw = """
        {
          // line comment
          "a": 1,
          "b": [1, 2,],
          /* block
             comment */
          "c": {"d": true,},
        }
        """
        data = json.loads(_strip_jsonc(raw))
        self.assertEqual(data["a"], 1)
        self.assertEqual(data["b"], [1, 2])
        self.assertTrue(data["c"]["d"])

    def test_strip_jsonc_preserves_escaped_quotes_and_comment_markers_in_strings(self):
        raw = r'{"text": "escaped \" // still string: /* not comment */", "items": [1,],}'
        data = json.loads(_strip_jsonc(raw))
        self.assertEqual(data["text"], 'escaped " // still string: /* not comment */')
        self.assertEqual(data["items"], [1])

    def test_strip_jsonc_preserves_comma_followed_by_brace_inside_string(self):
        raw = '{"url": "https://example.test/path,}", "items": [1,],}'
        data = json.loads(_strip_jsonc(raw))
        self.assertEqual(data["url"], "https://example.test/path,}")
        self.assertEqual(data["items"], [1])

    def test_api_key_is_loaded_from_private_env_file_not_config(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                '{"provider":{"qwen-proxy":{"options":{"baseURL":"http://localhost/v1",'
                '"apiKey":"config-secret"},"models":{"m":{}}}}}',
                encoding="utf-8",
            )
            (cfg / ".env").write_text("OPENCODE_PROXY_KEY=file-secret\n", encoding="utf-8")
            keys = ["OPENCODE_PROXY_KEY", "QWEN2API_KEY", "OPENCODE_API_KEY"]
            old = {k: os.environ.get(k) for k in ["OPENCODE_PORTABLE_ROOT", *keys]}
            try:
                os.environ["OPENCODE_PORTABLE_ROOT"] = str(root)
                for k in keys:
                    os.environ.pop(k, None)
                refs, _ = load_models()
                self.assertEqual(refs[0].api_key, "file-secret")
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

    def test_process_environment_overrides_private_env_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                '{"provider":{"qwen-proxy":{"models":{"m":{}}}}}', encoding="utf-8"
            )
            (cfg / ".env").write_text("OPENCODE_PROXY_KEY=file-secret\n", encoding="utf-8")
            old = {k: os.environ.get(k) for k in ["OPENCODE_PORTABLE_ROOT", "OPENCODE_PROXY_KEY"]}
            try:
                os.environ["OPENCODE_PORTABLE_ROOT"] = str(root)
                os.environ["OPENCODE_PROXY_KEY"] = "process-secret"
                refs, _ = load_models()
                self.assertEqual(refs[0].api_key, "process-secret")
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v

    def test_api_key_falls_back_to_global_auth_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                '{"provider":{"opencode":{"options":{"baseURL":"https://opencode.ai/zen/v1"},"models":{"big-pickle":{}}}}}',
                encoding="utf-8",
            )
            auth = Path(td) / "auth.json"
            auth.write_text('{"opencode":{"type":"api","key":"auth-secret"}}', encoding="utf-8")
            keys = ["OPENCODE_PROXY_KEY", "QWEN2API_KEY", "OPENCODE_API_KEY", "OPENCODE_ZEN_API_KEY"]
            with env_vars(
                OPENCODE_PORTABLE_ROOT=str(root),
                OPENCODE_CONFIG_DIR=None,
                OPENCODE_AUTH_PATH=str(auth),
                **{k: None for k in keys},
            ):
                refs, _ = load_models()
                self.assertEqual(refs[0].api_key, "auth-secret")

    def test_env_wins_over_global_auth_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                '{"provider":{"opencode":{"options":{"baseURL":"https://opencode.ai/zen/v1"},"models":{"big-pickle":{}}}}}',
                encoding="utf-8",
            )
            auth = Path(td) / "auth.json"
            auth.write_text('{"opencode":{"type":"api","key":"auth-secret"}}', encoding="utf-8")
            with env_vars(
                OPENCODE_PORTABLE_ROOT=str(root),
                OPENCODE_CONFIG_DIR=None,
                OPENCODE_AUTH_PATH=str(auth),
                OPENCODE_ZEN_API_KEY="env-secret",
                OPENCODE_PROXY_KEY=None,
                QWEN2API_KEY=None,
                OPENCODE_API_KEY=None,
            ):
                refs, _ = load_models()
                self.assertEqual(refs[0].api_key, "env-secret")

    def test_load_models_and_resolve(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                """
                {
                  "model": "qwen-proxy/qwen3.7-plus",
                  "provider": {
                    "qwen-proxy": {
                      "options": {"baseURL": "http://127.0.0.1:3456/v1", "apiKey": "k"},
                      "models": {"qwen3.7-plus": {"id":"qwen3.7-plus","name":"Qwen3.7 Plus","limit":{"context":16000,"output":5120}}}
                    }
                  }
                }
                """,
                encoding="utf-8",
            )
            old = {
                "OPENCODE_PORTABLE_ROOT": os.environ.get("OPENCODE_PORTABLE_ROOT"),
                "OPENCODE_CONFIG_DIR": os.environ.get("OPENCODE_CONFIG_DIR"),
                "OPENCODE_MODEL": os.environ.get("OPENCODE_MODEL"),
            }
            try:
                os.environ["OPENCODE_PORTABLE_ROOT"] = str(root)
                os.environ.pop("OPENCODE_CONFIG_DIR", None)
                os.environ.pop("OPENCODE_MODEL", None)
                refs, default = load_models()
                self.assertEqual(default, "qwen-proxy/qwen3.7-plus")
                self.assertEqual(refs[0].full_id, "qwen-proxy/qwen3.7-plus")
                self.assertEqual(resolve_model(None).model_id, "qwen3.7-plus")
                self.assertEqual(resolve_model("qwen3.6-plus").model_id, "qwen3.7-plus")
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v


    def test_opencode_config_and_content_override_layers(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            _write(
                cfg / "opencode.jsonc",
                '{"model":"a/base","provider":{"a":{"models":{"base":{}}}}}',
            )
            extra = Path(td) / "extra.jsonc"
            _write(
                extra,
                '{"provider":{"b":{"options":{"baseURL":"http://127.0.0.1:9999/v1"},'
                '"models":{"plus":{"limit":{"context":1234}}}}}}',
            )
            with env_vars(
                OPENCODE_PORTABLE_ROOT=str(root),
                OPENCODE_CONFIG_DIR=None,
                OPENCODE_CONFIG=str(extra),
                OPENCODE_CONFIG_CONTENT='{"model":"b/plus"}',
                OPENCODE_MODEL=None,
            ):
                data, sources = load_settings()
                refs, default = load_models(data)
                self.assertEqual(default, "b/plus")
                self.assertEqual(
                    {ref.full_id for ref in refs}, {"a/base", "b/plus"}
                )
                self.assertIn(str(extra), sources)
                self.assertIn("OPENCODE_CONFIG_CONTENT", sources)
                plus = next(ref for ref in refs if ref.model_id == "plus")
                self.assertEqual(plus.base_url, "http://127.0.0.1:9999/v1")
                self.assertEqual(plus.context, 1234)

    def test_disabled_providers_are_skipped(self):
        data = {
            "disabled_providers": ["a"],
            "provider": {"a": {"models": {"m": {}}}, "b": {"models": {"n": {}}}},
        }
        refs, _ = load_models(data)
        self.assertEqual([ref.full_id for ref in refs], ["b/n"])

    def test_validate_config_reports_errors_and_warnings(self):
        data = {
            "model": "missing/model",
            "disabled_providers": ["a"],
            "provider": {
                "a": {"options": {"baseURL": "ftp://bad"}, "models": {}},
                "b": {
                    "options": {"baseURL": "http://127.0.0.1:1/v1"},
                    "models": {"n": {"limit": {"context": 0}}},
                },
            },
            "permission": {"unknown_tool": "maybe", "bash": "deny"},
            "skills": {"paths": ["does-not-exist"]},
            "compaction": {"max_tokens": -1},
        }
        issues = validate_config(data)
        messages = [issue.message for issue in issues]
        self.assertTrue(any("baseURL" in message for message in messages))
        self.assertTrue(any("models 必須是非空物件" in message for message in messages))
        self.assertTrue(any("unknown_tool" in message for message in messages))
        self.assertTrue(any("ask/allow/deny" in message for message in messages))
        self.assertTrue(any("預設模型 missing/model" in message for message in messages))
        self.assertTrue(any("skills.paths 不存在" in message for message in messages))
        self.assertTrue(any("compaction.max_tokens" in message for message in messages))
        self.assertTrue(any("limit.context" in message for message in messages))

    def test_validate_config_check_keys_warns_without_key(self):
        data = {"provider": {"b": {"models": {"n": {}}}}}
        with env_vars(
            OPENCODE_PROXY_KEY=None,
            QWEN2API_KEY=None,
            OPENCODE_API_KEY=None,
            OPENCODE_ZEN_API_KEY=None,
            OPENCODE_PORTABLE_ROOT=tempfile.gettempdir(),
        ):
            issues = validate_config(data, check_keys=True)
        self.assertTrue(any("未設定金鑰" in issue.message for issue in issues))

    def test_load_jsonc_reports_path_on_parse_error(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "bad.jsonc"
            _write(path, '{"a": }')
            with self.assertRaises(ConfigError) as ctx:
                load_jsonc(path)
            self.assertIn(str(path), str(ctx.exception))
            self.assertIn("第", str(ctx.exception))

    def test_config_init_creates_template_without_overwrite(self):
        from opencode_python.cli import main

        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / ".opencode"
            with env_vars(OPENCODE_CONFIG_DIR=str(cfg)):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["config", "--init"]), 0)
                created = cfg / "opencode.jsonc"
                self.assertTrue(created.exists())
                original = created.read_text(encoding="utf-8")
                self.assertIn("qwen-proxy", original)
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["config", "--init"]), 0)
                self.assertEqual(created.read_text(encoding="utf-8"), original)


    def test_resolve_model_uses_last_state_when_no_request_or_env(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                """
                {
                  "model": "qwen-proxy/qwen3.7-plus",
                  "provider": {
                    "qwen-proxy": {
                      "options": {"baseURL": "http://127.0.0.1:3456/v1"},
                      "models": {
                        "qwen3.7-plus": {"id":"qwen3.7-plus"},
                        "qwen3.8-omni-flash": {"id":"qwen3.8-omni-flash"}
                      }
                    }
                  }
                }
                """,
                encoding="utf-8",
            )
            state = root / ".opencode" / "xdg" / "state"
            state.mkdir(parents=True)
            (state / "model-state.json").write_text('{"last_model":"qwen-proxy/qwen3.8-omni-flash"}', encoding="utf-8")
            with env_vars(
                OPENCODE_PORTABLE_ROOT=str(root),
                OPENCODE_CONFIG_DIR=None,
                OPENCODE_MODEL=None,
                XDG_STATE_HOME=str(state),
            ):
                self.assertEqual(resolve_model(None, use_last=False).model_id, "qwen3.7-plus")
                self.assertEqual(resolve_model(None, use_last=True).model_id, "qwen3.8-omni-flash")

    def test_env_model_overrides_last_state(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                """
                {
                  "model": "qwen-proxy/qwen3.7-plus",
                  "provider": {
                    "qwen-proxy": {"models": {"qwen3.7-plus": {}, "qwen3.8-omni-flash": {}}}
                  }
                }
                """,
                encoding="utf-8",
            )
            state = root / ".opencode" / "xdg" / "state"
            state.mkdir(parents=True)
            (state / "model-state.json").write_text('{"last_model":"qwen-proxy/qwen3.8-omni-flash"}', encoding="utf-8")
            with env_vars(
                OPENCODE_PORTABLE_ROOT=str(root),
                OPENCODE_CONFIG_DIR=None,
                OPENCODE_MODEL="qwen3.7-plus",
                XDG_STATE_HOME=str(state),
            ):
                self.assertEqual(resolve_model(None, use_last=True).model_id, "qwen3.7-plus")

    def test_resolve_model_info_reports_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "portable"
            cfg = root / ".opencode"
            cfg.mkdir(parents=True)
            (cfg / "opencode.jsonc").write_text(
                """
                {"model":"qwen-proxy/qwen3.7-plus","provider":{"qwen-proxy":{"models":{"qwen3.7-plus":{},"qwen3.8-omni-flash":{}}}}}
                """,
                encoding="utf-8",
            )
            state = root / ".opencode" / "xdg" / "state"
            state.mkdir(parents=True)
            (state / "model-state.json").write_text('{"last_model":"qwen-proxy/qwen3.8-omni-flash"}', encoding="utf-8")
            with env_vars(OPENCODE_PORTABLE_ROOT=str(root), OPENCODE_CONFIG_DIR=None, OPENCODE_MODEL=None, XDG_STATE_HOME=str(state)):
                model, source = resolve_model_info(None, use_last=True)
                self.assertEqual(model.model_id, "qwen3.8-omni-flash")
                self.assertEqual(source, "last")
            with env_vars(OPENCODE_PORTABLE_ROOT=str(root), OPENCODE_CONFIG_DIR=None, OPENCODE_MODEL="qwen3.7-plus", XDG_STATE_HOME=str(state)):
                model, source = resolve_model_info(None, use_last=True)
                self.assertEqual(model.model_id, "qwen3.7-plus")
                self.assertEqual(source, "request/env")


if __name__ == "__main__":
    unittest.main()
