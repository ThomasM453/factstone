# 07 · Cost model and savings

**Everything on this page is an estimate.** It comes from a spreadsheet-style model, reviewed by an independent auditor
agent, which found and corrected several errors; only the corrected figures are used here. The error probabilities are
**assumed, not measured**. Use this page to reason about *when* a library pays off, not to promise a saving.

## The short version

- **Price.** Looking a subject up costs about **25% of re-researching it** (range 17–78%; about $0.07 against $0.26 per use, estimate).
- **Correctness depends on what you compare against.** Against model memory, the library wins on correctness. Against
  re-research, it wins on price and **pays for that in staleness**: a stored answer can be out of date, a fresh one usually isn't.
- **Re-check on events and on new research, not on a calendar.** A check after a known event (a release, a major update)
  and the stale sweep that runs whenever new research on a subject is filed keep stored answers accurate; in case A, at one
  change every 2 years, removing either one raises the error rate by half or more.
- **It loses for fast-changing values.** For a value that changes every couple of months, store *where and how to check*,
  not the value.
- **Filing cost can decide the token comparison.** At a modelled $0.80 a filing it is small. At the costs measured on two
  real filing sessions ($2.4–3.2), a subject must be used roughly 40–55 times a year (more in the first year; about 25 at
  mid-tier prices) before the library is cheaper on tokens
  than re-research; below that it can still win on accuracy.

## Assumptions

| Input | Value | Basis |
|---|---|---|
| Prices | a mid-tier model at API list price: $2 / M input, $10 / M output, cache reads $0.10 / M, cache writes 1.25× input | list prices; read as relative weights if you are on a subscription |
| Library size | 60 subjects; INDEX ≈ 50 tokens a row; a subject ≈ 1,200–2,250 tokens | one real library; 60 is the model's base value (reason not recorded). The search test in [06](06-search-and-scaling.md) used a library of 57 subjects |
| Later steps in the session after a lookup | 15 | two sampled sessions (15–16 calls) |
| Session prefix | ~160k tokens | two sampled sessions |
| Share of later steps that rewrite the cache | 0–2% | bounded by the two samples (≤ ~5%) |
| One re-research run | 4 searches + 3 fetches by a sub-agent, ≈ $0.22 | modelled; measured sub-agents were cheaper |
| P(wrong), one un-audited research run | 8% | **assumed** |
| P(wrong), an audited filing | 2% | **assumed** |
| P(wrong), model memory on a niche fact | 60–90% by case | **assumed** |
| Staleness | changes arrive at random (Poisson) at rate λ per year; a stored answer is stale from the change until the next re-check | model |
| Token counts | bytes ÷ 4 | ±30% |

### Why a lookup costs more than its size

Text pulled into a session is **re-read on every later step** (from cache, but still paid). A 7k-token lookup read 15 more
times costs about 2–4 times its face value. A research sub-agent, by contrast, throws its working context away and hands
back only a short answer. That is why a lookup is about a quarter of a re-research, not a tiny fraction of it.

## Strategies compared

| Id | Strategy |
|---|---|
| S1 | Re-research on every use |
| S2 | Trust model memory |
| S3 | Factstone library: look up; re-checked by events and by new research |
| S4 | Alternatives: an always-loaded per-project note, RAG over notes, searching old transcripts |
| S5 | Hybrid: look up, then fetch the one source the entry names |

## Two numbers, never one

We publish **token cost** and **P(wrong)** separately. Adding them needs a dollar cost for acting on a wrong answer (E),
and E is different for every reader. Instead we give the **break-even E\***: the cost of a wrong answer above which the
more accurate, more expensive strategy wins. Place yourself.

> Errors from a stale entry are also *correlated* (wrong on every use until the next re-check); re-research errors are
> independent. Same average, more variance for the library.

## Results by case

The cases are told as stories in [08](08-use-cases.md). Figures are $ per subject per year, steady state, estimates.

### Case A: niche static facts (3 uses a week; facts change about once every 2–4 years)

How it stays fresh: the **stale sweep** runs whenever new research on the topic is filed (about 3 times a year), and a
**check after each known event** (such as a revised catalogue) is assumed to catch 70% of changes within days. The research that
triggers sweeps is assumed to happen anyway and is not charged; each sweep is assumed to catch the change.

| | Tokens $/yr | P(wrong) per use |
|---|---|---|
| S1 re-research | ~$40 | 8% |
| S2 model memory | ~$0.3 | ~60% |
| S3 library | ~$16 at $0.80 a filing; ~$19–21 at measured filing costs (~$22–25 in year 1) | ~4–6% |
| S5 hybrid | ~$33 | 2–8% |

- **At the assumed error rates** (audited entry 2%, fresh research 8%), with sweeps and event checks running, the library is
  cheaper than re-research **and** less often wrong. That holds only while audited entries stay below about 4% wrong, facts
  change less than about once every 14 months, and research on the topic is filed at least about once every 18 months and
  catches the change.
- **Both mechanisms matter.** At one change every 2 years: about 6% wrong with both; about 9% without sweeps; about 12%
  without event checks. With no event checks and only a yearly sweep or a 12-month calendar
  re-check, 17–21%, and re-research wins once a wrong answer costs more than about $1.3–1.9. (At one change every 4 years,
  dropping the sweeps alone keeps it under 8%.)
- Charging the triggering research to the library raises it to about $19–32 a year, still below re-research.
- Memory wins only if a wrong answer costs under about $0.20 ($0.40 if memory is right 70% of the time). The hybrid beats
  the library once a wrong answer costs more than about $3.2–6.4 at $0.80 a filing, or $2.5–5.3 at measured filing costs,
  and only if the fetched page rarely contradicts the stored entry.

### Case B: an engineer's own measured database benchmarks (1 use every 4 weeks, changes ~1× a year)

| | Total at E = $2 | P(wrong) per use |
|---|---|---|
| S1 re-measure every time | ~$14 | ~2% (a fresh measurement is accurate) |
| S4 always-loaded note (reviewed yearly, no audit) | ~$12 | ~42% |
| S3 library | ~$10 | ~13% |

- The library wins on cost, plus about **6.5 hours a year** of re-benchmarking (13 runs × 30 minutes) avoided, which is not in the dollars.
- Re-measuring wins only if a wrong number costs more than about **$4.3–4.6** (original and corrected base).
- On tokens alone, the library pays off above about **6 uses a year** (original base; direction only).

### Case C: a fee or vendor price that changes every ~2 months (1 use every 2 weeks)

| | Total at E = $20 | P(wrong) per use |
|---|---|---|
| S1 re-research | ~$48 | 8% |
| S3 plain library | ~$205 | **~38%** |
| S5 hybrid (entry says where and how to check; fetch it) | ~$20–51 | 2–8% |

- **The plain library is the worst choice.** It is stale more than a third of the time.
- On tokens alone, it would beat re-research only above about **28 uses a year** (original base; direction only).
- Store a **pointer plus a check recipe** (source, how to read it, change history), not the value. Whether the hybrid beats
  re-research depends on how often the fetched source must be trusted over the entry: anywhere from a clear win to a tie.

### Case F: version-pinned migration notes (3 subjects, 64 uses a year in upgrade waves)

| | Tokens $/yr, $0.80 a filing | at measured filing $2.4 / $3.2 | P(wrong) per use |
|---|---|---|---|
| S1 re-research | ~$17 | ~$17 | ~7.5% |
| S3 library | ~$15 | ~$25 / $30 | ~4% |
| S5 hybrid (pinned findings + fetch the current release page) | ~$18 | ~$24 / $27 | 3–8% |

- **Validity context makes it work.** A finding written "true for 4.x; removed in 5.0 (changelog, date)" does not go stale
  when 5.0 ships; the new version adds findings. Only "which version is current" changes, and that is stored as a pointer.
- **Without version pinning** (findings stored as "current behaviour"), the library is wrong about one time in eight to one
  in five, and re-research wins on both columns.
- **Filing cost decides the token column.** At $0.80 a filing the library is cheaper and less often wrong in steady state
  (slightly dearer in the first year: ~$18 against ~$17). At measured
  filing costs, re-research is cheaper on tokens and the library wins only on accuracy, once a failed upgrade costs more
  than about $3–5; the hybrid is then cheaper than the plain library, and also more accurate as long as the fetched page
  rarely has to override the stored entry (when it often does, the hybrid is about 8% wrong, worse than the library).
- On tokens alone the library needs about 18 uses per subject a year at $0.80 a filing, about 50 at $3 (about 76 in the first year); this case has
  about 21. In a quiet year with one upgrade wave, re-research is cheaper.

## Other findings

- **Memory loses on niche facts** once a wrong answer costs more than a few tens of cents (about $0.2–0.7 across the cases).
- **The medium matters less than the discipline.** In the model, notes and RAG lost mostly because they were given worse
  review habits (yearly, unaudited). RAG over the same audited store with the same re-checks came out *cheaper* than the
  plain library in an earlier test case where facts changed twice a year and were re-checked every two months (about $40
  against $50, original base). The trust layer is the point, not markdown.
- **INDEX growth is the scaling risk.** In that same earlier test case, on the original (uncorrected) cost base, re-research starts to beat the
  library at about **70 subjects** when the whole INDEX is read on every lookup. The corrected base moves that point higher;
  it has not been recomputed. Treat it as direction. Search-first ([06](06-search-and-scaling.md)) is the fix.
- **Filing cost** was modelled at about $0.80 a filing. The two measured filing sessions (top-tier model, research
  included, several files each) cost about $2.4–3.2 each at API prices, or about $1.6 repriced to a mid-tier model (derived,
  not measured). At measured costs, filing decides the token comparison for subjects used fewer than roughly 40–55 times a
  year (about 39 in case A, 43–55 in case F; more in the first year).

## Weak points

- The error probabilities are invented. The ranking in cases A, C and F turns on them.
- The share of changes caught by a known event (70% in case A, 90% in case F) is assumed and does much of the work; in
  case F one paid check a year is credited with catching 90%.
- The research that triggers stale sweeps is assumed to happen anyway and is not charged; each sweep is assumed to catch the change.
- The cache-rewrite share and steps per session come from two sampled sessions; they need measuring across many.
- Re-research cost is modelled, not anchored: measured sub-agents were cheaper than the "typical" run.
- Uniform use is assumed; real use clusters just after changes, which makes the library look better than it is.
- Token counts are a bytes ÷ 4 proxy, ±30%.

Measured numbers are on the roadmap ([15](15-roadmap.md)).
