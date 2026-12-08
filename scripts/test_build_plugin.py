"""Tests for build_plugin.py and the plugin manifests (written before them).
Run: python -m unittest discover -s scripts -p "test_*.py"."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import build_plugin as bp  # noqa: E402  (fails until the script exists: expected first run)

PLUGIN_JSON = REPO / ".claude-plugin" / "plugin.json"
MARKET_JSON = REPO / ".claude-plugin" / "marketplace.json"
USER_CONFIG_REF = re.compile(r"\$\{user_config\.([A-Za-z0-9_]+)\}")


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


class RenderTests(unittest.TestCase):
    SRC = ("---\nname: x\ndescription: Look things up in the research library at {{LIBRARY_PATH}}, before deciding.\n"
           "---\n\n<!-- Setup: replace every {{...}} placeholder\n     {{OWNER}} who -->\n\n# Title\n"
           "Run `{{PYTHON}} -B {{TOOLS_PATH}}/search_library.py --root {{LIBRARY_PATH}}`; never: {{NEVER_FILED}}; ask {{OWNER}}.\n")

    def test_every_placeholder_is_mapped_and_none_remain(self):
        out = bp.render_text(self.SRC, "SKILL.md")
        self.assertNotIn("{{", out)
        self.assertIn('`${user_config.python} -B "${CLAUDE_PLUGIN_ROOT}/tools/search_library.py" '
                      '--root "${user_config.library_path}"`', out)
        self.assertIn("never: ${user_config.never_filed}; ask ${user_config.owner}.", out)

    def test_paths_in_commands_are_quoted_paths_in_prose_are_not(self):
        out = bp.render_text("Run `X ${A} {{TOOLS_PATH}}/check_library.py {{LIBRARY_PATH}}`.\n"
                             "Read `{{LIBRARY_PATH}}/INDEX.md` and `{{LIBRARY_PATH}}`.\n", "FILING.md")
        self.assertIn('"${CLAUDE_PLUGIN_ROOT}/tools/check_library.py" "${user_config.library_path}"`', out)
        self.assertIn("Read `${user_config.library_path}/INDEX.md` and `${user_config.library_path}`.", out)

    def test_frontmatter_has_no_substitution_syntax(self):
        out = bp.render_text(self.SRC, "SKILL.md")
        front = out.split("---")[1]
        self.assertNotIn("${", front)
        self.assertNotIn("{{", front)
        self.assertIn("in the Factstone research library, before deciding", front)

    def test_setup_comment_replaced_by_generated_note(self):
        out = bp.render_text(self.SRC, "SKILL.md")
        self.assertNotIn("Setup: replace", out)
        self.assertIn(bp.GENERATED_NOTE, out)
        self.assertTrue(out.startswith("---\n"), "frontmatter must stay first")

    def test_file_without_frontmatter_gets_note_first(self):
        out = bp.render_text("# Filing\nAt `{{LIBRARY_PATH}}`.\n", "FILING.md")
        self.assertTrue(out.startswith(bp.GENERATED_NOTE))
        self.assertIn("At `${user_config.library_path}`.", out)

    def test_skill_gives_filled_values_for_filing(self):
        # FILING.md is read as a plain file, so Claude Code never fills its ${...}; SKILL.md must carry the values.
        out = bp.render_text(self.SRC, "SKILL.md")
        block = out[out.index(bp.VALUES_HEADING):]
        for value in bp.PLACEHOLDERS.values():
            self.assertIn(": " + value, block)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/plugin/skills/factstone/FILING.md", block)
        self.assertNotIn(bp.VALUES_HEADING, bp.render_text("# Filing\nAt {{OWNER}}.\n", "FILING.md"))

    def test_non_markdown_source_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            src.mkdir()
            (src / "helper.py").write_bytes(b"x = 1\n")
            with self.assertRaises(ValueError):
                bp.build(src, Path(tmp, "out"), check=True)

    def test_unknown_placeholder_is_an_error(self):
        with self.assertRaises(ValueError):
            bp.render_text("{{SOMETHING_NEW}}\n", "FILING.md")

    def test_check_mode_reports_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp, "src"), Path(tmp, "out")
            src.mkdir()
            (src / "FILING.md").write_bytes(b"At {{LIBRARY_PATH}}.\n")
            self.assertEqual(bp.build(src, out, check=True), 1)      # missing output
            self.assertEqual(bp.build(src, out, check=False), 0)     # writes it
            self.assertEqual(bp.build(src, out, check=True), 0)      # now in sync
            (out / "FILING.md").write_bytes(b"edited by hand\n")
            self.assertEqual(bp.build(src, out, check=True), 1)
            (out / "stray.md").write_bytes(b"x\n")
            bp.build(src, out, check=False)
            self.assertFalse((out / "stray.md").exists(), "build removes files the source no longer has")

    def test_output_uses_lf(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp, "src"), Path(tmp, "out")
            src.mkdir()
            (src / "FILING.md").write_bytes(b"a {{OWNER}}\nb\n")
            bp.build(src, out, check=False)
            self.assertNotIn(b"\r\n", (out / "FILING.md").read_bytes())


class ShippedPluginTests(unittest.TestCase):
    def test_generated_skill_is_in_sync_with_source(self):
        self.assertEqual(bp.build(bp.SOURCE, bp.OUTPUT, check=True), 0,
                         "run: python scripts/build_plugin.py")

    def test_plugin_manifest(self):
        m = _load(PLUGIN_JSON)
        self.assertEqual(m["name"], "factstone")
        self.assertRegex(m["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(m["license"], "MIT")
        for p in m["skills"]:
            self.assertTrue(p.startswith("./"), p)
            self.assertTrue((REPO / p / "factstone" / "SKILL.md").is_file(), p)
        self.assertEqual((REPO / m["skills"][0]).resolve(), bp.OUTPUT.parent.resolve())

    def test_every_user_config_reference_is_declared(self):
        declared = _load(PLUGIN_JSON)["userConfig"]
        used = set()
        for f in bp.OUTPUT.glob("*.md"):
            used |= set(USER_CONFIG_REF.findall(f.read_text(encoding="utf-8")))
        self.assertEqual(used, set(declared), "declared and used userConfig keys differ")
        self.assertEqual(set(bp.PLACEHOLDERS) - {"TOOLS_PATH"},
                         {k.upper() for k in ("library_path", "python", "never_filed", "owner")})
        for key, spec in declared.items():
            self.assertIn(spec["type"], {"string", "directory"})
            self.assertTrue(spec.get("title") and spec.get("description"), key)
            self.assertFalse(spec.get("sensitive", False), key)   # sensitive values are not substituted in skills
        self.assertTrue(declared["library_path"]["required"])
        self.assertEqual(declared["owner"]["default"], "owner")    # matches the [log] purge_approver default

    def test_marketplace_manifest(self):
        m = _load(MARKET_JSON)
        self.assertEqual(m["name"], "factstone")                   # install id: factstone@factstone
        self.assertTrue(m["owner"]["name"])
        self.assertEqual(len(m["plugins"]), 1)
        entry = m["plugins"][0]
        self.assertEqual(entry["name"], _load(PLUGIN_JSON)["name"])
        self.assertEqual(entry["source"], "./")
        self.assertNotIn("version", entry)                         # plugin.json is the one place for it

    def test_manual_copy_source_keeps_its_placeholders(self):
        text = (bp.SOURCE / "SKILL.md").read_text(encoding="utf-8")
        for name in bp.PLACEHOLDERS:
            self.assertIn("{{" + name + "}}", text + (bp.SOURCE / "FILING.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
