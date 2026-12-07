# 02 · Desk architecture

Factstone grew up inside a workspace organised as **desks**: one folder per area of work, each with its own instructions,
rules, skills and state. This doc describes that design in general form. You can use the library without it, but the
two were designed together.

It follows the orchestrator–workers pattern (one manager keeps the plan, workers each do one role) with one twist:
**nothing auto-delegates.** A person opens each thread. State moves between threads through plain files.

## The layers

Every piece of text an agent reads belongs to one layer. What a layer costs depends on *when it loads*.

| # | Layer | What it is | Loads | Answers |
|---|---|---|---|---|
| 1 | Workspace map | one global file listing the desks and their folders | every session | "Which folder do I open?" |
| 2 | Road signs | the desk's router `CLAUDE.md`, each thread's `CLAUDE.md`, READMEs of shared folders | router: every session in the desk and its sub-folders | "Which thread, which file next?" |
| 3 | Rules | standing constraints; settings deny rules and hooks | every session | "What must always / never happen?" |
| 4 | Skills | repeatable procedures | description every session; body only when used | "How do I do X the same way every time?" |
| 5 | Flowcharts | how each desk runs, with token notes | only when changing a workflow | "What is the order of steps?" |
| 6 | State | status files, decision logs, inbox notes, memory | status file first each session; the rest when needed | "Where are we?" |
| 7 | Archive | cold storage (`_archive/`) | never automatically | "What did we drop, and why?" |

**The one principle:** cost is what loads every session. Keep layers 1–3 short. Procedures go in skills, facts in state
files, history in the archive. The research library is outside these layers: it loads only through its skill.

## The shape of a desk

```
<desk>/                         router thread
  CLAUDE.md                     road sign: thread map, handoffs, who decides, desk-wide rules. SHORT
  router-status.md              router state: next steps, holds, watch list
  .claude/settings.json         shared memory folder, deny rules
  .claude/skills/<prefix>-*/    router skills
  memory/MEMORY.md              shared facts + pointers, one line each
  inbox/<recipient>/README.md   note format + markings
  inbox/<recipient>/done/       acted-on notes (moved, never deleted)
  _archive/STALE.md             holding area: revive or purge
  _archive/DECISION_AUDIT.md    superseded decisions (the auditor's file)
  <thread-a>/                   worker thread, ONE role
    CLAUDE.md                   role, first reads, work order, where its notes go
    notes/<thread>-status.md
    .claude/settings.json
  <thread-b>/ ...
  <folder-only-role>/README.md  a role with no thread yet: who may read it
```

Templates: [`templates/router-CLAUDE.md`](../templates/router-CLAUDE.md), [`templates/thread-CLAUDE.md`](../templates/thread-CLAUDE.md),
[`templates/inbox-README.md`](../templates/inbox-README.md), [`templates/rule.md`](../templates/rule.md).

## When to split a desk into threads

One role = one folder `CLAUDE.md`, no router. Split only when roles are genuinely different. Split when any is true:

- One `CLAUDE.md` would need two different "work, in order" lists.
- One role must not see the other's framing (an audit must not read the thing it audits).
- Different models fit (a strong model for judgment, a cheaper one for mechanical work).
- Sessions keep growing past a few hundred thousand tokens because two jobs share one context.

## Standard roles

| Role | Does | Never does |
|---|---|---|
| **Router** (manager) | keeps the plan, the thread map, handoffs; routes notes; owns the archive | the workers' work |
| **Thinker / auditor** | independent judgment, stage gates, audits of past decisions | read the audited thread's files (enforced by settings) |
| **Executor** | drafts, trackers, paperwork (cheaper model) | send, sign, pay, decide |
| **Builder** | the product; may have its own internal manager | take orders from anyone but the router |
| **Folder-only role** | files only, until it is worth a thread | — |

Some threads (an auditor, a reviewer of other threads' work) need **independence**: their material should not be
readable by every thread. That is why the library has a never-filed list (see [09](09-security.md)): a store every thread
reads would otherwise bypass that independence.

## Road signs

**Router `CLAUDE.md`, in this order:** purpose ("this file routes; it does no X work") · threads table (thread, open in,
owns, model) · standing processes for every router session · skill families · where each value is recorded ("a value
lives in exactly one file") · handoffs table (every row names a file path) · who decides what · desk-wide rules (point
to global rules, never restate) · one status line.

**Thread `CLAUDE.md`:** role · north star · before starting (at most three named files) · work, in order · outbound
(where its notes go) · ground rules (point to the router) · what its settings enforce.

**Length targets:** router about 150 lines, thread about 60. The router loads in every child thread, so each router line is
paid in every session of every thread. Going over is allowed with a one-line `Over budget: <n> lines: <why>` under the title.

Road-sign rules: point, don't restate · no changing state in a `CLAUDE.md` (it changes when the structure changes) ·
every folder other threads write into has a README with the format · absolute paths outside the desk, relative inside.

## Rules

Order, general to specific: global rules → desk rules → thread ground rules. A more specific rule overrides a general one
**only when it says so**. Write each rule as: rule · scope · why (one clause) · source and date. A rule that must hold
even when the agent forgets is also enforced in settings (deny rules, a pre-tool hook). A procedure with steps is a skill,
not a rule: rules load every session, skill bodies don't.

## Skills

Name `<family-prefix>-<verb-noun>`. Home: the thread that runs it. **The description is the trigger** ("Use at the start
of every X session, and whenever A or B happens"). Body: inputs → method → output → never-do list. Every skill ends by
writing state to a named file; a skill whose result lives only in chat is broken. Keep the count small: every installed
skill's description loads in every session.

## Communication between threads

Principles: **files, not chat** · **one value lives in one file** · **nothing auto-delegates** · **the router carries
handoffs**; workers never write into each other's folders.

| Mechanism | How |
|---|---|
| **Inbox notes** | `inbox/<recipient>/<date>-<from>-<topic>.md`, one topic per file, header `From / Status / Stale after / Ask`. The recipient marks it done and moves it to `done/`. |
| **Markings** (anything crossing to a third thread) | "approved decision" (always passes) · "router's discretion" · "not for `<thread>`" · "about the router" (goes to the person unfiltered) |
| **Holds** | every held note is a row in the router's status "Holds" table, with a review date |
| **Status files** | one per thread, the first file read each session |
| **Facts-only packets** | builder → auditor: numbers and dates, no self-assessment; the router decides whether to pass it |
| **Decision logs** | one per authority; other threads keep a pointer, never a copy |

Automation, cheapest first: standing processes in the router `CLAUDE.md` → skills with event triggers → a session-start
hook that prints one status line → a scheduled task that writes a report file (never sends) → one-line pings between
sessions → a local model for bulky, low-judgment digests. Never: automatic delegation chains, or anything that sends,
posts, signs or pays.

## Stale material: move, review, revive or purge

Nothing is deleted on sight. A stale block is cut verbatim into `_archive/STALE.md` with: id, title, where it came from,
when and by whom it moved, reason, review-by date, purge condition, revival trigger. At review it is **revived** (back to
the live file, with a note), **kept** (new date and reason, at most twice) or **purged** (only with the person's OK; a
tombstone row if it might matter later). Archive files are never in a read list and are searched, not read whole.

The library's own STALE archive follows the same idea for research claims ([03](03-library-format.md)).

## Acceptance checklist for a restructured desk

1. The workspace map has a row for the desk.
2. The router `CLAUDE.md` has the sections above, is near its length target, and holds no dated state beyond one status line.
3. Every thread folder has a `CLAUDE.md`, a status file and settings.
4. Every thread in the threads table has a folder, what it owns, and a model.
5. Every handoff row names a file path.
6. Spot check: five key values each appear in exactly one file.
7. Every shared folder others write into has a README with the format.
8. The archive files exist; worker settings deny the decision-audit file; no read list references them.
9. Independence: the auditor's settings deny reading the audited folder, and a test read is refused.
10. Every skill has a family prefix, a trigger-style description, a named state output, and tests.
11. `MEMORY.md` holds only pointers.
12. Nothing was deleted during the restructure: every removed block is in `STALE.md`.

## How the library fits

- One skill, installed globally, gives every thread the consult procedure; filing is in the same skill.
- A global rule says: when a research task finishes, file it; before planning or deciding, consult.
- The library's folders mirror the desks only as **placement** ("which desk mainly uses this"), never ownership.
- Independent threads' material and personal data never go in ([09](09-security.md)).
