# 06 · Search and the scaling path

At small sizes, the best lookup is the simplest: read the whole INDEX, pick at most two subjects. INDEX grows by about one
row per subject, and every byte of it is re-read on every later step of the session. So reading it whole stops scaling as
the library grows: the search-first switch is set at about 120 subjects, and at about 140 subjects INDEX passes the
~30,000-character limit at which some agent shells cut command output. The search tool is the answer, switched on in stages.

## The scaling path

| Library size | Lookup | Why |
|---|---|---|
| small (tens of subjects) | read INDEX whole, open ≤ 2 subjects | cheapest and most robust; the reader sees every row |
| any size, on an INDEX miss | **fallback search**: keyword search over subjects with different wording | finds subjects whose INDEX row uses other words |
| about **120 subjects**, or the first time INDEX goes over its prune budget (W3) | **search-first**: the tool prints only the top 5 INDEX rows; INDEX is read whole only when the result is weak | INDEX read cost mostly stops growing; a weak result still reads INDEX whole (4 of 52 test questions) |

The switch is a **latch**: once search-first turns on, a later INDEX prune that shrinks INDEX never turns it off again.
The checker warns (W5) when the latch is due, and the filer sets it as a reviewed one-line change: `search_first = "on"`
under `[search]` in the library's `factstone.toml` (and the README Limits line). The thresholds live there too.

## The tool

`tools/search_library.py`, standard-library Python 3.11+, read-only, no index on disk (it rebuilds in memory on each
call). Run it as `python -B tools/search_library.py --root <library> <command>`.

| Command | Does |
|---|---|
| `lookup "<3–6 keywords>"` | line 1 says `result: top5`, `index` or `weak → index`. `top5`: up to 5 INDEX rows, each with the words it `matched`. Otherwise: one line telling the reader to read `INDEX.md` with its file-read tool (INDEX is never printed through the shell, whose output may be cut). |
| `search "<other wording>"` | the fallback, ranked by a BM25-style score over slug, scope, title, headings, Summary and body |
| `section <path> --query "<keywords>"` | optional: frontmatter, Summary and Open always, plus the best-matching sections; the rest listed as not shown |
| `mode` | prints whether search-first is on and why |

**"Strong" only means the words match.** A result is marked weak when any query word appears in no subject, when coverage
is low, or when nothing matched a high-weight field. Even so, a strong hit can be about the wrong thing (a row about one
platform for a question about another). The consult skill therefore tells the reader to use a row only if it is about
the specific thing the question names.

The consult steps, in short: run `lookup` → pick ≤ 2 rows that fit, or read INDEX whole when told to → if nothing fits,
one `search` with different words → otherwise say "no prior research on X" → read each picked subject whole → check its
status and `review_by` → cite it. Any tool failure (non-zero exit, `error:` line, a refused shell) → read INDEX whole and
say so.

## What was measured

On one real library of 57 subjects, with 52 test questions that have an answer in the library (13 of them worded
differently from the INDEX row) and 6 that don't. Token counts are a bytes ÷ 4 proxy, ±30%.

| Lookup method | Found the right subject | Unanswerable questions correctly left unmatched |
|---|---|---|
| read INDEX whole (agent) | 52 / 52 | 6 / 6 |
| search-first + fallback (agent) | 52 / 52 | 6 / 6 |
| fallback only (agent) | 52 / 52 | 5 / 6 on the first run; 6 / 6 on a rerun whose search came back weak, so the revised wording was not exercised there |
| tool alone, top 5 | 52 / 52 | 6 / 6 marked weak |

The revised "specific thing" wording was then tested by a blind reader on 12 off-library probes: all 12 correctly answered
"no prior research".

All methods hit the ceiling, so at this size recall cannot rank them; only cost can. The test queries were written with
the INDEX in view, which makes the tool's own recall optimistic.

| Tokens per lookup (median; INDEX or lookup output + the subject read) | ≈ tokens | vs reading INDEX whole |
|---|---|---|
| read INDEX whole + whole subject | ~5,200 | — |
| fallback on a miss (search-first off) | ~5,200 | about +1% (one extra line of tool output) |
| search-first on, whole subject | ~2,500 | about −51% |
| search-first on, with optional section reads | ~1,900 | about −64% |

What the fallback buys at small sizes is a second chance on a miss, not fewer tokens. The saving comes from search-first,
and it grows with the library because the INDEX keeps growing and the top-5 output does not.

## Tried and not adopted

- **Section reads by default.** On the test library the section output was the whole file for about half the questions
  (the subjects are already short), and the median saving was about zero. A missed caveat costs more than that, so the
  reader reads the picked subject whole; `section` is optional for subjects over about 8 KB.
- **A small-model helper** that reads INDEX and returns only paths. It matched search-first on recall, but the helper agents used
  about 75k tokens per 20-question batch, almost all fixed overhead, to save about 3k main-thread tokens per lookup.
  Per-call cost was not measured. Not adopted.

## Known issues

- A bold paragraph that happens to start with "Open…" can be mistaken for the Open block. Fix planned: accept only the
  exact forms `## Open` or `**Open:**`, last match wins ([15](15-roadmap.md)).
- The latch-due warning detects an INDEX prune by a substring match on the LOG, so it may say "latch due" early.
- The stemmer is deliberately light: rate/rated, make/making, use/used don't match.
- Not timed formally on libraries much larger than 57 subjects.
