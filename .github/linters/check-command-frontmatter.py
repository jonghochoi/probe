#!/usr/bin/env python3
"""Check that every slash-command wrapper's front matter reads as YAML strings.

`.claude/commands/<name>.md` opens on a `---` block that Claude Code and
GitHub both parse as YAML. Every value there is meant as a string — the
command's `description` and its `argument-hint` — and a plain scalar written
the way the hint reads naturally is often not one: `[<id>] [--rounds N]`
opens a YAML list and fails to parse, `[<a> | <b>]` parses as a one-item list,
`yes` becomes a boolean. Nothing else reads these files, so this lint is the
only place the mistake shows.

Checks, per file:

  - the file opens on `---` and the block closes on a later `---`;
  - every line in it is one flat `key: value` pair, each key once, and
    `description` is present;
  - a plain (unquoted) value does not open on a YAML indicator character
    (`[ ] { } , & * ! | > % @ \\`` or `#`, `- `, `? `, `: `), carries no
    `: ` or ` #`, and is not a YAML 1.1 boolean, null or number;
  - a quoted value closes on its own quote, and a double-quoted one escapes
    every inner `"`.

Quoting the whole value in `"…"` fixes every plain-scalar finding. Standard
library only, so it runs where PyYAML is not installed.

Usage (repo root):
    python3 .github/linters/check-command-frontmatter.py [PATH ...]

No PATH -> scan `.claude/commands/*.md`.

Exit codes: 0 = clean / 1 = violations found / 2 = nothing to scan.
"""
from __future__ import annotations

import glob
import os
import re
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_REQUIRED = ("description",)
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


def check_file(path: str) -> list[tuple[int, str]]:
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except OSError as e:
        return [(0, f"<could not read: {e}>")]
    if not lines or lines[0].rstrip() != "---":
        return [(1, "front matter must open on `---`")]
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].rstrip() == "---")
    except StopIteration:
        return [(1, "front matter opens on `---` but never closes")]

    findings: list[tuple[int, str]] = []
    seen: set[str] = set()
    for i in range(1, end):
        line = lines[i]
        lineno = i + 1
        if not line.strip():
            continue
        m = _LINE.match(line)
        if not m:
            findings.append((lineno, "not a flat `key: value` line"))
            continue
        key, value = m["key"], (m["value"] or "").strip()
        if key in seen:
            findings.append((lineno, f"`{key}` appears twice"))
        seen.add(key)
        if not value:
            findings.append((lineno, f"`{key}` has no value"))
            continue
        problem = _check_value(key, value)
        if problem:
            findings.append((lineno, problem))
    for key in _REQUIRED:
        if key not in seen:
            findings.append((1, f"front matter has no `{key}`"))
    return findings


def main(argv: list[str]) -> int:
    paths = argv or sorted(
        os.path.relpath(p, _REPO_ROOT)
        for p in glob.glob(os.path.join(_REPO_ROOT, ".claude", "commands", "*.md"))
    )
    if not paths:
        sys.stderr.write("[check-command-frontmatter] nothing to scan\n")
        return 2
    total = 0
    for path in paths:
        abs_path = path if os.path.isabs(path) else os.path.join(_REPO_ROOT, path)
        for lineno, message in check_file(abs_path):
            total += 1
            print(f"{path}:{lineno}: {message}")
    if total:
        print(f"\n[check-command-frontmatter] {total} violation(s) across {len(paths)} file(s)")
        return 1
    print(f"[check-command-frontmatter] clean — {len(paths)} file(s) scanned")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
