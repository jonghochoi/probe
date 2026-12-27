"""Every number a rewrite states, looked up in the arXiv original it was read from.

`tracks/analysis/AUTHORING.md` §1 makes the original the source of every fact, and a
number is the fact a reader takes away and the easiest one to get wrong: a
digit slips, a figure from v1 survives into a rewrite of v2, a value from
another table lands beside the wrong method. `arxiv.py --grep` confirms one
number at a time when a writer thinks to ask. This module asks for all of
them at once: it reads the version the rewrite records (`arxiv_html:` or
`arxiv_src:`), never the newest, and prints every number in the rewrite that
the original does not carry.

A number counts as carried when the original states it, after reading it the
ways a rewrite may legitimately restate it:

- thousands written any way — `14,678`, `$14{,}678$`, `\\num{14678}`;
- a multiplier word — `5.78M`, `5.78 million`, `2만` (Korean 만 · 억);
- a percentage as a fraction and back — `88 %` against `0.88`;
- rounded to the rewrite's own precision — `35.3` against `35.27`.

What it cannot carry is read past, not guessed at: identifiers and pointers
(`D#` codes, arXiv ids, `§`, figure, table and equation numbers, citations
`[12]`, years, dates, URLs), inline code and code fences other than
`probe-*` (a code span quotes the code, not the paper), and a line that marks
its fact as the public code's (`공개 코드`).

Two lists come out, because the contract binds them differently:

1. **Headline numbers** — `metric:` and the `probe-hub` facts. AUTHORING
   says each is a number the paper itself states (§1 `metric`, G3), so a
   miss here is a defect until shown otherwise: a value read off a figure is
   stated, but only the image can show it (R18).
2. **Body numbers** — the rest. A miss is a question, not a verdict: the
   number was computed from the paper's (and the sentence should say so, as
   ours), read off a figure (and the sentence should say 약), taken from the
   code, or wrong.

The header prints the version read and the SHA-256 of its text, so a round
log can say exactly which original the numbers were checked against.

Exit status: 0 when every headline number is carried, 1 when one is not, 2
when the original cannot be read. Body misses never change it. Standard
library only, and run from the repo root:

    python3 site/builder/numcheck.py <arxiv-id> [<arxiv-id> ...] [--fresh]
"""
from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# A number: digits with optional thousands commas and a fraction, then an
# optional multiplier — `k`/`M`/`B` not followed by a letter (`5 Mbps` is a
# unit, not a million), a multiplier word, or Korean 만 · 억 (not `만큼`).
_NUM = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
    r"(?:\s*(?:([kKMB])(?![A-Za-z])|(thousand|million|billion)\b|(만|억)(?!큼)))?"
)
_MULT = {"k": 10**3, "K": 10**3, "M": 10**6, "B": 10**9,
         "thousand": 10**3, "million": 10**6, "billion": 10**9,
         "만": 10**4, "억": 10**8}
_MAX_DIGITS = 15            # past this a token is an identifier, not a quantity
_PRECISIONS = range(0, 4)   # decimal places a rewrite rounds a paper's number to

# What a rewrite line holds that is a pointer or an identifier, not a quantity.
_POINTERS = re.compile("|".join([
    r"`[^`]*`",                                   # inline code
    r"\]\([^)]*\)", r"https?://\S+",              # link targets, URLs
    r"\bD\d[A-Z]{2}\b", r"\bP\d\b",               # D# codes, pillars
    r"\b\d{4}\.\d{4,5}(?:v\d+)?\b",               # arXiv ids
    r"\b\d{4}-\d{2}-\d{2}\b",                     # dates
    r"(?<!\d)(?:19|20)\d{2}(?!\d)",               # years
    r"§\s*[\w.\-]+",                              # section anchors
    r"\b[SA]\d+(?:\.[A-Z]+\d+)+\b",               # LaTeXML ids (S3.F3)
    r"(?:Fig(?:ure)?|Table|Tab|Eq|Algorithm|Alg|Appendix|Sec|그림|표|식|부록|알고리즘)"
    r"\.?\s*[A-Z]?\d+(?:\.\d+)*(?:\([a-z]\))?",   # figure, table, equation numbers
    r"\[\d+(?:,\s*\d+)*\]",                       # citations
]))
# How LaTeX writes a thousands separator or a space inside a number.
_TEX_SPACING = re.compile(r"\{,\}|\\[,!;: ]")
_APPROX = re.compile(r"(?:약|~|≈|∼)\s*$")
_CODE_OWNED = "공개 코드"


@dataclass
class Miss:
    line: int
    where: str      # "metric", "facts" or the fence / "body" the line sits in
    token: str
    text: str
    approx: bool


def _numbers(text: str):
    """`(match, value)` per number token; `value` already multiplied."""
    for m in _NUM.finditer(text):
        whole = m.group(1).replace(",", "")
        if len(whole) > _MAX_DIGITS:
            continue
        try:
            value = Decimal(whole + (m.group(2) or ""))
        except InvalidOperation:
            continue
        suffix = m.group(3) or m.group(4) or m.group(5)
        yield m, value, (value * _MULT[suffix] if suffix else None)


def _forms(value: Decimal) -> set[Decimal]:
    """`value` as written and as a rewrite may restate it: ×100 or ÷100 (a
    percentage against a fraction), each rounded to every precision a
    rewrite uses."""
    out = set()
    for v in (value, value * 100, value / 100):
        out.add(v.normalize())
        for places in _PRECISIONS:
            q = Decimal(1).scaleb(-places)
            for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN):
                try:
                    out.add(v.quantize(q, rounding=mode).normalize())
                except InvalidOperation:
                    pass
    return out


def original_text(paper) -> str:
    """Every place the original states a number: abstract, sections, table
    cells and captions, figure captions."""
    blocks = [paper.title, paper.abstract]
    blocks += [f"{s.title}\n{s.text}" for s in paper.sections]
    blocks += [f"{t.caption}\n{t.markdown}" for t in paper.tables]
    blocks += [f.caption for f in paper.figures]
    return _TEX_SPACING.sub(lambda m: "," if m.group(0) == "{,}" else "", "\n".join(blocks))


def carried(text: str) -> set[Decimal]:
    out: set[Decimal] = set()
    for _, value, multiplied in _numbers(text):
        out |= _forms(value)
        if multiplied is not None:
            out |= _forms(multiplied)
    return out


def _lines(text: str) -> list[tuple[int, str, str]]:
    """`(line number, where, text)` for every rewrite line whose numbers are
    the paper's to carry. Front matter gives `metric:` alone; a code fence
    gives nothing unless it is a `probe-*` fence; in `probe-hub`, the
    lines holding a fact are `facts`."""
    lines = text.split("\n")
    out = []
    start = 0
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        for i in range(1, end):
            if lines[i].startswith("metric:"):
                out.append((i + 1, "metric", lines[i][len("metric:"):]))
        start = end + 1
    fence = None
    for i in range(start, len(lines)):
        line = lines[i]
        if line.startswith("```"):
            fence = (line[3:].strip() or "code") if fence is None else None
            continue
        if fence is not None and not fence.startswith("probe-"):
            continue
        if fence is None:
            line = re.sub(r"^## \d+ ", "", line)      # act number
        line = re.sub(r"^\s*\d+\.\s", "", line)        # list number
        where = fence or "body"
        if fence == "probe-hub" and re.search(r'"[kv]"\s*:', line):
            where = "facts"
        out.append((i + 1, where, line))
    return out


def check(text: str, numbers: set[Decimal]) -> tuple[int, list[Miss]]:
    """`(numbers read, misses)` for a rewrite's text."""
    seen, misses = 0, []
    for no, where, line in _lines(text):
        if _CODE_OWNED in line:
            continue
        clean = _POINTERS.sub(" ", line)
        for m, value, multiplied in _numbers(clean):
            seen += 1
            if value.normalize() in numbers or (
                    multiplied is not None and multiplied.normalize() in numbers):
                continue
            misses.append(Miss(no, where, m.group(0).strip(),
                               clean[max(0, m.start() - 40):m.end() + 30].strip(),
                               bool(_APPROX.search(clean[:m.start()]))))
    return seen, misses


def _version(front: dict[str, str], paper_id: str) -> str:
    return front.get("arxiv_html") or front.get("arxiv_src") or paper_id


def report(paper_id: str) -> int:
    from builder import arxiv, frontmatter

    path = REPO_ROOT / "tracks" / "analysis" / f"{paper_id}.md"
    if not path.exists():
        print(f"no rewrite: {path.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    front, _ = frontmatter.parse(text)
    version = _version(front, paper_id)
    try:
        paper = arxiv.load(version)
    except arxiv.Unavailable as exc:
        print(f"unavailable: {exc}", file=sys.stderr)
        return 2
    source = original_text(paper)
    numbers = carried(source)
    digest = hashlib.sha256(source.encode("utf-8")).hexdigest()[:12]
    seen, misses = check(text, numbers)
    head = [m for m in misses if m.where in ("metric", "facts")]
    body = [m for m in misses if m.where not in ("metric", "facts")]

    print(f"{paper.version} · original sha256 {digest} · "
          f"{seen} numbers in tracks/analysis/{paper_id}.md")
    print("\n── headline numbers: metric and probe-hub facts (AUTHORING §1, G3) ──")
    if not head:
        print("  every one is in the original")
    for m in head:
        print(f"  L{m.line:<5} {m.where:7} {m.token:>10}  {m.text}")
    print(f"\n── body numbers the original does not carry: {len(body)} — "
          "computed (say so), read off a figure (약), the code's, or wrong ──")
    for m in body:
        mark = "≈" if m.approx else " "
        print(f"  L{m.line:<5} {m.where[:11]:11} {mark}{m.token:>10}  {m.text}")
    return 1 if head else 0


def main(argv: list[str]) -> int:
    import argparse
    from builder import arxiv

    ap = argparse.ArgumentParser(prog="python3 site/builder/numcheck.py",
                                 description=__doc__.split("\n")[0])
    ap.add_argument("paper_ids", nargs="+", metavar="arxiv-id")
    ap.add_argument("--fresh", action="store_true",
                    help="download the original again rather than read .site-cache/arxiv/")
    args = ap.parse_args(argv)
    arxiv.fresh = args.fresh
    worst = 0
    for i, paper_id in enumerate(args.paper_ids):
        if i:
            print()
        worst = max(worst, report(paper_id.removesuffix(".md").rsplit("/", 1)[-1]))
    return worst


if __name__ == "__main__":  # `python3 site/builder/numcheck.py <arxiv-id> … [--fresh]`
    # Run from the repo root, as `builder.numcheck`, so `builder.arxiv` and
    # `builder.frontmatter` resolve without `cd site`. A reader piping into
    # `head` closes the pipe early; that ends the output, it is not an error.
    import os
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from builder.numcheck import main as _main
    sys.exit(_main(sys.argv[1:]))
