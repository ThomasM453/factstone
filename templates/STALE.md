# STALE archive

Claims cut from subjects because newer evidence contradicts them. Append-only. Grep it; never read it whole or load it
by default. Purging an entry needs the owner's OK and a `purged` LOG line.

Entry format:

```
## S-<n> · <subject> § <heading>
- Moved: YYYY-MM-DD by <thread>
- Reason: superseded by <source, date>
- Original text (verbatim):
  > <the cut text>
```
