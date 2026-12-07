# 11 · Related work

Several projects give agents a file-based or structured knowledge store. Many are good, and we borrowed from them. This
list comes from one limited web scan; star counts were read once and may be out of date. Corrections welcome.

## Closest projects

| Project | What it does | Overlap with Factstone |
|---|---|---|
| **koval-dev/nytka** | markdown knowledge with status, verified-by, confidence and stale-after frontmatter, plus a linter | very close on per-entry trust metadata; records *who* verified (agent or person) |
| **nvk/llm-wiki** | index-first wiki for LLMs, append-only log, confidence levels, lint with a CI gate | index-first reading, append-only log, CI fail threshold |
| **quad341/cairn** | freshness-tracked knowledge cache for agent fleets, branch-and-review writes, role scope | freshness tracking, reviewed writes |
| **Astro-Han/karpathy-llm-wiki** | skill-delivered ingest and lint, index plus log | delivery as an agent skill |
| **cranmer/cairn** | git + YAML per-project memory with an MCP server (MIT, pre-1.0) | file-based, git-friendly agent knowledge |
| **knowledge-catalog proposal** (a GitHub issue in a cloud vendor's catalog project) | proposed `status` and `last_verified` fields, source tags | the same fields, arrived at independently |

Also in the neighbourhood: the "LLM wiki" idea popularised in a public gist in 2026; basic-memory; Cline's Memory Bank;
claude-mem; Letta; mem0; Graphiti / Zep (temporal knowledge graphs with validity windows). Desk-like multi-agent setups:
agent-team-os, awtotty/orc, agent-message-queue. More agent-memory projects: KalebKE/cairn,
CairnRemembers/cairn.

## What Factstone adds

Within our limited search, we did not find these together elsewhere:

- an **independent sub-agent audit** of cited sources before a filing is recorded;
- an **admission test** with explicit never-filed classes;
- a **STALE archive** plus `review_by` per subject;
- a **size cap plus a reading budget** (INDEX, then at most two subjects);
- **snapshot / compare plus a checker** inside one procedure;
- written **growth rules** (families, categories, prune);
- pairing with a **router / role-thread workspace design**.

## Borrowed or planned from others

| Idea | From | Status |
|---|---|---|
| Record whether a claim was checked by an agent or a person | nytka | roadmap |
| Source hashes to detect when a cited source changed | quad341/cairn | roadmap |
| Source tags: ran / read / told / recalled; an anti-pattern subject type | knowledge-catalog proposal | roadmap |
| Index-only quick mode; CI fail-on threshold | llm-wiki | partly (search-first); CI on roadmap |
| Validity windows | Graphiti | idea only |

## How it differs from memory systems

Memory systems (mem0, Letta, claude-mem, Memory Bank) remember *what happened* and *what the user prefers*, usually
automatically. Factstone keeps *what research found*, deliberately, with sources and an audit trail. They complement each
other; see [01](01-concepts.md).
