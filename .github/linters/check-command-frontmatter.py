#!/usr/bin/env python3
"""Check that `.claude/commands/*.md` front matter reads as YAML strings (standard library only).
Checks: `---` block opens and closes; flat `key: value` lines, unique keys, `description` present;
plain values have no leading YAML indicator, `: ` or ` #`, and are not a YAML 1.1 bool/null/number;
quoted values close, with inner `"` escaped.
Exit codes: 0 clean, 1 violations, 2 nothing to scan.
"""
from __future__ import annotations

import re
import sys

from lintlib import give_up, repo_glob, report, scan

_LINE = re.compile(r"^(?P<key>[A-Za-z][A-Za-z0-9_-]*):(?: (?P<value>.*))?$")
_INDICATORS = set("[]{},&*!|>%@`#")
_NON_STRING = re.compile(
    r"^(?:y|Y|yes|Yes|YES|n|N|no|No|NO|true|True|TRUE|false|False|FALSE|"
    r"on|On|ON|off|Off|OFF|null|Null|NULL|~|[-+]?(?:\d[\d_]*)?\.?\d+(?:[eE][-+]?\d+)?)$"
)


def _check_value(key: str, value: str) -> str | None:
    if value.startswith('"'):
        if len(value) < 2 or not value.endswith('"') or value.endswith('\\"'):
            return f"`{key}` opens a double-quoted string it does not close"
        if re.search(r'(?<!\\)"', value[1:-1]):
            return f"`{key}` holds an unescaped `\"` inside its double quotes"
        return None
    if value.startswith("'"):
        if len(value) < 2 or not value.endswith("'") or "'" in value[1:-1].replace("''", ""):
            return f"`{key}` opens a single-quoted string it does not close"
        return None
    if value[:1] in _INDICATORS or value[:2] in ("- ", "? ", ": "):
        return f"`{key}` opens on `{value[:1]}`, which YAML reads as syntax — quote the value"
    if ": " in value or " #" in value:
        return f"`{key}` carries `: ` or ` #`, which YAML reads as syntax — quote the value"
    if _NON_STRING.match(value):
        return f"`{key}: {value}` is not a string in YAML — quote the value"
    return None


def check_file(_path: str, lines: list[str]):
    if lines[0].rstrip() != "---":
        yield 1, "front matter must open on `---`"
        return
    end = next((i for i, line in enumerate(lines[1:], start=1) if line.rstrip() == "---"), None)
    if end is None:
        yield 1, "front matter opens on `---` but never closes"
        return

    seen: set[str] = set()
    for lineno, line in enumerate(lines[1:end], start=2):
        if not line.strip():
            continue
        m = _LINE.match(line)
        if not m:
            yield lineno, "not a flat `key: value` line"
            continue
        key, value = m["key"], (m["value"] or "").strip()
        if key in seen:
            yield lineno, f"`{key}` appears twice"
        seen.add(key)
        problem = _check_value(key, value) if value else f"`{key}` has no value"
        if problem:
            yield lineno, problem
    if "description" not in seen:
        yield 1, "front matter has no `description`"


def main() -> int:
    paths = sys.argv[1:] or repo_glob(".claude/commands/*.md")
    if not paths:
        return give_up()
    return report(scan(paths, check_file), f"violation(s) across {len(paths)} file(s)",
                  f"{len(paths)} file(s) scanned")


if __name__ == "__main__":
    sys.exit(main())
