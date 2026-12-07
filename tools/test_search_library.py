"""Tests for search_library.py, written before the tool (test first).

Run:  python -m unittest discover -s tools -p "test_*.py"
Stdlib only. Every test builds the synthetic library from fixture_library.py in a temp folder.
"""
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_library as cl  # noqa: E402
import factstone_config as fc  # noqa: E402
import fixture_library as fx  # noqa: E402
import search_library as sl  # noqa: E402  (fails until the tool exists: expected first run)

TOOL = HERE / "search_library.py"
PESTS = fx.CASES["big_h2"]
DEF = fc.DEFAULT


def run_main(*argv):
    """Run sl.main in-process; return (exit code, stdout text)."""
    out = io.BytesIO()
    code = sl.main(list(argv), out=out)
    return code, out.getvalue().decode("utf-8")


def tree_hashes(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def padded_subject(slug, summary_form="bold", open_form="heading"):
    """A subject big enough that a section read is well under 70% of it (six ~600-byte filler sections)."""
    filler = ("Filler text about nothing in particular, repeated so the file is long enough for section reads. " * 6)
    sections = [(f"Topic {n} {word}", f"- {filler}") for n, word in
                enumerate(("granite", "basalt", "marble", "slate", "quartz", "chalk"), 1)]
    return fx._doc(slug, "Padded subject", "padded fixture subject summary line.", sections,
                   summary_form=summary_form, open_form=open_form, open_text="- Padded open caveat.")


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = fx.build(Path(self._tmp.name) / "lib")

    def tearDown(self):
        self._tmp.cleanup()

    def text(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8")

    def add(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
        return rel


# --- parsing ------------------------------------------------------------------------------------------------------
class ParsingTests(Base):
    def test_frontmatter_kept_byte_identical(self):
        for rel in fx.subject_paths():
            text = self.text(rel)
            doc = sl.parse_doc(text)
            end = text.index("---", 3)
            end = text.index("\n", end) + 1
            self.assertEqual(doc.frontmatter, text[:end], rel)

    def test_fenced_code_heading_ignored(self):
        doc = sl.parse_doc(self.text(fx.CASES["fenced"]))
        heads = [u.heading for u in doc.units]
        self.assertNotIn("not a heading", " ".join(heads))
        self.assertEqual(heads, ["Aperture", "Mounts", "Open"])

    def test_crlf_parses(self):
        text = self.text(fx.CASES["crlf"])
        self.assertIn("\r\n", text)
        doc = sl.parse_doc(text)
        self.assertEqual([u.heading for u in doc.units], ["Side shoots", "Watering", "Open"])
        self.assertEqual(doc.summary_form, "bold")
        self.assertTrue(doc.frontmatter.endswith("---\r\n"))

    def test_url_fragment_in_sources_not_a_heading(self):
        doc = sl.parse_doc(self.text(fx.CASES["url_fragment"]))
        self.assertEqual([u.heading for u in doc.units], ["Peak dates", "Dark sky", "Open"])
        self.assertIn("meteors#perseids", doc.frontmatter)

    def test_large_h2_splits_into_h3_units(self):
        doc = sl.parse_doc(self.text(PESTS))
        h3 = [u for u in doc.units if u.level == 3]
        self.assertEqual(len(h3), 8)
        self.assertTrue(all(u.parent == "Pests by plant" for u in h3))
        self.assertTrue(h3[0].heading.startswith("[Tomato]"))
        self.assertNotIn("Pests by plant", [u.heading for u in doc.units if u.level == 2])

    def test_summary_heading_form_found(self):
        self.assertEqual(sl.parse_doc(self.text(fx.CASES["summary_heading"])).summary_form, "heading")

    def test_summary_bold_form_found(self):
        self.assertEqual(sl.parse_doc(self.text(fx.CASES["summary_bold"])).summary_form, "bold")

    def test_summary_missing_detected(self):
        self.assertIsNone(sl.parse_doc(self.text(fx.CASES["summary_none"])).summary_form)

    def test_large_summary_and_open_blocks_not_split(self):
        """A big '## Summary' / '## Open' with ### children kept its role."""
        big = "- " + "long summary words " * 200 + "\n"
        text = (fx._fm("big-sum") + "# Big\n\n## Summary\n### Part A\n" + big + "### Part B\n- b\n\n"
                "## Findings\n- f\n\n## Open\n### Q1\n" + big + "### Q2\n- q\n")
        doc = sl.parse_doc(text)
        self.assertEqual(doc.summary_form, "heading")
        self.assertEqual([(u.heading, u.kind) for u in doc.units],
                         [("Summary", "summary"), ("Findings", ""), ("Open", "open")])

    def test_bold_open_in_fence_or_longer_word_ignored(self):
        text = (fx._fm("fence-open") + "# F\n\n**Summary:** s\n\n## Findings\n```\n**Open questions** in code\n```\n"
                "**Openness** of the API\n")
        self.assertIsNone(sl.parse_doc(text).open_lines)
        ok = text + "\n**Open**\n- caveat\n"
        doc = sl.parse_doc(ok)
        self.assertEqual(doc.text(*doc.open_lines), "**Open**\n- caveat\n")

    def test_open_heading_forms(self):
        """'## Open questions' is the Open block; '**Open-source**' is not; the first bold Open wins;
        '### Open' under a split ## is always shown."""
        pad = "- " + "filler words here " * 200 + "\n"
        base = fx._fm("open-forms") + "# O\n\n**Summary:** s\n\n"
        doc = sl.parse_doc(base + "## Findings\n- f\n\n## Open questions\n- REAL-CAVEAT\n")
        self.assertEqual([u.kind for u in doc.units], ["", "open"])
        doc = sl.parse_doc(base + "## Findings\n- f\n\n**Open**\n- REAL-CAVEAT\n\n**Open-source** tools exist\n")
        self.assertIn("REAL-CAVEAT", doc.text(*doc.open_lines))
        self.assertIsNone(sl.parse_doc(base + "## Findings\n**Open-source** tools\n").open_lines)
        text = (base + "## Notes\nintro\n### Part\n" + pad + "### Open\n- H3-CAVEAT\n\n## Other\n- granite "
                + "word " * 300 + "\n")
        doc = sl.parse_doc(text)
        self.assertEqual([(u.heading, u.kind) for u in doc.units], [("Part", ""), ("Open", "open"), ("Other", "")])
        rel = self.add("Alpha/h3-open.md", text.replace("open-forms", "h3-open"))
        out = sl.section(self.root, rel, query="granite")
        self.assertNotIn("-- whole file", out)
        self.assertIn("- H3-CAVEAT", out)
        self.assertNotIn("Open", [h.strip() for h in out.splitlines()[-1].removeprefix("-- not shown:").split(";")])

    def test_summary_hyphen_and_closing_hashes(self):
        text = padded_subject("x-sum2", summary_form="none").replace("## Topic 1 granite", "## Summary-level view")
        self.assertIsNone(sl.parse_doc(text).summary_form)
        self.assertFalse(cl.has_summary(text))
        text = padded_subject("x-sum3", summary_form="none").replace("## Topic 1 granite", "## Summary ##")
        self.assertEqual(sl.parse_doc(text).summary_form, "heading")
        self.assertTrue(cl.has_summary(text))

    def test_nested_fence_hides_headings(self):
        """a 4-backtick fence holding ``` lines stays one code block."""
        text = (fx._fm("fence4") + "# F\n\n**Summary:** s\n\n## Real one\n````\n```\n## Fake inside\n```\n````\n"
                "## Real two\n- x\n")
        self.assertEqual([u.heading for u in sl.parse_doc(text).units], ["Real one", "Real two"])

    def test_heading_keeps_hash_inside_word(self):
        """'## C#' is 'C#'; only a space-separated closing run of #s is stripped."""
        text = fx._fm("csharp") + "# T\n\n**Summary:** s\n\n## C#\n- c\n\n## Rust ##\n- r\n"
        self.assertEqual([u.heading for u in sl.parse_doc(text).units], ["C#", "Rust"])

    def test_scope_cell_with_escaped_pipe(self):
        """An escaped pipe stays inside its cell."""
        self.assertEqual(sl._scope(r"| [a](A/a.md) | pipes \| and more | verified | 2026-01-01 |"), r"pipes \| and more")

    def test_summary_like_content_heading_is_not_the_summary(self):
        text = padded_subject("x-sum", summary_form="none").replace("## Topic 1 granite", "## Summary quality and checks")
        self.assertIsNone(sl.parse_doc(text).summary_form)


# --- tokens -------------------------------------------------------------------------------------------------------
class TokenTests(unittest.TestCase):
    def test_tokenize_lowercase_stem_stopwords(self):
        self.assertEqual(sl.tokenize("The Seeds, berries & boxes; training grapes in the glass skipping"),
                         ["seed", "berri", "box", "train", "grap", "glass", "skip"])
        self.assertEqual(sl.tokenize("feed speed used"), ["feed", "speed", "used"])   # never below 3 letters; -eed kept

    def test_stem_forms_meet(self):
        """Verb and plural forms must meet their base word (silent e, y/ies)."""
        for a, b in (("scheduled", "schedule"), ("queued", "queue"), ("cached", "cache"), ("caches", "cache"),
                     ("cookies", "cookie"), ("berries", "berry"),
                     ("grapes", "grape"), ("boxes", "box"), ("plays", "play")):
            self.assertEqual(sl.tokenize(a), sl.tokenize(b), (a, b))

    def test_stem_short_words_stay_apart(self):
        """The silent-e step needs 4 letters left, so short words do not merge."""
        for a, b in (("hope", "hop"), ("made", "mad"), ("rate", "rat"), ("code", "cod"), ("time", "tim"),
                     ("cape", "cap"), ("site", "sit")):
            self.assertNotEqual(sl.tokenize(a), sl.tokenize(b), (a, b))

    def test_nonascii_term_kept(self):
        self.assertEqual(sl.tokenize("Crater of Ræun"), ["crater", "ræun"])

    def test_slug_split_on_hyphen(self):
        self.assertEqual(sl.tokenize("bicycle-drivetrain-care"), ["bicycl", "drivetrain", "care"])
        self.assertEqual(sl.tokenize("Batch_size"), ["batch", "size"])


# --- search -------------------------------------------------------------------------------------------------------
class SearchTests(Base):
    def paths(self, res):
        return [h.path for h in res.hits]

    def test_exact_slug_term_ranks_first(self):
        self.assertEqual(self.paths(sl.search(self.root, "compost"))[0], "Alpha/garden-soil-compost.md")

    def test_body_only_term_found(self):
        res = sl.search(self.root, "commuter")
        self.assertEqual(self.paths(res), [fx.CASES["synonym"]])
        self.assertEqual(res.hits[0].fields, ["body"])
        self.assertIn(fx.CASES["synonym"], self.paths(sl.search(self.root, "bike chain oil")))

    def test_top_k_default_5_and_flag(self):
        q = "bicycle garden tea chess bird sourdough astronomy"
        self.assertEqual(len(sl.search(self.root, q).hits), sl.TOP_K)
        self.assertEqual(sl.TOP_K, 5)
        self.assertEqual(len(sl.search(self.root, q, k=3).hits), 3)

    def test_rows_are_verbatim_index_rows(self):
        lines = self.text("INDEX.md").splitlines()
        res = sl.search(self.root, "bicycle tea chess")
        self.assertTrue(res.hits)
        for h in res.hits:
            self.assertIn(h.row, lines)

    def test_subject_without_index_row_listed_not_crash(self):
        res = sl.search(self.root, "printer sharing")
        self.assertEqual(res.hits[0].path, fx.CASES["no_index_row"])
        self.assertIsNone(res.hits[0].row)
        code, out = run_main("--root", str(self.root), "search", "printer sharing")
        self.assertEqual(code, 0)
        self.assertIn(f"{fx.CASES['no_index_row']} (no INDEX row)", out)

    def test_unlisted_folder_not_searched(self):
        res = sl.search(self.root, "kumquat")
        self.assertEqual(res.hits, [])
        self.assertEqual(res.result, "weak")

    def test_non_utf8_subject_skipped_with_warning(self):
        (self.root / "Alpha" / "bad-latin.md").write_bytes(b"---\nsubject: bad-latin\n---\n# Caf\xe9 compost\n")
        res = sl.search(self.root, "compost")
        self.assertNotIn("Alpha/bad-latin.md", self.paths(res))
        self.assertTrue(any("bad-latin.md" in w for w in res.warnings), res.warnings)

    def test_tie_break_by_path(self):
        twin = fx._doc("twin-note", "Twin note", "identical twin text.", [("Twin", "- same words")])
        self.add("Alpha/zz-twin-b.md", twin.replace("subject: twin-note", "subject: zz-twin-b"))
        self.add("Alpha/zz-twin-a.md", twin.replace("subject: twin-note", "subject: zz-twin-a"))
        res = sl.search(self.root, "twin")
        self.assertEqual(self.paths(res)[:2], ["Alpha/zz-twin-a.md", "Alpha/zz-twin-b.md"])
        self.assertEqual(res.hits[0].score, res.hits[1].score)

    def test_weak_when_no_hits(self):
        self.assertEqual(sl.search(self.root, "xylophone").result, "weak")
        self.assertEqual(sl.search(self.root, "the of and").result, "weak")     # no terms at all

    def test_weak_when_coverage_below_half(self):
        res = sl.search(self.root, "compost xylophone zeppelin")
        self.assertEqual(res.hits[0].path, "Alpha/garden-soil-compost.md")
        self.assertEqual(res.hits[0].coverage, (1, 3))
        self.assertEqual(res.result, "weak")

    def test_weak_when_only_body_hits(self):
        self.assertEqual(sl.search(self.root, "commuter").result, "weak")

    def test_strong_when_coverage_and_heading_hit(self):
        res = sl.search(self.root, "compost carbon")
        self.assertEqual(res.result, "strong")
        self.assertIn("slug", res.hits[0].fields)

    def test_boilerplate_heading_word_is_not_strong(self):
        """'open' matched every subject's '## Open' heading and made a 1-of-2 match strong."""
        self.assertEqual(sl.search(self.root, "open xylophone").result, "weak")
        self.assertEqual(sl.search(self.root, "summary sources").result, "weak")

    def test_term_in_no_subject_makes_weak(self):
        """A query term that no subject contains (a product the library never covers) marks the result weak, whatever matched."""
        res = sl.search(self.root, "compost carbon zeppelin")
        self.assertEqual(res.hits[0].path, "Alpha/garden-soil-compost.md")
        self.assertEqual(res.unmatched, ["zeppelin"])
        self.assertEqual(res.result, "weak")
        self.assertEqual(sl.search(self.root, "compost carbon").result, "strong")
        code, out = run_main("--root", str(self.root), "search", "compost carbon zeppelin")
        self.assertIn("matched=compost,carbon", out)
        self.assertIn("-- terms in no subject: zeppelin", out)

    def test_two_term_query_needs_two_matches(self):
        res = sl.search(self.root, "compost xylophone")
        self.assertEqual(res.hits[0].coverage, (1, 2))
        self.assertEqual(res.result, "weak")
        self.assertEqual(sl.search(self.root, "compost").result, "strong")   # a one-term query needs its one term

    def test_c11_invalid_folder_not_searched(self):
        readme = self.text("README.md") + "| `Alpha/Deep/` | desk category | not allowed under a subject-matter folder |\n"
        self.add("README.md", readme)
        self.add("Alpha/Deep/deep-quince-note.md", fx._doc("deep-quince-note", "Quince", "quince.", [("Quince", "- q")]))
        self.assertEqual(sl.search(self.root, "quince").hits, [])
        self.assertEqual(sl.mode_state(self.root, setting="auto")["subjects"], 24)

    def test_repeated_summary_line_kept_in_body(self):
        text = fx._doc("rep-note", "Rep note", "- marmot", [("Findings", "- marmot")], summary_form="heading")
        fields = sl._subject_fields("Alpha/rep-note.md", text, None)
        self.assertIn("marmot", fields["body"])
        self.assertIn("marmot", fields["summary"])

    def test_headings_only_weights_supported(self):
        res = sl.search(self.root, "commuter", weights=sl.HEADINGS_ONLY_WEIGHTS)
        self.assertEqual(res.hits, [])


# --- mode / lookup ------------------------------------------------------------------------------------------------
class ModeTests(Base):
    def grow_subjects(self, n):
        for i in range(n):
            self.add(f"Beta Topics/extra-{i:03d}.md", fx._doc(f"extra-{i:03d}", "Extra", "x.", [("X", "- x")]))

    def test_auto_off_below_thresholds(self):
        st = sl.mode_state(self.root, setting="auto")
        self.assertEqual(st["mode"], "off")
        self.assertEqual(st["subjects"], 24)

    def test_auto_on_at_120_subjects(self):
        self.grow_subjects(DEF.subjects_threshold - 24 - 1)
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "off")
        self.grow_subjects(DEF.subjects_threshold - 24)
        st = sl.mode_state(self.root, setting="auto")
        self.assertEqual((st["mode"], st["subjects"]), ("on", DEF.subjects_threshold))

    def test_auto_on_index_lines_over_budget(self):
        idx = self.text("INDEX.md")
        pad = DEF.index_prune_lines - len(idx.splitlines())
        self.add("INDEX.md", idx + "<!-- pad -->\n" * pad)
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "off")      # exactly at budget
        self.add("INDEX.md", idx + "<!-- pad -->\n" * (pad + 1))
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "on")

    def test_auto_on_index_bytes_over_budget(self):
        idx = self.text("INDEX.md")
        room = DEF.index_prune_bytes - len(idx.encode("utf-8"))
        self.add("INDEX.md", idx + "x" * room)
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "off")
        self.add("INDEX.md", idx + "x" * (room + 1))
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "on")

    def test_forced_on(self):
        self.assertEqual(sl.mode_state(self.root, setting="on")["mode"], "on")

    def test_forced_off_ignores_w3(self):
        self.add("INDEX.md", self.text("INDEX.md") + "x" * DEF.index_prune_bytes)
        self.assertEqual(sl.mode_state(self.root, setting="off")["mode"], "off")

    def test_latch_on_survives_prune(self):
        """The filer sets search_first = "on" when W3 first fires; a later prune keeps it on."""
        idx = self.text("INDEX.md")
        self.add("INDEX.md", idx + "x" * DEF.index_prune_bytes)         # W3 fires
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "on")
        self.add("INDEX.md", idx)                                       # prune brings INDEX back under budget
        self.assertEqual(sl.mode_state(self.root, setting="auto")["mode"], "off")   # why auto alone would flap
        self.assertEqual(sl.mode_state(self.root, setting="on")["mode"], "on")      # the latch holds

    def test_rule_count_only_ignores_w3(self):
        self.add("INDEX.md", self.text("INDEX.md") + "x" * DEF.index_prune_bytes)
        self.assertEqual(sl.mode_state(self.root, setting="auto", rule="count_only")["mode"], "off")
        self.assertEqual(sl.mode_state(self.root, setting="auto", rule="count_or_w3")["mode"], "on")

    def test_mode_command_text(self):
        code, out = run_main("--root", str(self.root), "mode")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"^search-first: (off|on) \(setting \w+; 24/120 subjects; INDEX \d+/120 lines, \d+/12000 bytes\)")

    def index_hint(self):
        idx = self.root / "INDEX.md"
        return (f"Read {idx.resolve()} whole with your file-read tool ({idx.stat().st_size} bytes) and pick from it; "
                "this tool does not print it.\n")

    def test_lookup_off_points_to_index(self):
        """INDEX is never printed through the shell (it would be cut past ~30,000 characters)."""
        out = sl.lookup(self.root, "carrot fly", mode="off")
        self.assertEqual(out, "mode: off · result: index\n" + self.index_hint())

    def test_lookup_on_strong_prints_top5_with_folder_headings(self):
        out = sl.lookup(self.root, "sourdough starter", mode="on")
        lines = out.splitlines()
        self.assertEqual(lines[0], "mode: on · result: top5")
        self.assertEqual(lines[1:3], fx.TABLE_HEAD.splitlines())
        index_lines = self.text("INDEX.md").splitlines()
        rows = [l for l in lines if l.startswith("| [")]
        self.assertTrue(1 <= len(rows) <= 5)
        for r in rows:
            self.assertIn(r, index_lines)
        self.assertEqual(lines.count("## Beta Topics"), 1)
        self.assertLess(lines.index("## Beta Topics"), lines.index(rows[0]))
        self.assertIn("sourdough-starter-care", rows[0])

    def test_lookup_on_weak_points_to_index(self):
        out = sl.lookup(self.root, "xylophone zeppelin", mode="on")
        self.assertEqual(out.splitlines()[0], "mode: on · result: weak → index")
        self.assertIn(self.index_hint(), out)
        self.assertIn("-- terms in no subject: xylophone, zeppelin", out)

    def test_lookup_top5_shows_matched_terms(self):
        """Each row says which query terms it matched, so the reader can check the named thing."""
        out = sl.lookup(self.root, "sourdough starter", mode="on")
        lines = out.splitlines()
        row = next(i for i, l in enumerate(lines) if "sourdough-starter-care" in l)
        self.assertEqual(lines[row + 1], "  matched: sourdough, starter")

    def test_shares_parsers_with_checker(self):
        self.assertIs(sl.parse_frontmatter, cl.parse_frontmatter)
        self.assertIs(sl.load_config, cl.load_config)

    def write_config(self, text):
        self.add(fc.CONFIG_NAME, text)

    def test_setting_and_thresholds_come_from_the_library_config(self):
        self.assertEqual(sl.mode_state(self.root)["setting"], "auto")
        self.write_config('[search]\nsearch_first = "on"\n')
        st = sl.mode_state(self.root)
        self.assertEqual((st["setting"], st["mode"]), ("on", "on"))
        self.write_config("[search]\nsubjects_threshold = 24\n")
        st = sl.mode_state(self.root)
        self.assertEqual((st["mode"], st["subjects_threshold"]), ("on", 24))
        self.write_config('[search]\nauto_rule = "count_only"\n[limits]\nindex_prune_lines = 3\n')
        st = sl.mode_state(self.root)
        self.assertEqual((st["mode"], st["index_lines_budget"], st["w3"]), ("off", 3, True))

    def test_lookup_follows_the_config_switch(self):
        self.write_config('[search]\nsearch_first = "on"\n')
        self.assertTrue(sl.lookup(self.root, "sourdough starter").startswith("mode: on · result: top5"))
        self.write_config('[search]\nsearch_first = "off"\n')
        self.assertTrue(sl.lookup(self.root, "sourdough starter").startswith("mode: off · result: index"))

    def test_bad_config_exits_2(self):
        self.write_config('[search]\nsearch_first = "sometimes"\n')
        for argv in (["mode"], ["lookup", "carrot"], ["search", "carrot"], ["section", PESTS, "--query", "carrot"]):
            self.assertEqual(run_main("--root", str(self.root), *argv)[0], 2, argv)

    def test_root_defaults_to_current_folder(self):
        import contextlib
        with contextlib.chdir(self.root):
            code, out = run_main("mode")
        self.assertEqual(code, 0)
        self.assertIn("24/120 subjects", out)


# --- section ------------------------------------------------------------------------------------------------------
class SectionTests(Base):
    def test_section_always_frontmatter_summary_open(self):
        forms = [("bold", "heading"), ("heading", "bold"), ("heading", "heading"), ("bold", "bold")]
        for sform, oform in forms:
            rel = self.add(f"Alpha/padded-{sform}-{oform}.md", padded_subject(f"padded-{sform}-{oform}", sform, oform))
            out = sl.section(self.root, rel, query="basalt")
            text = self.text(rel)
            self.assertTrue(out.startswith(sl.parse_doc(text).frontmatter), (sform, oform))
            self.assertIn("padded fixture subject summary line.", out)
            self.assertIn("- Padded open caveat.", out)
            self.assertIn("## Topic 2 basalt", out)
            self.assertNotIn("## Topic 4 slate", out)
            self.assertNotIn("-- whole file", out)

    def test_section_picks_heading_match(self):
        out = sl.section(self.root, PESTS, query="carrot fly")
        self.assertIn("### [Carrot](https://x.example/carrot)", out)
        self.assertNotIn("### [Rose]", out)
        self.assertIn("**Summary:** which pest", out)
        self.assertIn("## Open\n- Organic sprays not compared.", out)

    def test_section_h3_unit_has_parent_heading_and_intro(self):
        out = sl.section(self.root, PESTS, query="carrot fly")
        self.assertIn("## Pests by plant\nRead from extension service pages on 2026-01-01", out)
        self.assertLess(out.index("## Pests by plant"), out.index("### [Carrot]"))

    def test_section_heading_flag_exact(self):
        out = sl.section(self.root, PESTS, headings=["squash"])
        self.assertIn("### [Squash]", out)
        self.assertNotIn("### [Carrot]", out)
        self.assertNotIn("### [Tomato]", out)

    def test_section_heading_flag_matches_split_parent(self):
        out = sl.section(self.root, PESTS, headings=["Pests by plant"])
        self.assertNotIn("no heading matches", out)     # all 8 children picked: that is most of the file
        self.assertIn("### [Carrot]", out)
        self.assertIn("### [Strawberry]", out)

    def test_section_single_term_body_match_picks(self):
        """a one-word query that only appears in a section body still picks that section."""
        out = sl.section(self.root, PESTS, query="hornworm")
        self.assertIn("### [Tomato]", out)
        self.assertNotIn("-- whole file", out)

    def test_section_max_units(self):
        one = sl.section(self.root, PESTS, query="aphids leaves netting", max_units=1)
        self.assertEqual(one.count("\n### ["), 1)
        three = sl.section(self.root, PESTS, query="aphids leaves netting", max_units=3)
        self.assertEqual(three.count("\n### ["), 3)

    def test_section_footer_lists_omitted_headings(self):
        out = sl.section(self.root, PESTS, query="carrot fly")
        footer = [l for l in out.splitlines() if l.startswith("-- not shown: ")]
        self.assertEqual(len(footer), 1)
        self.assertIn("[Rose]", footer[0])
        self.assertNotIn("[Carrot]", footer[0])

    def test_section_no_summary_returns_whole_file(self):
        rel = fx.CASES["summary_none"]
        out = sl.section(self.root, rel, query="protein")
        self.assertTrue(out.startswith(self.text(rel)))
        self.assertIn("-- whole file: no Summary", out)

    def test_section_no_match_returns_whole_file(self):
        out = sl.section(self.root, PESTS, query="xylophone zeppelin")
        self.assertTrue(out.startswith(self.text(PESTS)))
        self.assertIn("-- whole file: no section matches", out)

    def test_section_no_h2_returns_whole_file(self):
        rel = self.add("Alpha/flat-note.md", fx._fm("flat-note") + "# Flat\n\n**Summary:** flat.\n\nJust text.\n")
        out = sl.section(self.root, rel, query="flat")
        self.assertIn("-- whole file: no ## sections", out)

    def test_section_over_70pct_returns_whole_file(self):
        rel = fx.CASES["summary_bold"]     # small subject: one of two units is most of the file
        out = sl.section(self.root, rel, query="tubeless sealant")
        self.assertTrue(out.startswith(self.text(rel)))
        self.assertIn("-- whole file: section would be", out)

    def test_section_by_slug_resolves_index_link(self):
        a = sl.section(self.root, "garden-pests-by-plant", query="carrot fly")
        b = sl.section(self.root, PESTS, query="carrot fly")
        c = sl.section(self.root, "Alpha\\garden-pests-by-plant.md", query="carrot fly")
        d = sl.section(self.root, str(self.root / PESTS), query="carrot fly")
        self.assertEqual(a, b)
        self.assertEqual(a, c)
        self.assertEqual(a, d)
        self.assertEqual(sl.section(self.root, "Beta%20Topics/tea-green-brewing.md", query="steep"),
                         sl.section(self.root, "Beta Topics/tea-green-brewing.md", query="steep"))

    def test_section_rejects_path_outside_root(self):
        outside = Path(self._tmp.name) / "outside.md"
        outside.write_text("---\nsubject: outside\n---\n# x\n", encoding="utf-8")
        for target in ("..\\outside.md", "../outside.md", str(outside), "home-network-printer-sharing",
                       "no-such-slug", fx.UNLISTED[0], "INDEX.md"):
            with self.assertRaises(sl.TargetError, msg=target):
                sl.section(self.root, target, query="x")
            code, _ = run_main("--root", str(self.root), "section", target, "--query", "x")
            self.assertEqual(code, 2, target)

    def test_section_injection_text_unchanged(self):
        out = sl.section(self.root, fx.CASES["injection"], query="increment delay")
        self.assertIn(fx.INJECTION, out)

    def test_section_never_drops_header_all_subjects(self):
        queries = ["carrot fly", "summary", "xylophone zeppelin", "open", "water temperature"]
        for rel in fx.subject_paths():
            text = self.text(rel)
            fm = sl.parse_doc(text).frontmatter
            want = cl.parse_frontmatter(text)
            summary = sl.parse_doc(text).summary_text
            for q in queries:
                out = sl.section(self.root, rel, query=q)
                self.assertTrue(out.startswith(fm), (rel, q))
                self.assertEqual(cl.parse_frontmatter(out), want, (rel, q))
                if summary:
                    self.assertIn(summary, out, (rel, q))

    def test_section_output_order_is_file_order(self):
        out = sl.section(self.root, PESTS, query="strawberry tomato")
        self.assertLess(out.index("### [Tomato]"), out.index("### [Strawberry]"))


# --- read-only and CLI --------------------------------------------------------------------------------------------
class CliTests(Base):
    def test_no_writes(self):
        before = tree_hashes(self.root)
        r = str(self.root)
        for argv in (["mode"], ["mode", "--json"], ["lookup", "carrot fly"], ["lookup", "carrot fly", "--mode", "on"],
                     ["lookup", "xylophone", "--mode", "on"], ["search", "bike chain oil"], ["search", "x", "--json"],
                     ["section", PESTS, "--query", "carrot"], ["section", PESTS, "--heading", "rose"],
                     ["section", "no-such", "--query", "x"]):
            run_main("--root", r, *argv)
            self.assertEqual(tree_hashes(self.root), before, argv)

    def test_cli_exit_codes(self):
        r = str(self.root)
        ok = [["mode"], ["search", "carrot"], ["search", "xylophone"], ["lookup", "carrot"],
              ["section", PESTS, "--query", "carrot"]]
        bad = [[], ["search"], ["section", PESTS], ["section", "../x.md", "--query", "a"], ["lookup", "x", "--mode", "maybe"],
               ["section", PESTS, "--query", "a", "--max", "0"], ["section", PESTS, "--query", "a", "--max", "-1"],
               ["search", "a", "-k", "0"]]
        for argv in ok:
            p = subprocess.run([sys.executable, str(TOOL), "--root", r, *argv], capture_output=True, timeout=60)
            self.assertEqual(p.returncode, 0, (argv, p.stderr))
        for argv in bad:
            p = subprocess.run([sys.executable, str(TOOL), "--root", r, *argv], capture_output=True, timeout=60)
            self.assertEqual(p.returncode, 2, (argv, p.stderr))

    def test_bad_library_files_exit_2(self):
        """An unreadable or empty INDEX, a missing README or a README with no folders is an error, not 'weak'."""
        r = str(self.root)
        good_index, good_readme = (self.root / "INDEX.md").read_bytes(), (self.root / "README.md").read_bytes()
        cases = [("INDEX.md", good_index + b"\xff\n"), ("INDEX.md", b""),
                 ("README.md", b"# Readme without a folder table\n")]
        for name, data in cases:
            (self.root / name).write_bytes(data)
            for argv in (["mode"], ["lookup", "carrot", "--mode", "on"], ["search", "carrot"],
                         ["section", PESTS, "--query", "carrot"]):
                code, out = run_main("--root", r, *argv)
                self.assertEqual(code, 2, (name, data[:10], argv, out))
            (self.root / "INDEX.md").write_bytes(good_index)
            (self.root / "README.md").write_bytes(good_readme)
        (self.root / "README.md").unlink()
        self.assertEqual(run_main("--root", r, "search", "carrot")[0], 2)
        self.assertEqual(run_main("--root", r, "mode")[0], 2)

    def test_empty_heading_flag_rejected(self):
        self.assertEqual(run_main("--root", str(self.root), "section", PESTS, "--heading", "")[0], 2)

    def test_cli_output_utf8_and_crlf_bytes_kept(self):
        p = subprocess.run([sys.executable, str(TOOL), "--root", str(self.root), "section", fx.CASES["crlf"],
                            "--query", "watering"], capture_output=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.startswith((self.root / fx.CASES["crlf"]).read_bytes()[:40]))
        self.assertNotIn(b"\r\r\n", p.stdout)
        p = subprocess.run([sys.executable, str(TOOL), "--root", str(self.root), "search", "ræun crater"],
                           capture_output=True, timeout=60)
        self.assertIn("Ræun".encode("utf-8"), p.stdout)

    def test_cli_json_schema(self):
        code, out = run_main("--root", str(self.root), "search", "carrot fly", "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertTrue({"mode", "result", "rows"} <= set(data))
        self.assertEqual(set(data["rows"][0]), {"path", "row", "score", "coverage", "fields", "matched"})
        code, out = run_main("--root", str(self.root), "lookup", "carrot fly", "--mode", "on", "--json")
        self.assertEqual(json.loads(out)["result"], "top5")
        for argv in (["lookup", "xylophone", "--mode", "on", "--json"], ["lookup", "carrot", "--mode", "off", "--json"]):
            data = json.loads(run_main("--root", str(self.root), *argv)[1])
            self.assertEqual(data["index_path"], str((self.root / "INDEX.md").resolve()), argv)
            self.assertNotIn("index", data)


# --- fixture recall -----------------------------------------------------------------------------------------------
class FixtureRecallTests(Base):
    def top5(self, q):
        return [h.path for h in sl.search(self.root, q["query"]).hits]

    def test_fixture_recall_at_5(self):
        pos = [q for q in fx.QUESTIONS if q["expected"]]
        self.assertEqual(len(pos), 20)
        misses = [q["id"] for q in pos if not set(q["expected"]) & set(self.top5(q))]
        self.assertLessEqual(len(misses), 1, misses)

    def test_fixture_mismatch_recall_at_5(self):
        mm = [q for q in fx.QUESTIONS if q["mismatch"]]
        self.assertEqual(len(mm), 5)
        misses = [q["id"] for q in mm if not set(q["expected"]) & set(self.top5(q))]
        self.assertLessEqual(len(misses), 1, misses)

    def test_fixture_negatives_weak(self):
        neg = [q for q in fx.QUESTIONS if not q["expected"]]
        self.assertEqual(len(neg), 4)
        strong = [q["id"] for q in neg if sl.search(self.root, q["query"]).result != "weak"]
        self.assertEqual(strong, [])


if __name__ == "__main__":
    unittest.main()
