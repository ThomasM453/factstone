# 04 · Filing and Verify

Filing is the only way anything enters or changes the library. It is deliberately heavy. Its job is to make each line
trustworthy enough that later readers don't have to redo the work.

**When:** at the end of a research task (a standing rule in the workspace says so), or when the person asks to file.

## Admission: all four must be yes

| # | Question | No means |
|---|---|---|
| Q1 | **About the world, not the project?** A fact, method, measurement or published guidance, not a plan, schedule, state, decision or data. | it stays in the project |
| Q2 | **Survives the project?** Still true and useful if the project closed tomorrow. | stays |
| Q3 | **Carries its own sources?** The findings that make it a subject name a path or URL and a date. | stays (a subject is never made from unsourced text) |
| Q4 | **Not excluded?** See the never-filed list below. | never filed |

Tie-breaks: done for one project but reusable → file only the general facts (the project report becomes the first
source) · measured on your own machine → general, if someone else could use the measurement · half project, half world →
file only the world half · **in doubt → don't file**, say which question was unclear; a later filing can promote it.

A lesson from practice: a fact check done *inside* a plan (one claim, checked for one decision) is usually not a research
task and is not filed. File when there is a reusable subject, not after every lookup.

### Never filed

- Material written by or taken from threads that must stay independent (for example an audit or review thread) and their notes.
- Regulated or personal data (for example health or financial records about people); credentials, keys, tokens,
  account numbers.
- Legal conclusions (record only that a legal question exists).

Make this list your own in the library README. The checker can block known paths (C7); paraphrased material with no path
is stopped only by the procedure. See [09](09-security.md).

## The steps

1. **Find the home.** Read INDEX. If a subject already covers this, update it; create a new one only if none fits.
   Choose the folder by placement ([05](05-growth.md)). Check whether the slug starts a family.
2. **Stale sweep** (every update, before writing). For this subject and any whose INDEX row overlaps it, look for:
   a `review_by` already past · open `flag` lines with no later `reviewed` line · findings the new material contradicts,
   or that are older and cover the same point · findings with no source or date, or still `[unverified]`, that the new
   material can now check. Use targeted greps, not a bulk read. Keep a list: found / will change / can't resolve (→ **Open**).
3. **Snapshot** before the first write (Verify 1).
4. **Write** the subject (≤ 12 KB): header, a refreshed Summary, Why it matters, Evidence level, findings each with a
   source and date, Open. Summarise and link; never copy a whole source.
5. **Supersede.** Every stale or contradicted finding: cut the old text verbatim into `_archive/STALE.md` with
   "superseded by <source, date>"; keep only the current claim in the subject. Nothing is deleted.
6. **Dates.** Set `last_verified` to today only if you actually checked; set `review_by`; add new sources.
7. **INDEX row:** update the subject's one row (scope, status, date).
8. **LOG line** with the sweep result, the `change:` kind and `verified:` ([03](03-library-format.md)). Mark resolved `flag` lines with a `reviewed` line.
9. **Compare** against the snapshot, naming the files you changed (Verify 2).
10. **Audit**, when the filing creates a subject, raises a status or takes text out of a subject (Verify 3).
11. **Record** the outcome in the LOG line's `verified:` field (Verify 4).
12. **Run the checker.** Fix every FAIL. Report W1 as a re-check list. W2 → families; W3 → INDEX prune ([05](05-growth.md)).
    If the search tool is installed and its switch is due (W5), latch it and run the compare and the checker again
    ([06](06-search-and-scaling.md)).
13. **Report** in a few lines: what was filed, its status, the sweep result ("stale sweep: nothing found" if nothing),
    and how it was verified.

The skill's `FILING.md` gives the same thirteen steps with the exact commands.

## Verify: every filing

1. **Snapshot** before the first write: SHA-256 and text of every library file, saved to a temp folder outside the library.
   Lost or skipped snapshot → the audit becomes mandatory whatever the change.
2. **Compare** after writing, naming the files you meant to change (`compare <snapshot> --diff --expect <paths>`).
   PASS = only those subjects plus INDEX, LOG (append-only) and STALE (append-only) differ; every other file is
   byte-identical. Read the diff: every changed line is *added* (with source and date), *changed* (old text now in
   STALE) or *removed* (now verbatim in STALE or in its new home). When text leaves a subject, grep a distinctive phrase
   at its destination, grep for links to the old heading, and leave a pointer line there (`See also: … → <slug>`) if
   anything links to it. The compare's warnings are part of the result: `untracked` (a file the snapshot cannot see) and
   `expected but unchanged` (a file you named but did not touch) are each explained in the report, or fixed.
3. **Independent audit**, required when a filing **creates a subject, raises a status, or takes text out of a subject**.
   A separate agent (a cheaper model is fine) that did not write the change gets only the subject path(s), the snapshot
   path and this brief: *run the compare with `--diff`; for every added or changed finding, open the source it cites and
   return one line: `match` / `differs: <what the source says>` / `unreachable`; for removed text, confirm it is verbatim
   at its destination; read no folder on the never-filed list; edit nothing.* It never sees the filer's notes or reasoning. The filer fixes each `differs`
   (correct it, mark it `[unverified]`, or cut it to STALE), compares again and re-audits only the changed lines.
   Two rounds at most; then the finding stays `[unverified]` in Open. `unreachable` never raises a status.
4. **Record** the outcome in the LOG line: `verified: snapshot + checker` or
   `verified: snapshot + checker + audit (<n> match / <n> fixed / <n> unverified)`. A wrong `change:` kind is a false
   record, like a false `verified:`.

## Who may write

- Filing threads, only through this procedure.
- Any thread: one `flag` line in the LOG. Nothing else.
- Nobody edits a project's own files from the library: it summarises and links; it never moves or rewrites sources.

## What is enforced by code, and what is not

| Enforced by the checker / tools | Enforced only by the procedure |
|---|---|
| file structure, header fields, links, slugs | whether something passes admission |
| one INDEX row per subject | whether the status is honest |
| LOG grammar, date order, `change:` / `verified:` fields | keeping paraphrased excluded material out |
| folder depth, category minimum | whether the audit really happened as logged |
| byte-identical compare outside the named files | whether the auditor really opened each source |

If you need stronger guarantees on the right column, see the roadmap items for agent-vs-person verification marks and
source hashes ([15](15-roadmap.md)).

## Cost

A filing session with an audit is not cheap: about $2.4–3.2 per session at API prices, measured on two sessions that ran on a top-tier model, included the research itself and filed several files each (about $1.6 repriced to a mid-tier model; derived, not measured). In the cost model it is
small next to the reads when a subject is used often; for a subject used fewer than roughly 40–55 times a year at measured filing costs (more in the first year; about 25 at mid-tier prices) it can decide
the token comparison (an estimate; [07](07-cost-model.md)), because a
subject is read far more often than it is filed.
