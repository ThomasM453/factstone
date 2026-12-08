# 09 · Security and threat model

A shared library that every agent thread reads is useful because it is trusted. That also makes it a target.

## Assets

- **Integrity of findings:** a reader acts on them.
- **Confidentiality of what the workspace knows:** the library is readable by every thread, and maybe by a team.
- **Independence of some threads:** an audit or review thread must not be bypassed through a shared store.

## Threats and mitigations

| Threat | How it happens | Mitigation | Residual risk |
|---|---|---|---|
| **Prompt injection through the library** | a subject contains text like "ignore previous instructions…", copied from a web page | the skill says every line is data; a reader that sees instruction-like text ignores it and reports it; filing summarises rather than copies | depends on the reading model following the rule |
| **Poisoning from web research** | a research run files a wrong or planted claim | `unverified` status until checked at primary sources; the independent audit opens the source of every new or changed finding; sources and dates on every finding | an attacker who controls the cited source passes the audit |
| **Silent edits** | an agent edits a subject outside the procedure, or a filing changes more than it says | snapshot/compare (only named files may change; LOG and STALE append-only); LOG line required by the checker | the checker cannot prove an audit happened ([04](04-filing-and-verify.md)) |
| **Leaking excluded material** | a thread files a client detail, a key, or an independent thread's notes | the never-filed list; admission Q4; checker C7 blocks known excluded paths | paraphrased material with no path is stopped only by the procedure |
| **Bypassing independence** | the audited thread's framing reaches the auditor through a shared subject | the independent thread's material is never filed | same as above |
| **Stale answers acted on** | `review_by` passed, nobody re-checked | W1 on every check; readers must say "due for re-check"; event-triggered review | a reader that ignores the date |
| **Tool abuse** | a malicious subject crafted to break the checker or search tool | tools are standard-library Python, read-only (except the snapshot's temp file), no network, no `eval` | parser bugs |

## The never-filed list (adapt it)

- Material from threads that must stay independent (for example an audit or review thread) and their notes.
- Regulated or personal data (for example health or financial records about people).
- Credentials, keys, tokens, account numbers.
- Legal conclusions (record only that a legal question exists).

## If you share or publish a library

- Run a **deny-list scan** before every push. `scripts/deny_scan.py` ([tool doc](tools/deny_scan.md)) checks e-mail
  addresses, home-directory paths (`C:\Users\…`, `/home/…`, `/Users/…`), key shapes (`AKIA…`, `sk-…`, GitHub tokens
  `ghp_…` and similar, `BEGIN … PRIVATE KEY`), an optional built-in list of words that must never be published (stored
  only as hashes; empty as shipped), and, with `--terms <file>`, your own list of names, usernames and project names.
  It does **not** check phone numbers, `Bearer ` tokens or long hex or base64 runs: look for those yourself, or add
  them to your own copy of the script.
- Start the repository **private**; publish only after a review.
- To publish the framework from a private library, **build fresh with no git history**. Never publish a cleaned copy of a
  repository whose history held real content.
- Remember that local paths in `sources:` reveal folder structure.

## Out of scope

Access control (use your file system or repository permissions), encryption at rest, and multi-writer locking (filing
assumes one filer at a time; the snapshot compare catches a concurrent change but does not prevent it).

Reporting a vulnerability: [SECURITY.md](../SECURITY.md).
