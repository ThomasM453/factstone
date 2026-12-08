# scripts/deny_scan.py

Last verified: 2026-12-07 against 6ac6996 (branch feat/launch-readiness; the code this doc describes is unchanged after it).

## Purpose
A publishing guard for this repository (and for any library you share): it fails when the tree holds an e-mail address,
a key shape or a home-folder path, or one of your own private terms.

## How it works
- Walks the tree (skipping `.git`, `__pycache__`, virtual environments and binary files) and applies fixed patterns:
  e-mail addresses, AWS, `sk-` and GitHub token shapes, PEM private-key headers, and `C:\Users\<name>`,
  `/home/<name>`, `/Users/<name>` paths.
- Allowed e-mail addresses: any address at the example domains (`example.com`, `.org`, `.net`), GitHub no-reply
  addresses, SSH remotes such as `git@github.com`, and exactly one other address, `noreply@anthropic.com` (the
  co-author trailer of AI-assisted commits), and not when a character an address may hold (such as `!` or `'`) sits
  just before it. Any other address at that domain is a hit (decision D36,
  [13](../13-decisions.md)).
- Not checked: phone numbers, `Bearer ` tokens, long hex or base64 runs ([09](../09-security.md)).
- Built-in hashed terms: `HASHED_TERMS` is an optional built-in list (empty as shipped) of SHA-256 hashes of
  lower-cased words a repository must never contain. Every run splits each line into letter-and-digit runs, and
  into runs joined by `-` or `_`, and hashes each, so the match is whole-word and case-insensitive, and the list does not publish the words (decision
  D41, [13](../13-decisions.md)). Rule name in the report: `hashed-term`.
- `--terms <file>` adds whole-word, case-sensitive private terms (names, internal project names). Keep that file outside
  the repository. The report gives `file:line` and the rule, never the matched text.

## Connects to
Run by CI (`.github/workflows/ci.yml`, job `deny-scan`). No imports from the tools.

## Command
`python scripts/deny_scan.py [folder] [--terms <file>]`. Exit 0 clean, 1 hits, 2 bad arguments or unreadable terms file.

## Tests
`scripts/test_deny_scan.py`; run `python -m unittest discover -s scripts -p "test_*.py"`.

## Not verified
- A hashed term hides a word from readers, not from someone who guesses it and hashes the guess: names and
  account handles belong in the `--terms` file, kept outside the repository.
- A hashed term written with a different separator (`Foo-Bar` for a term `foobar`) is not matched, nor is a term that
  holds other characters (a space, a dot).
- It is a backstop, not a privacy review: paraphrased private material, names not in the terms file and data in images
  are not caught.
