from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from .arxivtitles import plain_title
from .corpus import PILLAR_NAMES, REPO_ROOT

SCOUTING = REPO_ROOT / "tracks" / "scouting"

MEDALS = {"🥇": 1, "🥈": 2, "🥉": 3}
PICK = "🌱"
ROW = "📋"

GROUPS = ("shared", "top", "rest")

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ID = re.compile(r"arxiv\.org/abs/(\d{4}\.\d{4,5})")
_LINK_LINE = re.compile(r"^\[(?:arXiv:[^\]]+|DOI)\]\(https?://[^)]+\)\s*·")
_TITLE = re.compile(r"^\*\*(.+?)\*\*\s*$")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_BADGE_MD = re.compile(r"\[?!\[([A-Z0-9]+)\]\([^)]*\)\]?(?:\(#ref-[A-Za-z0-9]+\))?")
_SCORE_LINE = re.compile(r"^\*\*점수 (?P<total>\d{1,2})/15\*\* · ")
_SCORE_DIMS = re.compile(r"· R(?P<R>\d) · N(?P<N>\d) · M(?P<M>\d) · Real(?P<Real>\d) · "
                         r"Repro(?P<Repro>\d)\b")
_ROW_SCORES = re.compile(r"\d·\d·\d·\d")
DIMENSIONS = ("R", "N", "M", "Real", "Repro")
_CODE_LABELS = ("코드 공개 예정", "코드 공개")
EXPLORE = "새 갈래"
_ALIAS_ID = re.compile(r"\s*\(\d{4}\.\d{4,5}\)$")
BRIEF_LABELS = ("문제", "기존 한계", "핵심 방법", "차별점", "핵심 기여", "가치")
_BRIEF_ITEM = re.compile(r"^- \*\*(?P<label>[^*]+)\*\* — (?P<text>.*)$")


@dataclass
class Pick:
    pillar: str
    kind: str
    rank: int
    paper_id: str
    alias: str
    title: str = ""
    code: str = ""
    total: int | None = None
    meta: list[str] = field(default_factory=list)
    contrib: str = ""
    implic: str = ""
    check: str = ""
    gist: str = ""
    dims: dict[str, int] = field(default_factory=dict)
    explore: bool = False

    @property
    def full(self) -> bool:
        return self.kind != ROW

    @property
    def brief(self) -> list[tuple[str, str]]:
        return brief(self.contrib)


@dataclass
class Report:
    pillar: str
    date: str
    path: Path
    picks: list[Pick] = field(default_factory=list)

    @property
    def source(self) -> str:
        return self.path.relative_to(REPO_ROOT).as_posix()


@dataclass
class Paper:
    paper_id: str
    picks: list[Pick]

    @property
    def lead(self) -> Pick:
        return min(self.picks, key=lambda p: (not p.full, p.rank, -(p.total or 0)))

    @property
    def pillars(self) -> list[str]:
        seen = {p.pillar for p in self.picks}
        return [p for p in PILLAR_NAMES if p in seen]

    @property
    def group(self) -> str:
        if len(self.pillars) > 1:
            return "shared"
        return "top" if any(p.full for p in self.picks) else "rest"

    @property
    def best(self) -> int:
        return max((p.total or 0) for p in self.picks)

    @property
    def alias(self) -> str:
        return next((p.alias for p in sorted(self.picks, key=lambda p: p.full) if p.alias),
                    self.paper_id)

    @property
    def title(self) -> str:
        return next((p.title for p in self.picks if p.title), "")

    @property
    def code(self) -> str:
        return self.lead.code

    @property
    def gist(self) -> str:
        lead = self.lead
        if lead.contrib:
            first = next((l[2:].strip() for l in lead.contrib.splitlines()
                          if l.startswith("- ")), "")
            if first:
                return first
        return next((p.gist for p in self.picks if p.gist), "")


@dataclass
class Run:
    date: str
    reports: list[Report]
    papers: list[Paper]
    run_file: Path | None


def brief(contrib: str) -> list[tuple[str, str]]:
    fields: list[tuple[str, list[str]]] = []
    for line in contrib.splitlines():
        if (m := _BRIEF_ITEM.match(line.rstrip())) and m.group("label") in BRIEF_LABELS:
            fields.append((m.group("label"), [m.group("text")]))
        elif line.startswith("- "):
            if fields:
                break
        elif fields and line.strip():
            fields[-1][1].append(line)
    if [label for label, _ in fields] != list(BRIEF_LABELS):
        return []
    return [(label, "\n".join([body[0], textwrap.dedent("\n".join(body[1:]))]).strip())
            for label, body in fields]


def _sections(text: str, mark: str = "## ") -> list[tuple[str, str]]:
    out = []
    for chunk in re.split(rf"\n(?={mark})", text):
        if chunk.startswith(mark):
            head, _, body = chunk.partition("\n")
            out.append((head[len(mark):].strip(), body))
    return out


def _subsections(body: str) -> dict[str, str]:
    return {head[:3]: re.sub(r"(\n\s*-{3,}\s*)+$", "", rest.strip())
            for head, rest in _sections(body, "### ")}


def _rows(body: str):
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("|") and not re.match(r"^\|\s*:?-", s):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells[0] != "Paper":
                yield cells


def _first_id(cells: list[str]) -> str:
    m = _ID.search("|".join(cells))
    return m.group(1) if m else ""


def _plain(text: str) -> str:
    return _BADGE_MD.sub(lambda m: m.group(1), text)


def _code(text: str) -> str:
    return next((c for c in _CODE_LABELS if c in text), "")


def parse(path: Path, pillar: str, problems: list[str]) -> Report:
    text = _COMMENT.sub("", path.read_text(encoding="utf-8"))
    report = Report(pillar=pillar, date=path.stem, path=path)
    rows = 0
    for header, body in _sections(text):
        emoji = header[:1]
        if emoji in MEDALS or emoji == PICK:
            lines = body.splitlines()
            at = next((i for i, l in enumerate(lines) if _LINK_LINE.match(l.strip())), None)
            ident = _ID.search(lines[at]) if at is not None else None
            if ident is None:
                problems.append(f"{report.source}: {header} carries no arXiv link line")
                continue
            title = plain_title(next((t.group(1) for l in lines[:at]
                                      if (t := _TITLE.match(l.strip()))), ""))
            head, colon, _ = title.partition(":")
            short = colon and len(head.strip()) <= 32
            link = lines[at].strip()
            fields = [s.strip() for s in link.split("·")[1:]]
            subs = _subsections(body)
            pick = Pick(
                pillar=pillar, kind=emoji, rank=MEDALS.get(emoji, 4),
                paper_id=ident.group(1), alias=head.strip() if short else title, title=title,
                code=_code(link), meta=[s for s in fields if not _code(s) and s != EXPLORE],
                explore=EXPLORE in fields,
                contrib=_plain(subs.get("(b)", "")), implic=_plain(subs.get("(c)", "")),
                check=_plain(subs.get("(d)", "")),
            )
            score = next((s for l in lines[at + 1:] if (s := l.strip())), "")
            sm = _SCORE_LINE.match(score)
            if sm:
                pick.total = int(sm.group("total"))
                if (dm := _SCORE_DIMS.search(score)):
                    pick.dims = {d: int(dm.group(d)) for d in DIMENSIONS}
            else:
                problems.append(f"{report.source}: {header} has no score line under its "
                                f"header line (tracks/scouting/AUTHORING.md §5-1)")
            report.picks.append(pick)
        elif emoji == ROW:
            for cells in _rows(body):
                paper_id = _first_id(cells)
                at = next((i for i, c in enumerate(cells) if _ROW_SCORES.fullmatch(c)), None)
                if not paper_id or at is None:
                    continue
                rows += 1
                total = next((int(c.split("/")[0]) for c in cells
                              if re.fullmatch(r"\d{1,2}/15", c)), None)
                scores = cells[at].split("·") + cells[at + 1:at + 2]
                dims = (dict(zip(DIMENSIONS, map(int, scores)))
                        if re.fullmatch(r"\d", scores[-1]) and len(scores) == 5 else {})
                report.picks.append(Pick(
                    pillar=pillar, kind=ROW, rank=4 + rows, paper_id=paper_id,
                    alias=_ALIAS_ID.sub("", cells[0]), code=_code(" ".join(cells)),
                    total=total, gist=_plain(cells[-1]), dims=dims))
    return report


def _run_aliases(path: Path) -> dict[str, str]:
    text = _COMMENT.sub("", path.read_text(encoding="utf-8"))
    return {paper_id: _ALIAS_ID.sub("", cells[0])
            for header, body in _sections(text) if header.startswith("📐")
            for cells in _rows(body) if (paper_id := _first_id(cells))}


def discover() -> tuple[list[Run], list[str]]:
    problems: list[str] = []
    by_date: dict[str, list[Report]] = {}
    for pillar in PILLAR_NAMES:
        for path in sorted((SCOUTING / pillar).glob("*.md")):
            if _DATE.match(path.stem):
                by_date.setdefault(path.stem, []).append(parse(path, pillar, problems))
    runs = []
    for date in sorted(by_date, reverse=True):
        reports = by_date[date]
        merged: dict[str, list[Pick]] = {}
        for r in reports:
            for pick in r.picks:
                merged.setdefault(pick.paper_id, []).append(pick)
        papers = [Paper(pid, picks) for pid, picks in merged.items()]
        papers.sort(key=lambda p: (GROUPS.index(p.group), -len(p.pillars),
                                   min((x.rank for x in p.picks if x.full), default=9),
                                   -p.best))
        run_path = SCOUTING / "runs" / f"{date}.md"
        aliases = _run_aliases(run_path) if run_path.exists() else {}
        for pick in (p for r in reports for p in r.picks):
            pick.alias = aliases.get(pick.paper_id, pick.alias)
        runs.append(Run(date=date, reports=reports, papers=papers,
                        run_file=run_path if run_path.exists() else None))
    return runs, problems
