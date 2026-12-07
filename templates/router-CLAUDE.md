# <Desk name> — router

<One paragraph: what this desk is for.> This file routes; it does no <research / build / drafting> work itself.

## Threads
| Thread | Open the agent in | Owns | Model |
|---|---|---|---|
| Router | `<desk>/` | plan, thread map, handoffs, archive | strong |
| <Research> | `<desk>/research/` | research tasks; files finished research into the library | strong |
| <Build> | `<desk>/build/` | the product | strong |
| <Executor> | `<desk>/ops/` | drafts, trackers | cheaper |

## Standing processes (every router session)
1. Read `router-status.md`.
2. List new notes in `inbox/router/` (one line each) and route each by its marking.
3. At the end, update `router-status.md` and the memory index.

## Skill families
| Prefix | Family | Threads | Lives in |
|---|---|---|---|
| `<desk>-` | desk procedures | router | `.claude/skills/` |
Planned, not yet written: <names>.

## Where things are recorded
A value lives in exactly one file.
- Plan and next steps: `router-status.md`
- Decisions: `decisions.md`
- Prior research: the shared library, through its skill (never copied here)

## Handoffs
| From → to | How |
|---|---|
| Router → Research | `inbox/research/<date>-router-<topic>.md` |
| Research → Router | `inbox/router/<date>-research-<topic>.md` |
| Build → Auditor | `reports/for-auditor/<date>.md` (facts only) |

## Who decides what
- The person: scope, spending, anything sent outside.
- Router: order of work, routing.
- Auditor: pass/fail at stage gates.

## Desk-wide rules
- Global rules apply; see `<path to global rules>`. This desk adds: <rule · scope · why · source, date>.

## Status
<One line.> Details: `router-status.md`.
