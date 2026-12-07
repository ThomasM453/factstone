"""Structural check for a Factstone library.

Usage:  python tools/check_library.py [library_root]          (default: the current folder)
Prints PASS/FAIL per item and any warnings; exit code 0 when every item passes (warnings never fail), 1 if any item
fails, 2 if the folder does not exist or its factstone.toml is invalid.
Stdlib only. Settings: <library>/factstone.toml (factstone_config.py). Tests: test_check_library.py beside this file.

Subject folders are the rows of README's folder table whose first cell is a backticked folder ending in / or \\
(`Shared-Topics/`, `Project-A/`, `Project-A/Benchmarks/`); `_archive/` and `tools/` are never subject folders. A subject
is a *.md directly inside a listed folder. INDEX links are relative: spaces as %20 (`Field%20Notes/x.md`) or <...>.

Items
  C1 README.md, INDEX.md, LOG.md exist
  C2 every subject file (in a listed folder) is linked from INDEX.md
  C3 every relative INDEX.md link to a .md in a folder resolves to a subject file
  C4 every subject has frontmatter: subject (= file name), status, last_verified, review_by, >=1 source
  C5 no subject file over subject_max_bytes
  C6 INDEX.md is readable and has one row per subject: every linked subject is the first link of exactly one
     uncommented table line (`|`), so a subject cannot lose its row to a link inside another (size is W3, not C6)
  C7 no subject or INDEX line cites a path in [exclusions] path_markers
  C8 every LOG.md entry line is "- YYYY-MM-DD · <action> · ..." with a real date, an action from LOG_ACTIONS,
     and a date no earlier than the entry above it (newest at the bottom)
  C9 subject file names are lowercase-hyphen slugs
  C10 every created/updated/superseded/purged LOG line (dated on/after [log] verify_from, when set) ends with the
      field "verified: <how>"; created/superseded name an audit in that last field; purged names the approver
      ([log] purge_approver) in a note or that field; an updated line (on/after [log] change_from, when set) carries
      "change: minor|status|text-out" (kinds joined with +) as the field before "verified:" and names an audit unless
      the kind is exactly minor
  C11 every listed folder exists and is at most two levels deep; a two-level folder sits in a listed folder of Kind
      "desk" and has Kind "desk category" (holds at least category_min_subjects subjects) or "desk sub-folder"
      (approved by the owner); every *.md outside the top level, _archive/, tools/ and hidden or __pycache__ folders
      sits directly in a listed folder (an empty listed folder is fine)
  W1 (warning only) review_by date has passed: the subject needs a re-check before anyone relies on it
  W2 (warning only) a family (a slug's first word) has more subject files or INDEX row bytes than its limit
     ([limits.families], else family_default): propose a category change (docs/05-growth.md, Families)
  W3 (warning only) INDEX is above its prune budget, index_prune_lines or index_prune_bytes: run the INDEX prune
     (docs/05-growth.md). There is no hard cap: INDEX grows as needed
  W4 (warning only) a subject has no Summary: neither a '## Summary' heading nor a '**Summary' paragraph before the
     first '##' (fenced code ignored). Section reads (search_library.py section) then fall back to the whole file
  W5 (warning only) search-first latch due: [search] search_first is still "auto" while auto would be on
     (subjects_threshold or W3), or LOG shows an INDEX prune after the search tool's rollout line. Set it to "on"
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from factstone_config import (CONFIG_NAME, DEFAULT, Config, ConfigError, load_config,  # noqa: E402,F401
                              norm_path_text as _norm)

STATUSES = {"verified", "partly-verified", "unverified"}
REQUIRED_KEYS = ("subject", "status", "last_verified", "review_by", "sources")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# A relative Markdown link to a .md: (path) with %20 for spaces, or (<path with spaces>); optional #anchor and "title".
# No ':' allowed, so URLs and drive paths (C:/...) never count as links and stay visible to C7.
LINK = re.compile(r'\]\(\s*(?:<([^<>\n:#]+?\.md)(?:#[^<>\n]*)?>|([^()<>#\s:]+?\.md)(?:#[^)\s]*)?)(?:\s+"[^"]*")?\s*\)')
FOLDER_ROW = re.compile(r"^\s*\|\s*`([^`\n]+?)[\\/]`\s*\|([^|\n]*)", re.M)   # README row whose first cell is `<folder>/`
DESK_KIND = "desk"                                                  # Kind of a folder that may hold sub-folders
SUB_FOLDER_KINDS = {"desk category", "desk sub-folder"}             # made by a filing / approved by the owner
CATEGORY_KIND = "desk category"
RESERVED_DIRS = {"_archive", "tools", "__pycache__"}               # never subject folders
MAX_FOLDER_DEPTH = 2                                                # `<desk>/<category>/` at most
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
LOG_ENTRY = re.compile(r"^- (\d{4}-\d{2}-\d{2}) · \S")
LOG_BULLETISH = re.compile(r"^\s*(?:[-*+]\s|-\d)")
LIST_ITEM = re.compile(r"^\s*-(?:\s+|$)")
FILING_ACTIONS = {"created", "updated", "superseded", "purged"}
LOG_ACTIONS = FILING_ACTIONS | {"flag", "reviewed"}      # the six actions in LOG.md's header
LOG_SEP = " · "
VERIFIED_PREFIX = "verified: "
CHANGE_PREFIX = "change: "
CHANGE_KINDS = {"minor", "status", "text-out"}
AUDIT_ACTIONS = {"created", "superseded"}   # always need an audit; updated needs one unless change: minor
# W4, W5 and search_library.py share these. A Summary heading is "## Summary" alone or followed by ':', '(', an em/en dash
# or a spaced hyphen, so "## Summary quality and verification" and "## Summary-level view" are not the Summary; the bold
# form sits before the first ##. An Open heading is any heading whose first word is "Open" ("Open", "Open questions",
# "Open / uncertain"), never "Open-source" or "Openness".
SUMMARY_HEADING = re.compile(r"^summary(?:\s*$|\s*[:(—–]|\s+-(?:\s|$))", re.I)
OPEN_HEADING = re.compile(r"^open\b(?!-)", re.I)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")              # a fence line: ``` or ~~~ (3 or more), CommonMark style
HEADING_LINE = re.compile(r"^(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")   # '## C#' keeps 'C#'; '## Rust ##' is 'Rust'
LATCH_LOG_MARK, PRUNE_LOG_MARK = "search_library", "INDEX prune"   # W5: rollout line, then a prune line after it


@dataclass
class Report:
    items: list = field(default_factory=list)      # (item_id, ok, detail)
    warnings: list = field(default_factory=list)   # (warning_id, text)

    def warn(self, wid: str, text: str):
        self.warnings.append((wid, text))

    def add(self, item_id: str, problems: list[str], what: str):
        self.items.append((item_id, not problems, what if not problems else "; ".join(problems)))

    @property
    def ok(self) -> bool:
        return all(ok for _, ok, _ in self.items)

    def render(self) -> str:
        lines = [f"{item_id} {'PASS' if ok else 'FAIL'}  {detail}" for item_id, ok, detail in self.items]
        lines += [f"{wid} WARN  {w}" for wid, w in self.warnings]
        lines.append("RESULT: " + ("PASS" if self.ok else "FAIL"))
        return "\n".join(lines)


def parse_frontmatter(text: str):
    """Return dict for a leading '---' block, or None. A key followed by '- item' lines becomes a list."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None
    meta, current = {}, None
    for raw in lines[1:end]:
        if LIST_ITEM.match(raw) and current:
            if isinstance(meta[current], list):
                meta[current].append(_clean(LIST_ITEM.sub("", raw, count=1)))
            continue
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", raw)
        if m:
            current = m.group(1)
            value = _clean(m.group(2))
            meta[current] = value if value else []
    return meta


def _clean(value: str) -> str:
    """Drop a trailing ' # comment' and surrounding quotes."""
    value = re.sub(r"\s+#.*$", "", value.strip()).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1].strip()
    return value


def _date(value) -> date | None:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _read(path: Path) -> tuple[str, str | None]:
    """Text of a file (BOM tolerated) and an error string if it is not UTF-8."""
    try:
        return path.read_bytes().decode("utf-8-sig"), None
    except UnicodeDecodeError as exc:
        return "", f"{path.name}: not UTF-8 ({exc.reason} at byte {exc.start}); re-save as UTF-8"


def _relpath(raw: str, decode: bool = True) -> str:
    """'./Field%20Notes\\x.md' -> 'Field Notes/x.md' (%-decoded if decode, forward slashes, no leading ./ or
    trailing /)."""
    path = (unquote(raw) if decode else raw).replace("\\", "/").strip()
    while path.startswith("./"):
        path = path[2:]
    return path.strip("/")


def fence_step(state, line: str):
    """One line of fence tracking: returns (new state, is_fence_line). state is None outside code, else (char, length);
    a fence closes only on the same character, at least as long, with nothing after it (so a ```` block may hold ```)."""
    m = FENCE.match(line.rstrip("\r\n"))
    if state is None:
        return ((m.group(1)[0], len(m.group(1))), True) if m else (None, False)
    if m and m.group(1)[0] == state[0] and len(m.group(1)) >= state[1] and not m.group(2).strip():
        return None, True
    return state, False


def frontmatter_end(lines: list) -> int:
    """Index of the first line after a closed leading '---' block; 0 when there is none or it is not closed."""
    if lines and lines[0].strip() == "---":
        return next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    return 0


def body_lines(lines: list, start: int = 0):
    """(index, line, heading match or None) for every line outside fenced code, from start (fence lines skipped)."""
    state = None
    for i in range(start, len(lines)):
        state, is_fence = fence_step(state, lines[i])
        if is_fence or state is not None:
            continue
        line = lines[i].rstrip("\r\n")
        yield i, line, HEADING_LINE.match(line)


def has_summary(text: str) -> bool:
    """True if a subject has a '## Summary' heading (SUMMARY_HEADING) anywhere, or a line starting '**Summary' before the
    first '##' heading. Frontmatter (when closed) and fenced code are skipped: the same reading as search_library (W4)."""
    lines = text.splitlines()
    seen_h2 = False
    for _, line, m in body_lines(lines, frontmatter_end(lines)):
        if m and len(m.group(1)) == 2:
            seen_h2 = True
            if SUMMARY_HEADING.match(m.group(2).strip()):
                return True
        elif not seen_h2 and line.lstrip().startswith("**Summary"):
            return True
    return False


def latch_due(root: Path, cfg: Config, setting: str | None = None, log_text: str = "") -> str | None:
    """W5 reason text, or None. Due when the search-first setting is "auto" and either auto would be on now
    (subjects_threshold or W3) or LOG shows an INDEX prune (W3 fired, then a prune hid it); when LOG has a line naming
    search_library (the tool's rollout), only prunes after it count. setting overrides the configured value (tests and
    evaluation)."""
    try:
        import search_library as sl
    except ImportError:
        return None
    if (setting or cfg.search_first) != "auto":
        return None
    st = sl.mode_state(root, setting="auto", cfg=cfg)
    if st["mode"] == "on":
        return (f"{st['subjects']}/{st['subjects_threshold']} subjects, INDEX {st['index_lines']}/"
                f"{st['index_lines_budget']} lines, {st['index_bytes']}/{st['index_bytes_budget']} bytes")
    lines = log_text.splitlines()
    first = next((n for n, l in enumerate(lines) if LATCH_LOG_MARK in l), -1)   # no rollout line: every prune counts
    later = next((l for l in lines[first + 1:] if PRUNE_LOG_MARK in l), None)
    if later:
        since = " after the search tool's rollout" if first >= 0 else ""
        return f"LOG has an {PRUNE_LOG_MARK}{since} ({later[2:12]})"
    return None


def link_paths(text: str) -> list[str]:
    """Relative .md link targets in folders (a '/' in the path), decoded, in text order."""
    out = []
    for m in LINK.finditer(text):
        path = _relpath(m.group(1) or m.group(2))
        if "/" in path:
            out.append(path)
    return out


def subject_folders(readme_text: str) -> list[str]:
    """Folders listed in README's folder table (first cell `<folder>/`), in table order, without reserved names."""
    out = []
    for m in FOLDER_ROW.finditer(readme_text):
        folder = _relpath(m.group(1), decode=False)             # README names are literal folder names
        parts = folder.split("/")
        if folder and parts[0] not in RESERVED_DIRS and not parts[0].startswith(".") and folder not in out:
            out.append(folder)
    return out


def folder_kinds(readme_text: str) -> dict[str, str]:
    """{folder: its row's second cell, stripped} for README's folder table (the first row wins on a repeat)."""
    out = {}
    for m in FOLDER_ROW.finditer(readme_text):
        out.setdefault(_relpath(m.group(1), decode=False), m.group(2).strip())
    return out


def valid_folders(root: Path, readme_text: str) -> tuple[list[str], list[str]]:
    """(folders that hold subjects, C11 problems) for README's folder table: a listed folder counts only if it exists, is
    at most MAX_FOLDER_DEPTH deep, and a sub-folder sits in a listed desk folder with a sub-folder Kind. Shared with
    search_library.py so both tools agree on what a subject is."""
    problems, listed = [], []
    folders, kinds = subject_folders(readme_text), folder_kinds(readme_text)
    for folder in folders:
        parent = folder.rsplit("/", 1)[0] if "/" in folder else ""
        if len(folder.split("/")) > MAX_FOLDER_DEPTH:
            problems.append(f"README folder '{folder}/' is more than {MAX_FOLDER_DEPTH} levels deep")
        elif parent and parent not in folders:
            problems.append(f"README folder '{folder}/': its parent '{parent}/' is not listed")
        elif parent and kinds.get(parent, "").lower() != DESK_KIND:
            problems.append(f"README folder '{folder}/': its parent '{parent}/' is not a desk folder")
        elif parent and kinds.get(folder, "").lower() not in SUB_FOLDER_KINDS:
            problems.append(f"README folder '{folder}/': Kind '{kinds.get(folder, '')}' is not one of "
                            f"{sorted(SUB_FOLDER_KINDS)}")
        elif not (Path(root) / folder).is_dir():
            problems.append(f"README folder '{folder}/' does not exist")
        else:
            listed.append(folder)
    return listed, problems


def family_of(slug: str) -> str:
    """A subject's family: the first word of its slug ('recipe-bread-flour' -> 'recipe')."""
    return slug.split("-", 1)[0]


def family_stats(stems, index_text: str) -> dict[str, tuple[int, int]]:
    """{family: (subject files on disk, bytes of the uncommented INDEX lines linking a subject of that family)}.
    Only slug-shaped names count (C9 reports the rest). Line bytes include the line ending, like C6 measures on disk.
    A line with several subject links counts once, for its first link."""
    counts, sizes = {}, {}
    for stem in stems:
        if SLUG.match(stem):
            fam = family_of(stem)
            counts[fam] = counts.get(fam, 0) + 1
    for line in HTML_COMMENT.sub("", index_text).splitlines(keepends=True):
        paths = link_paths(line)
        stem = Path(paths[0]).stem if paths else ""
        if SLUG.match(stem):
            fam = family_of(stem)
            sizes[fam] = sizes.get(fam, 0) + len(line.encode("utf-8"))
    return {f: (counts.get(f, 0), sizes.get(f, 0)) for f in sorted(set(counts) | set(sizes))}


def family_warnings(stats: dict[str, tuple[int, int]], cfg: Config = None) -> list[str]:
    """W2 texts, one per family over its limit (strictly greater), in family order."""
    cfg = cfg or DEFAULT
    out = []
    for fam, (n, b) in stats.items():
        max_n, max_b = cfg.families.get(fam, cfg.family_default)
        if n > max_n or b > max_b:
            out.append(f"family '{fam}-': {n} subjects, {b} INDEX bytes (limit {max_n} / {max_b}); "
                       "propose a category change (docs/05-growth.md, Families)")
    return out


def check(root: Path, today: date | None = None, search_first: str | None = None, cfg: Config | None = None) -> Report:
    """Check the library at root. cfg defaults to the library's factstone.toml (ConfigError if it is invalid);
    search_first overrides its [search] search_first for W5 (tests and evaluation)."""
    today = today or date.today()
    root = Path(root)
    cfg = cfg or load_config(root)
    report = Report()
    index_path, log_path, readme_path = root / "INDEX.md", root / "LOG.md", root / "README.md"

    missing = [n for n in ("README.md", "INDEX.md", "LOG.md") if not (root / n).is_file()]
    report.add("C1", [f"missing {n}" for n in missing], "README.md, INDEX.md, LOG.md present")

    readme_text = _read(readme_path)[0] if readme_path.is_file() else ""
    listed, c11 = valid_folders(root, readme_text)
    kinds = folder_kinds(readme_text)
    for p in sorted(root.rglob("*.md")):
        parts = p.relative_to(root).parts
        if len(parts) == 1 or parts[0] in RESERVED_DIRS or not p.is_file() or \
                any(d.startswith(".") or d == "__pycache__" for d in parts[:-1]):
            continue
        if "/".join(parts[:-1]) not in listed:
            c11.append(f"{'/'.join(parts)}: not in a folder listed in README's folder table")

    index_text, index_err = _read(index_path) if index_path.is_file() else ("", None)
    linked = set(link_paths(HTML_COMMENT.sub("", index_text)))
    subjects = [p for folder in listed for p in sorted((root / folder).glob("*.md")) if p.is_file()]
    on_disk = {p.relative_to(root).as_posix() for p in subjects}
    for folder in listed:
        if kinds.get(folder, "").lower() == CATEGORY_KIND:
            n = sum(1 for p in subjects if p.parent == root / folder)
            if n < cfg.category_min_subjects:
                c11.append(f"'{folder}/' holds {n} subject(s); a desk category needs {cfg.category_min_subjects}")

    report.add("C2", [f"{p} not in INDEX" for p in sorted(on_disk - linked)],
               f"{len(on_disk)} subject file(s) in {len(listed)} folder(s) all listed in INDEX")
    report.add("C3", [f"INDEX links missing {p}" for p in sorted(linked - on_disk)],
               f"{len(linked)} INDEX link(s) all resolve")

    c4, c5, c7, c9 = [], [], [], []
    for p in subjects:
        text, err = _read(p)
        meta = None if err else parse_frontmatter(text)
        if err:
            c4.append(err)
        elif meta is None:
            c4.append(f"{p.name}: no frontmatter")
        else:
            missing_keys = {k for k in REQUIRED_KEYS if k not in meta or meta[k] in ("", [])}
            c4 += [f"{p.name}: missing {k}" for k in REQUIRED_KEYS if k in missing_keys]
            for key in ("subject", "status", "last_verified", "review_by"):
                if key not in missing_keys and not isinstance(meta[key], str):
                    c4.append(f"{p.name}: {key} must be a single value, not a list")
            sources = meta.get("sources")
            if "sources" not in missing_keys and not (
                    isinstance(sources, list) and any(s for s in sources)):
                c4.append(f"{p.name}: sources must be '- <path or URL>' lines with at least one entry")
            if isinstance(meta.get("subject"), str) and meta["subject"] and meta["subject"] != p.stem:
                c4.append(f"{p.name}: subject '{meta.get('subject')}' != file name")
            status = meta.get("status")
            if isinstance(status, str) and status and status not in STATUSES:
                c4.append(f"{p.name}: status '{status}' not in {sorted(STATUSES)}")
            lv, rb = _date(meta.get("last_verified")), _date(meta.get("review_by"))
            if "last_verified" not in missing_keys and lv is None:
                c4.append(f"{p.name}: last_verified not a valid YYYY-MM-DD date")
            elif lv and lv > today:
                c4.append(f"{p.name}: last_verified is in the future")
            if "review_by" not in missing_keys and rb is None:
                c4.append(f"{p.name}: review_by not a valid YYYY-MM-DD date")
            elif lv and rb and rb <= lv:
                c4.append(f"{p.name}: review_by must be after last_verified")
            elif rb and rb < today:
                report.warn("W1", f"{p.name}: review_by {rb} has passed; re-check before relying on it")
        if not err and not has_summary(text):
            report.warn("W4", f"{p.name}: no Summary ('## Summary' heading or '**Summary:**' paragraph before the "
                              "first '##'); add one at its next filing")
        size = p.stat().st_size
        if size > cfg.subject_max_bytes:
            c5.append(f"{p.name}: {size} bytes > {cfg.subject_max_bytes}")
        low = _norm(text)
        c7 += [f"{p.name}: cites excluded path '{m}'" for m in cfg.path_markers if m in low]
        if not SLUG.match(p.stem):
            c9.append(f"{p.name}: not a lowercase-hyphen slug")

    report.add("C4", c4, f"frontmatter complete in {len(subjects)} subject(s)")
    report.add("C5", c5, f"all subjects <= {cfg.subject_max_bytes} bytes")

    n_lines = len(index_text.splitlines())
    n_bytes = index_path.stat().st_size if index_path.is_file() else 0   # on disk, like C5
    c6, rows = ([index_err] if index_err else []), {}
    for line in HTML_COMMENT.sub("", index_text).splitlines():
        paths = link_paths(line) if line.lstrip().startswith("|") else []    # a row is a table line; its subject the first link
        if paths:
            rows[paths[0]] = rows.get(paths[0], 0) + 1
    c6 += [f"{p} has {n} INDEX rows (one per subject)" for p, n in sorted(rows.items()) if n > 1]
    c6 += [f"{p} has 0 INDEX rows (linked only inside another line)" for p in sorted(on_disk & linked) if p not in rows]
    report.add("C6", c6, f"INDEX {n_lines} lines, {n_bytes} bytes, one row per subject "
                         f"(prune budget {cfg.index_prune_lines} / {cfg.index_prune_bytes}: W3)")
    stats = family_stats([p.stem for p in subjects], index_text)
    for text in family_warnings(stats, cfg):
        report.warn("W2", text)
    if n_lines > cfg.index_prune_lines or n_bytes > cfg.index_prune_bytes:
        big = max(stats.items(), key=lambda kv: kv[1][1]) if stats else None   # first largest, family order
        largest = f"largest family '{big[0]}-' {big[1][1]} bytes" if big else "no family rows"
        report.warn("W3", f"INDEX {n_lines}/{cfg.index_prune_lines} lines, {n_bytes}/{cfg.index_prune_bytes} bytes "
                          f"(prune budget, not a cap); {largest}: run the INDEX prune (docs/05-growth.md)")

    low_index = _norm(LINK.sub("]()", index_text))   # relative links point inside the library, never at a source
    c7 += [f"INDEX.md: cites excluded path '{m}'" for m in cfg.path_markers if m in low_index]
    report.add("C7", c7, f"no excluded paths cited ({len(cfg.path_markers)} marker(s) in {CONFIG_NAME})")

    c8, c10 = [], []
    log_text = ""
    if log_path.is_file():
        log_text, log_err = _read(log_path)
        if log_err:
            c8.append(log_err)
        previous = None
        for n, line in enumerate(log_text.splitlines(), 1):
            if not LOG_BULLETISH.match(line):
                continue
            m = LOG_ENTRY.match(line)
            day = _date(m.group(1)) if m else None
            if not m:
                c8.append(f"LOG.md line {n}: '{line[:40]}' is not '- YYYY-MM-DD · ...'")
                continue
            if day is None:
                c8.append(f"LOG.md line {n}: '{m.group(1)}' is not a real date")
                continue
            fields = line.rstrip().split(LOG_SEP)
            action = fields[1].strip().lower() if len(fields) > 1 else ""
            if action not in LOG_ACTIONS:
                c8.append(f"LOG.md line {n}: action '{action[:20]}' is not one of {sorted(LOG_ACTIONS)}")
            if previous and day < previous:
                c8.append(f"LOG.md line {n}: date {day} is earlier than the entry above ({previous}); "
                          "append at the bottom with today's date")
            previous = max(day, previous) if previous else day
            c10 += _check_verified(n, day, action, fields, cfg)
    report.add("C8", c8, "LOG entries well formed")
    report.add("C9", c9, "subject file names are slugs")
    since = f" since {cfg.verify_from}" if cfg.verify_from else ""
    report.add("C10", c10, f"filing LOG lines{since} record how they were verified")
    report.add("C11", c11, f"{len(listed)} README folder(s) present; no subject file outside them")
    reason = latch_due(root, cfg, search_first, log_text)
    if reason:
        report.warn("W5", f"search-first latch due ({reason}): set search_first = \"on\" under [search] in "
                          f"{CONFIG_NAME} and the README Limits mirror (docs/06-search-and-scaling.md)")
    return report


def _check_verified(n: int, day: date, action: str, fields: list[str], cfg: Config) -> list[str]:
    """C10 problems for one well-formed LOG line, split on ' · ' (none for non-filing actions or before verify_from)."""
    if action not in FILING_ACTIONS or (cfg.verify_from and day < cfg.verify_from):
        return []
    last = fields[-1].strip() if len(fields) > 2 else ""
    if not last.startswith(VERIFIED_PREFIX) or not last[len(VERIFIED_PREFIX):].strip():
        return [f"LOG.md line {n}: does not end with a 'verified: <how>' field"]
    problems, needs_audit, why = [], action in AUDIT_ACTIONS, action
    if action == "updated" and not (cfg.change_from and day < cfg.change_from):
        if any(f.strip().lower().startswith(CHANGE_PREFIX) for f in fields[2:-2]):
            problems.append(f"LOG.md line {n}: more than one 'change:' field")
        kinds = _change_kinds(fields[-2] if len(fields) > 3 else "")
        if kinds is None:
            problems.append(f"LOG.md line {n}: updated line needs 'change: minor|status|text-out' as the field before 'verified:'")
        else:
            needs_audit, why = kinds != {"minor"}, "change: " + "+".join(sorted(kinds))
    if needs_audit and "audit" not in last.lower():
        problems.append(f"LOG.md line {n}: {why} without audit in the verified field")
    approver = cfg.purge_approver.lower()
    if action == "purged" and not any(approver in f.lower() for f in fields[4:]):
        problems.append(f"LOG.md line {n}: purged without the approver ('{cfg.purge_approver}') in the note or "
                        "verified field")
    return problems


def _change_kinds(field: str) -> set[str] | None:
    """{'minor'} / {'status','text-out'} ... from a 'change: a+b' field; None if absent, empty or not in CHANGE_KINDS."""
    f = field.strip().lower()
    if not f.startswith(CHANGE_PREFIX):
        return None
    kinds = {k.strip() for k in f[len(CHANGE_PREFIX):].split("+")}
    return kinds if kinds and kinds <= CHANGE_KINDS else None


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    if not root.is_dir():
        print(f"check_library.py: error: {root} is not a folder", file=sys.stderr)
        return 2
    try:
        report = check(root)
    except ConfigError as exc:
        print(f"check_library.py: error: {exc}", file=sys.stderr)
        return 2
    print(f"Library: {root}")
    print(report.render())
    return 0 if report.ok else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv))
