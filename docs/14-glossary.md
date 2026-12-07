# 14 · Glossary

| Term | Meaning |
|---|---|
| **Admission test** | the four yes/no questions a finding must pass to be filed ([04](04-filing-and-verify.md)) |
| **Audit (independent)** | a separate agent, without the filer's notes, opens the source of every new or changed finding and answers `match` / `differs` / `unreachable` |
| **Break-even E\*** | the dollar cost of a wrong answer above which a more accurate, more expensive strategy wins |
| **Carry-over** | tokens pulled into a session are re-read on every later step; why in-session reads cost more than their size |
| **Category (desk category)** | a sub-folder of a project folder holding ≥ 2 subjects of one kind; one level only |
| **Checker** | `check_library.py`: structural items C1–C11 (fail) and W1–W5 (warn) |
| **Consult** | the read path: INDEX or `lookup`, ≤ 2 subjects, check status and date, cite |
| **Desk** | one folder per area of work, with its own instructions, rules, skills and state |
| **Event-triggered review** | re-checking a subject when the event that changes it happens, instead of on a calendar |
| **Family** | subjects sharing a slug prefix (`bench-`), grouped by kind |
| **Filing** | the write path: admission → sweep → snapshot → write → INDEX → LOG → checker → audit |
| **Flag** | a one-line LOG entry any reader may add when something looks stale or wrong |
| **INDEX** | one table row per subject, under one heading per folder |
| **Inbox note** | a file one thread leaves for another, with `From / Status / Stale after / Ask` |
| **Latch** | search-first, once on, stays on even if the INDEX shrinks |
| **LOG** | append-only record of every change and how it was verified |
| **Open** | the section of a subject that lists what is unresolved or unverified |
| **Placement** | the rule that picks a subject's folder by who mainly uses it |
| **Prune (INDEX prune)** | a reviewed pass that rewrites stale scope lines, merges narrow subjects, and proposes families or categories; never drops a row to save space |
| **Prune budget** | the INDEX size (lines or bytes) above which the checker asks for a prune; a trigger, not a cap |
| **`review_by`** | the date by which a subject must be re-checked; past it, readers say "due for re-check" |
| **Road sign** | a short `CLAUDE.md` or README that tells an agent which thread or file comes next |
| **Router** | the manager thread of a desk: plan, thread map, handoffs |
| **Search-first** | lookup prints the top 5 INDEX rows instead of the reader reading INDEX whole |
| **Snapshot / compare** | hash every library file before writing; afterwards only the named files may differ |
| **STALE** | `_archive/STALE.md`: superseded claims, verbatim, with the reason |
| **Status** | `verified`, `partly-verified` or `unverified` |
| **Stale sweep** | the check for out-of-date findings that opens every update |
| **Subject** | one markdown file on one general topic, ≤ 12 KB |
| **Thread** | one long-lived agent session role inside a desk |
