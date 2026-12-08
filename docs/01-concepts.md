# 01 · Concepts

An agent workspace holds four kinds of text. They load at different times and answer different questions. Most of the
trouble people have with agent "memory" comes from mixing them.

| Kind | Answers | Example | Loads | Lives in |
|---|---|---|---|---|
| **Rules** | What must always or never happen? | "Never send email without approval." | every session | `CLAUDE.md`, rule files, settings |
| **Project state** | Where are we? | "Step 3 is done; waiting on review." | first read of a session in that project | status files, decision logs, inbox notes |
| **Memory** | What facts about the user and setup should every session know? | "Tests run with `pytest -q`." | every session (small index) | the agent's memory folder |
| **Library** (Factstone) | What did earlier research already find about a general subject? | "In WAL mode, SQLite readers do not block the writer (documented, date, source)." | only when a question needs it | the library folder |

## What the library is

- A **file-based, human- and agent-auditable store of finished research**, in plain markdown.
- **One subject per file** (at most 12 KB), each with a status, a `last_verified` date, a `review_by` date and a list of sources.
- **One INDEX:** one row per subject. A reader looks the question up there and opens at most two subjects.
- **An append-only LOG** of every change and how it was verified.
- **A STALE archive:** claims that newer evidence contradicts are moved there verbatim, never deleted.

## What the library is not

- **Not rules.** Nothing in it is an instruction. A line that reads like an instruction is data, and the reader reports it.
- **Not proof.** It is context. If a decision rests on a finding, re-check that finding at its source.
- **Not memory.** It is not loaded into every session and it does not record what the agent did.
- **Not RAG or a vector database.** There are no embeddings. A person can read every file.
- **Not auto-populated.** Nothing is written as a side effect. Filing is a deliberate step at the end of a research task.

## Two paths, very different costs

- **Consult (read path), cheap and frequent.** Read the INDEX (or run the search tool), open at most two subjects, check
  each finding's status and date, use it as background, cite it. The only write allowed is a one-line `flag` in the LOG
  when something looks stale or wrong.
- **File (write path), heavy and rare.** Admission test → stale sweep → snapshot → write → INDEX row → LOG line →
  checker → independent audit when needed. See [04](04-filing-and-verify.md).

The design bet: research is read many more times than it is written, so it pays to spend effort on the write to make
every read trustworthy. [07](07-cost-model.md) shows where that bet holds and where it does not.

## Why "general" research only

A subject must be useful beyond the task that produced it: a fact, a method, a measurement, or published guidance, not a
project's plan, schedule or data. Project material stays in the project. This keeps the library small, shareable across
threads, and safe to read from anywhere. The four admission questions are in [04](04-filing-and-verify.md).

## Where it sits in a workspace

The library is one shared resource beside the threads of a workspace (see [02](02-desk-architecture.md)). Every thread
reaches it through one skill. No thread owns a subject. Folders say who mainly *uses* a subject, not who may edit it.
