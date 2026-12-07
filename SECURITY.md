# Security policy

## Supported versions

Pre-1.0: fixes go to the default branch; once releases exist, only the latest release receives fixes.

## Reporting a vulnerability

Please **do not open a public issue** for a security problem. Use GitHub's private vulnerability reporting ("Report a
vulnerability" on the Security tab of this repository). This is the only reporting channel; there is no email address.

Include what you found, how to reproduce it, and what an attacker could do with it. We aim to acknowledge within a week.

## In scope

- The checker, snapshot and search tools: crashes, path traversal, writes outside the intended temp file, anything that
  executes content from a library file.
- The skill and filing procedure: a way to get unaudited or excluded content recorded as `verified`, or to make a reader
  act on library text as instructions.

## Out of scope

- The content of your own library.
- Access control and encryption (see [docs/09-security.md](docs/09-security.md), "Out of scope").
- Model behaviour in general that the procedure already documents as a residual risk.
