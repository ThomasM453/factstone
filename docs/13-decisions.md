# 13 · Decisions

Why each rule exists. Where nobody wrote the reason down, this page says **Reason not recorded** rather than inventing one.

| Id | Decision | Why |
|---|---|---|
| D1 | The library is context, never rules or proof | rules belong in rule files that load every session; a summary can be wrong, so decisions re-check at the source |
| D2 | One subject per file, ≤ 12 KB | keeps each file small, so a subject is spread over several focused files and a reader opens only the one it needs: full-file reads stay cheap while still giving the best context on a subject. The 12 KB figure itself was chosen as a round size, not measured |
| D3 | Read INDEX, then open at most two subjects | Reason not recorded (the cost model later showed why it matters: every token read is re-read on later steps, [07](07-cost-model.md)) |
| D4 | Status with three values | Reason not recorded |
| D5 | `review_by` defaults: +3 months, +2 for fast-moving subjects | a review date forces the subject to be audited again, so a finding whose information has changed, or that new information contradicts, is caught and updated. The exact intervals were chosen, not measured |
| D6 | Admission test with four questions | keeps project state out, so the library stays general and safe to read from any thread |
| D7 | "In doubt, don't file" | a later filing can promote it; nothing is lost by waiting |
| D8 | Never-filed classes, including independent threads' material | a store every thread reads would bypass an independent thread's (for example an auditor's) independence |
| D9 | Superseded text goes to STALE verbatim; nothing is deleted | from the workspace design: nothing is deleted on sight, so decisions and dropped material always leave a record for audits; purging needs the owner |
| D10 | Append-only LOG with `verified:` and `change:` fields | every change carries its own evidence, checkable by code |
| D11 | Snapshot before the first write; compare after | proves the filing changed only what it said |
| D12 | Independent audit on create, status raise, or text-out | the filer is anchored on its own reading; a fresh agent that never saw the reasoning opens each source |
| D13 | Audit capped at two rounds; unresolved → `[unverified]` in Open | Reason not recorded (the effect: an honest marker instead of a silent guess) |
| D14 | A consult may write only one `flag` line | Reason not recorded |
| D15 | Folders mean placement, not ownership | Reason not recorded (the rule as written: no project owns a subject; every write goes through one procedure) |
| D16 | New top-level folder needs the owner's OK; desk categories don't | Reason not recorded |
| D17 | Categories: one level deep, at least two subjects | Reason not recorded |
| D18 | Families declared only at the second subject of a kind | Reason not recorded (the rule as written: no empty families, no skeleton subjects) |
| D19 | Existing slugs move only on overlap, never in bulk | project files may cite the old path, and the library never edits a project's files; the hits are listed for the owning project to fix |
| D20 | INDEX has no cap; a prune budget triggers a quality prune | capping would push subjects out; the prune keeps every row and improves scope lines |
| D21 | Prune budget raised by 25% only when the prune finds nothing more | the budget is a trigger, not a cap. The 25% figure: Reason not recorded |
| D22 | Family limit 10 subjects / 3,000 INDEX bytes (warning) | Reason not recorded (raised once from a smaller limit) |
| D23 | Limits are settings mirrored in the README and pinned by a test | docs cannot drift from the settings |
| D24 | Search is standard-library, in memory, with no index on disk | tiny corpus; a stored index would go stale and show up in the snapshot compare |
| D25 | Search-first at about 120 subjects or the first prune-budget warning, as a latch | below that, reading INDEX whole is cheap and robust; a latch stops a prune from switching it back. The 120 figure: Reason not recorded |
| D26 | The search tool never prints INDEX; it tells the reader to read the file | shell output can be cut at about 30,000 characters, which a large INDEX passes |
| D27 | A query word found in no subject makes the result weak | cut false "strong" hits on questions the library cannot answer |
| D28 | The picked subject is read whole by default; section reads are optional | the median saving was about zero, and a missed caveat costs more |
| D29 | No small-model INDEX helper | it tied search-first on recall, but its agents used about 75k tokens per 20-question batch (mostly fixed overhead) to save about 3k main-thread tokens per lookup; per-call cost not measured |
| D30 | Lookups are never delegated to another agent | a lookup is two or three small reads |
| D31 | The checker never fails a filing on a warning | Reason not recorded |
| D32 | Tools are standard-library Python with no network | Reason not recorded |
| D33 | Cost claims are published as estimates, token cost and P(wrong) separately, with break-even E\* | the error costs are reader-specific and the error rates are assumed |
| D34 | Library settings live in a per-library `factstone.toml`; the tools hold no hard-coded dates or paths | Reason not recorded (settings in a config file, no hard-coded dates). Code: `tools/factstone_config.py`; test: `HygieneTests` in `tools/test_factstone_config.py` |
| D35 | The C10 date cutoffs are optional settings; by default every filing line is checked | the reference library used cutoffs only to exempt lines written before the rule existed; a new library has no such lines. Code: `_check_verified` in `tools/check_library.py` |
| D36 | `deny_scan` allows one exact address at the AI vendor's domain (`noreply@anthropic.com`), not the whole domain | a pre-publish review found the domain-wide allow would pass any real address there; the repository needs only the co-author trailer address. Code: `ALLOWED_EMAIL` and `_allowed_email` in `scripts/deny_scan.py`; test: `test_only_the_co_author_trailer_address_is_allowed_at_its_domain` |
| D37 | CI actions are pinned to a full commit SHA, with the release tag in a comment | a pre-publish review found them pinned to tags, which can be moved to other code; a commit SHA cannot. File: `.github/workflows/ci.yml` |
| D38 | `.gitattributes` stores and checks out text with LF on every OS; images and archives are binary | v0.1 had one catch-all rule (`* text=auto eol=lf`); explicit per-type LF and binary rules were added after a pre-publish review flagged the file. The tools and tests count bytes, so line endings must not change them. File: `.gitattributes` |
| D39 | The repository is both the plugin marketplace and the plugin (`.claude-plugin/`, `source: "./"`). The plugin's skill is a copy generated from `skill/factstone/`: each `{{...}}` placeholder becomes a plugin option (`${user_config.library_path}`, `python`, `never_filed`, `owner`) or `${CLAUDE_PLUGIN_ROOT}/tools`; the one placeholder in the frontmatter becomes plain words | one source serves both the manual copy and the plugin, and a test plus a CI step fail when the copy drifts. Claude Code substitutes `${...}` only in the skill body, not its frontmatter; only the library folder has no sensible default, so it is the one required option. Code: `scripts/build_plugin.py`; test: `scripts/test_build_plugin.py`; docs: code.claude.com/docs/en/plugins/publish, .../plugins/manifest-reference |
| D40 | `plugin.json` carries the version (`0.1.0`), and it changes with each release | Claude Code keeps an installed copy until the version changes (without a version it follows every commit), so users get changes on releases, not on every push. File: `.claude-plugin/plugin.json` |
| D41 | `deny_scan` also checks a built-in list of words the project must never publish, stored as SHA-256 hashes of the lower-cased word, matched as whole words in any case | a plain list in a public repository would publish the very words it guards. It hides the words from readers; it does not stop someone who guesses a word from confirming it, so private names go in the `--terms` file instead. The shipped list holds one term: a pre-publish audit flagged that a guess could confirm it, and the owner accepted shipping its hash (2026-12-07) because the word is public anyway. Code: `HASHED_TERMS` in `scripts/deny_scan.py`; tests: `test_hashed_terms_*`, `test_shipped_hashed_terms_*` |
