"""Tests for check_library.py, written before the checker (test first).

Run:  python -m unittest discover -s tools -p "test_*.py"
Stdlib only. Every test builds a small library in a temporary folder.
"""
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_library as cl  # noqa: E402  (fails until the checker exists: expected first run)
import factstone_config as fc  # noqa: E402

DEF = fc.DEFAULT
TODAY = date(2026, 10, 15)

GOOD_SUBJECT = """---
subject: disk-cache-sizing
status: partly-verified
last_verified: 2026-10-15
review_by: 2027-01-15
sources:
  - https://example.org/notes/disk-cache-benchmark
---
# Disk cache sizing

**Summary:** fixture summary (W4 needs one).

Body.
"""

GOOD_INDEX = """# Index

| Subject | What it covers | Status | Verified |
|---|---|---|---|
| [disk-cache-sizing](subjects/disk-cache-sizing.md) | sizing and fit | partly-verified | 2026-10-15 |
"""

GOOD_LOG = """# Log

- 2026-10-15 · created · disk-cache-sizing · seed build · from benchmark notes · verified: snapshot + checker + audit (1 match)
"""

SOURCE_LINE = "  - https://example.org/notes/disk-cache-benchmark\n"
INDEX_HEADER = GOOD_INDEX.split("| [disk-cache-sizing]")[0]
W1_SUBJECT = (GOOD_SUBJECT.replace("last_verified: 2026-10-15", "last_verified: 2026-07-01")
              .replace("review_by: 2027-01-15", "review_by: 2026-10-01"))
CUTOFF_CONFIG = "[log]\nverify_from = 2026-10-16\nchange_from = 2026-10-16\n"
MARKER_CONFIG = '[exclusions]\npath_markers = ["audit-team", "c:/private", "/srv/clients", "board-notes.md"]\n'


def family_row(name: str, pad: int = 0) -> str:
    return f"| [{name}](subjects/{name}.md) | scope{'x' * pad} | partly-verified | 2026-10-15 |\n"


def write_config(root: Path, text: str):
    (root / fc.CONFIG_NAME).write_bytes(text.encode("utf-8"))


def make_family(root: Path, names, pad=0, index_extra="", config=None):
    """Family fixture (W2/W3 tests): one GOOD_SUBJECT per name, one INDEX row per name, then index_extra.
    INDEX is written as exact LF bytes (write_text would turn \\n into \\r\\n on Windows and shift every byte count)."""
    subjects = {n: GOOD_SUBJECT.replace("disk-cache-sizing", n) for n in names}
    index = INDEX_HEADER + "".join(family_row(n, pad) for n in names) + index_extra
    make_library(root, subjects=subjects, index=None, config=config)
    (root / "INDEX.md").write_bytes(index.encode("utf-8"))
    return root


def index_on_disk(root: Path) -> str:
    return (root / "INDEX.md").read_bytes().decode("utf-8")


# Subject folders are the rows of README's folder table. This fixture lists one folder, `subjects/`.
FIXTURE_README = "# Readme\n\n| Folder | Holds |\n|---|---|\n| `subjects/` | fixture subjects |\n"


def make_library(root: Path, subjects=None, index=GOOD_INDEX, log=GOOD_LOG, readme=True, config=None):
    (root / "subjects").mkdir(parents=True, exist_ok=True)
    if readme:
        (root / "README.md").write_text(readme if isinstance(readme, str) else FIXTURE_README, encoding="utf-8")
    if index is not None:
        (root / "INDEX.md").write_text(index, encoding="utf-8")
    if log is not None:
        (root / "LOG.md").write_text(log, encoding="utf-8")
    if config is not None:
        write_config(root, config)
    else:
        (root / fc.CONFIG_NAME).unlink(missing_ok=True)      # a re-made library starts from the defaults
    for name, text in (subjects if subjects is not None else {"disk-cache-sizing": GOOD_SUBJECT}).items():
        (root / "subjects" / f"{name}.md").write_text(text, encoding="utf-8")
    return root


class CheckLibraryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self, **kw):
        return cl.check(self.root, TODAY, **kw)

    def failed_ids(self, report):
        return {item for item, ok, _ in report.items if not ok}

    def detail(self, report, item):
        return next(d for i, ok, d in report.items if i == item)

    # --- the good case -------------------------------------------------------
    def test_good_library_passes_every_item(self):
        make_library(self.root)
        report = self.run_check()
        self.assertEqual(self.failed_ids(report), set(), report.render())
        self.assertTrue(report.ok)
        self.assertEqual(report.warnings, [])

    # --- C1 required files ---------------------------------------------------
    def test_C1_missing_index_fails(self):
        make_library(self.root, index=None)
        self.assertIn("C1", self.failed_ids(self.run_check()))

    def test_C1_empty_folder_fails(self):
        report = self.run_check()
        self.assertIn("C1", self.failed_ids(report))
        self.assertFalse(report.ok)

    # --- C2 / C3 index <-> subjects ------------------------------------------
    def test_C2_subject_missing_from_index_fails(self):
        extra = GOOD_SUBJECT.replace("disk-cache-sizing", "orphan-subject")
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT, "orphan-subject": extra})
        self.assertIn("C2", self.failed_ids(self.run_check()))

    def test_C3_index_link_to_missing_file_fails(self):
        index = GOOD_INDEX + "| [ghost](subjects/ghost.md) | nothing | unverified | 2026-10-15 |\n"
        make_library(self.root, index=index)
        self.assertIn("C3", self.failed_ids(self.run_check()))

    # --- C4 frontmatter ------------------------------------------------------
    def test_C4_no_frontmatter_fails(self):
        make_library(self.root, subjects={"disk-cache-sizing": "# Disk cache sizing\n\nNo header.\n"})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_C4_missing_sources_fails(self):
        text = GOOD_SUBJECT.replace("sources:\n" + SOURCE_LINE, "sources:\n")
        make_library(self.root, subjects={"disk-cache-sizing": text})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_C4_bad_status_fails(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("partly-verified", "true")})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_C4_bad_or_future_date_fails(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("2026-10-15", "2026-13-01")})
        self.assertIn("C4", self.failed_ids(self.run_check()))
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("last_verified: 2026-10-15",
                                                                                   "last_verified: 2026-12-01")})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_C4_subject_name_must_match_file(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("subject: disk-cache-sizing",
                                                                                   "subject: something-else")})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    # --- C5 / C6 size ----------------------------------------------------------
    def test_C5_oversize_subject_fails(self):
        big = GOOD_SUBJECT + ("x" * 100 + "\n") * (DEF.subject_max_bytes // 100 + 5)
        make_library(self.root, subjects={"disk-cache-sizing": big})
        self.assertIn("C5", self.failed_ids(self.run_check()))

    def test_C5_limit_comes_from_config(self):
        make_library(self.root, config="[limits]\nsubject_max_bytes = 100\n")
        report = self.run_check()
        self.assertIn("C5", self.failed_ids(report))
        self.assertIn("> 100", self.detail(report, "C5"))

    def test_C6_long_index_passes_and_asks_for_a_prune(self):
        # INDEX has no size cap; its size is a prune trigger (W3), never a FAIL.
        index = GOOD_INDEX + "<!-- filler -->\n" * (DEF.index_prune_lines + 1)
        make_library(self.root, index=index)
        report = self.run_check(search_first="off")
        self.assertNotIn("C6", self.failed_ids(report))
        self.assertEqual([w for w, _ in report.warnings], ["W3"], report.render())

    def test_C6_second_row_for_a_subject_fails(self):
        row = GOOD_INDEX.splitlines(keepends=True)[-1]
        make_library(self.root, index=GOOD_INDEX + row.replace("sizing and fit", "again"))
        report = self.run_check()
        self.assertIn("C6", self.failed_ids(report))
        self.assertIn("subjects/disk-cache-sizing.md", self.detail(report, "C6"))

    def test_C6_subject_linked_only_inside_another_row_fails(self):
        # A prune must not drop a subject's own row and leave only a "see" link to it.
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT,
                                          "disk-b": GOOD_SUBJECT.replace("disk-cache-sizing", "disk-b")},
                     index=GOOD_INDEX.replace("sizing and fit", "sizing, see [b](subjects/disk-b.md)"))
        report = self.run_check()
        self.assertNotIn("C2", self.failed_ids(report))
        self.assertIn("C6", self.failed_ids(report))
        self.assertIn("subjects/disk-b.md has 0 INDEX rows", self.detail(report, "C6"))

    def test_C6_commented_row_and_prose_line_are_not_rows(self):
        row = GOOD_INDEX.splitlines(keepends=True)[-1]
        index = GOOD_INDEX + "<!-- " + row.rstrip("\n") + " -->\nProse naming [it](subjects/disk-cache-sizing.md).\n"
        make_library(self.root, index=index)
        self.assertEqual(self.failed_ids(self.run_check()), set())

    def test_C6_link_to_a_subject_later_in_a_row_is_not_a_second_row(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT,
                                          "disk-b": GOOD_SUBJECT.replace("disk-cache-sizing", "disk-b")},
                     index=GOOD_INDEX + "| [disk-b](subjects/disk-b.md) | see [x](subjects/disk-cache-sizing.md) "
                                        "| partly-verified | 2026-10-15 |\n")
        self.assertEqual(self.failed_ids(self.run_check()), set())

    # --- C7 excluded paths (configured in factstone.toml) ----------------------
    def test_C7_no_markers_by_default(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("Body.", "See audit-team/x.md")})
        self.assertNotIn("C7", self.failed_ids(self.run_check()))

    def test_C7_subject_citing_excluded_path_fails(self):
        make_library(self.root, config=MARKER_CONFIG,
                     subjects={"disk-cache-sizing": GOOD_SUBJECT.replace(
                         "https://example.org/notes/disk-cache-benchmark", "/srv/work/audit-team/pricing.md")})
        report = self.run_check()
        self.assertIn("C7", self.failed_ids(report))
        self.assertIn("audit-team", self.detail(report, "C7"))

    def test_C7_path_variants_caught(self):
        for variant in ("D:\\\\Work\\\\Audit-Team\\\\x.md",      # doubled backslashes, capitals
                        "/c/Private/todo.md",                         # Git Bash form of c:/private
                        "C:\\Private\\todo.md",
                        "audit-team\\research\\x.md",               # relative form
                        "/srv/clients/inbox",
                        "see Board-Notes.md"):
            make_library(self.root, config=MARKER_CONFIG,
                         subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("Body.", variant)})
            self.assertIn("C7", self.failed_ids(self.run_check()), variant)

    def test_C7_unlisted_paths_allowed(self):
        for variant in ("/srv/work/ops-team/notes/x.md", "C:\\Public\\docs\\benchmark.md"):
            make_library(self.root, config=MARKER_CONFIG,
                         subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("Body.", variant)})
            self.assertNotIn("C7", self.failed_ids(self.run_check()), variant)

    # --- C8 log format -------------------------------------------------------
    def test_C8_bad_log_line_fails(self):
        make_library(self.root, log=GOOD_LOG + "- yesterday I changed stuff\n")
        self.assertIn("C8", self.failed_ids(self.run_check()))

    # --- C9 file names -------------------------------------------------------
    def test_C9_bad_file_name_fails(self):
        text = GOOD_SUBJECT.replace("subject: disk-cache-sizing", "subject: Disk Cache Sizing")
        index = GOOD_INDEX.replace("disk-cache-sizing](subjects/disk-cache-sizing.md)",
                                   "Disk Cache Sizing](subjects/Disk Cache Sizing.md)")
        make_library(self.root, subjects={"Disk Cache Sizing": text}, index=index)
        self.assertIn("C9", self.failed_ids(self.run_check()))

    # --- W1 review date passed: warning, not failure -------------------------
    def test_W1_past_review_date_warns_only(self):
        make_library(self.root, subjects={"disk-cache-sizing": W1_SUBJECT})
        report = self.run_check()
        self.assertTrue(report.ok, report.render())
        self.assertEqual(len(report.warnings), 1)

    # --- edge cases ------------------------------------------------------------
    def test_C4_list_valued_status_reports_not_crashes(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace(
            "status: partly-verified", "status:\n  - verified")})
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_bom_file_is_read(self):
        make_library(self.root)
        p = self.root / "subjects" / "disk-cache-sizing.md"
        p.write_bytes(b"\xef\xbb\xbf" + GOOD_SUBJECT.encode("utf-8"))
        self.assertEqual(self.failed_ids(self.run_check()), set())

    def test_non_utf8_file_reports_not_crashes(self):
        make_library(self.root)
        p = self.root / "subjects" / "disk-cache-sizing.md"
        p.write_bytes(GOOD_SUBJECT.replace("Body.", "caf\xe9").encode("cp1252"))
        self.assertIn("C4", self.failed_ids(self.run_check()))

    def test_C4_placeholder_sources_fail(self):
        for repl in ("sources: []\n", "sources: none\n", "sources:\n  - \n"):
            text = GOOD_SUBJECT.replace("sources:\n" + SOURCE_LINE, repl)
            make_library(self.root, subjects={"disk-cache-sizing": text})
            self.assertIn("C4", self.failed_ids(self.run_check()), repl)

    def test_C4_inline_comment_quotes_and_unindented_list_ok(self):
        text = (GOOD_SUBJECT.replace("review_by: 2027-01-15", "review_by: 2027-01-15   # default +3 months")
                .replace("status: partly-verified", 'status: "partly-verified"')
                .replace("  - https://example.org", "- https://example.org"))
        make_library(self.root, subjects={"disk-cache-sizing": text})
        self.assertEqual(self.failed_ids(self.run_check()), set(), self.run_check().render())

    def test_C2_link_variants_and_commented_rows(self):
        for link in ("./subjects/disk-cache-sizing.md", "subjects/disk-cache-sizing.md#findings"):
            make_library(self.root, index=GOOD_INDEX.replace("subjects/disk-cache-sizing.md", link))
            self.assertNotIn("C2", self.failed_ids(self.run_check()), link)
        commented = GOOD_INDEX.replace("| [disk-cache-sizing]", "<!-- | [disk-cache-sizing]").rstrip("\n") + " -->\n"
        make_library(self.root, index=commented)
        self.assertIn("C2", self.failed_ids(self.run_check()))

    def test_C8_impossible_date_and_malformed_bullets_fail(self):
        for bad in ("- 2026-13-45 · created · x\n", "* 2026-10-16 · created · x\n",
                    "  - 2026-10-16 · created · x\n", "-2026-10-16 · created · x\n"):
            make_library(self.root, log=GOOD_LOG + bad)
            self.assertIn("C8", self.failed_ids(self.run_check()), bad)

    # --- C10: filing LOG lines say how they were verified ----------------------
    def c10(self, log_lines, config=None, today=date(2026, 10, 16)):
        make_library(self.root, log=GOOD_LOG + log_lines, config=config)
        return cl.check(self.root, today)

    def test_C10_filing_line_without_verified_fails(self):
        for action in ("created", "updated", "superseded", "purged"):
            self.assertIn("C10", self.failed_ids(self.c10(f"- 2026-10-16 · {action} · disk-cache-sizing · t · note\n")),
                          action)

    def test_C10_no_cutoff_by_default_every_filing_line_is_checked(self):
        make_library(self.root, log="# Log\n\n- 2001-01-01 · created · x · t · old line, no clause\n")
        self.assertIn("C10", self.failed_ids(self.run_check()))

    def test_C10_filing_line_with_verified_passes(self):
        report = self.c10("- 2026-10-16 · updated · disk-cache-sizing · t · note · change: minor · verified: snapshot + checker\n")
        self.assertNotIn("C10", self.failed_ids(report))

    def test_C10_lines_before_configured_cutoff_and_flag_reviewed_exempt(self):
        log = ("- 2026-10-15 · created · disk-cache-sizing · t · no clause yet\n"
               "- 2026-10-16 · flag · disk-cache-sizing · t · looks stale\n"
               "- 2026-10-16 · reviewed · disk-cache-sizing · t · flag closed\n")
        self.assertNotIn("C10", self.failed_ids(self.c10(log, config=CUTOFF_CONFIG)))
        self.assertIn("C10", self.failed_ids(self.c10(log)))

    def test_C10_created_and_superseded_need_audit_purged_needs_approver(self):
        bad = ("- 2026-10-16 · created · x · t · n · verified: snapshot + checker\n",
               "- 2026-10-16 · superseded · x · t · n · verified: snapshot + checker\n",
               "- 2026-10-16 · purged · x · t · n · verified: snapshot + checker\n")
        good = ("- 2026-10-16 · created · x · t · n · verified: snapshot + checker + audit (3 match)\n",
                "- 2026-10-16 · purged · x · t · owner OK in chat 2026-10-16 · verified: snapshot + checker\n")
        for line in bad:
            self.assertIn("C10", self.failed_ids(self.c10(line)), line)
        for line in good:
            self.assertNotIn("C10", self.failed_ids(self.c10(line)), line)

    def test_C10_purge_approver_word_from_config(self):
        line = "- 2026-10-16 · purged · x · t · lead editor OK · verified: snapshot + checker\n"
        self.assertIn("C10", self.failed_ids(self.c10(line)))
        self.assertNotIn("C10", self.failed_ids(self.c10(line, config='[log]\npurge_approver = "lead editor"\n')))

    def test_C10_empty_verified_clause_fails(self):
        self.assertIn("C10", self.failed_ids(self.c10("- 2026-10-16 · updated · x · t · n · verified: \n")))

    def test_C10_capitalised_action_not_exempt(self):
        self.assertIn("C10", self.failed_ids(self.c10("- 2026-10-16 · Created · x · t · n\n")))

    def c10_c8(self, lines, config=None):
        return self.failed_ids(self.c10(lines, config))

    def test_C10_superseded_good_line_passes(self):
        self.assertFalse({"C8", "C10"} & self.c10_c8(
            "- 2026-10-16 · superseded · x · t · n · verified: snapshot + checker + audit (2 match / 1 fixed)\n"))

    def test_C10_verified_clause_must_be_last_field(self):
        for line in ("- 2026-10-16 · created · x · t · n · verified: snapshot + checker · note: audit skipped\n",
                     "- 2026-10-16 · created · x · t · n · verified: snapshot + checker · audit pending\n",
                     "- 2026-10-16 · updated · x · t · n · verified: snapshot + checker · later note\n"):
            self.assertIn("C10", self.c10_c8(line), line)

    def test_C10_purged_names_approver_in_note_or_clause_case_insensitive(self):
        self.assertNotIn("C10", self.c10_c8(
            "- 2026-10-16 · purged · x · t · Owner OK in chat 2026-10-16 · verified: snapshot + checker\n"))
        self.assertIn("C10", self.c10_c8(
            "- 2026-10-16 · purged · x · the owner's research thread · n · verified: snapshot + checker\n"))

    def test_C8_unknown_action_fails(self):
        for action in ("created (seed)", "created.", "create", "**created**", "created/updated", "deleted"):
            self.assertIn("C8", self.c10_c8(f"- 2026-10-16 · {action} · x · t · n\n"), action)
        for action in ("created", "updated", "superseded", "purged", "flag", "reviewed", "Updated"):
            line = f"- 2026-10-16 · {action} · x · t · owner OK · verified: snapshot + checker + audit (1 match)\n"
            self.assertNotIn("C8", self.c10_c8(line), action)

    def test_C8_dates_must_not_go_backwards(self):
        self.assertIn("C8", self.c10_c8("- 2026-10-16 · updated · x · t · n · verified: snapshot + checker\n"
                                        "- 2026-10-15 · created · brand-new · t · backdated, no clause\n"))
        self.assertNotIn("C8", self.c10_c8("- 2026-10-15 · updated · x · t · n\n- 2026-10-15 · flag · x · t · n\n"))

    def test_C10_updated_minor_passes_without_audit(self):
        for line in ("- 2026-10-16 · updated · x · t · n · change: minor · verified: snapshot + checker\n",
                     "- 2026-10-16 · updated · x · t · n · stale sweep: nothing found · change: minor · verified: snapshot + checker\n",
                     "- 2026-10-16 · updated · x · t · n · Change: Minor · verified: snapshot + checker\n"):
            self.assertFalse({"C8", "C10"} & self.c10_c8(line), line)

    def test_C10_updated_status_or_text_out_needs_audit(self):
        for kind in ("status", "text-out", "status+text-out", "minor+status"):
            bad = f"- 2026-10-16 · updated · x · t · n · change: {kind} · verified: snapshot + checker\n"
            good = f"- 2026-10-16 · updated · x · t · n · change: {kind} · verified: snapshot + checker + audit (2 match / 1 fixed)\n"
            self.assertIn("C10", self.c10_c8(bad), kind)
            self.assertFalse({"C8", "C10"} & self.c10_c8(good), kind)

    def test_C10_updated_without_or_misplaced_change_field_fails(self):
        for line in ("- 2026-10-16 · updated · x · t · n · verified: snapshot + checker\n",                 # missing
                     "- 2026-10-16 · updated · x · t · change: minor · n · verified: snapshot + checker\n",  # not the field before verified:
                     "- 2026-10-16 · updated · x · t · n · change: big · verified: snapshot + checker\n",    # unknown kind
                     "- 2026-10-16 · updated · x · t · n · change:  · verified: snapshot + checker\n",       # empty
                     "- 2026-10-16 · updated · x · t · n · change: minor+ · verified: snapshot + checker\n", # dangling +
                     "- 2026-10-16 · updated · x · verified: snapshot + checker\n"):                          # too few fields
            self.assertIn("C10", self.c10_c8(line), line)

    def test_C10_change_field_not_required_before_cutoff_or_on_other_actions(self):
        for line in ("- 2026-10-15 · updated · x · t · n\n",
                     "- 2026-10-15 · updated · x · t · n · verified: snapshot + checker\n",
                     "- 2026-10-16 · created · x · t · n · verified: snapshot + checker + audit (1 match)\n",
                     "- 2026-10-16 · created · x · t · n · change: minor · verified: snapshot + checker + audit (1 match)\n",
                     "- 2026-10-16 · superseded · x · t · n · verified: snapshot + checker + audit (1 match)\n",
                     "- 2026-10-16 · purged · x · t · owner OK in chat · verified: snapshot + checker\n",
                     "- 2026-10-16 · flag · x · t · n\n"):
            self.assertNotIn("C10", self.c10_c8(line, CUTOFF_CONFIG), line)

    def test_C10_change_cutoff_separate_from_verify_cutoff(self):
        line = "- 2026-10-16 · updated · x · t · n · verified: snapshot + checker\n"
        self.assertIn("C10", self.c10_c8(line))
        self.assertNotIn("C10", self.c10_c8(line, "[log]\nchange_from = 2026-11-01\n"))

    def test_C10_missing_verified_reported_once_on_updated_line(self):
        detail = self.detail(self.c10("- 2026-10-16 · updated · x · t · n · change: minor\n"), "C10")
        self.assertEqual(detail.count("line 4"), 1, detail)
        self.assertIn("verified", detail)

    def test_C10_detail_names_the_kind(self):
        detail = self.detail(self.c10(
            "- 2026-10-16 · updated · x · t · n · change: text-out · verified: snapshot + checker\n"), "C10")
        self.assertIn("change: text-out without audit", detail)
        self.assertNotIn("needs 'change:", detail)

    def test_C10_unknown_or_dangling_kind_reports_the_missing_vocabulary(self):
        for kind in ("minor+typo", "minor+", "+minor", "big", ""):
            detail = self.detail(self.c10(
                f"- 2026-10-16 · updated · x · t · n · change: {kind} · verified: snapshot + checker + audit (1 match)\n"),
                "C10")
            self.assertIn("needs 'change:", detail, repr(kind))

    def test_C10_duplicate_change_field_fails(self):
        detail = self.detail(self.c10(
            "- 2026-10-16 · updated · x · t · n · change: status · change: minor · verified: snapshot + checker\n"), "C10")
        self.assertIn("more than one 'change:'", detail)

    def test_W3_counts_bytes_on_disk(self):
        # Under the prune budget with LF endings, over it with CRLF: only an on-disk measure catches it.
        index = GOOD_INDEX
        while len((index + "| " + "x" * 97 + " |\n").encode()) < DEF.index_prune_bytes - 5:
            index += "| " + "x" * 97 + " |\n"
        crlf = index.replace("\n", "\r\n").encode("utf-8")
        self.assertLess(len(index.encode()), DEF.index_prune_bytes)
        self.assertGreater(len(crlf), DEF.index_prune_bytes)
        make_library(self.root)
        (self.root / "INDEX.md").write_bytes(crlf)
        report = self.run_check()
        self.assertIn(f"{len(crlf)}/{DEF.index_prune_bytes} bytes", next(t for w, t in report.warnings if w == "W3"))
        self.assertTrue(report.ok, report.render())

    def test_C4_empty_date_reported_once(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace(
            "last_verified: 2026-10-15", "last_verified:")})
        self.assertEqual(self.detail(self.run_check(), "C4").count("last_verified"), 1)

    def test_render_lists_every_item(self):
        make_library(self.root)
        text = self.run_check().render()
        for item in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "C11"):
            self.assertIn(item, text)

    # --- config errors and the command line ------------------------------------
    def test_bad_config_raises_and_main_exits_2(self):
        make_library(self.root, config="[limits]\nsubject_max_bytes = -1\n")
        with self.assertRaises(fc.ConfigError):
            self.run_check()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cl.main(["check_library.py", str(self.root)])
        self.assertEqual(code, 2)
        self.assertIn("error:", err.getvalue())

    def test_main_defaults_to_the_current_folder(self):
        make_library(self.root)
        out = io.StringIO()
        with contextlib.chdir(self.root), contextlib.redirect_stdout(out):
            code = cl.main(["check_library.py"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("RESULT: PASS", out.getvalue())

    def test_main_missing_folder_exits_2(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = cl.main(["check_library.py", str(self.root / "nope")])
        self.assertEqual(code, 2)


LAYOUT_README = """# Readme

## Files
| File | What | Who reads it |
|---|---|---|
| `INDEX.md` | index | any |
| `_archive/STALE.md` | stale claims | grep |
| `tools/check_library.py` | checker | - |

## Folders and placement
| Folder | Kind | Holds |
|---|---|---|
| `Shared-Topics/` | subject matter | shared subjects |
| `Field Notes/` | subject matter | field subjects |
| `Project-A/` | desk | empty is fine |
| `Project B/` | desk | desk folder |
| `Project B\\Vendor-eval\\` | desk sub-folder | Windows separators accepted; one subject is fine (owner-approved) |

| Family | Holds |
|---|---|
| `field-` | not a folder: no trailing slash |
"""

LAYOUT_SUBJECTS = {"Shared-Topics/shared-a.md": "shared-a", "Field Notes/field-a.md": "field-a",
                   "Project B/Vendor-eval/vendor-a.md": "vendor-a"}


def layout_row(link: str, slug: str) -> str:
    return f"| [{slug}]({link}) | scope | partly-verified | 2026-10-15 |\n"


TABLE = "| Subject | What it covers | Status | Verified |\n|---|---|---|---|\n"
LAYOUT_INDEX = ("# Index\n\n## Shared-Topics\n" + TABLE + layout_row("Shared-Topics/shared-a.md", "shared-a")
                + "\n## Field Notes\n" + TABLE + layout_row("Field%20Notes/field-a.md", "field-a")
                + "\n## Project B/Vendor-eval\n" + TABLE
                + layout_row("<Project B/Vendor-eval/vendor-a.md>", "vendor-a"))


def make_layout(root: Path, files=None, index=LAYOUT_INDEX, readme=LAYOUT_README, dirs=()):
    """Folder-layout fixture: README with a folder table, subjects at the given relpaths, no `subjects/` folder."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text(readme, encoding="utf-8")
    (root / "INDEX.md").write_bytes(index.encode("utf-8"))
    (root / "LOG.md").write_text(GOOD_LOG, encoding="utf-8")
    for d in ("Shared-Topics", "Field Notes", "Project-A", "Project B/Vendor-eval", *dirs):
        (root / d).mkdir(parents=True, exist_ok=True)
    for rel, slug in (LAYOUT_SUBJECTS if files is None else files).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(GOOD_SUBJECT.replace("disk-cache-sizing", slug), encoding="utf-8")
    return root


class FolderLayoutTests(unittest.TestCase):
    """Subjects live in the folders README's folder table lists (at most two levels, e.g. `Project B/Vendor-eval/`)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def check(self):
        return cl.check(self.root, TODAY)

    def failed(self, report):
        return {item for item, ok, _ in report.items if not ok}

    def detail(self, report, item):
        return next(d for i, ok, d in report.items if i == item)

    def test_subject_folders_parsed_from_readme_table(self):
        self.assertEqual(cl.subject_folders(LAYOUT_README),
                         ["Shared-Topics", "Field Notes", "Project-A", "Project B", "Project B/Vendor-eval"])
        self.assertEqual(cl.subject_folders("| `_archive/` | x |\n| `tools/` | y |\n| `subjects/<slug>.md` | z |\n"), [])

    def test_subjects_in_listed_folders_pass(self):
        make_layout(self.root)
        report = self.check()
        self.assertEqual(self.failed(report), set(), report.render())
        self.assertIn("3 subject file(s)", self.detail(report, "C2"))
        self.assertIn("3 INDEX link(s)", self.detail(report, "C3"))
        self.assertIn("in 3 subject(s)", self.detail(report, "C4"))

    def test_link_forms_percent20_and_angle_brackets(self):
        for link in ("Field%20Notes/field-a.md", "<Field Notes/field-a.md>", "./Field%20Notes/field-a.md",
                     "Field%20Notes/field-a.md#findings"):
            make_layout(self.root, index=LAYOUT_INDEX.replace("(Field%20Notes/field-a.md)", f"({link})"))
            report = self.check()
            self.assertEqual(self.failed(report), set(), f"{link}: {report.render()}")
            self.assertIn("3 INDEX link(s)", self.detail(report, "C3"), link)

    def test_raw_space_link_is_not_a_link(self):
        make_layout(self.root, index=LAYOUT_INDEX.replace("(Field%20Notes/field-a.md)", "(Field Notes/field-a.md)"))
        self.assertIn("C2", self.failed(self.check()))

    def test_C2_unlinked_subject_in_folder_fails(self):
        make_layout(self.root, files={**LAYOUT_SUBJECTS, "Field Notes/field-b.md": "field-b"})
        report = self.check()
        self.assertIn("C2", self.failed(report))
        self.assertIn("Field Notes/field-b.md not in INDEX", self.detail(report, "C2"))

    def test_C3_link_to_missing_file_in_folder_fails(self):
        make_layout(self.root, index=LAYOUT_INDEX + layout_row("Field%20Notes/ghost.md", "ghost"))
        report = self.check()
        self.assertIn("C3", self.failed(report))
        self.assertIn("Field Notes/ghost.md", self.detail(report, "C3"))

    def test_C3_old_path_no_longer_resolves(self):
        make_layout(self.root, index=LAYOUT_INDEX.replace("(Shared-Topics/shared-a.md)", "(subjects/shared-a.md)"))
        report = self.check()
        self.assertIn("C3", self.failed(report))
        self.assertIn("C2", self.failed(report))

    def test_C11_subject_outside_listed_folders_fails(self):
        for stray in ("Stray/x-a.md", "subjects/x-a.md", "Shared-Topics/deep/x-a.md", "Project B/Other/x-a.md",
                      "Project B/Vendor-eval/deeper/x-a.md"):
            with self.subTest(stray=stray):
                root = self.root / stray.replace("/", "_")
                make_layout(root, files={**LAYOUT_SUBJECTS, stray: "x-a"})
                report = cl.check(root, TODAY)
                self.assertIn("C11", self.failed(report), report.render())
                self.assertIn(stray, self.detail(report, "C11"))

    def test_C11_top_level_archive_tools_and_pycache_are_not_subjects(self):
        make_layout(self.root)
        for rel in ("NOTES.md", "_archive/STALE.md", "tools/notes.md", "tools/__pycache__/x.md", ".git/x.md"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("# not a subject\n", encoding="utf-8")
        report = self.check()
        self.assertEqual(self.failed(report), set(), report.render())

    def test_C11_empty_listed_folder_ok_missing_listed_folder_fails(self):
        make_layout(self.root)
        self.assertFalse(any((self.root / "Project-A").iterdir()))
        self.assertNotIn("C11", self.failed(self.check()))
        (self.root / "Project-A").rmdir()
        report = self.check()
        self.assertIn("C11", self.failed(report))
        self.assertIn("Project-A", self.detail(report, "C11"))

    def test_C11_listed_folder_deeper_than_two_levels_fails(self):
        readme = LAYOUT_README + "| `Project B/Vendor-eval/Imaging/` | too deep |\n"
        make_layout(self.root, readme=readme, dirs=("Project B/Vendor-eval/Imaging",))
        report = self.check()
        self.assertIn("C11", self.failed(report))
        self.assertIn("Project B/Vendor-eval/Imaging", self.detail(report, "C11"))

    def category(self, root, n_subjects, kind="desk category", parent_kind=None, config=None):
        """`Project-A/Benchmarks/` with n subjects, listed with `kind`; Project-A's Kind replaced by parent_kind if given."""
        readme = LAYOUT_README + f"| `Project-A/Benchmarks/` | {kind} | benchmarks |\n"
        if parent_kind is not None:
            readme = readme.replace("| `Project-A/` | desk |", f"| `Project-A/` | {parent_kind} |")
        slugs = [f"bench-{c}" for c in "abc"[:n_subjects]]
        files = {**LAYOUT_SUBJECTS, **{f"Project-A/Benchmarks/{s}.md": s for s in slugs}}
        index = (LAYOUT_INDEX + "\n## Project-A/Benchmarks\n" + TABLE
                 + "".join(layout_row(f"Project-A/Benchmarks/{s}.md", s) for s in slugs))
        make_layout(root, files=files, index=index, readme=readme, dirs=("Project-A/Benchmarks",))
        if config:
            write_config(root, config)
        return cl.check(root, TODAY)

    def test_C11_category_inside_a_desk_folder_passes(self):
        report = self.category(self.root, 2)
        self.assertEqual(self.failed(report), set(), report.render())

    def test_C11_empty_or_one_subject_category_fails(self):
        for n in (0, 1):
            with self.subTest(n=n):
                report = self.category(self.root / str(n), n)
                self.assertIn("C11", self.failed(report), report.render())
                self.assertIn(f"'Project-A/Benchmarks/' holds {n} subject(s)", self.detail(report, "C11"))

    def test_C11_category_minimum_from_config(self):
        report = self.category(self.root, 2, config="[limits]\ncategory_min_subjects = 3\n")
        self.assertIn("C11", self.failed(report))
        self.assertIn("needs 3", self.detail(report, "C11"))

    def test_C11_owner_approved_sub_folder_may_hold_one_subject(self):
        make_layout(self.root)                                   # Vendor-eval: `desk sub-folder`, one subject
        self.assertNotIn("C11", self.failed(self.check()))

    def test_C11_category_kind_must_be_exact(self):
        for kind, parent_kind, why in (("x", None, "Kind 'x' is not"),
                                       ("desk category", "desktop tools", "'Project-A/' is not a desk folder")):
            with self.subTest(kind=kind, parent_kind=parent_kind):
                report = self.category(self.root / kind.replace(" ", "_"), 2, kind, parent_kind)
                self.assertIn("C11", self.failed(report), report.render())
                self.assertIn(why, self.detail(report, "C11"))

    def test_C11_category_needs_a_listed_desk_parent(self):
        for folder, why in (("Shared-Topics/Deep", "'Shared-Topics/' is not a desk folder"),
                            ("Ghost/Sub", "'Ghost/' is not listed")):
            with self.subTest(folder=folder):
                root = self.root / folder.replace("/", "_")
                readme = LAYOUT_README + f"| `{folder}/` | desk category | x |\n"
                make_layout(root, readme=readme, dirs=(folder,))
                report = cl.check(root, TODAY)
                self.assertIn("C11", self.failed(report), report.render())
                self.assertIn(why, self.detail(report, "C11"))

    def test_folder_kinds_reads_the_second_cell(self):
        kinds = cl.folder_kinds(LAYOUT_README)
        self.assertEqual(kinds["Project-A"], "desk")
        self.assertEqual(kinds["Shared-Topics"], "subject matter")
        self.assertEqual(kinds["Project B/Vendor-eval"], "desk sub-folder")
        self.assertNotIn("field-", kinds)

    def test_C11_no_folder_table_means_every_subject_is_stray(self):
        make_layout(self.root, readme="# Readme\n")
        self.assertIn("C11", self.failed(self.check()))

    def test_C9_checks_the_file_name_only(self):
        make_layout(self.root)          # folders with spaces and capitals: no C9
        self.assertNotIn("C9", self.failed(self.check()))
        files = {**LAYOUT_SUBJECTS, "Field Notes/Field A.md": "Field A"}
        make_layout(self.root, files=files, index=LAYOUT_INDEX + layout_row("<Field Notes/Field A.md>", "Field A"))
        report = self.check()
        self.assertIn("C9", self.failed(report))
        self.assertIn("Field A.md", self.detail(report, "C9"))

    def test_C7_index_links_into_library_folders_are_not_excluded_paths(self):
        files = {**LAYOUT_SUBJECTS, "Project-A/proja-a.md": "proja-a"}
        for link in ("Project-A/proja-a.md", "./Project-A/proja-a.md", "<Project-A/proja-a.md>"):
            index = LAYOUT_INDEX + "\n## Project-A\n" + TABLE + layout_row(link, "proja-a")
            make_layout(self.root, files=files, index=index)
            write_config(self.root, '[exclusions]\npath_markers = ["/project-a"]\n')
            report = self.check()
            self.assertEqual(self.failed(report), set(), f"{link}: {report.render()}")
        make_layout(self.root, index=LAYOUT_INDEX + "See /srv/work/Project-A/inbox\n")
        self.assertIn("C7", self.failed(self.check()))

    def test_family_stats_reads_folder_links(self):
        stats = cl.family_stats(["shared-a", "field-a", "vendor-a"], LAYOUT_INDEX)
        self.assertEqual({f: n for f, (n, b) in stats.items()}, {"field": 1, "shared": 1, "vendor": 1})
        self.assertTrue(all(b > 0 for n, b in stats.values()), stats)


class FamilyWarningTests(unittest.TestCase):
    """W2 (family over its limit) and W3 (INDEX over its prune budget). Warnings never fail a run."""

    RECIPE = "[limits.families]\nrecipe = [30, 6000]\n"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def warns(self, report, wid):
        return [text for w, text in report.warnings if w == wid]

    def check(self, root=None, **kw):
        return cl.check(root or self.root, TODAY, **kw)

    def pad_to(self, base: str, target_bytes: int) -> str:
        """An HTML-comment line that brings `base` to exactly target_bytes (UTF-8)."""
        need = target_bytes - len(base.encode("utf-8")) - len("<!--  -->\n")
        return "<!-- " + "x" * need + " -->\n"

    def test_family_of_first_word(self):
        for slug, fam in (("recipe-bread-flour", "recipe"), ("trading", "trading"), ("phone-and-pc-apps", "phone"),
                          ("2026-review", "2026")):
            self.assertEqual(cl.family_of(slug), fam, slug)

    def test_W2_silent_at_limit(self):
        names = [f"disk-a{i}" for i in range(1, 11)]
        make_family(self.root, names)
        self.assertEqual(cl.family_stats(names, index_on_disk(self.root))["disk"][0], DEF.family_default[0])
        report = self.check()
        self.assertEqual(self.warns(report, "W2"), [], report.render())
        self.assertTrue(report.ok, report.render())

    def test_W2_count_over_default_warns_once(self):
        make_family(self.root, [f"disk-a{i}" for i in range(1, 12)])
        report = self.check()
        w2 = self.warns(report, "W2")
        self.assertEqual(len(w2), 1, report.render())
        self.assertIn("'disk-'", w2[0])
        self.assertIn("11 subjects", w2[0])
        self.assertTrue(report.ok, report.render())

    def test_W2_bytes_over_default_warns(self):
        names = ["disk-a", "disk-b"]
        base = sum(len(family_row(n).encode()) for n in names)
        for sub, total, expect_w2 in (("over", 3_100, 1), ("under", 3_000, 0)):
            root = self.root / sub
            make_family(root, names, pad=(total - base) // 2)
            fam_bytes = cl.family_stats(names, index_on_disk(root))["disk"][1]
            if expect_w2:
                self.assertTrue(3_001 <= fam_bytes <= 3_400, fam_bytes)
            else:
                self.assertTrue(2_990 <= fam_bytes <= 3_000, fam_bytes)
            report = self.check(root)
            w2 = self.warns(report, "W2")
            self.assertEqual(len(w2), expect_w2, report.render())
            if expect_w2:
                self.assertIn(f"{fam_bytes} INDEX bytes", w2[0])
            self.assertEqual(self.warns(report, "W3"), [], report.render())
            self.assertTrue(report.ok, report.render())

    def test_W2_declared_family_limit_from_config(self):
        make_family(self.root / "thirty", [f"recipe-s{i}" for i in range(1, 31)], config=self.RECIPE)
        report = self.check(self.root / "thirty")
        self.assertEqual(self.warns(report, "W2"), [], report.render())
        make_family(self.root / "thirty-one", [f"recipe-s{i}" for i in range(1, 32)], config=self.RECIPE)
        w2 = self.warns(self.check(self.root / "thirty-one"), "W2")
        self.assertEqual(len(w2), 1)
        self.assertIn("limit 30 / 6000", w2[0])
        self.assertIn("'recipe-'", w2[0])
        make_family(self.root / "undeclared", [f"recipe-s{i}" for i in range(1, 12)])
        self.assertEqual(len(self.warns(self.check(self.root / "undeclared"), "W2")), 1)

    def test_W2_declared_family_byte_limit(self):
        names = ["recipe-a", "recipe-b"]
        base = sum(len(family_row(n).encode()) for n in names)
        for sub, total, expect_w2 in (("under", 5_900, 0), ("over", 6_100, 1)):
            root = self.root / sub
            make_family(root, names, pad=(total - base) // 2, config=self.RECIPE)
            fam_bytes = cl.family_stats(names, index_on_disk(root))["recipe"][1]
            w2 = self.warns(self.check(root), "W2")
            self.assertEqual(len(w2), expect_w2, fam_bytes)
            if expect_w2:
                self.assertIn("limit 30 / 6000", w2[0])
            else:
                self.assertTrue(3_001 <= fam_bytes <= 6_000, fam_bytes)

    def test_W2_prefixes_not_pooled(self):
        names = ([f"disk-a{i}" for i in range(1, 11)] + ["phone-x"]
                 + ["alpha-one", "bravo-two", "charlie-three", "delta-four", "echo-five"])
        make_family(self.root, names)
        stats = cl.family_stats(names, index_on_disk(self.root))
        self.assertEqual(stats["disk"][0], 10)
        self.assertEqual(len(stats), 7, stats)
        report = self.check()
        self.assertEqual(self.warns(report, "W2"), [], report.render())
        self.assertTrue(report.ok, report.render())

    def test_W2_commented_row_not_counted(self):
        row_a = family_row("disk-a")
        index = INDEX_HEADER + row_a + "<!-- " + family_row("disk-b", pad=3_000).rstrip("\n") + " -->\n"
        self.assertEqual(cl.family_stats(["disk-a"], index), {"disk": (1, len(row_a.encode()))})

    def test_W2_ignores_non_slug_names(self):
        self.assertEqual(cl.family_stats(["Disk Cache Sizing", "disk-a"], ""), {"disk": (1, 0)})

    def test_W3_bytes_warns_without_fail(self):
        base = INDEX_HEADER + family_row("disk-a")
        make_family(self.root, ["disk-a"], index_extra=self.pad_to(base, DEF.index_prune_bytes + 500))
        size = (self.root / "INDEX.md").stat().st_size
        report = self.check()
        w3 = self.warns(report, "W3")
        self.assertEqual(len(w3), 1, report.render())
        self.assertIn(f"{size}/{DEF.index_prune_bytes} bytes", w3[0])
        self.assertIn("INDEX prune", w3[0])
        self.assertNotIn("C6", {i for i, ok, _ in report.items if not ok})
        self.assertEqual(self.warns(report, "W2"), [], report.render())
        self.assertTrue(report.ok, report.render())

    def test_W3_lines_warns(self):
        make_family(self.root, ["disk-a"], index_extra="<!-- -->\n" * 120)    # 4 header + 1 row + 120 = 125 lines
        w3 = self.warns(self.check(), "W3")
        self.assertEqual(len(w3), 1)
        self.assertIn(f"125/{DEF.index_prune_lines} lines", w3[0])

    def test_W3_budget_from_config(self):
        make_family(self.root, ["disk-a"], config="[limits]\nindex_prune_lines = 3\n")
        self.assertIn("/3 lines", self.warns(self.check(), "W3")[0])

    def test_W3_silent_exactly_at_the_prune_budget(self):
        base = INDEX_HEADER + family_row("disk-a")
        make_family(self.root / "bytes", ["disk-a"], index_extra=self.pad_to(base, DEF.index_prune_bytes))
        self.assertEqual((self.root / "bytes" / "INDEX.md").stat().st_size, DEF.index_prune_bytes)
        self.assertEqual(self.warns(self.check(self.root / "bytes"), "W3"), [])
        make_family(self.root / "lines", ["disk-a"], index_extra="<!-- -->\n" * (DEF.index_prune_lines - 5))
        self.assertEqual(len(index_on_disk(self.root / "lines").splitlines()), DEF.index_prune_lines)
        self.assertEqual(self.warns(self.check(self.root / "lines"), "W3"), [])

    def test_W3_names_the_largest_family(self):
        base = INDEX_HEADER + "".join(family_row(n) for n in ("disk-a", "recipe-a", "recipe-b"))
        make_family(self.root, ["disk-a", "recipe-a", "recipe-b"],
                    index_extra=self.pad_to(base, DEF.index_prune_bytes + 500))
        w3 = self.warns(self.check(), "W3")
        self.assertEqual(len(w3), 1)
        self.assertIn("largest family 'recipe-'", w3[0])

    def test_W3_far_over_the_budget_still_passes(self):
        base = INDEX_HEADER + family_row("disk-a")
        make_family(self.root, ["disk-a"], index_extra=self.pad_to(base, DEF.index_prune_bytes * 4))
        report = self.check()
        self.assertTrue(report.ok, report.render())
        self.assertEqual(len(self.warns(report, "W3")), 1, report.render())

    def test_warnings_never_fail_exit_zero(self):
        names = [f"disk-a{i}" for i in range(1, 12)]
        base = INDEX_HEADER + "".join(family_row(n) for n in names)
        make_family(self.root, names, index_extra=self.pad_to(base, DEF.index_prune_bytes + 500))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cl.main(["check_library.py", str(self.root)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("W2 WARN", out.getvalue())
        self.assertIn("W3 WARN", out.getvalue())
        self.assertIn("RESULT: PASS", out.getvalue())

    def test_render_labels_warning_ids(self):
        make_family(self.root, [f"disk-a{i}" for i in range(1, 12)])
        (self.root / "subjects" / "disk-a1.md").write_text(W1_SUBJECT.replace("disk-cache-sizing", "disk-a1"),
                                                           encoding="utf-8")
        lines = self.check().render().splitlines()
        self.assertTrue(any(l.startswith("W1 WARN  disk-a1.md: review_by") for l in lines), lines)
        self.assertTrue(any(l.startswith("W2 WARN  family 'disk-'") for l in lines), lines)
        self.assertFalse(any(l.startswith("W1") and "family '" in l for l in lines), lines)

    def test_warnings_are_id_text_pairs(self):
        make_library(self.root, subjects={"disk-cache-sizing": W1_SUBJECT})
        report = self.check()
        self.assertEqual(len(report.warnings), 1, report.render())
        self.assertEqual(report.warnings[0][0], "W1")
        self.assertTrue(report.warnings[0][1].startswith("disk-cache-sizing.md: review_by 2026-10-01 has passed"))

    def test_family_stats_counts_line_once_for_first_link(self):
        line = "| [disk-a](subjects/disk-a.md) see [recipe-b](subjects/recipe-b.md) | u | d |\n"
        self.assertEqual(cl.family_stats(["disk-a", "recipe-b"], line),
                         {"disk": (1, len(line.encode())), "recipe": (1, 0)})

    # --- W4 no Summary (warning only) ------------------------------------------
    def test_W4_no_summary_warns(self):
        no_summary = GOOD_SUBJECT.replace("**Summary:** fixture summary (W4 needs one).\n\n", "")
        late_bold = no_summary + "\n## Findings\n**Summary:** too late, after the first ##.\n"
        for text in (no_summary, late_bold):
            make_library(self.root, subjects={"disk-cache-sizing": text})
            w4 = self.warns(self.check(), "W4")
            self.assertEqual(len(w4), 1)
            self.assertTrue(w4[0].startswith("disk-cache-sizing.md: no Summary"), w4)

    def test_W4_heading_form_ok(self):
        text = GOOD_SUBJECT.replace("**Summary:** fixture summary (W4 needs one).\n\n", "") + \
            "\n## Summary\nheading form.\n\n## Open\n- x\n"
        make_library(self.root, subjects={"disk-cache-sizing": text})
        self.assertFalse(self.warns(self.check(), "W4"))

    def test_W4_bold_form_ok(self):
        make_library(self.root)
        self.assertFalse(self.warns(self.check(), "W4"))

    def test_W4_never_fails(self):
        make_library(self.root, subjects={"disk-cache-sizing": GOOD_SUBJECT.replace("**Summary:**", "Summary:")})
        report = self.check()
        self.assertTrue(report.ok, report.render())
        self.assertIn("W4 WARN  disk-cache-sizing.md: no Summary", report.render())

    def test_W4_fenced_heading_does_not_count(self):
        text = GOOD_SUBJECT.replace("**Summary:** fixture summary (W4 needs one).\n\n", "") + "\n```\n## Summary\n```\n"
        make_library(self.root, subjects={"disk-cache-sizing": text})
        self.assertTrue(self.warns(self.check(), "W4"))

    # --- W5 search-first latch due (warning only) ------------------------------
    def over_w3(self, log=GOOD_LOG, config=None):
        make_library(self.root, log=log, config=config)
        (self.root / "INDEX.md").write_bytes(GOOD_INDEX.encode("utf-8") + b"<!-- " + b"x" * DEF.index_prune_bytes + b" -->\n")

    def test_W5_latch_due_when_auto_would_turn_on(self):
        self.over_w3()
        report = self.check()                                 # default setting: auto
        w5 = self.warns(report, "W5")
        self.assertEqual(len(w5), 1, report.render())
        self.assertIn('search_first = "on"', w5[0])
        self.assertIn("factstone.toml", w5[0])
        self.assertTrue(report.ok)

    def test_W5_stays_after_a_prune_via_log(self):
        log = (GOOD_LOG + "- 2026-10-15 · updated · library · setup · new tools/search_library.py (search-first auto) · "
               "change: minor · verified: snapshot\n"
               "- 2026-10-15 · updated · library · t · INDEX prune: 2 scope lines rewritten · change: minor · verified: x\n")
        make_library(self.root, log=log)                     # INDEX back under budget after the prune
        w5 = self.warns(self.check(), "W5")
        self.assertEqual(len(w5), 1)
        self.assertIn("INDEX prune", w5[0])

    def test_W5_any_prune_counts_without_a_rollout_line(self):
        # A library built from the templates has no rollout line: a prune that hid W3 must still keep W5.
        log = GOOD_LOG + "- 2026-10-15 · updated · library · t · INDEX prune: 3 scope lines · change: minor · verified: x\n"
        make_library(self.root, log=log)
        w5 = self.warns(self.check(), "W5")
        self.assertEqual(len(w5), 1)
        self.assertIn("INDEX prune", w5[0])

    def test_W5_prune_before_rollout_does_not_count(self):
        log = (GOOD_LOG + "- 2026-10-15 · updated · library · t · INDEX prune: 1 scope line · change: minor · verified: x\n"
               "- 2026-10-15 · updated · library · setup · new tools/search_library.py · change: minor · verified: s\n")
        make_library(self.root, log=log)
        self.assertEqual(self.warns(self.check(), "W5"), [])

    def test_W5_silent_when_latched_or_rolled_back(self):
        for setting in ("on", "off"):
            self.over_w3(config=f'[search]\nsearch_first = "{setting}"\n')
            self.assertEqual(self.warns(self.check(), "W5"), [], setting)
            # the search_first argument overrides the file (tests and evaluation)
            self.assertEqual(len(self.warns(self.check(search_first="auto"), "W5")), 1, setting)

    def test_W5_silent_below_thresholds(self):
        make_library(self.root)
        self.assertEqual(self.warns(self.check(), "W5"), [])

    def test_has_summary_matches_section_reader(self):
        """Unclosed frontmatter and closing #s are read the same way as search_library.parse_doc."""
        self.assertTrue(cl.has_summary("---\nsubject: x\n# T\n\n**Summary:** s\n\n## A\n- a\n"))
        self.assertTrue(cl.has_summary("---\nsubject: x\n---\n# T\n\n## Summary ##\ns\n"))
        self.assertFalse(cl.has_summary("---\nsubject: x\n---\n# T\n\n## Summary-level view\ns\n"))


if __name__ == "__main__":
    unittest.main()
