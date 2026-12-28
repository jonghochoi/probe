from __future__ import annotations

import calendar
import re
from itertools import groupby

from markdown_it import MarkdownIt

from .. import components as c
from ..components import esc
from ..mdext import ghmath
from ..render import _decorate_refs
from .common import WEEKDAYS, arxiv_href, even_columns, md_date, md_plain

_PICK_LABEL = {"🥇": "1위", "🥈": "2위", "🥉": "3위", "🌱": "인접", "📋": "추가"}
_REAL_LABEL = {3: "실물 정량, 다수 과제", 2: "실물 정량 결과", 1: "실물 시연만", 0: "실물 결과 없음"}
_TABS = (("q", "문제", (("문제", "질문"), ("기존 한계", "한계"))),
         ("m", "방법", (("핵심 방법", "핵심"), ("차별점", "차이"))),
         ("r", "결과", (("핵심 기여", "기여"), ("가치", "가치"))))
_ANNOUNCE_MAX = 22
_LABEL_WIDTH = 22

_WORD = re.compile(r"[가-힣A-Za-z0-9]{2,}")
_TAG = re.compile(r"(<[^>]+>)")
_FIGURE = re.compile(r"(?<![A-Za-z\d.])(\d[\d,]*(?:\.\d+)?"
                     r"(?:\s?(?:%|시간|개|회|편|배|×|Hz)|(?![\d.,가-힣A-Za-z])))")
_LABEL_ITEM = re.compile(
    r'(<li>(?:\s*<p>)?)((?:[^<\n—]|<b class="sc-fig">[^<]*</b>)+?) — ')
_CAP_MATH = re.compile(r"\$([^$]+)\$")
_XCOLOR = re.compile(r"\\(color|textcolor)\[(rgb|RGB|HTML|gray)\]\{([^{}]*)\}")

_BRANCH_ICON = ('<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" '
                'stroke-width="1.6" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/>'
                '<path d="m10.6 5.4-1.7 3.5-3.5 1.7 1.7-3.5z" fill="currentColor" stroke="none"/></svg>')


def _xcolor(m: re.Match[str]) -> str:
    """KaTeX's `\\color` takes no xcolor model, only a hex or a name."""
    cmd, model, spec = m.groups()
    try:
        if model == "HTML":
            rgb = [int(spec.strip()[i:i + 2], 16) for i in (0, 2, 4)]
        elif model == "gray":
            rgb = [round(float(spec) * 255)] * 3
        else:
            r, g, b = (float(v) * (255 if model == "rgb" else 1) for v in spec.split(","))
            rgb = [round(r), round(g), round(b)]
    except ValueError:
        return m[0]
    return f"\\{cmd}{{#{''.join(f'{max(0, min(255, v)):02x}' for v in rgb)}}}"


class _Text:
    """A report's Markdown as HTML; `*_figures` also sets its numbers bold."""

    def __init__(self, decisions: dict, katex):
        self.decisions = decisions
        self.katex = katex
        self.md = MarkdownIt("commonmark", {"html": False})
        ghmath.install(self.md, katex.inline, katex.block)

    def inline(self, text: str) -> str:
        return _decorate_refs(self.md.renderInline(ghmath.mask_source(text)), self.decisions)

    def inline_figures(self, text: str) -> str:
        return _bold_figures(self.inline(text))

    def block_figures(self, text: str) -> str:
        return _bold_figures(_decorate_refs(self.md.render(ghmath.mask_source(text)), self.decisions))

    def caption(self, text: str) -> str:
        return "".join(self.katex.inline(_XCOLOR.sub(_xcolor, part.strip())) if i % 2 else esc(part)
                       for i, part in enumerate(_CAP_MATH.split(text)))


def _bold_figures(html: str) -> str:
    return "".join(part if part.startswith("<") else _FIGURE.sub(r'<b class="sc-fig">\1</b>', part)
                   for part in _TAG.split(html))


def _bold_labels(html: str) -> str:
    def sub(m: re.Match) -> str:
        label = _TAG.sub("", m[2])
        width = sum(1 if "\u1100" <= ch <= "\u11ff" or "\u3000" <= ch <= "\ud7a3" else .55 for ch in label)
        return m[0] if width > _LABEL_WIDTH else f"{m[1]}<strong>{label}</strong> — "
    return _LABEL_ITEM.sub(sub, html)


def _bullets(md: str) -> list[str]:
    return [line[2:].strip() for line in md.splitlines() if line.startswith("- ")]


def by_rank(paper) -> list:
    return sorted(paper.picks, key=lambda p: (not p.full, p.rank))


def scout_split(run) -> tuple[list, list]:
    """The papers dealt as cards, and the other written-up ones listed under them."""
    ordered = sorted(run.papers, key=lambda p: (p.group != "shared", not p.lead.full, p.lead.rank))
    first = [p for p in ordered if p.group == "shared" or (p.lead.full and p.lead.rank == 1)]
    return first, [p for p in ordered if p not in first and p.lead.full]


def _pick_chips(paper) -> str:
    return "".join(f'<span class="sn-pick">{c.pillar_chips([p.pillar])}'
                   f'<span class="sn-rk">{_PICK_LABEL[p.kind]}</span></span>' for p in by_rank(paper))


def _new_branch(paper) -> str:
    axes = [p.pillar for p in paper.picks if p.explore]
    if not axes:
        return ""
    tip = f"{' · '.join(axes)}에서 읽어 온 논문들과 다른 갈래 — 키워드 검색으로만 찾은 논문에 남겨 둔 3위"
    return f'<span class="sn-new" title="{tip}">{_BRANCH_ICON}<span>새 갈래</span></span>'


def _tags(paper) -> str:
    tags = " · ".join(filter(None, (_REAL_LABEL.get(paper.lead.dims.get("Real")), paper.code)))
    return f'<p class="card-tags">{tags}</p>' if tags else ""


def _subtitle(paper) -> str:
    """The title, less what the alias printed beside it already says."""
    head, _, rest = paper.title.partition(":")
    if rest.strip() and head.strip() == paper.alias:
        return rest.strip()
    return paper.title if paper.title != paper.alias else ""


def _problem(paper, text: _Text) -> str:
    line = dict(paper.lead.brief).get("문제", "").partition("\n")[0]
    return f'<p class="card-ask"><b>문제</b>{text.inline(line)}</p>' if line else ""


def _card(paper, i: int, text: _Text, fig: dict | None) -> str:
    pid = esc(paper.paper_id)
    chips = c.pillar_chips([p.pillar for p in by_rank(paper)])
    title = _subtitle(paper)
    figure = (f'<div class="card-fig"><img src="{esc(fig["url"])}" alt="" loading="lazy" '
              f'decoding="async" draggable="false"></div>' if fig else
              f'<div class="card-fig is-word">{esc(title or paper.alias)}</div>')
    return (f'<article class="card" style="--d:{i}" data-open="{pid}">{figure}<div class="card-b">'
            f'<div class="card-n"><p class="card-chips">{chips}</p>'
            f'<h3><a href="#p-{pid}" data-detail="{pid}" title="{esc(paper.title)}">'
            f'{esc(paper.alias)}</a></h3></div>'
            + (f'<p class="card-title">{esc(title)}</p>' if title and fig else "")
            + (f'<p class="card-gist">{_new_branch(paper)}{text.inline(paper.gist)}</p>' if paper.gist else "")
            + _problem(paper, text)
            + f'<div class="card-foot">{_tags(paper)}'
            f'<a class="card-id" href="{arxiv_href(paper.paper_id)}" target="_blank" '
            f'rel="noopener" title="arXiv 초록">{pid}</a></div></div></article>')


def _row(paper, text: _Text) -> str:
    pid, full_title = esc(paper.paper_id), esc(paper.title)
    title = _subtitle(paper)
    full = f'<span class="tl-full" title="{full_title}">{esc(title)}</span>' if title else ""
    return (f'<li class="tl-row" data-open="{pid}">'
            f'<a class="tl-id" href="{arxiv_href(paper.paper_id)}" target="_blank" '
            f'rel="noopener" title="arXiv 초록">{pid}</a>'
            f'<a class="tl-main" href="#p-{pid}" data-detail="{pid}" title="{full_title}">'
            f'<span class="tl-t">{esc(paper.alias)}{full}</span>'
            f'<span class="tl-g">{_new_branch(paper)}{text.inline(paper.gist) if paper.gist else full_title}'
            f'</span></a><span class="tl-p">{_pick_chips(paper)}</span></li>')


def _section(noun: str, body: str) -> str:
    return f'<section class="dx-ns"><h4 class="dx-nh">{noun}</h4>{body}</section>'


def _brief_field(noun: str, md: str, gist_words: list[str], text: _Text) -> str:
    """The field's lead line is dropped where it only announces the list under it or repeats the gist."""
    lead, _, rest = md.partition("\n")
    plain = md_plain(lead).strip()
    words = _WORD.findall(plain)
    shared = sum(w in words for w in gist_words)
    announces = bool(rest.strip()) and len(plain) < _ANNOUNCE_MAX
    repeats = shared >= max(2, len(gist_words) / 2)
    body = "" if announces or repeats else f'<p class="dx-lead">{text.inline_figures(lead)}</p>'
    if rest.strip():
        body += text.block_figures(rest)
    return _section(noun, body)


def _implications(paper, text: _Text) -> str:
    picks = [p for p in by_rank(paper) if p.full] or by_rank(paper)
    out = ""
    for pick in picks:
        lines = (_bullets(pick.implic) or [pick.implic]) if pick.full else [pick.gist]
        who = (f'<p class="dx-axl">{pick.pillar} · {_PICK_LABEL[pick.kind]}</p>'
               if len(picks) > 1 else "")
        items = "".join(f"<li>{text.inline_figures(line)}</li>" for line in lines[1:])
        out += (f'<div class="dx-ax">{who}<p class="dx-lead">{text.inline_figures(lines[0])}</p>'
                + (f"<ul>{items}</ul>" if items else "") + "</div>")
    return out


def _detail(paper, text: _Text, fig: dict | None, rewrite: str) -> str:
    pid = esc(paper.paper_id)
    lead = paper.lead
    title = _subtitle(paper)
    by = " · ".join(map(esc, lead.meta))
    head = (f'<header class="sd-h"><div class="sd-top"><p class="card-chips">{_pick_chips(paper)}</p>'
            f'<a class="card-id" href="{arxiv_href(paper.paper_id)}" target="_blank" '
            f'rel="noopener">arXiv {pid} ↗</a>'
            + (f'<a class="card-id sd-rw" href="{esc(rewrite)}">분석 읽기</a>' if rewrite else "")
            + f'</div><h2>{esc(paper.alias)}</h2>'
            + (f'<p class="sd-t">{esc(title)}</p>' if title else "")
            + (f'<p class="sd-by">{by}</p>' if by else "")
            + (f'<p class="sd-g">{_new_branch(paper)}{text.inline(paper.gist)}</p>' if paper.gist else "")
            + _tags(paper) + "</header>")
    figure = (f'<figure class="sd-fig"><img src="{esc(fig["url"])}" alt="" loading="lazy" '
              f'decoding="async"><figcaption>{text.caption(fig["caption"])}'
              f'<span class="sd-src">{esc(fig["source"])}</span></figcaption></figure>' if fig else "")

    tabs: list[tuple[str, str, int, str]] = []
    if fields := dict(lead.brief):
        gist_words = _WORD.findall(md_plain(paper.gist))
        tabs = [(key, name, 0, "".join(_brief_field(noun, fields[label], gist_words, text)
                                       for label, noun in labels))
                for key, name, labels in _TABS]
    else:
        lines = lead.contrib.splitlines()
        headline = next((i for i, line in enumerate(lines) if line.startswith("- ")), None)
        if headline is not None:
            del lines[headline]
        if what := "\n".join(lines).strip():
            tabs = [("w", "요지", 0, _section("요지", text.block_figures(what)))]
    judgement = _section("시사점", _implications(paper, text))
    if lead.check.strip():
        judgement += _section("확인", text.block_figures(lead.check))
    tabs.append(("u", "판단", len(_bullets(lead.check)), judgement))

    bar = "".join(
        f'<button type="button" role="tab" data-dx-tab="{key}" aria-selected="{"false" if i else "true"}">'
        f'{name}' + (f'<span class="dx-tc">{n}</span>' if n else "") + "</button>"
        for i, (key, name, n, _) in enumerate(tabs))
    panes = "".join(
        f'<div class="dx-pane" role="tabpanel" data-dx-pane="{key}"><h3 class="dx-pt">{name}</h3>{body}</div>'
        for key, name, _, body in tabs)
    return (f'<article class="sd" id="p-{pid}" data-sd="{pid}">{head}{figure}'
            f'<div class="dx"><div class="dx-tabbar" role="tablist">{bar}</div>'
            f'{_bold_labels(panes)}</div></article>')


def _calendar(runs: list, here: str, href) -> str:
    by_date = {r.date: r for r in runs}
    out = ""
    for ym in sorted({r.date[:7] for r in runs}, reverse=True):
        y, m = map(int, ym.split("-"))
        cells = "".join(f'<span class="sn-dow">{d}</span>' for d in WEEKDAYS)
        for day in calendar.Calendar().itermonthdates(y, m):
            date = day.isoformat()
            off = "" if day.month == m else " is-out"
            if run := by_date.get(date):
                selected = ' is-sel" aria-current="page' if date == here else ""
                cells += (f'<a class="sn-day has-run{off}{selected}" href="{href(date)}" '
                          f'aria-label="{day.month}월 {day.day}일 회차, {len(run.papers)}편">'
                          f'<span class="sn-cnt">{len(run.papers)}편</span><span class="sn-dn">{day.day}</span></a>')
            else:
                cells += f'<span class="sn-day{off}"><span class="sn-dn">{day.day}</span></span>'
        out += (f'<div class="sn-month" data-month="{ym}"><div class="sn-cal-h"><h2>{m}월 <span>{y}</span></h2>'
                f'<button type="button" class="sn-nav" data-cal="1" aria-label="이전 달">{c.icon("chevron", 18)}</button>'
                f'<button type="button" class="sn-nav" data-cal="-1" aria-label="다음 달">{c.icon("chevron", 18)}</button>'
                f'</div><div class="sn-grid">{cells}</div></div>')
    total = len(runs)
    return ('<details class="sn-calw" data-scout-cal>'
            f'<summary class="hang-d hang-cal" title="달력으로 보기" aria-label="달력으로 보기, 전체 {total}회">'
            f'<b>{c.icon("calendar", 20)}</b>'
            f'<span class="hang-n"><span data-cal-word>전체</span> <span data-cal-n>{total}</span>회</span></summary>'
            f'<div class="sn-cal" data-here="{here[:7]}">{c.wire()}{out}</div></details>')


def _dates(runs: list, here: str, href) -> str:
    months = ""
    for month, group in groupby(runs, key=lambda r: r.date[:7]):
        days = "".join(
            f'<a class="hang-d" href="{href(r.date)}"'
            + (' aria-current="page"' if r.date == here else "")
            + f' aria-label="{int(r.date[5:7])}월 {int(r.date[8:10])}일 회차, {len(r.papers)}편">'
            f'<b>{int(r.date[8:10])}</b><span class="hang-n">{len(r.papers)}</span></a>'
            for r in group)
        months += f'<div class="hang-g"><span class="hang-m" aria-hidden="true">{int(month[5:7])}월</span>{days}</div>'
    return ('<nav class="hang" aria-label="탐색 회차">'
            f'<div class="hang-items" data-pline>{months}</div>{_calendar(runs, here, href)}</nav>')


def _fan_nav(run, runs: list, n: int, href) -> str:
    at = next(i for i, r in enumerate(runs) if r.date == run.date)
    newer = older = ""
    if at > 0:
        date = runs[at - 1].date
        newer = (f'<a class="fan-run" data-newer href="{href(date)}#end" '
                 f'aria-label="다음 회차 {md_date(date)}">‹ {md_date(date)}</a>')
    if at + 1 < len(runs):
        date = runs[at + 1].date
        older = (f'<a class="fan-run" data-older href="{href(date)}" '
                 f'aria-label="이전 회차 {md_date(date)}">{md_date(date)} ›</a>')
    return (f'<nav class="fan-nav" aria-label="추천 논문 넘기기">{newer}'
            '<button type="button" data-step="-1" aria-label="앞 논문">‹</button>'
            f'<span class="fan-n" data-fan-n>1 / {n}</span>'
            f'<button type="button" data-step="1" aria-label="다음 논문">›</button>{older}</nav>')


def _styles(up: str) -> str:
    return c.stylesheet(up, "index.css") + c.stylesheet(up, "scout.css")


def scouting_run_page(run, runs: list, decisions: dict, papers_by_id: dict,
                      figures: dict, *, depth: int, katex) -> str:
    up = "../" * depth
    text = _Text(decisions, katex)

    def href(date: str) -> str:
        return f"{'../' * (depth - 1)}{date}/index.html"

    first, more = scout_split(run)
    n = len(first)
    fan = '<p class="corpus-empty">이 회차에 게이트를 통과한 논문이 없습니다.</p>'
    if first:
        cards = "".join(_card(p, i, text, figures.get(p.paper_id)) for i, p in enumerate(first))
        fan = (f'<div class="fan" style="--n:{n}" data-fan><div class="fan-sc" data-fan-sc>'
               f'<div class="cards" style="--cols:{even_columns(n, 4)}">{cards}</div></div>'
               f'{_fan_nav(run, runs, n, href)}</div>')
    table = ('<div class="tframe"><div class="tl-head" aria-hidden="true"><span>arXiv</span>'
             '<span>논문 · 한 줄</span><span>연구 축</span></div>'
             f'<ul class="tl">{"".join(_row(p, text) for p in more)}</ul></div>' if more else "")
    details = "".join(
        _detail(p, text, figures.get(p.paper_id),
                f"{up}p/{p.paper_id}/index.html" if p.paper_id in papers_by_id else "")
        for p in first + more)

    body = f"""<main class="sn" data-scout>
  {c.page_name("탐색")}
  {_dates(runs, run.date, href)}
  {fan}
  {table}
  <section class="sd-all" aria-label="세부 내용">{details}</section>
</main>
"""
    return c.page(
        title=f"{run.date} 탐색 · PROBE",
        here="scout",
        description=f"{run.date} 스카우팅 회차 — 연구 축마다 먼저 읽을 논문을 고른 목록",
        body=body,
        up=up,
        scripts=["leaf.js", "scout.js", "fan.js"],
        extra_head=_styles(up),
    )


def scouting_empty_page() -> str:
    body = f"""<main class="hub hub-wide">
  {c.page_name("탐색")}
  <p class="corpus-empty">아직 탐색 회차가 없습니다.</p>
</main>
"""
    return c.page(title="탐색 · PROBE", here="scout", body=body, up="../", extra_head=_styles("../"))
