# 10 · Limits: when not to use it

## Don't use it when

- **The value changes faster than you can re-check it.** A price, a fee, a queue length, today's status. Store where and
  how to check instead ([08](08-use-cases.md), case C).
- **You need the current answer every time and a wrong one is expensive.** Re-research, or use the hybrid.
- **You want automatic memory.** Nothing is filed as a side effect; someone has to decide a task is finished research.
- **You have one short project.** The write path costs more than it saves if the research is read twice.
- **You read a fact only a handful of times a year.** At measured filing costs a subject needs roughly 40–55 uses a year (more in the first year)
  to beat re-research on tokens; below that it wins only on accuracy, if at all ([07](07-cost-model.md)).
- **You need access control between readers.** Every reader sees everything.
- **Several agents file at the same time.** Filing assumes one filer; concurrent filings will conflict.

## Honest weaknesses

| Weakness | Effect | What helps |
|---|---|---|
| Judgment is not enforced by code | admission, honest status and whether the audit happened depend on the model following the procedure | human review of diffs; roadmap: agent-vs-person marks |
| Filing is heavy | about $2.4–3.2 per filing session at API prices (two measured sessions on a top-tier model, research included), plus an audit agent | file subjects you will read often; below roughly 40–55 uses a year at measured filing costs, filing can cost more tokens than it saves (estimate) |
| Staleness | a stored answer can be wrong between a change and the next re-check | the stale sweep on every new filing; event-triggered re-checks; pointer + check for fast values |
| Reading the whole INDEX doesn't scale | lookup cost grows with every subject | search-first from about 120 subjects ([06](06-search-and-scaling.md)) |
| Single-owner governance | some decisions (new top-level folder, raising limits, purging) need one person | fine for a person or a small team; a larger team needs its own review rule |
| The cost model is uncalibrated | error rates are assumed | treat [07](07-cost-model.md) as reasoning, not a promise |
| Keyword search only | synonyms the stemmer doesn't know are missed | the fallback asks the reader for different wording; INDEX whole on a weak result |
| Small test set | search recall was measured on one library of 57 subjects | measure on yours |

## Common misuses

- Loading the library into every session (a `CLAUDE.md` read list, an `@`-import, memory). It defeats the purpose.
- Filing project state ("the plan for Tuesday") because it was researched.
- Raising a status without the audit.
- Treating a `verified` subject as proof. It is context; re-check the finding a decision rests on.
