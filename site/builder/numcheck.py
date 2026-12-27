"""Every number a rewrite states, looked up in the arXiv original it was read from."""
from __future__ import annotations

import hashlib
import re
import sys
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

_NUM = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?"
    r"(?:\s*([kKMB](?![A-Za-z])|(?:thousand|million|billion)\b|[만억](?!큼)))?"
)
_MULT = {"k": 10**3, "K": 10**3, "M": 10**6, "B": 10**9,
         "thousand": 10**3, "million": 10**6, "billion": 10**9,
         "만": 10**4, "억": 10**8}
_MAX_DIGITS = 15
_PRECISIONS = range(0, 4)

_POINTERS = re.compile("|".join([
    r"`[^`]*`",
    r"\]\([^)]*\)", r"https?://\S+",
    r"\bD\d[A-Z]{2}\b", r"\bP\d\b",
    r"\b\d{4}\.\d{4,5}(?:v\d+)?\b",
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"(?<!\d)(?:19|20)\d{2}(?!\d)",
    r"§\s*[\w.\-]+",
    r"\b[SA]\d+(?:\.[A-Z]+\d+)+\b",
    r"(?:Fig(?:ure)?|Table|Tab|Eq|Algorithm|Alg|Appendix|Sec|그림|표|식|부록|알고리즘)"
    r"\.?\s*[A-Z]?\d+(?:\.\d+)*(?:\([a-z]\))?",
    r"\[\d+(?:,\s*\d+)*\]",
]))
_TEX_SPACING = re.compile(r"\{,\}|\\[,!;: ]")
_APPROX = re.compile(r"(?:약|~|≈|∼)\s*$")
_CODE_OWNED = "공개 코드"


@dataclass
class Miss:
    line: int
    where: str
    token: str
    text: str
    approx: bool


def _numbers(text: str):
    for m in _NUM.finditer(text):
        whole = m.group(1).replace(",", "")
        if len(whole) > _MAX_DIGITS:
            continue
        value = Decimal(whole + (m.group(2) or ""))
        yield m, value, (value * _MULT[m.group(3)] if m.group(3) else None)


def _forms(value: Decimal) -> set[Decimal]:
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
            line = re.sub(r"^## \d+ ", "", line)
        line = re.sub(r"^\s*\d+\.\s", "", line)
        where = fence or "body"
        if fence == "probe-hub" and re.search(r'"[kv]"\s*:', line):
            where = "facts"
        out.append((i + 1, where, line))
    return out


def check(text: str, numbers: set[Decimal]) -> tuple[int, list[Miss]]:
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


def report(paper_id: str) -> int:
    from builder import arxiv, frontmatter

    path = REPO_ROOT / "tracks" / "analysis" / f"{paper_id}.md"
    if not path.exists():
        print(f"no rewrite: {path.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    front, _ = frontmatter.parse(text)
    try:
        paper = arxiv.load(front.get("arxiv_html") or front.get("arxiv_src") or paper_id)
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


if __name__ == "__main__":
    import os
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from builder.numcheck import main as _main
    sys.exit(_main(sys.argv[1:]))
