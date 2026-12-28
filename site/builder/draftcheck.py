"""The wording a rewrite's proofreading keeps correcting by hand: calques (R16), late term anchors (R4), translated Korean and bare pronouns (R17)."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT = REPO_ROOT / "tracks" / "analysis" / "AUTHORING.md"

_MASKED = re.compile(r"`[^`]*`|\]\([^)]*\)|https?://\S+|<[^>\s]+>")
_ANCHOR = re.compile(r"\[([^\]]+)\]\(term:([\w-]+)\)")
_FENCE = re.compile(r"^```.*?^```$", re.M | re.S)
_CLOSE = r"(?:것입니다|것이에요|것이죠|것이지요|겁니다|거죠|거예요|셈입니다)"

PATTERNS = (
    ("formal-noun close", re.compile(rf"(?:다는|라는) (?:점입니다|점이에요|{_CLOSE})|(?<![다라])[는은] {_CLOSE}")),
    ("cleft", re.compile(r"(?:핵심|관건|요점|답)은 ")),
    ("double particle", re.compile(r"에서의 |(?<!앞)으로의 |[가-힣](?<![으경회통])로의 ")),
    ("inanimate 보여 줍니다", re.compile(r"[은는이가] [^.]{0,60}보여 ?(?:줍니다|줘요|준다)")),
    ("significance stamp", re.compile(r"시사하는 바|주목할 만|의미가 (?:큽|깊)|흥미롭|인상적|만합니다|결론적으로")),
    ("stock metaphor", re.compile(r"짚어 ?둘|렌즈로|의 결[이은을]|급소|발목|문지기")),
    ("bare 이것·그것", re.compile(r"(?<![가-힣])(?:이것|그것)(?:이|은|을|도|으로|만|의|과|에)?(?= )")),
)


@dataclass
class Late:
    line: int
    label: str
    anchored: int


def calques(contract: str) -> list[tuple[str, str]]:
    section = contract.split("### 2-14. R16", 1)[-1].split("\n### ", 1)[0]
    rows = re.findall(r"^\|([^|\n]+)\|([^|\n]+)\|([^|\n]+)\|$", section, re.M)
    return [(stem.strip(), write.strip())
            for _, never, write in rows[2:] for stem in never.split(",")]


def _blank(m: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", m.group(0))


def _split(text: str) -> tuple[str, str]:
    """The text with code and links masked, and its body with every fence, heading and the 요약 masked too."""
    masked = _FENCE.sub(lambda m: m.group(0) if m.group(0).startswith("```probe-") else _blank(m), text)
    masked = _MASKED.sub(_blank, masked)
    front = re.match(r"---\n.*?\n---\n", text, re.S)
    body = text if front is None else _blank(front) + text[front.end():]
    body = _FENCE.sub(_blank, body.split("\n::: glance", 1)[0])
    return masked, re.sub(r"^#.*$", _blank, body, flags=re.M)


def _line(text: str, at: int) -> int:
    return text.count("\n", 0, at) + 1


def late_anchors(body: str) -> list[Late]:
    out = []
    for m in _ANCHOR.finditer(body):
        label = m.group(1).strip("*`$ ")
        if len(label) < 2:
            continue
        first = re.search(rf"(?<![가-힣A-Za-z]){re.escape(label)}(?![A-Za-z+])", body[:m.start()])
        if first:
            out.append(Late(_line(body, first.start()), label, _line(body, m.start())))
    return out


def report(paper_id: str) -> int:
    path = REPO_ROOT / "tracks" / "analysis" / f"{paper_id}.md"
    if not path.exists():
        print(f"no rewrite: {path.relative_to(REPO_ROOT)}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    table = calques(CONTRACT.read_text(encoding="utf-8"))
    if not table:
        print("the R16 table of tracks/analysis/AUTHORING.md could not be read", file=sys.stderr)
        return 2
    masked, body = _split(text)

    print(f"tracks/analysis/{paper_id}.md")
    print("\n── calques: the word is in the R16 table's never column ──")
    terms = 0
    for stem, write in table:
        at = [_line(masked, m.start())
              for m in re.finditer(rf"(?<![가-힣]){re.escape(stem)}", masked)]
        if at:
            terms += 1
            more = f" … {len(at)} in all" if len(at) > 6 else ""
            print(f"  {stem} → {write}   " + " ".join(f"L{n}" for n in at[:6]) + more)
    late = late_anchors(body)
    print("\n── term anchors after the term's first use (R4) ──")
    for x in late:
        print(f"  L{x.line:<5} {x.label} — anchored at L{x.anchored}")
    print("\n── sentences to reread (R17) ──")
    lines = masked.split("\n")
    prose = 0
    for name, pattern in PATTERNS:
        for no, line in enumerate(lines, 1):
            m = pattern.search(line)
            if m:
                prose += 1
                print(f"  L{no:<5} {name:22} {line[max(0, m.start() - 30):m.end() + 12].strip()}")
    print(f"\n{terms} calques · {len(late)} late anchors · {prose} sentences")
    return 1 if terms or late else 0


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="python3 site/builder/draftcheck.py", description=__doc__)
    ap.add_argument("paper_ids", nargs="+", metavar="arxiv-id")
    worst = 0
    for i, paper_id in enumerate(ap.parse_args(argv).paper_ids):
        if i:
            print()
        worst = max(worst, report(paper_id.removesuffix(".md").rsplit("/", 1)[-1]))
    return worst


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    sys.exit(main(sys.argv[1:]))
