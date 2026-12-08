"""Scan a tree for things that must not be published: e-mail addresses, key shapes, home-folder paths, and (optionally)
a private list of terms such as names or internal project names.

Usage:  python scripts/deny_scan.py [folder] [--terms <file>]      (folder: default the current folder)
The terms file holds one term per line (# comments allowed). Keep it OUTSIDE the repository: it is the list of what
must not appear, so it must not be published either. A term matches case-sensitively, as a whole word (no letter or
digit touching either end). The report gives file:line and the rule, never the matched text.
HASHED_TERMS is a built-in list of terms this project must never publish, stored only as SHA-256 hashes of the
lower-cased word so the list does not publish them either; every run checks them (whole word, any case). A hash does
not stop someone who guesses a term from confirming it: keep private names in the --terms file.
Exit 0 clean, 1 hits, 2 bad arguments. Stdlib only. Tests: test_deny_scan.py beside this file.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
ALLOWED_EMAIL = re.compile(r"(?:@(?:example\.(?:com|org|net)|users\.noreply\.github\.com)"
                           r"|^noreply@anthropic\.com"                    # the co-author trailer, this address only
                           r"|^git@(?:github|gitlab|bitbucket)\.(?:com|org))$", re.I)   # last: SSH remotes
RULES = {
    # the domain starts with a letter, so image names like logo@2x.png are not addresses
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z][A-Za-z0-9-]*(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"),
    "aws-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "sk-key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "github-token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "private-key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "windows-home": re.compile(r"\b[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z]", re.I),
    "posix-home": re.compile(r"(?<![\w.])/(?:home|Users)/[A-Za-z]"),
}

# SHA-256 of a lower-cased word that must never appear in this tree: ASCII letters and digits, with `-` or `_` allowed
# inside (no other characters, no spaces). Add one with:
#   python -c "import hashlib; print(hashlib.sha256('<word>'.lower().encode()).hexdigest())"
HASHED_TERMS: tuple[str, ...] = (
    "99cad1a0cbd06588bc89678eba8c4911ad0507f0b3d59263562d2321e8866812",
)
TOKENS = (re.compile(r"[A-Za-z0-9]+"),                                # plain runs
          re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?"))      # runs joined by - or _


EXACT_ALLOWED = "noreply@anthropic.com"
# Characters a real address may hold before the part the e-mail rule matches (RFC 5322 atext the rule leaves out).
# Next to the exact allowed address they mean a different, longer address, so it is a hit.
LOCAL_PART_EXTRA = set("!#$&'*/=?^{|}~")   # not the backtick: Markdown code spans wrap addresses


def _allowed_email(line: str, m: re.Match) -> bool:
    if not ALLOWED_EMAIL.search(m.group(0)):
        return False
    if m.group(0).lower() == EXACT_ALLOWED and m.start() > 0 and line[m.start() - 1] in LOCAL_PART_EXTRA:
        return False
    return True


@dataclass
class Hit:
    path: str
    line: int
    rule: str


def load_terms(path) -> list[str]:
    out = []
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        term = raw.strip()
        if term and not term.startswith("#"):
            out.append(term)
    return out


def _files(root: Path):
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not any(part in SKIP_DIRS for part in rel.parts[:-1]):
            yield p, rel.as_posix()


def _hashed_hit(line: str, hashed: frozenset) -> bool:
    return any(hashlib.sha256(tok.lower().encode()).hexdigest() in hashed
               for rx in TOKENS for tok in rx.findall(line))


def scan(root, terms=(), hashed=None) -> list[Hit]:
    root = Path(root)
    hashed = frozenset(HASHED_TERMS if hashed is None else hashed)
    term_res = [re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])") for t in terms]
    hits = []
    for p, rel in _files(root):
        data = p.read_bytes()
        if b"\x00" in data[:8192]:
            continue                                        # binary
        text = data.decode("utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            for rule, rx in RULES.items():
                for m in rx.finditer(line):
                    if rule == "email" and _allowed_email(line, m):
                        continue
                    hits.append(Hit(rel, n, rule))
                    break
            if any(rx.search(line) for rx in term_res):
                hits.append(Hit(rel, n, "term"))
            if hashed and _hashed_hit(line, hashed):
                hits.append(Hit(rel, n, "hashed-term"))
    return hits


def render(hits) -> str:
    lines = [f"{h.path}:{h.line}  {h.rule}" for h in hits]
    lines.append(f"RESULT: {'FAIL' if hits else 'PASS'}  {len(hits)} hit(s)")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deny_scan.py", description=__doc__.split("\n")[0])
    ap.add_argument("folder", nargs="?", default=".")
    ap.add_argument("--terms", help="file of private terms, one per line (keep it outside the repository)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2                    # --help is not an error
    root = Path(args.folder)
    if not root.is_dir():
        print(f"deny_scan.py: error: {root} is not a folder", file=sys.stderr)
        return 2
    try:
        terms = load_terms(args.terms) if args.terms else []
    except (OSError, UnicodeDecodeError) as exc:
        print(f"deny_scan.py: error: cannot read the terms file: {exc}", file=sys.stderr)
        return 2
    hits = scan(root, terms)
    print(render(hits))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
