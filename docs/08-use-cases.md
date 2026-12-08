# 08 · Use cases

Six synthetic stories. A, B, C and F use the cost model in [07](07-cost-model.md); their numbers are **estimates**
under its assumptions. D and E are illustrations without modelled numbers.

---

## A. The catalogue writer and the niche static facts

**Who:** a writer at a regional museum who drafts object labels and catalogue entries. Their writing thread checks the
same niche facts (dates, makers, materials of the collection's objects) about **3 times a week**. The facts rarely
change, maybe once every few years, when a revised scholarly catalogue or a new source revises them. Model memory gets niche facts wrong most of the time (assumed: about 60%).

**Before:** each writing session researches the fact again: about $0.26 of agent work each time, ~$40 a year on tokens. The
research sometimes lands on an outdated or wrong page (assumed 8% of the time).

**With the library:** the fact is filed once with its sources. Two things keep it fresh. Whenever the writer files new
research on the topic, the stale sweep moves anything it contradicts into STALE and rewrites the current finding with
validity context ("true since the 2025 catalogue revision"). And after a known event, such as a revised catalogue, the subject is
re-checked within days (assumed to catch 70% of changes). Lookups cost about $16–21 a year, and the stored answer is wrong about 4–6% of the time: cheaper
*and* less often wrong than re-research, at the assumed error rates and under the conditions in [07](07-cost-model.md)
(facts change less than about once every 14 months; research on the topic is filed at least every 18 months or so).

**Lesson:** for static facts, freshness comes from **new research and known events**, not from a calendar. Without either,
the stored answer drifts to about one wrong answer in five, and re-research wins.

---

## B. The data engineer and the database benchmarks

**Who:** a data engineer measured query times, memory use and write throughput for several database configurations on
one test server. A planning thread needs these numbers about **once a month**. Engine and server upgrades change them
about **once a year**.

**Before:** re-measure when needed: about $1 in tokens plus **30 minutes** of server and human time per run.

**With the library:** the measurements are filed once as a `bench-` subject (status `verified`: measured, with the
commands and dates as sources). Lookups cost ~$10 a year against ~$14 for re-measuring, and about **6.5 hours a year** of
benchmarking are avoided. The answer is stale about 13% of the time (an engine upgrade the engineer didn't note), so the
subject's Open says "re-check after an engine or server upgrade".

**Lesson:** the library is strongest for **expensive, slow-changing, own-measured facts**. It wins on tokens from about 6 uses a year.

---

## C. The small business and the vendor price

**Who:** a small business owner asks an agent about a payment processor's fee schedule about **every two weeks**. The
fees change about **every two months**, and a wrong number in a quote costs real money (assume $20).

**With the plain library:** the stored fee is out of date about **38%** of the time. The yearly total is about $205,
four times re-research (~$48). **The library is the wrong tool for the value itself.**

**What works:** file a subject that stores **where and how to check**: the official pricing page, which table to read,
what changed last time, and the date checked. Each use fetches that one page. Cost falls to roughly $20–51 a year and the
error rate to about 2–8%, depending on how often the fetched page must be trusted over the stored entry.

**Lesson:** for fast-changing values, store the **pointer and the check recipe**, not the number.

---

## D. A small team sharing vendor research

**Who:** a four-person team evaluates tools (an observability vendor, a CI service) every few months. Each person used to
ask their own agent, and the answers disagreed.

**With the library:** one shared library in the team's repository. A research thread files each evaluation with sources;
the independent audit opens the source of every new or changed finding. Teammates' agents consult it before a purchase discussion
and cite `library: <subject> (verified <date>)`. Disagreements become `flag` lines in the LOG, answered at the next filing.
Pull requests make every change reviewable by a person, which closes part of the "honest status" gap ([04](04-filing-and-verify.md)).

**Watch out:** the library does not do access control. Vendor quotes under NDA stay out (never-filed list), and so does
anything only some team members may see.

---

## E. A researcher tracking papers after the model's training cutoff

**Who:** a researcher whose agent's training data stops before the papers that matter most to them.

**With the library:** each important paper becomes a subject (or a finding in a topic subject): claim, method, dataset,
reported numbers, link, date read, status `partly-verified` until the code or a replication is checked. Model memory
can't know these papers at all, so the library is the only way the agent can cite them without a fresh search each time.
A `review_by` of a few months fits a fast-moving field; the stale sweep moves superseded results (a retracted claim, a
better baseline) into STALE with the reason.

**Watch out:** a filing based on an abstract alone is `unverified`. Raising it needs the audit to open the paper itself.

---

## F. The maintainer and the version-pinned migration notes

**Who:** a developer looks after several services on the same web framework and upgrades them one at a time, in one or
two upgrade waves a year. Each wave means many questions of the form "what breaks when I move from 4.x to 5.0?".

**Before:** each upgrade re-reads the changelogs: about 64 lookups a year, ~$17 in tokens, wrong about one time in thirteen
(assumed).

**With the library:** the first upgrade files every breaking change with **validity context**: "true for 4.x; removed in
5.0 (changelog, date)". A finding pinned to a version doesn't go stale when the next version ships; the new version just
adds findings. "Which version is current" is never stored as a value, only as where to check. The library is then wrong
about one time in twenty-five (assumed rates). On tokens it costs about the same as re-research when filing is cheap
(~$15 a year in steady state, a little more in the first year) and more at measured filing costs (~$25–30). The hybrid
(pinned findings plus a fetch of the current release page) is then the cheaper choice, and the more accurate one as long
as the fetched page rarely has to override the stored entry.

**Lesson:** write the version into every finding and INDEX row, and freshness becomes a pointer problem, not a calendar
problem. Skip it and the same library is wrong about one time in eight to one in five.
