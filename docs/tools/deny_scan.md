# scripts/deny_scan.py

Last verified: 2026-12-06 against v0.1, the first public version.

## Purpose
A publishing guard for this repository (and for any library you share): it fails when the tree holds an e-mail address,
a key shape or a home-folder path, or one of your own private terms.

## How it works
- Walks the tree (skipping `.git`, `__pycache__`, virtual environments and binary files) and applies fixed patterns:
  e-mail addresses (example domains, GitHub no-reply addresses and SSH remotes allowed), AWS, `sk-` and GitHub token
  shapes, PEM private-key headers, and `C:\Users\<name>`, `/home/<name>`, `/Users/<name>` paths.
- `--terms <file>` adds whole-word, case-sensitive private terms (names, internal project names). Keep that file outside
  the repository. The report gives `file:line` and the rule, never the matched text.

## Connects to
Run by CI (`.github/workflows/ci.yml`, job `deny-scan`). No imports from the tools.

## Command
`python scripts/deny_scan.py [folder] [--terms <file>]`. Exit 0 clean, 1 hits, 2 bad arguments or unreadable terms file.

## Tests
`scripts/test_deny_scan.py`; run `python -m unittest discover -s scripts -p "test_*.py"`.

## Not verified
- It is a backstop, not a privacy review: paraphrased private material, names not in the terms file and data in images
  are not caught.
