# Factstone

**A research library your AI agents can trust, check and keep fresh: plain markdown, one subject per file, every finding sourced and dated, every change logged and independently audited.**

Factstone is a pattern and a small reference implementation for keeping *finished research* in a multi-thread AI
workspace (Claude Code, or any agent that reads files). Instead of re-researching the same question in every session,
or trusting what a model remembers, an agent reads a one-page INDEX, opens at most two subject files, and gets a
summary with its sources, a status (`verified`, `partly-verified`, `unverified`) and a date by which it must be re-checked.
Writes go through one procedure: an admission test, a sweep for stale claims, a before/after snapshot, a structure
checker, and, when a subject is created, its status raised or text cut, an audit by a separate agent that opens the
source of every new or changed finding. Old claims are moved to an archive, never deleted.
It comes with a workspace design (a router thread plus one thread per role) that tells you where the library fits.

> Status: v0.1, the first public version. It includes the method docs, the Claude Code skill (also installable as a
> plugin), the reference tools (standard-library Python 3.11+) with unit tests, templates, a demo library and CI.
> What comes next: [docs/15-roadmap.md](docs/15-roadmap.md).

## Who it's for

- You run **several long-lived agent threads** (projects, roles, "desks") and they keep researching the same things.
- You want research results that **say how sure they are and when they go stale**, not just notes.
- You want **files you can read, diff and grep**, with no database, no embeddings and no service to run.
- You are fine with a **deliberate, somewhat heavy write path** in exchange for a cheap, trustworthy read path.

Not for you if the values you need change every month or two and you need the current value every time (see
[when not to use it](docs/10-limits.md)), or if you want automatic memory of everything an agent saw.

## What makes it different: the trust layer

Many projects give agents a markdown wiki or a memory store. Factstone is built around *how much you can trust a line in it*.

| Piece | What it does | Enforced by |
|---|---|---|
| **Admission test** | Four yes/no questions decide whether something is general research (filed) or project state (stays in the project). Some classes are never filed. | the filing procedure (model judgment) |
| **Status per subject** | `verified` = checked at primary sources; `partly-verified`; `unverified` = leads only. Readers must say so when they use an unverified finding. | checker (field present and valid); honesty is procedural |
| **Review dates** | Every subject has `last_verified` and `review_by` (default +3 months, +2 for fast-moving topics). Past-due subjects are flagged on every check. | checker (warning) |
| **Independent audit** | When a subject is created, its status is raised or text is removed, a separate agent that never saw the filer's reasoning opens the source of every new or changed finding and answers `match` / `differs` / `unreachable`. | the filing procedure + the LOG line records it |
| **STALE archive** | Superseded claims are cut verbatim into an archive with the reason, never deleted. Purging needs the owner's OK. | snapshot compare (only append-only changes allowed) |
| **Append-only LOG** | One line per change: date, action, subject, thread, note, kind of change, and how it was verified. | checker (grammar, dates, required fields) |
| **Snapshot / compare** | A hash snapshot before the first write; after it, only the named files may differ. | tool |

We are explicit about the split: **structure is enforced by code; judgment (admission, honest status, whether an audit
really happened) is enforced only by the procedure.** See [docs/04-filing-and-verify.md](docs/04-filing-and-verify.md).

## Install in Claude Code (plugin)

Get a copy of this repository first (clone or download): the quickstart's steps 1 and 4 use its `templates/` and
`tools/`. Create the library folder (step 1 below), then, in a Claude Code session:

```
/plugin marketplace add factstone/factstone
/plugin install factstone@factstone
```

Claude Code asks for the plugin's settings when you enable it (if it does not, run
`/plugin configure factstone@factstone`): the **library folder** (required: the folder that holds `INDEX.md`), the
Python command (default `python`; macOS and Linux usually need `python3`), the never-filed list (default: the list in
the library README) and the owner (default `owner`, as in `factstone.toml`). Change them later with
`/plugin configure`. The plugin brings the skill (`/factstone:factstone`) and its own copy of the tools, so step 2
of the quickstart is done. Prefer a manual copy? Skip this section and follow step 2.

## 5-minute quickstart

1. **Copy the library skeleton** from [`templates/`](templates/) into a folder your agents can read, e.g. `library/`:
   `README.md` (format + folders), `INDEX.md`, `LOG.md`, `_archive/STALE.md` (from `templates/STALE.md`), and optionally
   `factstone.toml` (settings; every value in the template is the default). Create the folders the README's folder table
   lists (`Shared-Topics/`, `Project-A/`; rename or delete the `Project-A/` row first if you like), and save
   [`templates/example-subject.md`](templates/example-subject.md) as `Shared-Topics/sqlite-wal-mode.md`: the template
   INDEX and LOG already list it. A complete example: [`examples/demo-library/`](examples/demo-library/).
2. **Add the skill** (skip if you installed the plugin). Copy [`skill/factstone/`](skill/factstone/) into your agent's skills folder (Claude Code:
   `.claude/skills/factstone/`) and replace its `{{...}}` placeholders (library path, tools path, Python command,
   never-filed list, owner). Its description is the trigger: "look up prior research before planning, designing or
   deciding something".
3. **File your own first subject** by hand, using the example as a model: header,
   Summary, findings each with a source and date, an **Open** section. Add one INDEX row and one LOG line.
4. **Run the checker**: `python tools/check_library.py library/` → `RESULT: PASS` (or a list of what to fix). Try it
   first on the demo: `python tools/check_library.py examples/demo-library`.
5. **Ask a question in a new session** ("what do we already know about X?"). The agent reads INDEX, opens the subject,
   and cites it as `library: <subject> (verified <date>)`.

Then: tell your research threads to file through the procedure when a research task finishes, and point any project
thread at the library through the skill, not by loading it into every session.

## How it fits together

```mermaid
flowchart LR
  subgraph Workspace
    R[Router thread<br/>plan, thread map, handoffs]
    A[Role thread A<br/>e.g. research]
    B[Role thread B<br/>e.g. build]
    R -- inbox notes --> A
    R -- inbox notes --> B
  end
  subgraph Library["Factstone library (markdown)"]
    I[INDEX.md<br/>one row per subject]
    S[subjects/*.md<br/>status, review_by, sources]
    L[LOG.md<br/>append-only]
    X[_archive/STALE.md]
  end
  A -- consult: INDEX, then ≤2 subjects --> I
  B -- consult --> I
  I --> S
  A -- file: admission → sweep → snapshot → write → checker → audit --> S
  S -- superseded text --> X
  A -- one line per change --> L
  Au[Independent audit agent] -. opens sources of new or changed findings .-> S
```

## Docs

| # | Doc | Read it for |
|---|---|---|
| 01 | [Concepts](docs/01-concepts.md) | library vs memory vs rules vs project files |
| 02 | [Desk architecture](docs/02-desk-architecture.md) | router + role threads, inbox notes, when to split |
| 03 | [Library format](docs/03-library-format.md) | INDEX rows, subject header, LOG grammar, STALE |
| 04 | [Filing and Verify](docs/04-filing-and-verify.md) | admission, stale sweep, the steps, the audit |
| 05 | [Growth](docs/05-growth.md) | folders, categories, families, size limits, INDEX prune |
| 06 | [Search and scaling](docs/06-search-and-scaling.md) | when reading the INDEX stops scaling, and what replaces it |
| 07 | [Cost model and savings](docs/07-cost-model.md) | estimates, assumptions, break-even, where it loses |
| 08 | [Use cases](docs/08-use-cases.md) | six worked stories, most with numbers |
| 09 | [Security and threat model](docs/09-security.md) | prompt injection, poisoning, what to never file |
| 10 | [Limits: when not to use it](docs/10-limits.md) | honest weaknesses |
| 11 | [Related work](docs/11-related-work.md) | similar projects and what we borrowed |
| 12 | [FAQ](docs/12-faq.md) | |
| 13 | [Decisions](docs/13-decisions.md) | why each rule exists |
| 14 | [Glossary](docs/14-glossary.md) | |
| 15 | [Roadmap](docs/15-roadmap.md) | |
| — | [Tool docs](docs/tools/) | one page per module: purpose, how it works, settings, tests |

Also: [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), [templates/](templates/).

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 The Factstone authors.
