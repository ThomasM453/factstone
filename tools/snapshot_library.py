"""Snapshot / compare a Factstone library around a filing (docs/04-filing-and-verify.md, Verify).

Usage:
  python tools/snapshot_library.py save    [--root <library>] [--out <file.json>]
  python tools/snapshot_library.py compare <snapshot.json> [--root <library>] [--expect <relpath> ...] [--diff]
  (--root defaults to the current folder)

save     Writes {"root", "taken", "files": {relpath: {"sha256", "text"}}} for every top-level *.md, factstone.toml,
         _archive/*.md, tools/*.py and <folder>/*.md for each subject folder in README's folder table
         (check_library.subject_folders, at most two levels deep) (text decoded utf-8-sig; null if not UTF-8, or over
         64 KB except for the append-only LOG.md / _archive/STALE.md, which are always kept whole). Refuses a --root
         that is not a folder holding LOG.md and INDEX.md. Default --out: a new
         factstone-snapshot-YYYYMMDD-HHMMSS-<random>.json in the system temp folder. Prints the path. Never writes
         under --root.
compare  One line per file: "unchanged|changed|added|removed  <relpath>". INDEX.md, LOG.md and _archive/STALE.md may
         always change, but LOG.md and _archive/STALE.md only by appending (the old lines are the first lines of the
         new file; line endings and BOM are ignored) unless the path is in --expect. Any other changed/added/removed
         path must be in --expect. --diff prints a unified diff for every changed/added/removed text file.
         Warnings (never a failure): LOG.md unchanged (every filing logs); an --expect path that did not change;
         files in any folder of the library that the snapshot does not track (other extensions, unlisted or nested
         folders; hidden folders and __pycache__ skipped). Paths in --expect may use \\ or /.
         Exit 0 "RESULT: PASS", 1 "RESULT: FAIL  unexpected: <paths>", 2 bad snapshot or snapshot of another root.
Stdlib only. Tests: test_snapshot_library.py beside this file.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_library import CONFIG_NAME, MAX_FOLDER_DEPTH, subject_folders  # noqa: E402  (one README folder parser)

PATTERNS = ("*.md", CONFIG_NAME, "_archive/*.md", "tools/*.py")   # plus <folder>/*.md per README subject folder
ALWAYS_ALLOWED = ("INDEX.md", "LOG.md", "_archive/STALE.md")
APPEND_ONLY = ("LOG.md", "_archive/STALE.md")
TEXT_MAX_BYTES = 64 * 1024          # text kept up to this size; APPEND_ONLY files are always kept whole
REQUIRED_FILES = ("LOG.md", "INDEX.md")
SNAPSHOT_PREFIX = "factstone-snapshot-"


def _rel(path: str) -> str:
    rel = path.replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def _inside(path: Path, root: Path) -> bool:
    p, r = os.path.normcase(str(Path(path).resolve())), os.path.normcase(str(Path(root).resolve()))
    return p == r or p.startswith(r.rstrip("\\/") + os.sep)


def subject_dirs(root: Path) -> list[str]:
    """Subject folders README lists (at most MAX_FOLDER_DEPTH levels deep); [] if README is missing or not UTF-8."""
    try:
        text = (Path(root) / "README.md").read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return []
    return [f for f in subject_folders(text) if len(f.split("/")) <= MAX_FOLDER_DEPTH]


def _candidates(root: Path) -> list[Path]:
    """Every path read_tree may track: PATTERNS, then <folder>/*.md per README subject folder."""
    found = [p for pattern in PATTERNS for p in sorted(root.glob(pattern))]
    for folder in subject_dirs(root):
        if (root / folder).is_dir():
            found += sorted((root / folder).glob("*.md"))
    return found


def read_tree(root: Path) -> dict:
    """{relpath: {"sha256": hex, "text": str | None}} for every tracked file under root."""
    root = Path(root)
    files = {}
    for p in _candidates(root):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        data = p.read_bytes()
        text = None
        if len(data) <= TEXT_MAX_BYTES or rel in APPEND_ONLY:
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = None
        files[rel] = {"sha256": hashlib.sha256(data).hexdigest(), "text": text}
    return files


def untracked(root: Path, tracked) -> list[str]:
    """Files in any folder under root that read_tree does not track (other extensions, unlisted or nested folders).
    Top-level files are not reported; hidden folders and __pycache__ are skipped."""
    root, found = Path(root), []
    for p in sorted(root.rglob("*")):
        parts = p.relative_to(root).parts
        if len(parts) < 2 or not p.is_file() or any(d.startswith(".") or d == "__pycache__" for d in parts[:-1]):
            continue
        rel = "/".join(parts)
        if rel not in tracked:
            found.append(rel)
    return found


def save(root: Path, out: Path | None = None) -> Path:
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError(f"library root is not a folder: {root}")
    missing = [n for n in REQUIRED_FILES if not (root / n).is_file()]
    if missing:
        raise ValueError(f"{root} is not a library (missing {', '.join(missing)})")
    if out is None:
        if _inside(Path(tempfile.gettempdir()), root):
            raise ValueError(f"the temp folder {tempfile.gettempdir()} is inside the library; pass --out")
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        fd, name = tempfile.mkstemp(prefix=f"{SNAPSHOT_PREFIX}{stamp}-", suffix=".json")
        os.close(fd)
        out = Path(name)
    out = Path(out)
    if _inside(out, root):
        raise ValueError(f"snapshot must not be written inside the library: {out}")
    snapshot = {"root": str(root), "taken": datetime.now().isoformat(timespec="seconds"), "files": read_tree(root)}
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _diff(rel: str, old: str | None, new: str | None, old_missing: bool, new_missing: bool) -> list[str]:
    if (old is None and not old_missing) or (new is None and not new_missing):
        return [f"(no text diff for {rel}: over 64 KB or not UTF-8)"]
    lines = list(difflib.unified_diff((old or "").splitlines(), (new or "").splitlines(),
                                      fromfile="/dev/null" if old_missing else f"a/{rel}",
                                      tofile="/dev/null" if new_missing else f"b/{rel}", lineterm=""))
    return lines or [f"(no text change in {rel}: line endings, BOM or bytes only)"]


def _append_only_problem(old_text: str | None, new_text: str | None) -> str | None:
    """Why an append-only file's change is not a pure append, or None if it is (lines compared, not characters)."""
    if old_text is None or new_text is None:
        return "is no longer UTF-8 text (or over the size cap)"
    old_l, new_l = old_text.splitlines(), new_text.splitlines()
    if new_l[:len(old_l)] != old_l:
        return "is append-only (an existing line changed or was removed)"
    return None


def _load_snapshot(snapshot: Path) -> tuple[dict, str, dict]:
    """(snapshot, root, files) or ValueError naming what is wrong."""
    try:
        snap = json.loads(Path(snapshot).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(str(exc)) from exc
    if not isinstance(snap, dict) or not isinstance(snap.get("root"), str) or not isinstance(snap.get("files"), dict):
        raise ValueError("not a snapshot (needs a 'root' string and a 'files' object)")
    for rel, entry in snap["files"].items():
        if not (isinstance(entry, dict) and isinstance(entry.get("sha256"), str)
                and isinstance(entry.get("text"), (str, type(None)))):
            raise ValueError(f"entry for {rel!r} needs 'sha256' (string) and 'text' (string or null)")
    return snap, snap["root"], snap["files"]


def compare(snapshot: Path, root: Path, expect=(), diff: bool = False) -> tuple[int, str]:
    try:
        snap, old_root, old_files = _load_snapshot(snapshot)
    except ValueError as exc:
        return 2, f"Cannot read snapshot {snapshot}: {exc}\nRESULT: FAIL  bad snapshot"
    root = Path(root).resolve()
    if not _same_path(Path(old_root), root):
        return 2, (f"Snapshot root {old_root} != library root {root}; compare against the library you snapshotted."
                   "\nRESULT: FAIL  root mismatch")
    expected = {_rel(e) for e in expect}
    new_files = read_tree(root)
    out, unexpected, diffs = [f"Library: {root}", f"Snapshot: {snapshot} (taken {snap.get('taken', '?')})"], [], []
    changed = set()
    for rel in sorted(set(old_files) | set(new_files)):
        old, new = old_files.get(rel), new_files.get(rel)
        if old and new and old["sha256"] == new["sha256"]:
            out.append(f"unchanged  {rel}")
            continue
        changed.add(rel)
        state = "added" if old is None else "removed" if new is None else "changed"
        out.append(f"{state}  {rel}")
        old_text, new_text = (old or {}).get("text"), (new or {}).get("text")
        if rel in expected:
            pass
        elif rel in APPEND_ONLY and state == "changed":
            problem = _append_only_problem(old_text, new_text)
            if problem:
                out.append(f"FAIL {rel} {problem}; pass --expect {rel} only for an approved edit "
                           f"(a STALE purge the owner approved, or a format-header change)")
                unexpected.append(rel)
        elif rel not in ALWAYS_ALLOWED or state != "changed":
            unexpected.append(rel)
        if diff:
            diffs += _diff(rel, old_text, new_text, old is None, new is None)
    if old_files.get("LOG.md") and new_files.get("LOG.md") and \
            old_files["LOG.md"]["sha256"] == new_files["LOG.md"]["sha256"]:
        out.append("WARN LOG.md unchanged (every filing logs)")
    out += [f"WARN expected but unchanged: {rel}" for rel in sorted(expected - changed)]
    out += [f"WARN untracked: {rel} (not covered by the snapshot; check it by hand)"
            for rel in untracked(root, new_files)]
    if diffs:
        out += ["", "--- diff ---", *diffs, ""]
    out.append("RESULT: " + (f"FAIL  unexpected: {', '.join(unexpected)}" if unexpected else "PASS"))
    return (1 if unexpected else 0), "\n".join(out)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="snapshot_library.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_save = sub.add_parser("save", help="snapshot the library (written outside it)")
    p_save.add_argument("--root", default=None, help="library folder (default: the current folder)")
    p_save.add_argument("--out")
    p_cmp = sub.add_parser("compare", help="compare the library with a snapshot")
    p_cmp.add_argument("snapshot")
    p_cmp.add_argument("--root", default=None, help="library folder (default: the current folder)")
    p_cmp.add_argument("--expect", nargs="+", default=[], metavar="RELPATH")
    p_cmp.add_argument("--diff", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else Path.cwd()
    if args.cmd == "save":
        try:
            path = save(root, Path(args.out) if args.out else None)
        except ValueError as exc:
            parser.error(str(exc))
        print(path)
        return 0
    code, text = compare(Path(args.snapshot), root, expect=args.expect, diff=args.diff)
    print(text)
    return code


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
