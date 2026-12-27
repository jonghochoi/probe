#!/usr/bin/env python3
"""Check that D# citations in agent outputs resolve to the pillars' open questions.
EXISTENCE: each cited `D<n>` exists; ids on MASTER's `Retired:` line are reported as retired.
ALLOCATION: a `P<m> / D<n>` pair names the pillar that owns the question.
FORM: numeric ids (`D17`) are malformed.
Exit codes: 0 clean, 1 bad citations, 2 no questions or no `Retired:` line parsed.
"""
from __future__ import annotations

import os
import re
import sys

from lintlib import REPO_ROOT, give_up, repo_glob, report, scan

# `site/builder/decisions.py` reads the same `Retired:` line; keep the two in step.
_RETIRED_LINE = re.compile(r"^Retired:(.*)$", re.MULTILINE)
_RETIRED_CODE = re.compile(r"(?<![A-Za-z0-9_])(D\d[A-Z]{2}|D\d{1,2})(?![A-Za-z0-9])")

_OLD_FORM = re.compile(r"(?<![A-Za-z0-9_])(D\d{1,2})(?![A-Za-z0-9])")

_HEADING = re.compile(r"^####\s*\[(D\d[A-Z]{2})\]", re.MULTILINE)

_DREF = re.compile(r"(?<![A-Za-z0-9_])(D\d[A-Z]{2})(?![A-Za-z0-9])")
_PAIR = re.compile(r"(?<![A-Za-z0-9_])P(\d)\s*(?:[/·]\s*)?(D\d[A-Z]{2})(?![A-Za-z0-9])")
_CODE_SPAN = re.compile(r"`[^`\n]*`")
_DESIGNATOR = re.compile(
    r"(?:Fig\.?|Figure|Table|Tab\.?|Eq\.?|Equation|App\.?|Appendix|Sec\.?|Section|§)\s*$",
    re.IGNORECASE,
)


def _read_context(name: str) -> str:
    with open(os.path.join(REPO_ROOT, "context", name), encoding="utf-8") as fh:
        return fh.read()


def harvest_decision_log() -> dict[str, int]:
    owners: dict[str, int] = {}
    for path in repo_glob("context/P[0-9].md"):
        name = os.path.basename(path)
        pillar = int(name[1])
        for n in _HEADING.findall(_read_context(name)):
            if owners.get(n, pillar) != pillar:
                print(f"context: {n} defined in both P{owners[n]} and P{pillar} — duplicate allocation")
            owners[n] = pillar
    return owners


def harvest_retired() -> set[str] | None:
    try:
        m = _RETIRED_LINE.search(_read_context("MASTER.md"))
    except OSError:
        return None
    return set(_RETIRED_CODE.findall(m.group(1))) if m else None


def _citations(pattern: re.Pattern, line: str):
    """Matches of `pattern`, less the labels of a figure, table or section (`Fig. D1`)."""
    return (m for m in pattern.finditer(line) if not _DESIGNATOR.search(line[:m.start()]))


def _check_lines(lines: list[str], owners: dict[str, int], retired: set[str]):
    for lineno, raw in enumerate(lines, start=1):
        line = _CODE_SPAN.sub(lambda c: " " * len(c.group()), raw)
        for m in _citations(_DREF, line):
            n = m.group(1)
            if n in retired:
                yield lineno, f"{n} is retired — cite the question it folded into"
            elif n not in owners:
                yield lineno, f"{n} cited but not in any pillar's open questions"
        for m in _citations(_OLD_FORM, line):
            n = m.group(1)
            yield lineno, f"{n} is {'retired' if n in retired else 'a numeric id'} — ids are D + digit + two letters"
        for m in _citations(_PAIR, line):
            pillar, n = int(m.group(1)), m.group(2)
            if owners.get(n, pillar) != pillar:
                yield lineno, f"P{pillar} / {n} tie — {n} belongs to P{owners[n]}"


def main() -> int:
    owners = harvest_decision_log()
    if not owners:
        return give_up("no open-question entries parsed from context/")
    retired = harvest_retired()
    if retired is None:
        return give_up("no `Retired:` line in context/MASTER.md — retired ids cannot be resolved")

    docs = sys.argv[1:] or [
        doc for doc in repo_glob("tracks/analysis/*.md", "tracks/scouting/P*/*.md", "tracks/comparison/*.md")
        if os.path.basename(doc) != "AUTHORING.md"
    ]
    return report(
        scan(docs, lambda _path, lines: _check_lines(lines, owners, retired)),
        f"bad citation(s) across {len(docs)} doc(s)",
        f"{len(docs)} doc(s) scanned against {len(owners)} live decision(s) and {len(retired)} retired",
    )


if __name__ == "__main__":
    sys.exit(main())
