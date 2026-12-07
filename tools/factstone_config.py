"""Library settings for the Factstone tools: built-in defaults, overridden by <library>/factstone.toml.

Every setting a library may change lives here and in that file, not in the tools' code. A library without the file
uses the defaults below (the same values as templates/factstone.toml). Unknown sections or keys, wrong types and
impossible values raise ConfigError, so a typo never silently falls back to a default.

Stdlib only (tomllib: Python 3.11+). Tests: test_factstone_config.py.
"""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

CONFIG_NAME = "factstone.toml"
SEARCH_SETTINGS = ("off", "auto", "on")
AUTO_RULES = ("count_or_w3", "count_only")
FAMILY_WORD = re.compile(r"^[a-z0-9]+$")


class ConfigError(ValueError):
    """factstone.toml cannot be read or holds an invalid setting."""


@dataclass(frozen=True)
class Config:
    # [limits]
    subject_max_bytes: int = 12_000                 # C5
    index_prune_lines: int = 120                    # W3 prune budget: a trigger, not a cap
    index_prune_bytes: int = 12_000
    family_default: tuple = (10, 3_000)             # W2: max subjects, max INDEX row bytes per family
    families: dict = field(default_factory=dict)    # W2: declared wider families {word: (subjects, bytes)}
    category_min_subjects: int = 2                  # C11: a desk category holds at least this many subjects
    # [exclusions]
    path_markers: tuple = ()                        # C7: normalised path fragments no subject or INDEX line may cite
    # [log]
    verify_from: date | None = None                 # C10: filing lines dated earlier are exempt (None: none exempt)
    change_from: date | None = None                 # C10: updated lines dated earlier need no change: field
    purge_approver: str = "owner"                   # C10: a purged line names this approver
    # [search]
    search_first: str = "auto"                      # off | auto | on (the latch sets "on")
    subjects_threshold: int = 120                   # auto: on at this many subjects ...
    auto_rule: str = "count_or_w3"                  # ... or when INDEX is over its W3 budget; count_only ignores W3


DEFAULT = Config()

# section -> {key: (Config field, parser)}
_INT, _PAIR, _FAMILIES, _MARKERS, _DATE, _TEXT, _SEARCH, _RULE = range(8)
SCHEMA = {
    "limits": {"subject_max_bytes": _INT, "index_prune_lines": _INT, "index_prune_bytes": _INT,
               "family_default": _PAIR, "families": _FAMILIES, "category_min_subjects": _INT},
    "exclusions": {"path_markers": _MARKERS},
    "log": {"verify_from": _DATE, "change_from": _DATE, "purge_approver": _TEXT},
    "search": {"search_first": _SEARCH, "subjects_threshold": _INT, "auto_rule": _RULE},
}


def norm_path_text(text: str) -> str:
    """Lowercase, any run of \\ or / collapsed to one /, and the Git Bash drive form '/c/' written as 'c:/'. Used on
    both the text being checked and the configured markers, so every spelling of a path meets."""
    text = re.sub(r"[\\/]+", "/", text.lower())
    return re.sub(r"(?<![a-z0-9:])/([a-z])/", r"\1:/", text)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _positive(where: str, v) -> int:
    if not _is_int(v) or v < 1:
        raise ConfigError(f"{where} must be a whole number of at least 1, not {v!r}")
    return v


def _pair(where: str, v) -> tuple:
    if not isinstance(v, list) or len(v) != 2:
        raise ConfigError(f"{where} must be [subjects, bytes], not {v!r}")
    return (_positive(where, v[0]), _positive(where, v[1]))


def _parse(kind: int, where: str, v):
    if kind == _INT:
        return _positive(where, v)
    if kind == _PAIR:
        return _pair(where, v)
    if kind == _FAMILIES:
        if not isinstance(v, dict):
            raise ConfigError(f"{where} must be a table of family = [subjects, bytes]")
        out = {}
        for word, limit in v.items():
            if not FAMILY_WORD.match(word):
                raise ConfigError(f"{where}.{word}: a family is the first word of a slug (lowercase letters, digits)")
            out[word] = _pair(f"{where}.{word}", limit)
        return out
    if kind == _MARKERS:
        if not isinstance(v, list) or not all(isinstance(m, str) and m.strip() for m in v):
            raise ConfigError(f"{where} must be a list of non-empty strings")
        return tuple(norm_path_text(m.strip()) for m in v)
    if kind == _DATE:
        if isinstance(v, date) and not hasattr(v, "hour"):
            return v
        if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            try:
                return date.fromisoformat(v)
            except ValueError:
                pass
        raise ConfigError(f"{where} must be a date (YYYY-MM-DD), not {v!r}")
    if kind == _TEXT:
        if not isinstance(v, str) or not v.strip():
            raise ConfigError(f"{where} must be a non-empty string")
        return v.strip()
    choices = SEARCH_SETTINGS if kind == _SEARCH else AUTO_RULES
    if v not in choices:
        raise ConfigError(f"{where} must be one of {', '.join(choices)}, not {v!r}")
    return v


def parse_config(text: str, source: str = CONFIG_NAME) -> Config:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{source}: not valid TOML ({exc})") from None
    values = {}
    for section, body in data.items():
        if section not in SCHEMA:
            raise ConfigError(f"{source}: unknown section [{section}] (known: {', '.join(SCHEMA)})")
        if not isinstance(body, dict):
            raise ConfigError(f"{source}: '{section}' must be a [{section}] table")
        for key, v in body.items():
            if key not in SCHEMA[section]:
                raise ConfigError(f"{source}: unknown key '{key}' in [{section}] "
                                  f"(known: {', '.join(SCHEMA[section])})")
            values[key] = _parse(SCHEMA[section][key], f"{source} [{section}] {key}", v)
    return Config(**values)


def load_config(root) -> Config:
    """The library's settings: DEFAULT, or <root>/factstone.toml when it exists."""
    path = Path(root) / CONFIG_NAME
    if not path.is_file():
        return DEFAULT
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{path}: not UTF-8 ({exc.reason} at byte {exc.start})") from None
    except OSError as exc:
        raise ConfigError(f"{path}: cannot be read ({exc})") from None
    return parse_config(text, str(path))
