#!/usr/bin/env python3
"""Check that `context/` keeps the shape its own documents promise.
SPINE: each `P<n>.md` has the `## N.` sections of `_TEMPLATE.md`.
COUNT: MASTER §3 question counts match each pillar's `#### [D…]` headings.
SECTION: section names claimed as MASTER's exist there.
PILLARSET: prose pillar counts and `P<a>–P<b>` ranges match the pillar files.
SHAPE: open-question headings and bullets follow `context/SETUP.md`.
Exit codes: 0 clean, 1 inconsistencies, 2 nothing to scan.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

from lintlib import (
    GUIDE_DOCS, PILLARS_AND_RULES, REPO_ROOT, TABLE_RULE, give_up, named, outside_fences, read_lines, repo_glob,
    report, split_row,
)

_DEFAULT_DOCS = (*GUIDE_DOCS, "context/SETUP.md", "context/MASTER.md", *PILLARS_AND_RULES)

_PILLAR_FILE = re.compile(r"^P(\d)\.md$")

_NUMBERED_HEADING = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$")
_ANY_H2 = re.compile(r"^##\s+(.+?)\s*$")
_TRAILING_MARKERS = re.compile(r"\s*\[[^\]]*\]")
_PILLAR_TAG = re.compile(r"\s*[—-]\s*P(?:\d+|<N>)\s*$")

_DECISION_HEADING = re.compile(r"^####\s+\[D")
_PILLAR_LABEL = re.compile(r"^\**P(\d)\**\b")

_CLAIM_BLOCKQUOTE = re.compile(r"([^.—]+?)\s+are\s+`?context/MASTER\.md`?", re.I)
_CLAIM_OWNERSHIP = re.compile(
    r"`?MASTER\.md`?\s+holds only what crosses pillars\s*—\s*([^.]+)"
)
_CLAIM_SPLIT = re.compile(r",|\band\b")
_CLAIM_STOPWORDS = {"those", "that", "which", "it", "them"}
_PILLARS_ALIAS = re.compile(r"^(?:pillars?|p\d+-p\d+) overview$")

_NUMBER_WORDS = {
    "five": 5, "six": 6, "seven": 7,
    "다섯": 5, "여섯": 6, "일곱": 7,
}
_PILLAR_COUNTS = (
    re.compile(r"\b(five|six|seven)\s+(pillars?)\b", re.I),
    re.compile(r"(다섯|여섯|일곱)\s*(?:개(?:의)?\s*)?(필러|연구\s*축)"),
)
_PILLAR_RANGE = re.compile(r"\bP(\d)\s*[–—-]\s*P(\d)")

_DASHES = str.maketrans({"–": "-", "—": "-"})

_BULLET_MAX = 420
_HANGUL = re.compile("[\uac00-\ud7a3]")
_TITLE = re.compile(r"^####\s+\[D[0-9A-Za-z]+\]\s+(.*?)\s*\(P\d\)\s*$")
_EMOJI = re.compile("[\u2600-\u27bf\U0001f300-\U0001faff\ufe0f]")


def _display(path: str) -> str:
    rel = os.path.relpath(path, REPO_ROOT)
    return rel if not rel.startswith(os.pardir) else path


def _normalize_title(title: str) -> str:
    text = _PILLAR_TAG.sub("", _TRAILING_MARKERS.sub("", title))
    text = text.translate(_DASHES).strip().strip("*` ")
    return re.sub(r"\s+", " ", text).lower()


def _normalize_claim(name: str) -> str:
    text = name.translate(_DASHES).strip().strip("*`\"' ")
    text = re.sub(r"^the\s+", "", text, flags=re.I)
    text = re.sub(r"'s$", "", text)
    return re.sub(r"\s+", " ", text).lower()


def _context_dir_for(doc_abs: str) -> str | None:
    own = os.path.dirname(doc_abs)
    candidates = (own, os.path.join(own, "context"), os.path.join(REPO_ROOT, "context"))
    return next((d for d in candidates if os.path.exists(os.path.join(d, "MASTER.md"))), None)


def check_spine(lines: list[str], context_dir: str):
    template = os.path.join(context_dir, "_TEMPLATE.md")
    spine = [m.groups() for raw in read_lines(template) or [] if (m := _NUMBERED_HEADING.match(raw))]
    present = {_normalize_title(m.group(2)): lineno
               for lineno, raw in enumerate(lines, start=1) if (m := _NUMBERED_HEADING.match(raw))}
    for idx, (number, title) in enumerate(spine):
        if _normalize_title(title) in present:
            continue
        following = [present[n] for _, t in spine[idx + 1:] if (n := _normalize_title(t)) in present]
        yield (min(following, default=max(len(lines), 1)),
               f'SPINE missing section "## {int(number)}. {_TRAILING_MARKERS.sub("", title).strip()}" — '
               f"{_display(template)} defines the spine")


def check_shape(lines: list[str]):
    listed: list[tuple[int, bool]] = []
    # Two blank lines past the end stand in for a heading's missing bullet and follower.
    padded = [*lines, "", ""]
    for i, raw in enumerate(lines):
        if not _DECISION_HEADING.match(raw):
            continue
        heading, bullet, after = raw.strip(), padded[i + 1], padded[i + 2]
        at = i + 2
        m = _TITLE.match(heading)
        if not m or not _HANGUL.search(m.group(1)):
            yield i + 1, f"SHAPE {heading!r} — a question's title is the question, in Korean, then `(P<m>)`"
        if not bullet.startswith("- "):
            yield at, f"SHAPE {heading!r} — the line below a question heading is its one bullet"
            continue
        if after.strip() and not after.startswith("#"):
            yield at + 1, ("SHAPE a question's bullet is one line — the line after it is neither blank "
                           "nor a heading")
        listed.append((at, "Threads:" in bullet))
        if "**" in bullet:
            yield at, "SHAPE a question's bullet is plain — no bold marks a thread as the preferred one"
        if "$" in bullet or _EMOJI.search(bullet):
            yield at, "SHAPE a question's bullet is plain text — no TeX, no emoji"
        if len(bullet) > _BULLET_MAX:
            yield at, (f"SHAPE question bullet is {len(bullet)} characters — at most {_BULLET_MAX}; "
                       "an argument lives outside the pillar file")

    if any(has for _, has in listed):
        for at, has in listed:
            if not has:
                yield at, ("SHAPE this question lists no `Threads:` while others in the file do — "
                           "all of them or none")


def check_count(lines: list[str], context_dir: str):
    count_col = file_col = None
    for lineno, raw in enumerate(lines, start=1):
        cells = split_row(raw)
        if not cells:
            count_col = None
            continue
        if TABLE_RULE.match(raw):
            continue
        lowered = [c.lower() for c in cells]
        if "questions" in lowered and "file" in lowered:
            count_col, file_col = lowered.index("questions"), lowered.index("file")
            continue
        if count_col is None or max(count_col, file_col) >= len(cells):
            continue

        label = _PILLAR_LABEL.match(cells[0])
        stated = cells[count_col].strip("* ")
        if not label or not stated.isdigit():
            continue
        target = cells[file_col].strip("`* ")
        candidates = (os.path.join(context_dir, os.path.basename(target)), os.path.join(REPO_ROOT, target))
        resolved = next((c for c in candidates if os.path.exists(c)), None)
        if resolved is None:
            yield lineno, f"COUNT P{label.group(1)} row names {target}, which does not exist"
            continue
        pillar_lines = read_lines(resolved)
        if pillar_lines is None:
            continue
        actual = sum(1 for line in pillar_lines if _DECISION_HEADING.match(line))
        if int(stated) != actual:
            yield lineno, (f"COUNT P{label.group(1)} row states {stated} questions; "
                           f"{_display(resolved)} holds {actual} `#### [D…]` heading(s)")


def _master_headings(master_path: str) -> list[str]:
    return [re.sub(r"^\d+\.\s*", "", _TRAILING_MARKERS.sub("", m.group(1)).strip())
            for raw in read_lines(master_path) or [] if (m := _ANY_H2.match(raw))]


def check_section(lines: list[str], context_dir: str):
    master = os.path.join(context_dir, "MASTER.md")
    headings = _master_headings(master)
    if not headings:
        return
    names = [_normalize_title(h) for h in headings]

    # A claim may wrap: match on one line of text, count newlines to find where it stood.
    text = "\n".join(re.sub(r"^\s*>\s?", "", raw).strip() for raw in lines) + "\n"
    flat = text.replace("\n", " ")
    for pattern in (_CLAIM_BLOCKQUOTE, _CLAIM_OWNERSHIP):
        for m in pattern.finditer(flat):
            for raw in map(str.strip, _CLAIM_SPLIT.split(m.group(1))):
                claim = _normalize_claim(raw)
                if not claim or claim in _CLAIM_STOPWORDS or "/" in claim or claim.endswith(".md"):
                    continue
                name = "pillars" if _PILLARS_ALIAS.match(claim) else claim
                if any(n == name or n.startswith(name + " ") for n in names):
                    continue
                yield (text.count("\n", 0, flat.find(raw, m.start(1))) + 1,
                       f'SECTION claim "{raw}" names no `## ` heading in {_display(master)} '
                       f"(headings: {', '.join(headings)})")


def check_pillarset(lines: list[str], context_dir: str):
    indices = sorted(int(os.path.basename(p)[1]) for p in glob.glob(os.path.join(context_dir, "P[0-9].md")))
    if not indices:
        return
    actual, lo, hi = len(indices), indices[0], indices[-1]
    for lineno, raw in outside_fences(enumerate(lines, start=1)):
        for m in (m for pattern in _PILLAR_COUNTS for m in pattern.finditer(raw)):
            stated = _NUMBER_WORDS[m.group(1).lower()]
            if stated != actual:
                yield lineno, (f'PILLARSET "{m.group(0)}" claims {stated}; context/ holds {actual} '
                               f"pillar file(s) (P{lo}–P{hi})")
        for m in _PILLAR_RANGE.finditer(raw):
            if (int(m.group(1)), int(m.group(2))) != (lo, hi):
                yield lineno, (f'PILLARSET range "{m.group(0)}" does not cover the pillar set P{lo}–P{hi} '
                               f"({actual} file(s) in context/)")


def check_file(path: str) -> list[tuple[int, str]] | None:
    """None when no `context/` stands near the doc to check it against."""
    abs_path = os.path.join(REPO_ROOT, path)
    lines = read_lines(abs_path)
    if lines is None:
        return [(0, f"<could not read {path}>")]
    context_dir = _context_dir_for(abs_path)
    if context_dir is None:
        return None

    name = os.path.basename(abs_path)
    findings = [*check_pillarset(lines, context_dir), *check_section(lines, context_dir)]
    if _PILLAR_FILE.match(name):
        findings += check_spine(lines, context_dir)
        findings += check_shape(lines)
    if name == "MASTER.md":
        findings += check_count(lines, context_dir)
    return sorted(findings)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check that context/ keeps the shape its documents promise."
    )
    parser.add_argument(
        "paths", nargs="*", help="docs to scan (default: context/ plus the index docs)"
    )
    docs = parser.parse_args().paths or repo_glob(*_DEFAULT_DOCS)
    if not docs:
        return give_up()

    checked = [(doc, check_file(doc)) for doc in docs]
    if all(findings is None for _, findings in checked):
        return give_up("nothing to scan — no context/ anchor found")
    return report(
        (finding for doc, findings in checked for finding in named(doc, findings or [])),
        f"inconsistency(ies) across {len(docs)} doc(s)", f"{len(docs)} doc(s) scanned",
    )


if __name__ == "__main__":
    sys.exit(main())
