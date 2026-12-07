# tools/factstone_config.py

Last verified: 2026-12-06 against v0.1, the first public version.

## Purpose
One place for every setting a library may change, so the tools hold no library-specific values (D34 in
[13](../13-decisions.md)).

## How it works
- `load_config(root)` returns the built-in `DEFAULT` when `<root>/factstone.toml` does not exist, else parses it with
  `tomllib`. Missing keys keep their defaults.
- Unknown sections or keys, wrong types, values under 1, unknown choices, empty path markers and bad dates raise
  `ConfigError`, so a typo never falls back silently.
- Path markers are normalised like the checked text (`norm_path_text`: lowercase, `\` and `/` alike, `/c/` read as `c:/`).

| Section | Key | Default | Used by |
|---|---|---|---|
| `[limits]` | `subject_max_bytes` | 12000 | C5 |
| | `index_prune_lines`, `index_prune_bytes` | 120, 12000 | W3, search-first auto |
| | `family_default` | [10, 3000] | W2 |
| | `families` (table) | none | W2, declared wider families |
| | `category_min_subjects` | 2 | C11 |
| `[exclusions]` | `path_markers` | [] | C7 |
| `[log]` | `verify_from`, `change_from` | unset (every line checked) | C10 (D35) |
| | `purge_approver` | "owner" | C10 |
| `[search]` | `search_first` | "auto" | lookup, W5 |
| | `subjects_threshold` | 120 | search-first auto |
| | `auto_rule` | "count_or_w3" | search-first auto |

## Connects to
Imported by `check_library.py` (and through it by the other tools). Template: `templates/factstone.toml`.

## Tests
`tools/test_factstone_config.py` (parsing, errors, the template equals the defaults, README mirrors, and a hygiene
check that the shipped tools hold no hard-coded dates or machine paths).

## Not verified
- TOML files written by other tools with unusual encodings beyond UTF-8 with or without a BOM.
