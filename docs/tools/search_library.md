# tools/search_library.py

Last verified: 2026-12-06 against v0.1, the first public version.

## Purpose
Read-only lookup for agents: `lookup` (search-first), `search` (keyword fallback), `section` (part of one subject) and
`mode` (is search-first on, and why). Why it exists and what was measured: [06](../06-search-and-scaling.md).

## How it works
- Builds an index in memory on every call: each subject's slug, INDEX scope, title, headings, Summary, frontmatter and
  body become token fields (lowercase, stop words dropped, a small suffix stemmer).
- Ranks with a BM25-style score, weighted by field (`FIELD_WEIGHTS`). A result is `weak` when a query word is in no
  subject, coverage is under half, fewer than two words match, or nothing matched a high-weight field.
- `lookup` prints the top 5 INDEX rows only when search-first is on and the result is strong; otherwise it tells the
  reader to read `INDEX.md` with its file-read tool. It never prints INDEX itself (some shells cut long output).
- `section` keeps the frontmatter, preamble, Summary and Open, adds the best-matching sections, and falls back to the
  whole file when that is safer (the last line says why).

## Connects to
- `check_library.py` for parsing (folders, links, frontmatter, Summary and Open headings) and `load_config`.
- `check_library.py` calls `mode_state` for W5.

## Settings
`[search]` (`search_first`, `subjects_threshold`, `auto_rule`) and the prune budget in `[limits]`. The ranking
constants (`TOP_K`, weights, thresholds) are part of the tool, not library settings.

## Command
`python -B tools/search_library.py [--root <library>] mode | lookup "<words>" | search "<words>" | section <path|slug> --query "<words>"`
(`--root` defaults to the current folder; `--json` on any command). Exit 0 on any result, 2 on errors.

## Tests
`tools/test_search_library.py` on the generated library in `tools/fixture_library.py` (24 subjects, 24 questions);
run `python -m unittest discover -s tools -p "test_*.py"`.

## Not verified
- Recall on real libraries other than the one measured in [06](../06-search-and-scaling.md); the fixture's questions
  were written with its INDEX in view.
- Non-English text beyond the fixture's few non-ASCII words (the stemmer is English-only).
