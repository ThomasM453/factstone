"""Tests for snapshot_library.py, written before the tool (test first).

Run:  python -m unittest discover -s tools -p "test_*.py"
Stdlib only. Every test works on a temporary library.
"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_check_library import GOOD_LOG, GOOD_SUBJECT, make_library  # noqa: E402
import snapshot_library as sl  # noqa: E402  (fails until the tool exists: expected first run)

STALE = "# Stale claims\n\n## entry one\nold claim A\n\n## entry two\nold claim B\n"
SLUG = "disk-cache-sizing"


def tree_hashes(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class SnapshotLibraryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._out = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "Library"
        self.out_dir = Path(self._out.name)
        make_library(self.root)
        (self.root / "TOPIC_MAP.md").write_text("# Topic map\n", encoding="utf-8")
        (self.root / "AUDIT.md").write_text("# Audit\n", encoding="utf-8")
        (self.root / "factstone.toml").write_text('[search]\nsearch_first = "auto"\n', encoding="utf-8")
        (self.root / "_archive").mkdir()
        (self.root / "_archive" / "STALE.md").write_text(STALE, encoding="utf-8")
        (self.root / "tools").mkdir()
        (self.root / "tools" / "check_library.py").write_text("print('check')\n", encoding="utf-8")
        self.snap = self.out_dir / "snap.json"

    def tearDown(self):
        self._tmp.cleanup()
        self._out.cleanup()

    # helpers ---------------------------------------------------------------
    def save(self):
        return sl.save(self.root, self.snap)

    def compare(self, expect=(), diff=False, root=None):
        return sl.compare(self.snap, root or self.root, expect=expect, diff=diff)

    def append(self, rel, text):
        p = self.root / rel
        p.write_bytes(p.read_bytes() + text.encode("utf-8"))

    def edit_subject(self, name=SLUG, new="Body, updated."):
        p = self.root / "subjects" / f"{name}.md"
        p.write_text(p.read_text(encoding="utf-8").replace("Body.", new), encoding="utf-8")

    # tests -----------------------------------------------------------------
    def test_save_writes_json_outside_root_and_changes_nothing(self):
        before = tree_hashes(self.root)
        path = sl.save(self.root)                       # default --out
        try:
            self.assertEqual(tree_hashes(self.root), before)
            self.assertFalse(Path(path).resolve().is_relative_to(self.root.resolve()), path)
            self.assertTrue(Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()), path)
            self.assertTrue(Path(path).name.startswith("factstone-snapshot-"), path)
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertIn("root", data)
            self.assertIn("taken", data)
        finally:
            Path(path).unlink(missing_ok=True)

    def test_save_tracks_every_file(self):
        (self.root / "tools" / "__pycache__").mkdir()
        (self.root / "tools" / "__pycache__" / "x.pyc").write_bytes(b"\x00\x01")
        data = json.loads(Path(self.save()).read_text(encoding="utf-8"))
        self.assertEqual(set(data["files"]), {
            "README.md", "INDEX.md", "LOG.md", "TOPIC_MAP.md", "AUDIT.md", "_archive/STALE.md", "factstone.toml",
            f"subjects/{SLUG}.md", "tools/check_library.py"})
        for rel, entry in data["files"].items():
            self.assertEqual(entry["sha256"], hashlib.sha256((self.root / rel).read_bytes()).hexdigest(), rel)
            # text is the raw decoded bytes (write_text on Windows writes CRLF), so compare with the bytes
            self.assertEqual(entry["text"], (self.root / rel).read_bytes().decode("utf-8-sig"), rel)

    def test_compare_no_change_passes(self):
        self.save()
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: PASS", out)
        for rel in ("README.md", "INDEX.md", f"subjects/{SLUG}.md", "tools/check_library.py", "factstone.toml"):
            self.assertIn(f"unchanged  {rel}", out)

    def test_compare_expected_subject_plus_index_log_stale_passes(self):
        self.save()
        self.edit_subject()
        self.append("INDEX.md", "| new row |\n")
        self.append("LOG.md", f"- 2025-03-16 · updated · {SLUG} · t · n · verified: snapshot + checker\n")
        self.append("_archive/STALE.md", "\n## entry three\nold claim C\n")
        code, out = self.compare(expect=[f"subjects/{SLUG}.md"])
        self.assertEqual(code, 0, out)
        self.assertIn(f"changed  subjects/{SLUG}.md", out)
        self.assertIn("RESULT: PASS", out)

    def test_compare_unexpected_subject_fails_and_names_it(self):
        other = GOOD_SUBJECT.replace(SLUG, "other-subject")
        (self.root / "subjects" / "other-subject.md").write_text(other, encoding="utf-8")
        self.save()
        self.edit_subject()
        self.edit_subject("other-subject", "Body, edited too.")
        code, out = self.compare(expect=[f"subjects/{SLUG}.md"])
        self.assertEqual(code, 1, out)
        fail_line = next(line for line in out.splitlines() if line.startswith("RESULT: FAIL"))
        self.assertIn("unexpected:", fail_line)
        self.assertIn("subjects/other-subject.md", fail_line)
        self.assertNotIn(f"subjects/{SLUG}.md", fail_line)

    def test_compare_added_subject_needs_expect(self):
        self.save()
        (self.root / "subjects" / "x.md").write_text(GOOD_SUBJECT.replace(SLUG, "x"), encoding="utf-8")
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("added  subjects/x.md", out)
        code, out = self.compare(expect=["subjects/x.md"])
        self.assertEqual(code, 0, out)

    def test_compare_removed_subject_needs_expect(self):
        self.save()
        (self.root / "subjects" / f"{SLUG}.md").unlink()
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn(f"removed  subjects/{SLUG}.md", out)
        code, out = self.compare(expect=[f"subjects\\{SLUG}.md"])     # Windows separator accepted
        self.assertEqual(code, 0, out)

    def test_compare_readme_map_config_tools_change_fails(self):
        for rel in ("README.md", "TOPIC_MAP.md", "factstone.toml", "tools/check_library.py"):
            with self.subTest(rel=rel):
                self.save()
                original = (self.root / rel).read_bytes()
                self.append(rel, "# convention change\n")
                code, out = self.compare()
                self.assertEqual(code, 1, out)
                self.assertIn(rel, next(l for l in out.splitlines() if l.startswith("RESULT: FAIL")))
                code, out = self.compare(expect=[rel])
                self.assertEqual(code, 0, out)
                (self.root / rel).write_bytes(original)

    def test_log_must_be_append_only(self):
        self.save()
        p = self.root / "LOG.md"
        p.write_text(GOOD_LOG.replace("from benchmark notes", "from benchmark notes (rewritten)")
                     + "- 2025-03-16 · updated · x · t · n · verified: snapshot + checker\n", encoding="utf-8")
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("LOG.md is append-only", out)

    def test_stale_append_only_unless_expected(self):
        self.save()
        (self.root / "_archive" / "STALE.md").write_text(
            STALE.replace("\n## entry two\nold claim B\n", ""), encoding="utf-8")
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("_archive/STALE.md is append-only", out)
        code, out = self.compare(expect=["_archive/STALE.md"])
        self.assertEqual(code, 0, out)

    def test_log_unchanged_warns_not_fails(self):
        self.save()
        self.edit_subject()
        code, out = self.compare(expect=[f"subjects/{SLUG}.md"])
        self.assertEqual(code, 0, out)
        self.assertIn("WARN LOG.md unchanged (every filing logs)", out)

    def test_diff_prints_old_and_new_lines(self):
        self.save()
        self.edit_subject(new="Body, updated.")
        code, out = self.compare(expect=[f"subjects/{SLUG}.md"], diff=True)
        self.assertEqual(code, 0, out)
        self.assertIn("\n-Body.", out)
        self.assertIn("\n+Body, updated.", out)
        _, quiet = self.compare(expect=[f"subjects/{SLUG}.md"], diff=False)
        self.assertNotIn("+Body, updated.", quiet)

    def test_root_mismatch_exit_2(self):
        self.save()
        other = Path(self._tmp.name) / "OtherLibrary"
        make_library(other)
        code, out = self.compare(root=other)
        self.assertEqual(code, 2, out)
        self.assertIn(str(self.root.resolve()), out)
        self.assertIn(str(other.resolve()), out)

    def test_hash_is_bytes_text_is_utf8_sig(self):
        p = self.root / "subjects" / f"{SLUG}.md"
        p.write_bytes(b"\xef\xbb\xbf" + GOOD_SUBJECT.encode("utf-8"))           # BOM file
        data = json.loads(Path(self.save()).read_text(encoding="utf-8"))
        self.assertEqual(data["files"][f"subjects/{SLUG}.md"]["text"], GOOD_SUBJECT)
        p.write_bytes(GOOD_SUBJECT.replace("\n", "\r\n").encode("utf-8"))      # same text, CRLF, no BOM
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn(f"changed  subjects/{SLUG}.md", out)

    def test_main_exit_codes_and_no_write_into_root(self):
        before = tree_hashes(self.root)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc_save = sl.main(["save", "--root", str(self.root), "--out", str(self.snap)])
        self.assertEqual(rc_save, 0)
        self.assertIn(str(self.snap), buf.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            rc_ok = sl.main(["compare", str(self.snap), "--root", str(self.root), "--diff"])
        self.assertEqual(rc_ok, 0)
        self.assertEqual(tree_hashes(self.root), before)                       # nothing new under root
        self.append("README.md", "x\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc_fail = sl.main(["compare", str(self.snap), "--root", str(self.root)])
            rc_pass = sl.main(["compare", str(self.snap), "--root", str(self.root), "--expect", "README.md"])
        self.assertEqual((rc_fail, rc_pass), (1, 0))
        with contextlib.redirect_stdout(io.StringIO()):
            rc_missing = sl.main(["compare", str(self.out_dir / "nope.json"), "--root", str(self.root)])
        self.assertEqual(rc_missing, 2)
        with self.assertRaises(SystemExit):                                     # --out inside root refused
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                sl.main(["save", "--root", str(self.root), "--out", str(self.root / "snap.json")])
        self.assertFalse((self.root / "snap.json").exists())

    def test_default_out_inside_root_is_refused_and_leaves_no_file(self):
        tmp_inside = self.root / "tmp"
        tmp_inside.mkdir()
        old = tempfile.tempdir
        tempfile.tempdir = str(tmp_inside)
        try:
            with self.assertRaises(ValueError):
                sl.save(self.root)
        finally:
            tempfile.tempdir = old
        self.assertEqual(list(tmp_inside.iterdir()), [])

    def test_root_defaults_to_current_folder(self):
        with contextlib.chdir(self.root), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sl.main(["save", "--out", str(self.snap)]), 0)
            self.assertEqual(sl.main(["compare", str(self.snap)]), 0)

    # --- edge cases ----------------------------------------------------------
    def write_log(self, text: str, newline: str = "\n"):
        (self.root / "LOG.md").write_bytes(text.replace("\n", newline).encode("utf-8"))

    def test_log_last_line_cannot_be_edited(self):
        self.write_log(GOOD_LOG.rstrip("\n"))                            # no final newline
        self.save()
        self.write_log(GOOD_LOG.rstrip("\n") + " · later edit\n"
                       "- 2025-03-16 · updated · y · t · n · verified: snapshot + checker\n")
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("LOG.md is append-only", out)

    def test_crlf_only_rewrite_of_log_is_not_an_edit(self):
        self.write_log(GOOD_LOG)
        self.save()
        self.write_log(GOOD_LOG + "- 2025-03-16 · updated · y · t · n · verified: snapshot + checker\n", "\r\n")
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        self.write_log(GOOD_LOG, "\r\n")                                 # CRLF only, nothing appended
        code, out = self.compare()
        self.assertEqual(code, 0, out)

    def test_append_only_files_keep_text_beyond_cap(self):
        big = GOOD_LOG + "".join(f"- 2025-03-15 · updated · s{i} · t · {'n' * 80}\n" for i in range(1000))
        self.assertGreater(len(big.encode()), sl.TEXT_MAX_BYTES)
        self.write_log(big)
        (self.root / "AUDIT.md").write_bytes(b"# Audit\n" + b"a" * (sl.TEXT_MAX_BYTES + 10) + b"\n")
        data = json.loads(Path(self.save()).read_text(encoding="utf-8"))
        self.assertIsNotNone(data["files"]["LOG.md"]["text"])
        self.assertIsNone(data["files"]["AUDIT.md"]["text"])
        self.append("LOG.md", "- 2025-03-16 · updated · y · t · n · verified: snapshot + checker\n")
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        self.append("AUDIT.md", "more\n")                                # over-cap non-log file: hash still compared
        code, out = self.compare(diff=True)
        self.assertEqual(code, 1, out)
        self.assertIn("changed  AUDIT.md", out)
        code, out = self.compare(expect=["AUDIT.md"], diff=True)
        self.assertEqual(code, 0, out)
        self.assertIn("no text diff for AUDIT.md", out)

    def test_append_only_non_utf8_message(self):
        self.save()
        p = self.root / "LOG.md"
        p.write_bytes(p.read_bytes() + "- 2025-03-16 · caf\xe9\n".encode("cp1252"))
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("LOG.md is no longer UTF-8 text (or over the size cap)", out)
        self.assertNotIn("an existing line changed", out)

    def test_append_only_failure_names_the_owner_not_a_person(self):
        self.save()
        self.write_log("# Log\n")
        out = self.compare()[1]
        self.assertIn("owner", out)

    def test_save_refuses_bad_root(self):
        missing = Path(self._tmp.name) / "Libraryy"
        empty = Path(self._tmp.name) / "Empty"
        empty.mkdir()
        for bad in (missing, empty):
            with self.assertRaises(ValueError):
                sl.save(bad, self.snap)
            with self.assertRaises(SystemExit) as cm:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    sl.main(["save", "--root", str(bad), "--out", str(self.snap)])
            self.assertNotEqual(cm.exception.code, 0)
        self.assertFalse(self.snap.exists())

    def test_expect_of_unchanged_path_warns(self):
        self.save()
        code, out = self.compare(expect=["subjects/does-not-exist.md", "README.md"])
        self.assertEqual(code, 0, out)
        self.assertIn("WARN expected but unchanged: subjects/does-not-exist.md", out)
        self.assertIn("WARN expected but unchanged: README.md", out)

    def test_untracked_files_warn(self):
        self.save()
        (self.root / "subjects" / "deep").mkdir()
        strays = ("subjects/deep/x.md", "subjects/x.txt", "tools/x.json", "_archive/old.txt")
        for rel in strays:
            (self.root / rel).write_text("stray\n", encoding="utf-8")
        (self.root / "tools" / "__pycache__").mkdir()
        (self.root / "tools" / "__pycache__" / "y.pyc").write_bytes(b"\x00")
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        for rel in strays:
            self.assertIn(f"WARN untracked: {rel}", out)
        self.assertNotIn("y.pyc", out)

    def test_malformed_snapshot_exits_2(self):
        root = str(self.root.resolve())
        for body in ('{"root": 123, "files": {}}', json.dumps({"root": root, "files": []}),
                     json.dumps({"root": root, "files": {"LOG.md": "x"}}), "{", "[]"):
            self.snap.write_text(body, encoding="utf-8")
            code, out = self.compare()
            self.assertEqual(code, 2, body)
            self.assertIn("RESULT: FAIL", out)

    # --- folder layout: subject folders come from README's folder table ----------
    FOLDER_README = ("# Readme\n\n## Folders and placement\n| Folder | Holds |\n|---|---|\n| `subjects/` | old |\n"
                     "| `Field Notes/` | field |\n| `Project-A/` | desk, empty |\n| `Project B/` | desk |\n"
                     "| `Project B/Vendor-eval/` | desk sub-folder |\n")

    def use_folders(self):
        (self.root / "README.md").write_text(self.FOLDER_README, encoding="utf-8")
        for d in ("Field Notes", "Project-A", "Project B/Vendor-eval"):
            (self.root / d).mkdir(parents=True, exist_ok=True)
        (self.root / "Project B" / "Vendor-eval" / "vendor-a.md").write_text(
            GOOD_SUBJECT.replace(SLUG, "vendor-a"), encoding="utf-8")

    def test_save_tracks_listed_folders(self):
        self.use_folders()
        (self.root / "Field Notes" / "field-a.md").write_text(GOOD_SUBJECT, encoding="utf-8")
        files = set(json.loads(Path(self.save()).read_text(encoding="utf-8"))["files"])
        self.assertTrue({f"subjects/{SLUG}.md", "Field Notes/field-a.md",
                         "Project B/Vendor-eval/vendor-a.md"} <= files, files)

    def test_move_between_folders_is_removed_plus_added(self):
        self.use_folders()
        self.save()
        old = self.root / "subjects" / f"{SLUG}.md"
        new = self.root / "Field Notes" / f"{SLUG}.md"
        new.write_bytes(old.read_bytes())
        old.unlink()
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn(f"removed  subjects/{SLUG}.md", out)
        self.assertIn(f"added  Field Notes/{SLUG}.md", out)
        fail_line = next(l for l in out.splitlines() if l.startswith("RESULT: FAIL"))
        self.assertIn(f"Field Notes/{SLUG}.md", fail_line)
        code, out = self.compare(expect=[f"subjects\\{SLUG}.md", f"Field Notes\\{SLUG}.md"], diff=True)
        self.assertEqual(code, 0, out)                                   # Windows separators, space in the folder
        self.assertIn(f"+++ b/Field Notes/{SLUG}.md", out)

    def test_nested_strays_in_folders_warn(self):
        self.use_folders()
        self.save()
        strays = ("Field Notes/deep/x.md", "Field Notes/x.txt", "Project B/Other/y.md",
                  "Project B/Vendor-eval/deeper/z.md", "Stray/w.md")
        for rel in strays:
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("stray\n", encoding="utf-8")
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        for rel in strays:
            self.assertIn(f"WARN untracked: {rel}", out)
        self.assertNotIn("untracked: Project B/Vendor-eval/vendor-a.md", out)

    def test_empty_listed_folder_is_fine(self):
        self.use_folders()
        self.save()
        code, out = self.compare()
        self.assertEqual(code, 0, out)
        self.assertNotIn("Project-A", out)

    def test_file_replaced_by_directory_fails(self):
        self.save()
        (self.root / "AUDIT.md").unlink()
        (self.root / "AUDIT.md").mkdir()
        code, out = self.compare()
        self.assertEqual(code, 1, out)
        self.assertIn("removed  AUDIT.md", out)


if __name__ == "__main__":
    unittest.main()
