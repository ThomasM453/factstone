---
subject: python-zoneinfo-tzdata
status: verified
last_verified: 2026-12-06
review_by: 2027-03-06
sources:
  - https://docs.python.org/3/library/zoneinfo.html
  - https://peps.python.org/pep-0615/
---

## Summary
Python's standard `zoneinfo` module (since 3.9) reads the system's IANA time zone data and, when the system has none,
falls back to the first-party `tzdata` package from PyPI. Windows is the notable system without the data, so code that
must run there should depend on `tzdata`. `ZoneInfo` objects are cached by key. All findings were read at the official
documentation on the date shown; confidence is high.

**Why it matters:** project A runs the same scheduling code on Linux servers and Windows laptops; a missing time zone
database fails only on the laptops.
**Evidence level:** official documentation and the PEP, read at source; no local measurement.

## Findings
- The `zoneinfo` module was added in Python 3.9. (source: https://docs.python.org/3/library/zoneinfo.html, read 2026-12-06)
- `zoneinfo` uses the system's time zone data when available; if none is available, it falls back to the first-party
  `tzdata` package on PyPI. (source: https://docs.python.org/3/library/zoneinfo.html, read 2026-12-06)
- Some systems, notably Windows, do not have an IANA database available.
  (source: https://docs.python.org/3/library/zoneinfo.html, Data sources, read 2026-12-06)
- Calls to `ZoneInfo(key)` with the same key return the same object, unless the cache was cleared with
  `ZoneInfo.clear_cache()`. (source: https://docs.python.org/3/library/zoneinfo.html, read 2026-12-06)
- `ZoneInfo.no_cache(key)` bypasses the cache and returns a new object on each call.
  (source: https://docs.python.org/3/library/zoneinfo.html, read 2026-12-06)
- The design is PEP 615, "Support for the IANA Time Zone Database in the Standard Library".
  (source: https://peps.python.org/pep-0615/, read 2026-12-06; the page marks itself a historical document and points
  to the module docs as current)

## Open
- How often the `tzdata` package is released relative to IANA updates was not checked.

<!-- A demo subject for Factstone. Re-read the sources before relying on it. -->
