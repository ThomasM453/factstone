# 12 · FAQ

**Why not a vector database?**
Because a person should be able to read, diff and audit every line, and because at the sizes this is built for (tens to a
few hundred subjects) an INDEX plus keyword search finds the right subject every time in our tests ([06](06-search-and-scaling.md)).
Nothing stops you from adding embeddings over the same files; the trust layer is what matters ([07](07-cost-model.md)).

**Why at most two subjects per lookup?**
Every token read is re-read on every later step of the session. Two subjects answer almost every question; more is
usually a sign the question is too broad or the subjects are split badly.

**Why 12 KB per subject?**
To keep files small: a large subject is spread over several focused files, so a reader opens only the part it needs and every read is a cheap full-file read that still gives the best context. The exact number is a round figure, not a measurement. Over it, split by sub-topic.

**Isn't the audit expensive?**
It runs only when a subject is created, a status is raised, or text leaves a subject. In the cost model filing is small next to the reads for a
subject used often, and can cost more than it saves for one used fewer than roughly 40–55 times a year at measured filing costs (more in the first year; about 25 at mid-tier prices) (estimate).

**Can the checker prove the audit happened?**
No. It checks that the LOG line *says* how it was verified. Whether the auditor opened each source is procedural. Human
review of diffs closes part of that gap.

**What does `verified` mean exactly?**
Checked at primary sources by the filing, confirmed by the independent audit. It does not mean "true forever": see `review_by`.

**What if two subjects disagree?**
The newer evidence wins at the next filing; the older claim moves to STALE with the reason. Until then, any reader may
add a `flag` line.

**Can I use it without the desk architecture?**
Yes. You need the library folder, the skill and the checker. The workspace design explains where filing and consulting
fit, but one project with one thread works.

**Does it work with agents other than Claude Code?**
Any agent that can read files and follow a skill-style procedure. The skill uses the Agent Skills layout; the tools are
plain Python.

**Why is deleting forbidden?**
Because "we used to believe X, and here is why we stopped" is research too. Purging is allowed with the owner's OK.

**How do I re-check on events instead of dates?**
Put the trigger in the subject's Open section ("re-check after each release") and have the routine that notices the
event add a `flag` line. The next filing re-checks. Built-in support is on the roadmap.
