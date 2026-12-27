#!/usr/bin/env python3
"""Check commit subjects against the root CLAUDE.md commit style (arguments, or `-` for stdin).
Checks: a routine-commit pattern, else `type(scope): description` with known type and scope,
lowercase start, no trailing period or `(#NN)`, <= 72 chars, imperative non-vague first word.
Exit codes: 0 pass, 1 violations, 2 nothing to check.
"""
from __future__ import annotations

import re
import sys

_TYPES = "feat|fix|refactor|docs|chore|style|deps"

_SCOPES = {
    "site", "scouting", "analysis", "comparison", "distinction", "adaptation",
    "context", "prompts", "assets", "linters", "ci", "config",
}

_HUMAN = re.compile(rf"^({_TYPES})(\(([^)\s]+)\))?: (.+)$")

_GENERATED = [
    re.compile(r"^scout: report \d{4}-\d{2}-\d{2} \((?:P\d)(?: P\d)*\)$"),
    re.compile(r"^analysis: (add|update) \S+ rewrite.*"),
    re.compile(r"^compare: (add|update) [a-z0-9]+(-[a-z0-9]+)*$"),
    re.compile(r"^events: update \d{4}-\d{2}-\d{2} \(\+\d+ -\d+ ~\d+\)$"),
    re.compile(r"^venues: update \d{4}-\d{2}-\d{2} \(\+\d+ ~\d+\)$"),
    re.compile(r"^run: record \d{4}-\d{2}-\d{2}$"),
    re.compile(r"^versus: (add|update) \d{4}\.\d{5} × [a-z0-9_]+( \(.+\))?$"),
]

_NON_IMPERATIVE = set("""
    added adds adding fixed fixes fixing removed removes removing updated updates updating
    changed changes changing renamed renames renaming moved moves moving
    improved improves improving refactored refactoring new
""".split())


def check_subject(subject: str) -> list[str]:
    if not subject.strip():
        return ["empty subject"]
    s = subject.rstrip("\n")
    if any(p.match(s) for p in _GENERATED):
        return []

    m = _HUMAN.match(s)
    if not m:
        return [
            "does not match `<type>(<scope>): <description>` "
            f"(type in {_TYPES}) or a documented generated-commit format"
        ]

    scope, desc = m.group(3), m.group(4)
    problems: list[str] = []
    if scope is not None and scope not in _SCOPES:
        problems.append(f'scope "{scope}" is not one of {", ".join(sorted(_SCOPES))} (omit it for a repo-wide change)')
    if len(s) > 72:
        problems.append(f"subject is {len(s)} chars (limit 72)")
    if desc[0].isupper():
        problems.append("description must start lowercase (imperative verb)")
    if desc.rstrip().endswith("."):
        problems.append("no trailing period")
    if re.search(r"\(#\d+\)\s*$", desc):
        problems.append("drop the manual (#NN) — the subject lands on main as written")
    first = re.split(r"[\s:]", desc, maxsplit=1)[0].lower()
    if first in _NON_IMPERATIVE:
        problems.append(f'first word "{first}" is not an imperative verb '
                        "(use add/fix/remove/rename/move/refactor/… per CLAUDE.md)")
    elif first == "update":
        problems.append('first word "update" is too vague — say what changed (add/drop/rename/tighten/… per CLAUDE.md)')
    return problems


def main() -> int:
    subjects = sys.argv[1:]
    if subjects == ["-"]:
        subjects = [line for line in sys.stdin.read().splitlines() if line.strip()]
    if not subjects:
        sys.stderr.write("[check-commit-style] nothing to check\n")
        return 2

    problems = [(s, problem) for s in subjects for problem in check_subject(s)]
    for s, problem in problems:
        print(f"{s!r}: {problem}")
    if problems:
        print(f"\n[check-commit-style] {len(problems)} violation(s) in {len(subjects)} subject(s)")
        return 1
    print(f"[check-commit-style] clean — {len(subjects)} subject(s) checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
