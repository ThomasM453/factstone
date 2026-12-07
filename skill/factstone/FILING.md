# Filing into the library

The only way anything enters or changes the library at `{{LIBRARY_PATH}}`. Full rationale: the Factstone docs,
`docs/04-filing-and-verify.md` and `docs/05-growth.md`. Tools (Python 3.11+, standard library only):

```
CHECK    = {{PYTHON}} {{TOOLS_PATH}}/check_library.py {{LIBRARY_PATH}}
SNAPSHOT = {{PYTHON}} {{TOOLS_PATH}}/snapshot_library.py
```

## 1. Admission: all four must be yes
| # | Question | No means |
|---|---|---|
| Q1 | About the world, not the project? (a fact, method, measurement or published guidance; not a plan, state or decision) | it stays in the project |
| Q2 | Still true and useful if the project closed tomorrow? | it stays |
| Q3 | Do the findings name a source (path or URL) and a date? | it stays |
| Q4 | Not on the never-filed list: {{NEVER_FILED}}? | never filed |

In doubt, don't file: say which question was unclear.

## 2. Steps
1. **Find the home.** Read `INDEX.md`. Update an existing subject if one covers this; create one only if none fits.
   Choose the folder by the README's placement rule. Check whether the slug starts a family.
2. **Stale sweep**, before writing: for this subject and any whose INDEX row overlaps it, look for a passed
   `review_by`, open `flag` lines with no later `reviewed` line, findings the new material contradicts, and findings
   still `[unverified]` that the new material can check. Targeted greps, not a bulk read.
3. **Snapshot** before the first write: `SNAPSHOT save --root {{LIBRARY_PATH}}` (prints the snapshot path; it is
   written outside the library).
4. **Write** the subject (≤ the README's size limit): header, a refreshed Summary, Why it matters, Evidence level,
   findings each with a source and date, Open. Summarise and link; never copy a whole source.
5. **Supersede**: cut every stale or contradicted finding verbatim into `_archive/STALE.md` with
   "superseded by <source, date>". Nothing is deleted.
6. **Dates**: `last_verified` = today only if you actually checked; set `review_by` (+3 months, +2 for fast-moving).
7. **INDEX row**: one row per subject (scope, status, date), sorted by slug under its folder heading.
8. **LOG line**: `- YYYY-MM-DD · created|updated|superseded · <subject> · <thread> · <note with the sweep result>
   [· change: minor|status|text-out] · verified: <how>`. Answer resolved `flag` lines with a `reviewed` line.
9. **Compare**: `SNAPSHOT compare <snapshot> --root {{LIBRARY_PATH}} --diff --expect <each subject path you changed>`.
   PASS = only those subjects plus INDEX, LOG (append-only) and STALE (append-only) differ. Read the diff; explain or
   fix every `WARN` line.
10. **Audit**, required when you create a subject, raise a status or take text out of a subject: a separate agent that
    did not write the change gets only the subject path(s), the snapshot path and this brief: *run the compare with
    `--diff`; for every added or changed finding, open the source it cites and return one line: `match` /
    `differs: <what the source says>` / `unreachable`; for removed text, confirm it is verbatim at its destination;
    read nothing on the never-filed list; edit nothing.* Fix each `differs` (correct it, mark it `[unverified]`, or cut
    it to STALE) and re-audit only the changed lines; two rounds at most. `unreachable` never raises a status.
11. **Record** the outcome in the LOG line's last field: `verified: snapshot + checker` or
    `verified: snapshot + checker + audit (<n> match / <n> fixed / <n> unverified)`.
12. **Check**: run `CHECK`. Fix every FAIL. Report W1 as a re-check list; W2 → propose a family or category change;
    W3 → run an INDEX prune; W5 → set `search_first = "on"` under `[search]` in `{{LIBRARY_PATH}}/factstone.toml` and
    the README Limits line, then run the compare again with `--expect factstone.toml README.md` (plus your subject
    paths) and the checker again.
13. **Report** in a few lines: what was filed, its status, the sweep result, and how it was verified.

## Who may write
- Filing threads, only through this procedure. Purges and new top-level folders need {{OWNER}}'s OK, named in the LOG.
- Any thread: one `flag` line in the LOG. Nothing else.
