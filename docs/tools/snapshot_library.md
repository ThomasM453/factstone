# tools/snapshot_library.py

Last verified: 2026-12-06 against v0.1, the first public version.

## Purpose
The before/after record for a filing (Verify, [04](../04-filing-and-verify.md)): `save` hashes every library file before
the first write; `compare` proves that only the named files changed, and that `LOG.md` and `_archive/STALE.md` only grew.

## How it works
- `save` reads every top-level `*.md`, `factstone.toml`, `_archive/*.md`, `tools/*.py` and the subjects in the README's
  folders, and writes their SHA-256 and text to a JSON file outside the library (default: the system temp folder;
  refused if that folder is inside the library).
- `compare` hashes the tree again and prints one line per file. A change to anything but INDEX, LOG and STALE must be
  named with `--expect`; LOG and STALE must be pure appends (lines compared, so line endings and a BOM do not count).
  It warns about an unchanged LOG, expected-but-unchanged paths and files it cannot see.

## Connects to
- `check_library.py` for the README folder parser (`subject_folders`) and the config file name.

## Settings
None of its own. `TEXT_MAX_BYTES` (64 KB of text kept per file) is part of the tool.

## Command
`python tools/snapshot_library.py save [--root <library>] [--out <file>]`, then
`python tools/snapshot_library.py compare <snapshot> [--root <library>] [--expect <paths>] [--diff]`
(`--root` defaults to the current folder). Exit 0 pass, 1 unexpected change, 2 bad snapshot or another library.

## Tests
`tools/test_snapshot_library.py`; run `python -m unittest discover -s tools -p "test_*.py"`.

## Not verified
- Libraries on network drives or with symlinked folders (paths are compared after `resolve()`).
