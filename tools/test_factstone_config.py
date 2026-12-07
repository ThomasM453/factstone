"""Tests for factstone_config.py, the README mirrors and the tools' hygiene. Written before the code (test first).

Run:  python -m unittest discover -s tools -p "test_*.py"
Stdlib only.
"""
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import factstone_config as fc  # noqa: E402  (fails until the module exists: expected first run)

TEMPLATE_README = REPO / "templates" / "library-README.md"
TEMPLATE_CONFIG = REPO / "templates" / "factstone.toml"
DEMO = REPO / "examples" / "demo-library"
TOOL_MODULES = ("factstone_config.py", "check_library.py", "snapshot_library.py", "search_library.py")


def write_config(root: Path, text: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / fc.CONFIG_NAME).write_bytes(text.encode("utf-8"))
    return root


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_missing_file_gives_defaults(self):
        cfg = fc.load_config(self.root)
        self.assertEqual(cfg, fc.DEFAULT)
        self.assertEqual(cfg.subject_max_bytes, 12_000)
        self.assertEqual((cfg.index_prune_lines, cfg.index_prune_bytes), (120, 12_000))
        self.assertEqual(cfg.family_default, (10, 3_000))
        self.assertEqual(cfg.families, {})
        self.assertEqual(cfg.category_min_subjects, 2)
        self.assertEqual(cfg.path_markers, ())
        self.assertIsNone(cfg.verify_from)
        self.assertIsNone(cfg.change_from)
        self.assertEqual(cfg.purge_approver, "owner")
        self.assertEqual((cfg.search_first, cfg.subjects_threshold, cfg.auto_rule), ("auto", 120, "count_or_w3"))

    def test_partial_file_overrides_only_what_it_names(self):
        write_config(self.root, '[limits]\nsubject_max_bytes = 8000\n\n[limits.families]\nrecipe = [30, 6000]\n'
                                '[search]\nsearch_first = "on"\n')
        cfg = fc.load_config(self.root)
        self.assertEqual(cfg.subject_max_bytes, 8000)
        self.assertEqual(cfg.families, {"recipe": (30, 6000)})
        self.assertEqual(cfg.search_first, "on")
        self.assertEqual(cfg.index_prune_lines, 120)

    def test_dates_as_toml_dates_or_strings(self):
        write_config(self.root, '[log]\nverify_from = 2026-01-16\nchange_from = "2026-02-01"\n')
        cfg = fc.load_config(self.root)
        self.assertEqual((cfg.verify_from, cfg.change_from), (date(2026, 1, 16), date(2026, 2, 1)))

    def test_markers_normalised(self):
        write_config(self.root, '[exclusions]\npath_markers = ["Audit-Team\\\\Notes", "/c/Private"]\n')
        self.assertEqual(fc.load_config(self.root).path_markers, ("audit-team/notes", "c:/private"))

    def test_bad_files_raise_config_error(self):
        bad = ('[limits]\nsubject_max_bytes = "big"\n',            # wrong type
               '[limits]\nsubject_max_bytes = 0\n',                # not positive
               '[limits]\nsubjekt_max_bytes = 10\n',               # unknown key (typo)
               '[mystery]\nx = 1\n',                               # unknown section
               '[search]\nsearch_first = "maybe"\n',               # unknown value
               '[search]\nauto_rule = "sometimes"\n',
               '[limits]\nfamily_default = [10]\n',                # needs two numbers
               '[limits.families]\nRecipe = [3, 100]\n',           # family must be a slug word
               '[exclusions]\npath_markers = [""]\n',              # empty marker would match everything
               '[log]\nverify_from = "yesterday"\n',
               '[log]\npurge_approver = ""\n',
               '[limits\n',                                        # not TOML
               'limits = 3\n')                                     # a section that is not a table
        for text in bad:
            with self.subTest(text=text):
                write_config(self.root, text)
                with self.assertRaises(fc.ConfigError):
                    fc.load_config(self.root)
        (self.root / fc.CONFIG_NAME).write_bytes(b"[limits]\nsubject_max_bytes = 1\n# caf\xe9\n")
        with self.assertRaises(fc.ConfigError):
            fc.load_config(self.root)

    def test_bool_is_not_an_int(self):
        write_config(self.root, "[limits]\nsubject_max_bytes = true\n")
        with self.assertRaises(fc.ConfigError):
            fc.load_config(self.root)

    def test_template_config_equals_defaults(self):
        shutil.copy(TEMPLATE_CONFIG, self.root / fc.CONFIG_NAME)
        self.assertEqual(fc.load_config(self.root), fc.DEFAULT)


def readme_limits(text: str) -> dict:
    """The values the library README's Limits section states (the mirror of factstone.toml)."""
    pats = {"subject_max_bytes": r"Subject size: ([\d,]+) bytes",
            "family": r"Family: (\d+) subjects or ([\d,]+) INDEX bytes",
            "prune": r"INDEX prune budget: (\d+) lines or ([\d,]+) bytes",
            "search": r"Search-first: `(\w+)` \(on at (\d+) subjects"}
    out = {}
    for key, pat in pats.items():
        m = re.search(pat, text)
        if m is None:
            raise AssertionError(f"README Limits line for {key} not found")
        out[key] = tuple(g if not g.replace(",", "").isdigit() else int(g.replace(",", "")) for g in m.groups())
    return out


def expected_limits(cfg) -> dict:
    return {"subject_max_bytes": (cfg.subject_max_bytes,), "family": cfg.family_default,
            "prune": (cfg.index_prune_lines, cfg.index_prune_bytes),
            "search": (cfg.search_first, cfg.subjects_threshold)}


class MirrorTests(unittest.TestCase):
    """A setting the README mirrors changes in both places (CONTRIBUTING.md)."""

    def test_template_readme_mirrors_defaults(self):
        self.assertEqual(readme_limits(TEMPLATE_README.read_text(encoding="utf-8")), expected_limits(fc.DEFAULT))

    def test_demo_readme_mirrors_demo_config(self):
        cfg = fc.load_config(DEMO)
        self.assertEqual(readme_limits((DEMO / "README.md").read_text(encoding="utf-8")), expected_limits(cfg))


class HygieneTests(unittest.TestCase):
    """The shipped tools carry no hard-coded dates and no machine-specific paths or launchers."""

    def tool_text(self, name):
        return (HERE / name).read_text(encoding="utf-8")

    def test_no_hard_coded_dates(self):
        for name in TOOL_MODULES:
            text = self.tool_text(name)
            self.assertIsNone(re.search(r"\b(?:19|20)\d\d-\d\d-\d\d\b", text), name)
            self.assertIsNone(re.search(r"\bdate\(\s*\d{4}", text), name)

    def test_no_machine_specific_paths_or_launchers(self):
        for name in TOOL_MODULES:
            text = self.tool_text(name)
            self.assertIsNone(re.search(r"\b[A-Za-z]:\\\\", text), name)       # C:\\... in source
            self.assertNotIn("py -3", text, name)
            self.assertIsNone(re.search(r"/(?:home|Users)/[a-z]", text), name)


if __name__ == "__main__":
    unittest.main()
