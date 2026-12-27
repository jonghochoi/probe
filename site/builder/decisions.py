""".github/linters/check-decision-refs.py parses the same context files separately; change both."""

from __future__ import annotations

import re

from .corpus import REPO_ROOT, SEEDS, Paper, tracked

_HEADING = re.compile(r"^####\s*\[(D\d[A-Z]{2})\]\s*(.*?)\s*(?:\(P\d\))?\s*$", re.MULTILINE)


def _pillar_texts() -> dict[str, str]:
    return {path.stem: path.read_text(encoding="utf-8")
            for path in sorted((REPO_ROOT / "context").glob("P[0-9].md"))}


def harvest_decisions() -> dict[str, tuple[int, str]]:
    out: dict[str, tuple[int, str]] = {}
    for code, text in _pillar_texts().items():
        pillar = int(code[1:])
        for n, title in _HEADING.findall(text):
            if n in out and out[n][0] != pillar:
                print(
                    f"context: {n} defined in both P{out[n][0]} and P{pillar} "
                    f"— duplicate allocation"
                )
            out[n] = (pillar, title)
    return out


def recorded_pillars() -> set[str]:
    return {code for code, text in _pillar_texts().items() if "Threads:" not in text}


_RETIRED_LINE = re.compile(r"^Retired:(.*)$", re.MULTILINE)
_CODE = re.compile(r"\bD\d[A-Z]{2}\b")


def retired_decisions() -> set[str]:
    text = (REPO_ROOT / "context" / "MASTER.md").read_text(encoding="utf-8")
    m = _RETIRED_LINE.search(text)
    return set(_CODE.findall(m.group(1))) if m else set()


_INTRO = re.compile(r"^> \*\*소개\*\* —[ \t]*(.*(?:\n>.*)*)", re.MULTILINE)


def pillar_cards(papers: list[Paper]) -> dict[str, dict]:
    lit = tracked(papers)
    out: dict[str, dict] = {}
    for code, text in _pillar_texts().items():
        intro = _INTRO.search(text)
        lines = [l.lstrip(">").strip() for l in intro.group(1).splitlines()] if intro else []
        out[code] = {"intro": " ".join(filter(None, lines)),
                     "decisions": [list(found) for found in _HEADING.findall(text)],
                     "seeds": [[p.stem, p.alias or p.title]
                               for p in lit.get(code, [])[:SEEDS]]}
    return out
