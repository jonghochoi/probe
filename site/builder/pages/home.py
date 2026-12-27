from __future__ import annotations

import datetime as dt
import math
import re
from collections import Counter
from itertools import groupby

from .. import components as c
from ..components import esc
from ..corpus import PILLAR_NAMES, Paper
from .common import WEEKDAYS, display_alias, md_date, md_plain, newest_first
from .scouting import by_rank, scout_split

NEAR_DAYS = 7
PADS, PAD_ROWS = 3, 4


def _paper_url(paper: Paper) -> str:
    return f"p/{esc(paper.stem)}/index.html"


def _cmp_url(comp) -> str:
    return f"c/{esc(comp.slug)}/index.html"


def _mascot(ordered: list[Paper], cmps: list, run, monday: str) -> str:
    def link(href: str, text: str) -> str:
        return f'<a href="{href}"><b>{esc(text)}</b></a>'

    top = ordered[0]
    thesis = next((l[2:].strip() for l in top.body.splitlines() if l.startswith("# ")), "")
    n_week = sum(p.date >= monday for p in ordered)
    says = [("base", f"이번 주엔 <b>{esc(display_alias(top))}</b>부터 읽어 보세요."
                     + (f" “{esc(md_plain(thesis))}”" if thesis else ""))]
    if run:
        name = link("s/index.html", f"{int(run.date[5:7])}월 {int(run.date[8:10])}일 회차")
        says += [("run", f"{name}가 나왔어요. 연구 축마다 이번 주 읽을 논문을 골랐어요."),
                 ("scout", f"{name}에서 고른 논문 {len(run.papers)}편이 기다려요.")]
    says.append(("analysis", f"재작성본 {link('p/index.html', f'{len(ordered)}편')}이 쌓였어요."
                             + (f" 이번 주에만 {n_week}편." if n_week else "")))
    news = [(top.date, display_alias(top), _paper_url(top))]
    if cmps:
        x = cmps[0]
        news.append((x.date, x.title, _cmp_url(x)))
        says.append(("compare", f"비교 {link(_cmp_url(x), x.title)}. 갈리는 자리만 모았어요."))
    new_date, new_title, new_url = max(news)
    says += [
        ("idea", "읽다 떠오른 생각은 논문마다 메모로 남겨 둘 수 있어요."),
        ("distinguish", "관심 논문을 내 방법과 맞대 보려면 <b>/distinguish</b>. 결과는 내 폴더에만 남아요."),
        ("adapt", "재작성본 한 편을 슬라이드·오디오·마인드맵으로 바꾸려면 <b>/adapt</b>."),
        ("new", f"새 글이 올라왔어요. {link(new_url, new_title)}"),
        ("deadline", "<b data-dl-name></b>까지 <b data-dl-n></b>. 일정을 확인하세요."),
        ("night", f"늦었어요. 내일은 {link(_paper_url(top), display_alias(top))}부터 읽어요."),
    ]
    bubble = "".join(f'<span data-say="{key}"{"" if key == "base" else " hidden"}>{text}</span>'
                     for key, text in says)
    run_attr = f' data-run="{run.date}"' if run else ""
    return (f'<div class="hm-mascot" data-mascot data-new="{new_date}" data-new-key="{new_url}"{run_attr}>'
            f'<span class="hm-mk" aria-hidden="true">{c.mark(64, wardrobe=True)}</span>'
            f'<p class="hm-bubble">{bubble}</p></div>')


_LETTERS = {
    "P": (35.2, "M3.7 52.3V3.7H18.4a13.1 13.1 0 0 1 0 26.2H3.7"),
    "R": (37.2, "M3.7 52.3V3.7H20.2a12.65 12.65 0 0 1 0 25.3H3.7M19.2 29 33.5 52.3"),
    "B": (37.2, "M3.7 26.5H20.6a12.9 12.9 0 0 1 0 25.8H3.7V3.7H20a11.4 11.4 0 0 1 0 22.8"),
    "E": (33.2, "M29.5 3.7H3.7V52.3H29.5M3.7 27.3H27"),
}
_CLAY = ('<linearGradient id="in-clay" gradientUnits="userSpaceOnUse" x1="2" y1="0" x2="34" y2="56">'
         '<stop offset="0"/><stop offset=".5"/><stop offset="1"/></linearGradient>')

# Where a paper stops in the intro: lane, x, title width and the heights of its three bars.
_HITS = ((2, 30, 150, (14, 22, 30)), (9, 34, 180, (12, 20, 32)), (5, 92, 130, (12, 20, 20)),
         (8, 86, 170, (12, 20, 9)), (6, 30, 120, (20, 14, 26)))


def _letter(ch: str) -> str:
    width, path = _LETTERS[ch]
    return (f'<svg class="hm-in-ltr" viewBox="0 0 {width} 56">{_CLAY if ch == "P" else ""}'
            f'<path d="{path}"/></svg>')


def _star_path(big: float, small: float) -> str:
    points = ((small if k % 2 else big, k * math.pi / 9) for k in range(18))
    return "M" + "L".join(f"{math.sin(a) * r:.1f} {-math.cos(a) * r:.1f}" for r, a in points) + "Z"


def _intro(ordered: list[Paper], cmps: list) -> str:
    ids = [p.stem for p in ordered]

    def noise(i: int) -> float:
        x = math.sin(i * 45.164 + 2.3) * 43758.5453
        return x - math.floor(x)

    def item(pid: str, width: int) -> str:
        return (f'<span class="hm-in-id">{esc(pid)}</span>'
                f'<span class="hm-in-b" style="width:{width}px"></span>')

    lanes = ""
    for i in range(11):
        far = i % 3 == 1
        row = "".join(
            f'<span class="hm-in-it">'
            f'{item(ids[(i * 7 + j * 5) % len(ids)], round(50 + noise(i * 40 + j) * 150))}</span>'
            for j in range(12))
        style = (f"--top:{5 + i * 8.7:.1f}%;--o:{.4 if far else .55 + noise(i + 500) * .35:.2f};"
                 f"--dur:{140 if far else 90 + noise(i + 700) * 40:.1f}s;--delay:-{noise(i + 900) * 120:.1f}s")
        lanes += f'<div class="hm-in-lane{" is-far" if far else ""}" style="{style}">{row}{row}</div>'

    head = cmps[0].paper_ids[:3] if cmps else []
    trio = (head + [pid for pid in ids if pid not in head] + ids * 3)[:3]
    rest = [pid for pid in ids if pid not in trio] + ids
    hits = ""
    for pid, (lane, x, width, bars) in zip([rest[0], *trio, rest[1 % len(rest)]], _HITS):
        rects = "".join(f'<rect x="{4 + 16 * k}" y="{36 - h}" width="9" height="{h}" rx="1.5"/>'
                        for k, h in enumerate(bars))
        hits += (f'<div class="hm-in-hit" data-lane="{lane}" data-x="{x}">'
                 f'<div class="hm-in-row">{item(pid, width)}</div><div class="hm-in-rule"></div>'
                 f'<div class="hm-in-fold hm-in-lines">{"<span></span>" * 4}</div>'
                 '<div class="hm-in-fold hm-in-chart">'
                 f'<svg viewBox="0 0 64 40" width="64" height="40">{rects}'
                 '<ellipse class="hm-in-ring" cx="40.5" cy="24" rx="10" ry="18" pathLength="100"/></svg>'
                 '</div></div>')

    rays = "".join(f'<path class="hm-in-ray" transform="rotate({d})" d="M0 -42V-56"/>'
                   for d in range(20, 360, 45))
    return ('<div class="hm-in" data-intro data-p="plain"><div class="hm-in-art" aria-hidden="true">'
            f'<div class="hm-in-lanes">{lanes}</div>{hits}'
            '<div class="hm-in-idea"><div><span class="hm-in-q">????.?????</span>'
            '<span class="hm-in-bar"></span></div></div><svg class="hm-in-wires"></svg>'
            '<div class="hm-in-foe"><span></span><b></b></div><span class="hm-in-vs">vs</span>'
            f'<svg class="hm-in-pow" viewBox="-60 -60 120 120"><path d="{_star_path(34, 17)}"/>'
            f'<path class="hm-in-core" d="{_star_path(18, 9)}"/>{rays}</svg>'
            f'<p class="hm-in-word">{_letter("P")}{_letter("R")}<span class="hm-mk hm-in-mk"></span>'
            f'{_letter("B")}{_letter("E")}</p></div>'
            '<button class="hm-in-skip" type="button" aria-label="인트로 건너뛰기" title="건너뛰기">'
            '<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" focusable="false">'
            '<path d="M5.5 5 L13 10 L5.5 15 Z"/><path d="M15 5 V15"/></svg></button></div>')


def _cmp_line(comp, papers_by_id: dict) -> str:
    if len(comp.stances) != len(comp.paper_ids):
        return esc(comp.problem or comp.tagline)
    return " · ".join(
        f'<span class="hm-a">{esc(display_alias(papers_by_id[pid]))}</span> {esc(stance)}'
        for pid, stance in zip(comp.paper_ids, comp.stances))


def _feed(ordered: list[Paper], cmps: list, run) -> str:
    """The newest entry of each kind, then the rest, which a phone keeps folded."""
    papers_by_id = {p.stem: p for p in ordered}
    scouted = [p for part in scout_split(run) for p in part if p.lead.full] if run else []
    entries = (
        [("분석", p.date, _paper_url(p), display_alias(p), esc(p.tagline), p.filed) for p in ordered[:3]]
        + [("탐색", run.date, f"s/index.html#p-{esc(p.paper_id)}", p.alias, esc(md_plain(p.gist)),
            [x.pillar for x in by_rank(p)]) for p in scouted[:2]]
        + [("비교", x.date, _cmp_url(x), x.title, _cmp_line(x, papers_by_id), x.pillars) for x in cmps[:1]])
    entries.sort(key=lambda e: e[1], reverse=True)
    lead = [next(e for e in entries if e[0] == kind) for kind in ("분석", "탐색", "비교")
            if any(e[0] == kind for e in entries)]
    out = ""
    for entry in lead + [e for e in entries if e not in lead]:
        kind, date, href, title, sub, axes = entry
        out += (f'<li{"" if entry in lead else " class=\"hm-x\""}><a href="{href}">'
                f'<span class="hm-k">{kind}<small>{md_date(date)}{" 회차" if kind == "탐색" else ""}</small></span>'
                f'<b>{esc(title)}</b><span class="hm-ax">{c.pillar_chips(axes[:2])}</span>'
                + (f'<span class="hm-s">{sub}</span>' if sub else "") + "</a></li>")
    return out


def _pillars(ordered: list[Paper], monday: str) -> str:
    filed = Counter(k for p in ordered for k in p.filed)
    week = Counter(k for p in ordered if p.date >= monday for k in p.filed)
    most = max(filed.values(), default=1)
    return "".join(
        f'<li><span class="hm-pchip">{c.pillar_chips([k])}</span><b>{esc(name)}</b>'
        + (f'<span class="hm-pnew">이번 주 +{week[k]}</span>' if week[k] else "")
        + f'<span class="hm-pn">{filed[k]}편</span>'
          f'<span class="hm-pbar" style="--n:{filed[k] / most:.1%};--c:var(--{k.lower()}-ink)"></span></li>'
        for k, name in PILLAR_NAMES.items() if filed[k])


def _event(e, today: str) -> str:
    day = dt.date.fromisoformat(e.start)
    days = (day - dt.date.fromisoformat(today)).days
    sub = " · ".join(filter(None, (f"{md_date(e.end)}까지" if e.end != e.start else "", e.place)))
    name = re.sub(r" 20[0-9]{2}(?= |$)", "", e.name)
    return (f'<a class="hm-ev {e.kind}{" is-near" if days <= NEAR_DAYS else ""}" href="{esc(e.url)}" '
            f'target="_blank" rel="noopener" data-start="{e.start}" data-end="{e.end}">'
            f'<span class="hm-day">{day.day}<small>{WEEKDAYS[day.weekday()]}</small></span>'
            f'<span class="hm-en"><b>{esc(name)}</b>' + (f"<small>{esc(sub)}</small>" if sub else "")
            + f'</span><span class="hm-dd" data-dday>{"진행 중" if days <= 0 else f"D-{days}"}</span></a>')


def _events(events: list, today: str) -> str:
    """A sheet per month; `home.js` brings the hidden ones in as earlier months pass."""
    pads = ""
    upcoming = (e for e in events if e.end >= today)
    for i, (month, group) in enumerate(groupby(upcoming, key=lambda e: e.start[:7])):
        rows = [_event(e, today) for e in group]
        rest = rows[PAD_ROWS:]
        more = (f'<details class="hm-more"><summary>외 <span data-more>{len(rest)}</span>건</summary>'
                f'{"".join(rest)}</details>' if rest else "")
        pads += (f'<div class="hm-pad"{" hidden" if i >= PADS else ""}>{c.wire()}'
                 f'<h3>{int(month[5:])}월 <span>{month[:4]}</span></h3>{"".join(rows[:PAD_ROWS])}{more}</div>')
    return (f'<section class="hm-blk hm-cal" data-events data-near="{NEAR_DAYS}" data-pads="{PADS}" '
            f'data-rows="{PAD_ROWS}">{c.wire()}<h2 class="hm-h">학회 일정</h2>'
            f'<div class="hm-pads">{pads}</div></section>' if pads else "")


def home_page(papers: list[Paper], comps: list, runs: list, events: list, today: str) -> str:
    ordered = newest_first(papers)
    cmps = newest_first(comps)
    run = runs[0] if runs else None
    newest = dt.date.fromisoformat(ordered[0].date if ordered else today)
    monday = (newest - dt.timedelta(days=newest.weekday())).isoformat()

    body = f"""<main class="hm">
  {_intro(ordered, cmps) if ordered else ""}
  {_mascot(ordered, cmps, run, monday) if ordered else ""}
  <div class="hm-two">
    <section class="hm-blk hm-panel"><h2 class="hm-h">최근</h2>
      <ul class="hm-feed">{_feed(ordered, cmps, run)}</ul></section>
    <section class="hm-blk hm-panel"><h2 class="hm-h">연구 축</h2>
      <ul class="hm-pl">{_pillars(ordered, monday)}</ul></section>
  </div>
  {_events(events, today)}
</main>
"""
    return c.page(
        title="PROBE",
        body=body,
        up="",
        description="손 조작 연구를 고르고, 풀어 쓰고, 나란히 놓는 곳 — 최근 글과 연구 축, 학회 일정",
        scripts=["brand.js", "home.js"],
        extra_head=c.stylesheet("", "home.css"),
        body_attrs="data-home",
    )
