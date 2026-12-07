# tools/check_library.py

Last verified: 2026-12-06 against v0.1, the first public version.

## Purpose
The structure checker. It answers "is this library well formed?" after every filing: items C1–C11 fail the run,
warnings W1–W5 never do. It checks structure only; whether a status is honest or an audit really happened is left to
the procedure ([04](../04-filing-and-verify.md)).

## How it works
- Reads `README.md`'s folder table to find the subject folders (`subject_folders`, `valid_folders`); a subject is a
  `*.md` directly inside a listed folder.
- Reads `INDEX.md` links (`link_paths`), each subject's frontmatter (`parse_frontmatter`) and `LOG.md` lines, and fills a
  `Report` of `(item, ok, detail)` rows plus `(warning, text)` pairs.
- W5 asks `search_library.mode_state` whether search-first would be on (imported lazily, because `search_library`
  imports this module).
- Item definitions: the module docstring and [03](../03-library-format.md).

## Connects to
- `factstone_config.py` for every setting (`load_config`); an invalid `factstone.toml` raises `ConfigError` (exit 2).
- `search_library.py` and `snapshot_library.py` import its parsers, so all three tools agree on what a subject is.

## Settings
`[limits]`, `[exclusions]`, `[log]` and `[search]` in `factstone.toml`; defaults and meanings in
[`factstone_config.md`](factstone_config.md) and `templates/factstone.toml`.

## Command
`python tools/check_library.py [library]` (default: the current folder). Exit 0 pass, 1 fail, 2 missing folder or bad config.

## Tests
`tools/test_check_library.py`; run `python -m unittest discover -s tools -p "test_*.py"`.

## Not verified
- Behaviour on libraries with thousands of subjects (speed was not measured).
