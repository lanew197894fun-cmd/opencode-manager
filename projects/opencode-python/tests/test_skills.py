import tempfile
import unittest
from pathlib import Path

from opencode_python.skills import discover_skills, get_skill
from opencode_python.tools import execute_tool


class ToolTests(unittest.TestCase):
    def test_read_tool_reads_file_with_line_ranges(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.txt"
            path.write_text("one\ntwo\nthree\n", encoding="utf-8")
            result = execute_tool("read", {"file_path": str(path), "offset": 2, "limit": 1}, Path(td))
            self.assertIn("2|two", result)
            self.assertNotIn("1|one", result)

    def test_write_tool_rejects_path_outside_workspace(self):
        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "outside.txt"
            with self.assertRaises(PermissionError):
                execute_tool("write", {"file_path": str(target), "content": "bad"}, Path(td))
            self.assertFalse(target.exists())

    def test_skill_tool_returns_skill_body(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            skill_dir = root / ".opencode/skills/demo"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text("---\nname: demo\ndescription: demo skill\n---\nUse this.", encoding="utf-8")
            result = execute_tool("skill", {"name": "demo"}, root)
            self.assertEqual(result, "Use this.")


class SkillsTest(unittest.TestCase):
    def test_discovers_local_frontmatter_and_body(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / ".opencode/skills/review/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text('---\nname: "code-review"\ndescription: Check code\n---\n# Review\nDo it.\n', encoding="utf-8")
            skills = discover_skills(root, home=root / "home")
            self.assertEqual([s.name for s in skills], ["code-review"])
            self.assertEqual(skills[0].description, "Check code")
            self.assertEqual(skills[0].content, "# Review\nDo it.\n")
            self.assertEqual(get_skill("code-review", root, home=root / "home").content, skills[0].content)

    def test_nearer_project_overrides_global_and_invalid_names_ignored(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "repo"
            home = Path(td) / "home"
            for base, body in ((home / ".config/opencode/skill/shared", "global"), (root / ".opencode/skill/shared", "local")):
                base.mkdir(parents=True)
                (base / "SKILL.md").write_text(f"---\nname: shared\ndescription: test\n---\n{body}\n", encoding="utf-8")
            bad = root / ".opencode/skill/bad-name/SKILL.md"
            bad.parent.mkdir(parents=True)
            bad.write_text("---\nname: ../escape\n---\nx", encoding="utf-8")
            skills = discover_skills(root, home=home)
            self.assertEqual([s.name for s in skills], ["shared"])
            self.assertEqual(skills[0].content, "local\n")

    def test_configured_paths_and_nested_ancestry(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            project = base / "parent/child"
            project.mkdir(parents=True)
            custom = base / "custom"
            skill = custom / "mine/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("---\nname: mine\ndescription: configured\n---\nbody", encoding="utf-8")
            ancestor = base / "parent/.agents/skills/above/SKILL.md"
            ancestor.parent.mkdir(parents=True)
            ancestor.write_text("---\nname: above\ndescription: ancestor\n---\nbody", encoding="utf-8")
            result = discover_skills(project, home=base / "home", config={"skills": {"paths": [str(custom)]}})
            self.assertEqual({s.name for s in result}, {"mine", "above"})

    def test_missing_lookup_returns_none(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(get_skill("missing", Path(td), home=Path(td) / "home"))


if __name__ == "__main__":
    unittest.main()
