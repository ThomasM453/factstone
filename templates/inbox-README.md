# inbox/<recipient>/

Notes other threads leave for **<recipient>**. One topic per file.

## File name
`<YYYY-MM-DD>-<from>-<topic>.md`

## Header
```
From: <thread>
Status: open | done <date> — <what happened>
Stale after: <YYYY-MM-DD>
Marking: approved decision | router's discretion | not for <thread> | about the router
Ask: <one line: what the recipient should do>
```

## Body
Facts, file paths and dates. No pasted chat; point to files.

## Rules
- The sender edits only its own open notes.
- The recipient sets `Status: done <date> — <what happened>` and moves the note to `done/`.
- A note past `Stale after` goes to `done/` with `Status: done <date> — stale, not acted on`.
- Only the person clears `done/`.
