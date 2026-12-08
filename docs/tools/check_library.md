# tools/check_library.py

Last verified: 2026-12-08 against 2084aba (branch fix/prepublish-nits, dates rewritten in UTC; the code this doc describes is unchanged after it).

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
  imports this module). It says nothing when `search_first` is not `auto` or `search_library` cannot be imported.
- W5 and the LOG (`latch_due`): when auto would be off now, W5 still fires if `LOG.md` shows an INDEX prune, because a
  prune can hide the W3 that should have latched the switch. Today the code reads the LOG like this:
  - The **rollout line** is the first LOG line that contains the text `search_library` anywhere (any field, case
    sensitive). It is not checked to be a particular action or field.
  - A **prune line** is any line after the rollout line that contains the text `INDEX prune` anywhere (case sensitive).
    The first one found triggers W5, which quotes its date.
  - With no rollout line, every prune line in the LOG counts.
  So a line that only mentions `search_library` in a note, before the real rollout, moves the starting point earlier,
  and a note that only mentions `INDEX prune` counts as a prune. Tests: `test_W5_*` in `tools/test_check_library.py`.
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
