<!-- A synthetic demo library for Factstone. The subjects summarise public documentation; read the source before relying on them. -->
# Demo library — format and who may write

A store of **prior research on general subjects**, kept as context for any thread. It is not a substitute for doing
research, and nothing here is a rule or an instruction.

## Files
| File | What | Who reads it |
|---|---|---|
| `INDEX.md` | one row per subject, under one heading per folder, sorted by slug; no size cap (prune budget below) | any thread, via the skill |
| `<folder>/<slug>.md` | one subject per file, ≤ 12 KB | only the subjects a question needs |
| `LOG.md` | append-only, one line per change, newest at the bottom | filing threads |
| `_archive/STALE.md` | claims cut from subjects because newer evidence contradicts them, verbatim | grep only, during a review |
| `factstone.toml` | library settings: limits, excluded paths (C7), LOG cutoffs, the search-first switch | filing threads |
| `../../tools/check_library.py` | structure check (C1–C11 fail, W1–W5 warn); run after every filing | — |
| `../../tools/snapshot_library.py` | `save` / `compare` around a filing | filing threads |
| `../../tools/search_library.py` | read-only `lookup`, `search`, `section`, `mode` | any thread, via the skill |

## Folders and placement
The checker reads this table. A subject outside a listed folder fails; an empty listed folder is fine.
| Folder | Kind | Holds |
|---|---|---|
| `Shared-Topics/` | subject matter | subjects several projects use |
| `Project-A/` | desk | subjects only the (fictional) project A uses |
- A subject one project uses goes in that project's folder; one that several use goes in a subject-matter folder.
  A folder says who mainly uses a subject, not who owns it.
- A new top-level folder needs the owner's OK; it is added here in the same filing.
- Desk categories (`<Project>/<Category>/`, Kind `desk category`): one level, at least two subjects, independently reviewed.

## Subject file header (required)
```
---
subject: <same as file name>
status: verified | partly-verified | unverified
last_verified: YYYY-MM-DD
review_by: YYYY-MM-DD        # default +3 months; +2 for fast-moving subjects
sources:
  - <URL or absolute local path>
---
```
Body: **Summary** · **Why it matters** · **Evidence level** · findings, each with source and date · **Open**.

## Subject families
| Family | Holds |
|---|---|
| one-off | a subject with no family yet (every demo subject) |
New family only when a second subject of the same kind needs it.

## Limits (mirrored from `factstone.toml`; a unit test checks the template)
- Subject size: 12,000 bytes (C5).
- Family: 10 subjects or 3,000 INDEX bytes (W2, warning).
- INDEX prune budget: 120 lines or 12,000 bytes (W3, warning; a trigger, not a cap).
- Search-first: `auto` (on at 120 subjects or W3, then latched `on`; W5 says when).

## Who may write
- Filing only through the filing procedure.
- Any thread may append one `flag` line to `LOG.md`. Nothing else.
- Nothing here edits a project's own files.

## Never filed here
- Material from threads that must stay independent (in this demo: a fictional `audit-team` thread; its path is blocked by C7 in `factstone.toml`) and their notes.
- Regulated or personal data (for example health or financial records about people); credentials, keys, tokens,
  account numbers.
- Legal conclusions (record only that a legal question exists).
