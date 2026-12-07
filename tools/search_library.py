"""Read-only search and section reads for a Factstone library.

Usage:  python -B tools/search_library.py [--root <library>] <command> ...   (-B: no __pycache__; --root: default the
                                                                             current folder)
  mode                                     search-first state: setting, subject count, INDEX size vs its prune budget
  lookup "<3-6 keywords>" [--mode on|off]  search-first on and a strong match: the top 5 INDEX rows, each with the terms it
                                           matched. Otherwise a line telling the reader to read INDEX.md whole with its
                                           file-read tool (INDEX is never printed: shells cut long output). Line 1 says which.
  search "<keywords>" [-k 5]               keyword search (the fallback on an INDEX miss), whatever the mode; lists the
                                           query terms found in no subject (such a result is always weak)
  section "<path or slug>" --query "<keywords>" [--heading <text>]... [--max 2]
                                           one subject: frontmatter + preamble (title, Summary) + Summary + Open, plus the
                                           best-matching sections; the whole file when that is safer (last line says why)
  --json on any command gives the same data as JSON.
Exit codes: 0 on any result (a weak match is not an error); 2 on bad arguments, a path outside the library, an unknown
subject, an invalid factstone.toml, or a library it cannot read (INDEX.md missing, empty or not UTF-8; README.md missing
or with no folder table).
Stdlib only. Never writes a file (with -B). Builds its index in memory on every call (no persistent index to go stale).
The search-first switch and its thresholds are library settings ([search] in factstone.toml); the ranking constants
below are part of the tool. The library layout (folders from README's folder table, INDEX links, frontmatter) is read
with check_library.py's own functions, so both tools agree on what a subject is. Tests: test_search_library.py
(synthetic library: fixture_library.py).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_library import (HTML_COMMENT, OPEN_HEADING, SUMMARY_HEADING, Config, ConfigError,  # noqa: E402
                           _read, body_lines, frontmatter_end, link_paths, load_config, parse_frontmatter,
                           subject_folders, valid_folders)

# --- ranking constants (the search-first switch and thresholds are library settings: factstone.toml [search]) ------
TOP_K = 5                       # rows `lookup` and `search` show
WEAK_COVERAGE = 0.5             # top hit is strong iff >= this share of query terms match AND one hits a high field
MIN_MATCHED = 2                 # ... AND at least this many terms match (fewer only if the query has fewer terms)
UNMATCHED_MAKES_WEAK = True     # ... AND no query term is missing from every subject
BOILERPLATE_HEADINGS = ("sources", "why it matters", "evidence level", "evidence")
                                # with the Summary and Open headings: headings most subjects carry, not indexed in the
                                # high-weight headings field (their text stays in summary/body)
HIGH_FIELDS = ("slug", "scope", "title", "headings")
FIELD_WEIGHTS = {"slug": 3.0, "scope": 3.0, "title": 3.0, "headings": 2.0, "summary": 2.0, "meta": 1.0, "body": 1.0}
HEADINGS_ONLY_WEIGHTS = {"slug": 3.0, "scope": 3.0, "title": 3.0, "headings": 2.0, "summary": 0.0, "meta": 0.0,
                         "body": 0.0}                       # ablation: frontmatter/headings fields only
K1, B = 1.2, 0.75               # BM25 constants
MAX_TERMS = 12
SPLIT_BYTES = 3_000             # a ## block bigger than this with ### children is read as its ### units
SECTION_MAX = 2                 # units picked by the query
WHOLE_FILE_SHARE = 0.70         # if a section read would be >= this share of the file, print the whole file
ALWAYS_OPEN = True              # the Open block is always shown with the Summary
STOP_WORDS = frozenset("""a an and are as at be but by can could do does for from had has have how i if in into is it
its me my not of on or our should so than that the their them then there these they this to too us was we what when
where which who why will with would you your""".split())

WORD = re.compile(r"[^\W_]+")
URL = re.compile(r"\]\([^)]*\)|https?://\S+")
LINK_TEXT = re.compile(r"\[([^\]]*)\]\([^)]*\)")
BOLD_LEAD = re.compile(r"^\s*\*\*([^*]+)\*\*")


class TargetError(ValueError):
    """section target is outside the library, not a subject, or a slug INDEX does not list (exit code 2)."""


# --- tokens -------------------------------------------------------------------------------------------------------
def stem(word: str) -> str:
    """Tiny suffix stemmer. Step 1: ies->i, es after s/x/z/ch/sh, s, ing, ed (never below 3 letters; -eed, -ss, -us,
    -is kept; a doubled final consonant undone: skipping -> skip). Step 2 (so forms meet): a
    final silent e is dropped only when 4+ letters remain (hope/hop, made/mad, rate/rat stay apart), and a
    final consonant+y becomes i on stems of 4+ letters: schedule/scheduled -> schedul, berry/berries -> berri.
    Known misses, by design: rate/rated, make/making, use/used (short stems are not merged)."""
    w = word
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-2]                                  # berries -> berri
    elif w.endswith("es") and len(w) - 2 >= 3 and re.search(r"(?:s|x|z|ch|sh)es$", w):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")) and len(w) - 1 >= 3:
        w = w[:-1]
    else:
        for suf in ("ing", "ed"):
            if w.endswith(suf) and len(w) - len(suf) >= 3 and not (suf == "ed" and w.endswith("eed")):
                w = w[:-len(suf)]
                if len(w) >= 4 and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]                      # running -> run, skipping -> skip
                break
    if len(w) >= 5 and w.endswith("e") and not w.endswith("ee"):
        w = w[:-1]
    elif len(w) >= 4 and w.endswith("y") and w[-2] not in "aeiou":
        w = w[:-1] + "i"
    return w


def tokenize(text: str) -> list[str]:
    """Lowercase Unicode words (underscore and hyphen split), stop words and 1-letter words dropped, stemmed."""
    out = []
    for w in WORD.findall(text.lower()):
        if len(w) < 2 or w in STOP_WORDS:
            continue
        out.append(stem(w))
    return out


def term_words(query: str) -> dict:
    """{stem: the first query word that gave it}, for printing terms the way the reader wrote them."""
    out = {}
    for w in WORD.findall(query.lower()):
        if len(w) >= 2 and w not in STOP_WORDS:
            out.setdefault(stem(w), w)
    return out


def query_terms(query: str) -> list[str]:
    seen = []
    for t in tokenize(query):
        if t not in seen:
            seen.append(t)
    return seen[:MAX_TERMS]


def _plain(text: str) -> str:
    """Link text kept, link targets and bare URLs dropped (so headings like '### [Rose](https://...)' index
    as 'Rose')."""
    return URL.sub(" ", LINK_TEXT.sub(r"\1", text))


# --- document parsing ---------------------------------------------------------------------------------------------
@dataclass
class Unit:
    heading: str                  # heading text as written (without the #s)
    level: int                    # 2 or 3
    lines: tuple                  # (start, end) line indexes of the unit's own block
    parent: str | None = None     # level-3 unit: its ## heading text
    parent_lines: tuple | None = None   # (start, end): the ## line + its intro before the first ###
    kind: str = ""                # "summary" | "open" | ""


@dataclass
class Doc:
    lines: list                   # lines with their original endings
    frontmatter: str
    fm_end: int                   # index of the first line after the frontmatter
    preamble: tuple               # (start, end)
    units: list
    summary_form: str | None      # "heading" | "bold" | None
    summary_text: str | None
    open_lines: tuple | None      # (start, end) of an Open block that is not a whole unit (bold form)
    has_h2: bool

    def text(self, start: int, end: int) -> str:
        return "".join(self.lines[start:end])


def parse_doc(text: str) -> Doc:
    lines = text.splitlines(keepends=True)
    bare = [l.rstrip("\r\n") for l in lines]
    fm_end = frontmatter_end(bare)
    outside = list(body_lines(lines, fm_end))      # (index, line, heading match) outside fenced code
    heads = [(i, len(m.group(1)), m.group(2)) for i, _, m in outside if m and len(m.group(1)) <= 3]
    h2 = [h for h in heads if h[1] == 2]
    first_h2 = h2[0][0] if h2 else len(lines)
    units = []
    for n, (i, _, htext) in enumerate(h2):
        end = h2[n + 1][0] if n + 1 < len(h2) else len(lines)
        kids = [h for h in heads if h[1] == 3 and i < h[0] < end]
        size = len("".join(lines[i:end]).encode("utf-8"))
        keep_whole = SUMMARY_HEADING.match(htext) or OPEN_HEADING.match(htext)   # always-shown blocks stay one unit
        if size > SPLIT_BYTES and kids and not keep_whole:
            intro = (i, kids[0][0])
            for k, (j, _, ktext) in enumerate(kids):
                kend = kids[k + 1][0] if k + 1 < len(kids) else end
                units.append(Unit(ktext, 3, (j, kend), parent=htext, parent_lines=intro))
        else:
            units.append(Unit(htext, 2, (i, end)))
    summary_form = summary_text = None
    for u in units:
        if u.level == 2 and SUMMARY_HEADING.match(u.heading):
            u.kind = "summary"
            summary_form = "heading"
            summary_text = "".join(lines[u.lines[0] + 1:u.lines[1]]).strip() or None
            break
    if summary_form is None:
        for i, line, m in outside:
            if i >= first_h2:
                break
            if not m and line.lstrip().startswith("**Summary"):
                summary_form, summary_text = "bold", line.strip()
                break
    open_lines = None
    for u in units:                                 # '## Open ...', or '### Open ...' inside a split block
        if u.kind == "" and OPEN_HEADING.match(u.heading):
            u.kind = "open"
    if not any(u.kind == "open" for u in units):
        heading_idx = {h[0] for h in heads}
        for i, line, m in outside:                  # the FIRST bold '**Open...**' lead after the first ##
            b = None if (m or i < first_h2) else BOLD_LEAD.match(line)
            if b and OPEN_HEADING.match(b.group(1).strip()):
                e = next((j for j in range(i + 1, len(bare)) if j in heading_idx), len(lines))
                open_lines = (i, e)
                break
    return Doc(lines, "".join(lines[:fm_end]), fm_end, (fm_end, first_h2), units, summary_form, summary_text,
               open_lines, bool(h2))


# --- library --------------------------------------------------------------------------------------------------------
@dataclass
class Subject:
    path: str                     # relative, forward slashes, spaces as spaces
    text: str
    fields: dict                  # field -> token list


@dataclass
class Library:
    root: Path
    subjects: dict                # path -> Subject
    index_text: str
    rows: dict                    # path -> verbatim INDEX row (first link of an uncommented table line)
    row_heading: dict             # path -> the "## ..." heading line above the row
    table_head: str
    warnings: list = field(default_factory=list)


def _index_rows(index_text: str):
    rows, heading_of, head = {}, {}, None
    table_head, current = "", None
    lines = HTML_COMMENT.sub("", index_text).splitlines()
    for n, line in enumerate(lines):
        if line.startswith("## "):
            current = line.rstrip()
        if not table_head and line.lstrip().startswith("|") and n + 1 < len(lines) and \
                re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[n + 1]):
            table_head = line + "\n" + lines[n + 1]
        if line.lstrip().startswith("|"):
            paths = link_paths(line)
            if paths and paths[0] not in rows:
                rows[paths[0]] = line
                heading_of[paths[0]] = current
    return rows, heading_of, table_head


def _scope(row: str | None) -> str:
    if not row:
        return ""
    cells = [c.strip() for c in re.split(r"(?<!\\)\|", row.strip().strip("|"))]     # '\|' inside a cell is text
    return cells[1] if len(cells) > 1 else ""


def _subject_fields(path: str, text: str, row: str | None) -> dict:
    doc = parse_doc(text)
    meta = parse_frontmatter(text) or {}
    meta_text = " ".join([meta.get("subject", "") if isinstance(meta.get("subject"), str) else ""] +
                         [s for s in meta.get("sources", []) if isinstance(meta.get("sources"), list)])
    title, heads, body = "", [], []
    summary_line = None
    skip = set()
    if doc.summary_form == "heading":
        u = next(u for u in doc.units if u.kind == "summary")
        skip = set(range(u.lines[0] + 1, u.lines[1]))
    for i, line, m in body_lines(doc.lines, doc.fm_end):
        if i in skip:
            continue
        if m and len(m.group(1)) > 3:
            m = None                                # #### and deeper count as body text
        if m and len(m.group(1)) == 1 and not title:
            title = m.group(2)
        elif m and len(m.group(1)) in (2, 3):
            h = m.group(2).strip()
            if not (SUMMARY_HEADING.match(h) or OPEN_HEADING.match(h) or h.lower().rstrip(":") in BOILERPLATE_HEADINGS):
                heads.append(m.group(2))
        elif doc.summary_form == "bold" and summary_line is None and line.strip() == doc.summary_text:
            summary_line = line
        else:
            body.append(line)
    summary = summary_line or ""
    if doc.summary_form == "heading":
        u = next(u for u in doc.units if u.kind == "summary")
        summary = doc.text(u.lines[0] + 1, u.lines[1])
    slug = path.rsplit("/", 1)[-1][:-3]
    return {"slug": tokenize(slug), "scope": tokenize(_plain(_scope(row))), "title": tokenize(_plain(title)),
            "headings": tokenize(_plain(" \n".join(heads))), "summary": tokenize(_plain(summary)),
            "meta": tokenize(meta_text), "body": tokenize(_plain("\n".join(body)))}


def _listed_subject_files(root: Path, readme_text: str):
    out = []
    for folder in valid_folders(root, readme_text)[0]:
        out += [p for p in sorted((root / folder).glob("*.md")) if p.is_file()]
    return out


def load_library(root) -> Library:
    root = Path(root)
    readme = _read(root / "README.md")[0] if (root / "README.md").is_file() else ""
    index_text = _read(root / "INDEX.md")[0] if (root / "INDEX.md").is_file() else ""
    rows, heading_of, table_head = _index_rows(index_text)
    subjects, warnings = {}, []
    for p in _listed_subject_files(root, readme):
        rel = p.relative_to(root).as_posix()
        text, err = _read(p)
        if err:
            warnings.append(f"skipped {rel}: {err}")
            continue
        subjects[rel] = Subject(rel, text, _subject_fields(rel, text, rows.get(rel)))
    return Library(root, subjects, index_text, rows, heading_of, table_head, warnings)


# --- search ---------------------------------------------------------------------------------------------------------
@dataclass
class Hit:
    path: str
    row: str | None
    score: float
    coverage: tuple               # (matched terms, query terms)
    fields: list                  # fields with at least one matched term, in FIELD_WEIGHTS order
    matched: list = field(default_factory=list)   # the query terms (stems) this subject matched, in query order


@dataclass
class SearchResult:
    terms: list
    hits: list
    result: str                   # "strong" | "weak"
    warnings: list
    unmatched: list = field(default_factory=list)  # query terms found in no subject at all (any field)
    words: dict = field(default_factory=dict)      # stem -> the reader's word (display only)

    def say(self, stems) -> list:
        return [self.words.get(s, s) for s in stems]


def _rank(lib: Library, terms: list, weights: dict):
    docs = list(lib.subjects.values())
    n = len(docs)
    if not n or not terms:
        return []
    avg = {f: (sum(len(d.fields[f]) for d in docs) / n) or 1.0 for f in FIELD_WEIGHTS}
    counts = {d.path: {f: {} for f in FIELD_WEIGHTS} for d in docs}
    for d in docs:
        for f, toks in d.fields.items():
            c = counts[d.path][f]
            for t in toks:
                c[t] = c.get(t, 0) + 1
    df = {t: sum(1 for d in docs if any(counts[d.path][f].get(t) for f in FIELD_WEIGHTS if weights.get(f)))
          for t in terms}
    hits = []
    for d in docs:
        score, matched, fields = 0.0, [], set()
        for t in terms:
            tf = 0.0
            for f, w in weights.items():
                c = counts[d.path][f].get(t, 0)
                if c and w:
                    tf += w * c / (1 - B + B * len(d.fields[f]) / avg[f])
                    fields.add(f)
            if tf:
                matched.append(t)
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                score += idf * tf / (K1 + tf)
        if matched:
            hits.append(Hit(d.path, lib.rows.get(d.path), round(score, 4), (len(matched), len(terms)),
                            [f for f in FIELD_WEIGHTS if f in fields], matched))
    hits.sort(key=lambda h: (-h.score, h.path))
    return hits


def strength(hits: list, unmatched: list = ()) -> str:
    """Strong iff: no query term is missing from the whole library (such a term usually names a thing the library
    does not cover), the top hit matches >= WEAK_COVERAGE of the terms and >= MIN_MATCHED of them, and one match is in
    a high field."""
    if not hits or (UNMATCHED_MAKES_WEAK and unmatched):
        return "weak"
    top = hits[0]
    m, n = top.coverage
    enough = m >= min(MIN_MATCHED, n)
    return "strong" if n and m / n >= WEAK_COVERAGE and enough and any(f in HIGH_FIELDS for f in top.fields) else "weak"


def unmatched_terms(lib: Library, terms: list) -> list:
    vocab = set()
    for s in lib.subjects.values():
        for toks in s.fields.values():
            vocab.update(toks)
    return [t for t in terms if t not in vocab]


def search(root, query: str, k: int = TOP_K, weights: dict | None = None, lib: Library | None = None) -> SearchResult:
    lib = lib or load_library(root)
    terms = query_terms(query)
    hits = _rank(lib, terms, weights or FIELD_WEIGHTS)
    missing = unmatched_terms(lib, terms)
    return SearchResult(terms, hits[:k], strength(hits, missing), lib.warnings, missing, term_words(query))


# --- search-first switch --------------------------------------------------------------------------------------------
def mode_state(root, setting: str | None = None, rule: str | None = None, cfg: Config | None = None) -> dict:
    """Stateless: evaluated from the library on every call. setting and rule override the library's [search] settings
    (tests and evaluation). W3 test as in check_library (lines of the decoded text, bytes on disk)."""
    root = Path(root)
    cfg = cfg or load_config(root)
    setting = setting or cfg.search_first
    rule = rule or cfg.auto_rule
    readme = _read(root / "README.md")[0] if (root / "README.md").is_file() else ""
    n_subjects = len(_listed_subject_files(root, readme))
    index = root / "INDEX.md"
    n_lines = len(_read(index)[0].splitlines()) if index.is_file() else 0
    n_bytes = index.stat().st_size if index.is_file() else 0
    w3 = n_lines > cfg.index_prune_lines or n_bytes > cfg.index_prune_bytes
    if setting == "on":
        mode = "on"
    elif setting == "off":
        mode = "off"
    elif setting == "auto":
        mode = "on" if n_subjects >= cfg.subjects_threshold or (rule == "count_or_w3" and w3) else "off"
    else:
        raise ValueError(f"search-first setting must be off, auto or on, not {setting!r}")
    return {"mode": mode, "setting": setting, "rule": rule, "subjects": n_subjects,
            "subjects_threshold": cfg.subjects_threshold, "index_lines": n_lines, "index_lines_budget": cfg.index_prune_lines,
            "index_bytes": n_bytes, "index_bytes_budget": cfg.index_prune_bytes, "w3": w3}


def mode_text(st: dict) -> str:
    return (f"search-first: {st['mode']} (setting {st['setting']}; {st['subjects']}/{st['subjects_threshold']} subjects; "
            f"INDEX {st['index_lines']}/{st['index_lines_budget']} lines, {st['index_bytes']}/{st['index_bytes_budget']} "
            "bytes)\n")


def _lookup(root, query: str, mode: str | None = None):
    lib = load_library(root)
    mode = mode or mode_state(root)["mode"]
    if mode == "off":
        return "off", "index", None, lib
    res = search(root, query, lib=lib)
    return "on", ("top5" if res.result == "strong" else "weak → index"), res, lib


def _top5_text(res: SearchResult, lib: Library) -> str:
    groups = {}
    for h in res.hits:
        groups.setdefault(lib.row_heading.get(h.path) if h.row else None, []).append(h)
    out = [lib.table_head + "\n"] if lib.table_head else []
    for heading, hits in groups.items():
        if heading:
            out.append(heading + "\n")
        for h in hits:
            out.append((h.row if h.row else f"{h.path} (no INDEX row)") + "\n")
            out.append("  matched: " + ", ".join(res.say(h.matched)) + "\n")
    return "".join(out)


def index_hint(root) -> str:
    idx = (Path(root) / "INDEX.md").resolve()
    return (f"Read {idx} whole with your file-read tool ({idx.stat().st_size} bytes) and pick from it; "
            "this tool does not print it.\n")


def _unmatched_line(res: SearchResult | None) -> str:
    return f"-- terms in no subject: {', '.join(res.say(res.unmatched))}\n" if res and res.unmatched else ""


def lookup(root, query: str, mode: str | None = None) -> str:
    """Line 1 says what follows. INDEX itself is never printed (some shells cut output past ~30,000 characters, which
    INDEX passes at about 140 subjects); the reader reads it with its file-read tool."""
    mode, result, res, lib = _lookup(root, query, mode)
    head = f"mode: {mode} · result: {result}\n"
    if result == "top5":
        return head + _top5_text(res, lib) + _unmatched_line(res)
    return head + index_hint(root) + _unmatched_line(res)


# --- section reads --------------------------------------------------------------------------------------------------
def resolve(root, target: str, lib: Library | None = None) -> str:
    """A subject's relative path from a path (relative or absolute, / or \\, %20 or spaces) or a slug INDEX lists."""
    lib = lib or load_library(root)
    root_r = Path(root).resolve()
    t = target.strip()
    if not t.lower().endswith(".md") and "/" not in t and "\\" not in t:
        matches = [p for p in lib.rows if p.rsplit("/", 1)[-1][:-3] == t]
        if len(matches) != 1 or matches[0] not in lib.subjects:
            raise TargetError(f"'{target}' is not a slug INDEX.md links to a subject")
        return matches[0]
    p = Path(unquote(t).replace("\\", "/"))
    full = (p if p.is_absolute() else root_r / p).resolve()
    try:
        rel = full.relative_to(root_r).as_posix()
    except ValueError:
        raise TargetError(f"'{target}' is outside the library {root_r}") from None
    if rel not in lib.subjects:
        raise TargetError(f"'{target}' is not a subject file in a folder README lists")
    return rel


def _unit_score(doc: Doc, u: Unit, terms: set):
    """3 x heading hits + body hits. A split ### unit's heading includes its parent ## heading. A unit qualifies on a
    heading hit, or on body hits >= 2 (>= 1 for a one-term query)."""
    head = set(tokenize(_plain(u.heading + " " + (u.parent or ""))))
    body = set(tokenize(_plain(doc.text(u.lines[0] + 1, u.lines[1]))))
    h, b = len(terms & head), len(terms & body)
    return 3 * h + b, (h > 0 or b >= min(2, max(len(terms), 1)))


def _section(root, target: str, query: str = "", headings=(), max_units: int = SECTION_MAX):
    lib = load_library(root)
    rel = resolve(root, target, lib)
    text = lib.subjects[rel].text
    doc = parse_doc(text)
    terms = set(query_terms(query))
    picked = []
    if headings:
        wants = [h.lower() for h in headings]
        picked = [u for u in doc.units if any(w in u.heading.lower() or w in (u.parent or "").lower() for w in wants)]
    else:
        scored = []
        for n, u in enumerate(doc.units):
            if u.kind:
                continue
            s, ok = _unit_score(doc, u, terms)
            if ok:
                scored.append((-s, n, u))
        picked = [u for _, _, u in sorted(scored)[:max_units]]
    reason = None
    if not doc.has_h2:
        reason = "no ## sections"
    elif doc.summary_form is None:
        reason = "no Summary"
    elif not picked:
        reason = "no heading matches" if headings else "no section matches"
    keep = set(range(0, doc.preamble[1]))                    # frontmatter + preamble
    always = [u for u in doc.units if (u.kind == "summary") or (ALWAYS_OPEN and u.kind == "open")]
    for u in always + picked:
        keep.update(range(*u.lines))
        if u.parent_lines:
            keep.update(range(*u.parent_lines))
    if ALWAYS_OPEN and doc.open_lines:
        keep.update(range(*doc.open_lines))
    shown = "".join(doc.lines[i] for i in sorted(keep))
    total = len(text.encode("utf-8"))
    if reason is None and total and len(shown.encode("utf-8")) >= WHOLE_FILE_SHARE * total:
        reason = f"section would be {len(shown.encode('utf-8')) * 100 // total}% of the file"
    nl = "" if text.endswith("\n") or not text else "\n"
    if reason:
        return rel, text + nl + f"-- whole file: {reason}\n", reason, doc, []
    omitted = [u for u in doc.units if u not in always and u not in picked]
    sep = "" if shown.endswith("\n") else "\n"
    foot = "-- not shown: " + "; ".join(u.heading for u in omitted) + "\n" if omitted else ""
    return rel, shown + sep + foot, None, doc, picked


def section(root, target: str, query: str = "", headings=(), max_units: int = SECTION_MAX) -> str:
    return _section(root, target, query, headings, max_units)[1]


# --- CLI -------------------------------------------------------------------------------------------------------------
class _Parser(argparse.ArgumentParser):
    def error(self, message):              # exit 2 like argparse, but without SystemExit escaping main() in tests
        raise _ArgError(message)


class _ArgError(Exception):
    pass


def _parser() -> argparse.ArgumentParser:
    ap = _Parser(prog="search_library.py", description="Read-only search and section reads for the library.")
    ap.add_argument("--root", default=None, help="library folder (default: the current folder)")
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=_Parser)
    m = sub.add_parser("mode")
    m.add_argument("--json", action="store_true")
    lk = sub.add_parser("lookup")
    lk.add_argument("query")
    lk.add_argument("--mode", choices=("on", "off"), help="override the switch (tests and evaluation)")
    lk.add_argument("--json", action="store_true")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=TOP_K)
    s.add_argument("--json", action="store_true")
    se = sub.add_parser("section")
    se.add_argument("target")
    se.add_argument("--query", default=None)
    se.add_argument("--heading", action="append", default=[])
    se.add_argument("--max", type=int, default=SECTION_MAX)
    se.add_argument("--json", action="store_true")
    return ap


def _hit_dict(h: Hit) -> dict:
    return {"path": h.path, "row": h.row, "score": h.score, "coverage": list(h.coverage), "fields": h.fields,
            "matched": h.matched}


def _search_text(res: SearchResult) -> str:
    out = []
    for h in res.hits:
        out.append((h.row if h.row else f"{h.path} (no INDEX row)") + "\n")
        out.append(f"  score={h.score} coverage={h.coverage[0]}/{h.coverage[1]} matched={','.join(res.say(h.matched))} "
                   f"fields={','.join(h.fields)}\n")
    out.append(_unmatched_line(res))
    out.append(f"RESULT: {res.result}\n")
    return "".join(out)


class LibraryError(Exception):
    """The library cannot be read as a library (exit code 2)."""


def check_library_files(root: Path):
    """Raise LibraryError unless INDEX.md and README.md exist, are UTF-8, INDEX is not empty and README lists at least
    one subject folder. An unreadable library must not look like 'weak / no prior research'."""
    for name in ("INDEX.md", "README.md"):
        p = root / name
        if not p.is_file():
            raise LibraryError(f"no {name} under {root}")
        text, problem = _read(p)
        if problem:
            raise LibraryError(problem)
        if name == "INDEX.md" and not text.strip():
            raise LibraryError(f"{p} is empty")
        if name == "README.md" and not subject_folders(text):
            raise LibraryError(f"{p} has no folder table (no subject folders listed)")


def main(argv=None, out=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    out = out if out is not None else sys.stdout.buffer
    err = sys.stderr

    def emit(text: str):
        out.write(text.encode("utf-8"))
        out.flush()

    try:
        args = _parser().parse_args(argv)
        if args.cmd == "section" and args.query is None and not args.heading:
            raise _ArgError("section needs --query or --heading")
        if args.cmd == "search" and args.k < 1:
            raise _ArgError("-k must be at least 1")
        if args.cmd == "section" and args.max < 1:
            raise _ArgError("--max must be at least 1")
        if args.cmd == "section" and any(not h.strip() for h in args.heading):
            raise _ArgError("--heading needs some text")
    except _ArgError as exc:
        err.write(f"search_library.py: error: {exc}\n")
        return 2
    root = Path(args.root) if args.root else Path.cwd()
    try:
        check_library_files(root)
        load_config(root)
    except (LibraryError, ConfigError) as exc:
        err.write(f"search_library.py: error: {exc}; read INDEX.md whole instead\n")
        return 2
    try:
        if args.cmd == "mode":
            st = mode_state(root)
            emit(json.dumps(st, ensure_ascii=False) + "\n" if args.json else mode_text(st))
        elif args.cmd == "search":
            lib = load_library(root)
            res = search(root, args.query, k=args.k, lib=lib)
            for w in res.warnings:
                err.write(f"warning: {w}\n")
            if args.json:
                emit(json.dumps({"mode": mode_state(root)["mode"], "result": res.result, "terms": res.terms,
                                 "unmatched": res.unmatched, "rows": [_hit_dict(h) for h in res.hits]},
                                ensure_ascii=False) + "\n")
            else:
                emit(_search_text(res))
        elif args.cmd == "lookup":
            mode, result, res, lib = _lookup(root, args.query, args.mode)
            for w in lib.warnings:
                err.write(f"warning: {w}\n")
            if args.json:
                emit(json.dumps({"mode": mode, "result": result,
                                 "rows": [_hit_dict(h) for h in res.hits] if res and result == "top5" else [],
                                 "unmatched": res.unmatched if res else [],
                                 "index_path": str((root / "INDEX.md").resolve())},
                                ensure_ascii=False) + "\n")
            else:
                emit(lookup(root, args.query, mode))
        elif args.cmd == "section":
            rel, text, reason, doc, picked = _section(root, args.target, args.query or "", args.heading, args.max)
            if args.json:
                emit(json.dumps({"path": rel, "whole_file": reason, "picked": [u.heading for u in picked],
                                 "text": text}, ensure_ascii=False) + "\n")
            else:
                emit(text)
    except TargetError as exc:
        err.write(f"search_library.py: error: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
