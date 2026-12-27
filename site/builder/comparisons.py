from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import corpus, frontmatter, primers

COMPARISON_DIR = corpus.REPO_ROOT / "tracks" / "comparison"

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SOURCE_RE = re.compile(r"^(\d{4}\.\d{4,5})v(\d+)$")

COMPARE_MIN, COMPARE_MAX = 2, 3
STANCE_MAX, COMMON_MAX = 20, 30
PROBLEM_MAX, PLAIN_MAX = 60, 40
_LATIN_OR_MATH = re.compile(r"[A-Za-z$\\]")


@dataclass
class Comparison(corpus.Document):
    slug: str
    path: Path
    front: dict
    body: str

    common = corpus.front_field("common")
    problem = corpus.front_field("problem")
    paper_ids = corpus.front_list("compares")
    sources = corpus.front_list("sources")
    stances = corpus.front_list("stances")
    plain = corpus.front_list("plain")
    primer = corpus.front_list("primer")

    @property
    def thesis(self) -> str:
        m = re.search(r"^#[ \t]+(.+?)[ \t]*$", self.body, re.M)
        return corpus.plain_text(m.group(1)) if m else ""

    @property
    def date(self) -> str:
        return self.generated_at[:10]

    @property
    def order_key(self) -> tuple[str, str]:
        return (self.generated_at, self.slug)


def discover(papers_by_id: dict) -> tuple[list[Comparison], list[str]]:
    comps: list[Comparison] = []
    problems: list[str] = []
    for path in sorted(COMPARISON_DIR.glob("*.md")):
        if path.name == "AUTHORING.md":
            continue
        comp, found = _read(path, papers_by_id)
        if comp:
            comps.append(comp)
        problems += [f"tracks/comparison/{path.name}: {line}" for line in found]
    return comps, problems


def _read(path: Path, papers_by_id: dict) -> tuple[Comparison | None, list[str]]:
    if not SLUG_RE.match(path.stem):
        return None, ["name is not a slug — lowercase words joined by hyphens, drawn from "
                      "the question the comparison asks"]
    try:
        front, body = frontmatter.parse(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return None, [str(exc)]

    comp = Comparison(slug=path.stem, path=path, front=front, body=body)
    ids = comp.paper_ids
    if not COMPARE_MIN <= len(ids) <= COMPARE_MAX:
        return None, [f"`compares` names {len(ids)} papers — {COMPARE_MIN}–{COMPARE_MAX}. Two "
                      f"is a contrast and three is a field; four is a survey and wants a "
                      f"different shape"]
    missing = [pid for pid in ids if pid not in papers_by_id]
    if missing:
        return None, [f"{', '.join(missing)} has no rewrite in `tracks/analysis/` — not "
                      f"published. A comparison links out for every paper's own detail, so "
                      f"every compared paper needs a page to link to. Run `/analyze` on it "
                      f"first, or compare other papers"]
    if len(set(ids)) != len(ids):
        return None, ["`compares` names the same paper twice"]

    problems = _check_sources(ids, comp.sources) + _check_fork(ids, comp.stances, comp.common)
    problems += _check_plain(ids, comp.problem, comp.plain) + _check_primer(comp.primer)
    problems += [f"missing `{key}`" for key in ("title", "tagline", "summary")
                 if not front.get(key)]
    if not comp.generated_at:
        problems.append(f"`generated` is {front.get('generated', '')!r} — write it as "
                        f"`YYYY-MM-DD HH:MM`")
    return comp, problems


def _check_sources(ids: list[str], sources: list[str]) -> list[str]:
    if not sources:
        return ["missing `sources` — the arXiv edition read for each paper, as `<id>v<n>`, "
                "in the order `compares` names them"]
    if len(sources) != len(ids):
        return [f"`sources` has {len(sources)} entries for {len(ids)} papers — one edition "
                f"per compared paper"]
    problems = []
    for pid, src in zip(ids, sources):
        m = SOURCE_RE.match(src)
        if not m:
            problems.append(f"`sources` entry {src!r} is not `<id>v<n>`")
        elif m.group(1) != pid:
            problems.append(f"`sources` is out of step with `compares` — {src!r} sits "
                            f"where {pid} does")
    return problems


def _check_fork(ids: list[str], stances: list[str], common: str) -> list[str]:
    if not stances:
        problems = ["missing `stances` — what each paper does about the question, one per "
                    "entry of `compares`, in the same order"]
    elif len(stances) != len(ids):
        problems = [f"`stances` has {len(stances)} entries for {len(ids)} papers — one per "
                    f"compared paper, in `compares` order"]
    else:
        problems = [f"the stance for {pid} is {len(stance)} chars — keep it to {STANCE_MAX}. "
                    f"One that needs a clause of mechanism to land is not a stance; that "
                    f"clause is a `probe-matrix` cell"
                    for pid, stance in zip(ids, stances) if len(stance) > STANCE_MAX]
    if not common:
        problems.append(f"missing `common` — the commitment all {len(ids)} share, in one line")
    elif len(common) > COMMON_MAX:
        problems.append(f"`common` is {len(common)} chars — keep it to {COMMON_MAX}. It prints "
                        f"as the trunk of a fork, on one line")
    return problems


def _check_plain(ids: list[str], problem: str, plain: list[str]) -> list[str]:
    problems = []
    if len(problem) > PROBLEM_MAX:
        problems.append(f"`problem` is {len(problem)} chars — keep it to {PROBLEM_MAX}. It is "
                        f"the one sentence under the question")
    if plain and len(plain) != len(ids):
        return problems + [f"`plain` has {len(plain)} entries for {len(ids)} papers — one per "
                           f"compared paper, in `compares` order"]
    for pid, line in zip(ids, plain):
        if len(line) > PLAIN_MAX:
            problems.append(f"the plain line for {pid} is {len(line)} chars — keep it to "
                            f"{PLAIN_MAX}")
        if _LATIN_OR_MATH.search(line):
            problems.append(f"the plain line for {pid} carries Latin script or math ({line!r}) "
                            f"— say it in everyday Korean; the term belongs in a cell")
    return problems


def _check_primer(primer: list[str]) -> list[str]:
    problems = [f"`primer` names {pid!r}, which is not a card — one of "
                f"{', '.join(primers.PRIMERS)}" for pid in primer if pid not in primers.PRIMERS]
    if len(set(primer)) != len(primer):
        problems.append("`primer` names a card twice")
    return problems


def for_paper(paper_id: str, comps: list[Comparison]) -> list[Comparison]:
    hits = [c for c in comps if paper_id in c.paper_ids]
    return sorted(hits, key=lambda c: c.order_key, reverse=True)
