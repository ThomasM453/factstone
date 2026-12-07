# 03 · Library format

Everything is plain markdown. The checker enforces the parts marked **(C)**; warnings are marked **(W)**.
Item ids (C1–C11, W1–W5) are listed at the end.

## Files

```
library/
  README.md            format, folders table, families table, limits, who may write, never-filed list
  INDEX.md             one row per subject, under one heading per folder
  LOG.md               append-only, one line per change, newest at the bottom
  _archive/STALE.md    claims cut from subjects, verbatim, with the reason
  <folder>/<slug>.md   subjects (only in folders the README lists)
  factstone.toml       optional settings: limits, excluded paths, LOG cutoffs, search-first switch
tools/                 checker, snapshot, search (in this repository; read-only except snapshot's temp file)
```

## Subject file

```markdown
---
subject: sqlite-wal-mode            # = the file name (C4), lowercase-hyphen slug (C9)
status: partly-verified             # verified | partly-verified | unverified (C4)
last_verified: 2026-01-15
review_by: 2026-04-15               # default last_verified + 3 months; +2 for fast-moving subjects
sources:                            # at least one (C4)
  - https://www.sqlite.org/wal.html
---

## Summary
3–5 lines: what is currently believed, and how sure.

**Why it matters:** one line.
**Evidence level:** e.g. "official docs, read at source; one local measurement".

## Findings
- Finding text. (source: <URL or path>, <date>)

## Open
- What is unresolved, unverified or contradicted.
```

- At most **12 KB** per subject (C5). Over that, split it ([05](05-growth.md)).
- **Status meanings.** `verified`: checked at primary sources. `partly-verified`: some read at source, the rest second-hand
  or from a single run. `unverified`: a draft, search-result summaries, or model output not yet checked. A reader treats
  `unverified` as leads only and says so.
- **Every finding names a source and a date.** An unsourced finding is marked `[unverified]` or left out.
- **A Summary** is expected (W4 if missing): search and section reads use it.
- A full example: [`templates/example-subject.md`](../templates/example-subject.md).

## INDEX

```markdown
## Shared-Topics
| Subject | What it covers | Status | Last verified |
|---|---|---|---|
| [sqlite-wal-mode](Shared-Topics/sqlite-wal-mode.md) | SQLite write-ahead logging: concurrency, checkpoints, limits | partly-verified | 2026-01-15 |
```

- One heading per folder; rows sorted by slug within each heading.
- **Exactly one row per subject (C2, C6)**; every link resolves (C3). Spaces in folder names are written `%20`.
- The scope line ("What it covers") must let a reader decide whether to open the file, in one line.
- INDEX has **no size cap**. Above a prune budget the checker warns (W3) and the next filing runs an INDEX prune ([05](05-growth.md)).

## LOG

```
- YYYY-MM-DD · action · subject · thread · note [· change: minor|status|text-out] · verified: <how>
```

- Actions: `created`, `updated`, `superseded`, `purged`, `flag`, `reviewed` (C8). Dates never go backwards (C8).
- Every `created` / `updated` / `superseded` / `purged` line ends with `verified: <how>` (C10), for example
  `verified: snapshot + checker` or `verified: snapshot + checker + audit (4 match / 1 fixed / 0 unverified)`.
- An `updated` line names the **kind of change** just before `verified:` (C10):
  - `minor`: findings added or reworded in place; status unchanged or lowered; nothing left the subject;
  - `status`: status raised;
  - `text-out`: text left the subject (superseded, moved, merged, split, cut to STALE);
  - kinds combine with `+` (`status+text-out`).
- Every kind except `minor`, and every `created` and `superseded` line, must name an **audit** (C10).
- `purged` lines name the owner's OK.
- Any thread may append a `flag` line ("this looks stale; newer source X"). A later filing answers it with a `reviewed` line.

Example lines (synthetic):

```
- 2026-01-15 · created · sqlite-wal-mode · research · from the storage spike; stale sweep: n/a · verified: snapshot + checker + audit (5 match / 0 fixed / 0 unverified)
- 2026-02-02 · flag · sqlite-wal-mode · build · checkpoint default may differ in newer release; see release notes
- 2026-02-10 · updated · sqlite-wal-mode · research · answered 2026-02-02 flag; old default to STALE · change: text-out · verified: snapshot + checker + audit (1 match / 0 fixed / 0 unverified)
- 2026-02-10 · reviewed · sqlite-wal-mode · research · 2026-02-02 flag resolved
```

## STALE archive

`_archive/STALE.md` receives every claim cut from a subject because newer evidence contradicts it. Each entry: id, subject
and heading it came from, date and thread, reason ("superseded by <source, date>"), and the **original text verbatim**.
It is append-only. It is grep-searched during reviews, never read whole and never loaded by default. Purging an entry
needs the owner's OK and a `purged` LOG line. Header template: [`templates/STALE.md`](../templates/STALE.md).

## Folders table (in the library README)

| Folder | Kind | Holds |
|---|---|---|
| `Shared-Topics/` | subject matter | subjects several projects use |
| `Project-A/` | desk | subjects only project A uses |
| `Project-A/Benchmarks/` | desk category | two or more benchmark subjects project A uses |

The checker reads this table (C11). Growth rules: [05](05-growth.md).

## Checker items

| Id | Checks | Kind |
|---|---|---|
| C1 | `README.md`, `INDEX.md`, `LOG.md` exist | fail |
| C2 | every subject file is linked from INDEX | fail |
| C3 | every INDEX link resolves to a subject file | fail |
| C4 | every subject has the header: `subject` (= file name), `status`, `last_verified`, `review_by`, ≥ 1 source | fail |
| C5 | no subject over the size limit | fail |
| C6 | exactly one INDEX row per subject | fail |
| C7 | no subject or INDEX line cites an excluded path (`[exclusions] path_markers` in `factstone.toml`) | fail |
| C8 | LOG lines: real date, known action, dates in order | fail |
| C9 | file names are lowercase-hyphen slugs | fail |
| C10 | filing LOG lines carry `change:` and `verified:` as required, with an audit where required | fail |
| C11 | every listed folder exists, at most two levels deep; second-level folders are desk categories with ≥ 2 subjects or owner-approved sub-folders; no subject outside a listed folder | fail |
| W1 | `review_by` has passed: re-check before relying on it | warning |
| W2 | a family is over its limit (subjects or INDEX bytes) | warning |
| W3 | INDEX over its prune budget | warning |
| W4 | a subject has no Summary | warning |
| W5 | the search-first switch is due to be latched on | warning |

Warnings never stop a filing; they appear in the filer's report.
