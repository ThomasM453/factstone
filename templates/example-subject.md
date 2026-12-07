---
subject: sqlite-wal-mode
status: verified
last_verified: 2026-12-06
review_by: 2027-03-06
sources:
  - https://www.sqlite.org/wal.html
---

## Summary
SQLite's write-ahead log (WAL) mode lets readers and one writer work at the same time, and is faster than the default
rollback journal for most workloads. It needs every process on the same host (no network file systems) and adds two
files beside the database. All findings below were read at the official documentation on the date shown; confidence is high.

**Why it matters:** choosing WAL is a common first step when a local app sees "database is locked" errors under concurrent use.
**Evidence level:** official documentation, read at source; no local measurement.

## Findings
- WAL is turned on with `PRAGMA journal_mode=WAL`, and the setting is persistent: it stays in effect after the database is
  closed and reopened. (source: https://www.sqlite.org/wal.html, read 2026-12-06)
- Readers do not block the writer and the writer does not block readers, but there can still be only one writer at a time.
  (source: https://www.sqlite.org/wal.html, read 2026-12-06)
- By default a checkpoint runs automatically when the WAL file reaches 1000 pages. (source: https://www.sqlite.org/wal.html, read 2026-12-06)
- All processes using the database must be on the same host computer; WAL does not work over a network file system.
  (source: https://www.sqlite.org/wal.html, read 2026-12-06)
- WAL adds a `-wal` file and a `-shm` shared-memory file beside the database. (source: https://www.sqlite.org/wal.html, read 2026-12-06)
- The docs call WAL significantly faster in most scenarios, but possibly 1–2% slower for apps that mostly read and seldom
  write. (source: https://www.sqlite.org/wal.html, read 2026-12-06)

## Open
- No local benchmark yet: the speed claim is the documentation's, not ours.
- Re-check when a new SQLite release changes the WAL page (the page carries its own last-updated date).

<!-- This is an example subject for the Factstone templates. Re-read the source before relying on it. -->
