from __future__ import annotations

import json
from collections import Counter
from itertools import groupby

from .. import components as c
from ..components import esc
from ..corpus import PILLAR_GLOSS, PILLAR_NAMES, Paper, main_figure
from ..render import DocRenderer
from .common import SITE_BASE, axis_line, byline, newest_first

CORPUS_INDEX_BUDGET = 100 * 1024


def _script(name: str, payload: dict) -> str:
    return f"window.{name}={json.dumps(payload, ensure_ascii=False, separators=(',', ':'))};\n"


def corpus_index(papers: list[Paper], comps: list, axes: dict) -> str:
    return _script("ProbeIndex", {
        "pillars": PILLAR_NAMES,
        "pillarGloss": PILLAR_GLOSS,
        "axes": axes,
        "papers": [
            {"id": p.stem, "title": p.title, "tagline": p.tagline,
             "pillars": p.filed, "date": p.date,
             **({"d": p.decisions} if p.decisions else {})}
            for p in newest_first(papers)
        ],
        "comparisons": [
            {"slug": x.slug, "title": x.title, "tagline": x.tagline,
             "pillars": x.pillars, "date": x.date, "of": x.paper_ids}
            for x in newest_first(comps)
        ],
    })


def haystack(papers: list[Paper]) -> str:
    """`assets/haystack.js` — `{id: [identity, everything]}`, which `filter.js` fetches
    only for a list opened on a query: it outweighs the whole list page."""
    return _script("ProbeHaystack", {p.stem: [p.search_key, p.search_hay] for p in papers})


_FIRST_RUN = ('<p class="corpus-empty">아직 재작성한 논문이 없습니다.<br>'
              '<code>/analyze &lt;arXiv id&gt;</code> 로 첫 편을 추가하면 '
              "여기에 첫 줄이 생깁니다.</p>")
_RESUME = ('<div class="resume" data-resume="" hidden><span class="resume-k">책갈피</span>'
           '<span class="resume-chips" data-resume-chips></span>'
           '<a class="resume-all" data-resume-all href="../shelf/index.html#marks">서재 →</a></div>')
_FIGBOX = ('<dialog class="figbox" data-figbox aria-label="대표 그림">'
           '<div class="figbox-bar"><button type="button" class="figbox-x" data-figbox-close '
           f'aria-label="닫기">{c.icon("close", 18)}</button></div>'
           '<img alt=""><p class="figbox-c"></p><p class="figbox-s"></p></dialog>')


def analysis_page(papers: list[Paper], katex, partial: bool, comps: list) -> str:
    ordered = sorted(papers, key=lambda p: (p.date, p.order_key), reverse=True)
    # No decisions here: a D# tooltip needs paper.js, which this page does not load.
    inline = DocRenderer(katex).inline
    rows = _month("", 0)
    for month, group in groupby(ordered, key=lambda p: p.date[:7]):
        cards = [_row(p, inline, [x for x in comps if p.stem in x.paper_ids]) for p in group]
        rows += _month(month, len(cards)) + "".join(cards)

    when = f'<span data-corpus-when> · 최근 {esc(ordered[0].date)}</span>' if ordered else ""
    line = axis_line(Counter(k for p in ordered for k in p.filed),
                     '<span class="pline-stat">'
                     f'<span data-result-count>{len(ordered)}편</span>{when}</span>')

    body = f"""<div class="deck">
  <main class="corpus" data-corpus data-haystack="{c.asset("../assets/haystack.js")}">
    {c.page_name("분석")}
    {line}
    {"" if ordered else _FIRST_RUN}
    {_RESUME}
    <p class="corpus-partial" data-partial hidden>
      모든 단어를 포함하는 논문이 없어, <b>일부만 일치</b>하는 논문을 관련도순으로 보여줍니다.
    </p>
    <div class="browse" data-browse{"" if ordered else " hidden"}>
      <div class="tframe">
        <div class="listhead">
          <span>재작성</span><span>arXiv</span><span>논문 · 한 줄</span><span>연구 축</span>
        </div>
        <div class="rows" data-rows>{rows}</div>
      </div>
      <div class="pane" data-pane></div>
    </div>
    <p class="corpus-empty" data-empty hidden>
      조건에 맞는 논문이 없습니다. <button type="button" class="linkish" data-reset>필터를 지워</button> 보세요.
    </p>
  </main>
</div>
{_FIGBOX}
"""
    return c.page(
        title="PROBE",
        here="papers",
        description=f"Dexterous manipulation 논문 {len(ordered)}편을 원문에서 다시 쓴 한글 판",
        body=body,
        up="../",
        scripts=["shelf.js", "stack.js", "filter.js"],
        extra_head=(c.stylesheet("../", "index.css")
                    + ("" if partial else
                       '\n<link rel="alternate" type="text/plain" title="llms.txt" href="../llms.txt">')),
    )


def _month(month: str, n: int) -> str:
    name = f"{month[:4]}년 {int(month[5:7])}월" if month else "관련도순"
    return (f'<h2 class="month" data-month="{month}"{"" if month else " hidden"}>{name}'
            f'<span data-month-n>{n}편</span><i data-at></i></h2>')


def _row(paper: Paper, inline, comps: list) -> str:
    stem, title = esc(paper.stem), esc(paper.title)
    star = (f'<button type="button" class="rowstar" data-star="{stem}" data-star-title="{title}" '
            f'aria-pressed="false" aria-label="즐겨찾기">{c.icon("star", 15)}</button>')
    links = "".join(
        f'<a class="row-link" href="{esc(url)}" target="_blank" rel="noopener" '
        f'title="{esc(label)}" aria-label="{esc(label)}">{c.src_mark(kind)}</a>'
        for kind, label, url in paper.links)
    fig = main_figure(paper.body)
    figattrs = (f' data-fig="{esc(fig["url"])}" data-fig-cap="{esc(fig["caption"])}" '
                f'data-fig-src="{esc(fig["source"])}"' if fig else "")
    return f"""<article class="row" data-card{figattrs}
  data-read-of="{stem}" data-id="{stem}" data-pillars="{" ".join(paper.filed)}" data-order="{esc(f"{paper.date} {paper.order_token}")}">
  {star}
  <span class="row-when">{esc(paper.date[5:] or paper.date)}</span>
  <span class="row-id">{stem}</span>
  <div class="row-main">
    <span class="row-title"><a class="row-go" href="{stem}/index.html" title="{title}">{title}</a>{f'<span class="row-links">{links}</span>' if links else ""}</span>
    <span class="row-tagline">{inline(paper.tagline)}</span>
  </div>
  <span class="row-pillars">{c.pillar_chips(paper.filed)}</span>
  <a class="row-open" href="{stem}/index.html" aria-label="논문 열기" title="논문 열기">{c.icon("arrow", 15)}</a>
  <template>{_sheet(paper, inline, fig, star, links, comps)}</template>
</article>"""


def _sheet(paper: Paper, inline, fig: dict | None, star: str, links: str, comps: list) -> str:
    stem = esc(paper.stem)
    hub = paper.glance.hub if paper.glance else {}
    if fig:
        pic = ('<button type="button" class="sheet-fig" data-figopen aria-haspopup="dialog" '
               f'aria-label="대표 그림 크게 보기"><img src="{esc(fig["url"])}" alt="" decoding="async" draggable="false"></button>')
    else:
        pic = f'<div class="sheet-fig">{esc(paper.alias or paper.stem)}</div>'
    names, orgs = byline(paper)
    who = " · ".join(filter(None, (orgs or names, paper.venue)))
    facts = "".join(f'<div><dt>{inline(str(f["k"]))}</dt><dd>{inline(str(f["v"]))}</dd></div>'
                    for f in hub.get("facts", []))
    held = "".join(f'<a href="../c/{esc(x.slug)}/index.html">{esc(x.title)}</a>' for x in comps)
    return (
        f'<article class="sheet">{pic}<div class="sheet-b">'
        f'<div class="sheet-h">{c.pillar_chips(paper.filed)}'
        f'<h2>{esc(paper.title)}</h2>{star}</div>'
        + (f'<p class="sheet-who" title="{esc(names)}">{esc(who)}</p>' if who else "")
        + f'<p class="sheet-th">{inline(str(hub.get("thesis", "")))}</p>'
        f'<p class="sheet-g">{inline(paper.tagline)}</p>'
        + (f"<dl>{facts}</dl>" if facts else "")
        + (f'<p class="sheet-c"><b>비교</b>{held}</p>' if held else "")
        + '<div class="sheet-f">'
        + (f"<span>공개 {esc(paper.published)}</span>" if paper.published else "")
        + f'<span class="sheet-id">{stem}</span><span>읽기 {paper.read_minutes}분</span>'
        f'<span class="sheet-l">{links}</span></div></div></article>'
    )


SHELF_TABS = (
    ("stars", "즐겨찾기", "star"),
    ("marks", "책갈피", "flag"),
    ("memos", "메모", "pencil"),
)


def shelf_page(papers: list[Paper]) -> str:
    tabs = "".join(
        f'<button type="button" role="tab" id="sh-t-{key}" aria-controls="sh-{key}" '
        f'aria-selected="{"false" if i else "true"}" data-shelf-tab="{key}">'
        f'{c.icon(icon, 16)}<b>{label}</b><span class="tab-n" data-tab-count>0</span></button>'
        for i, (key, label, icon) in enumerate(SHELF_TABS)
    )
    panels = "".join(
        f'<section id="sh-{key}" role="tabpanel" aria-labelledby="sh-t-{key}" '
        f'data-shelf-panel="{key}"{" hidden" if i else ""}></section>'
        for i, (key, _, _) in enumerate(SHELF_TABS)
    )
    menu = (
        '<div class="sh-more">'
        '<button type="button" class="sh-more-b" data-hub-more aria-haspopup="true" '
        'aria-expanded="false" aria-label="내보내기 · 가져오기" title="내보내기 · 가져오기">'
        f'{c.icon("more", 18)}</button>'
        '<div class="sh-menu" data-hub-menu hidden>'
        '<button type="button" data-hub-action="export-json" disabled>JSON 내보내기</button>'
        '<button type="button" data-hub-action="export-md" disabled>마크다운 내보내기</button>'
        '<label class="sh-menu-i">가져오기<input type="file" accept="application/json" '
        'data-hub-import hidden></label></div></div>'
    )

    body = f"""<div class="deck"><main class="shelf" data-hub>
  {c.page_name("서재")}
  <div class="sh-tabs" role="tablist" aria-label="서재 보기">{tabs}<span class="filter-spacer"></span>{menu}</div>
  <p class="hub-status" data-hub-status aria-live="polite"></p>
  {panels}
  <p class="sh-foot">이 브라우저에만 저장됩니다.</p>
  <noscript><p class="corpus-empty">서재는 브라우저에 저장되므로 JavaScript 가 필요합니다.</p></noscript>
</main></div>
"""
    return c.page(
        title="서재 · PROBE",
        here="shelf",
        description="즐겨찾기 · 책갈피 · 메모 — 이 브라우저에 담아 둔 논문과 읽던 자리",
        body=body,
        up="../",
        scripts=["memo.js", "shelf.js", "hub.js"],
        extra_head=c.stylesheet("../", "index.css"),
    )


def not_found_page(papers: list[Paper]) -> str:
    recent = "".join(
        f'<li><a href="{SITE_BASE}p/{esc(p.stem)}/index.html">{esc(p.title)}</a></li>'
        for p in newest_first(papers)[:5]
    )
    body = f"""<main class="hub notfound">
  <h1>404</h1>
  <p>이 주소에는 아무것도 없습니다. 찾던 논문은 제목의 한 단어나 arXiv id 로 찾을 수 있습니다.</p>
  <p class="notfound-acts"><button type="button" class="notfound-find" data-cmdk-open>논문 찾기</button>
    <a href="{SITE_BASE}p/">논문 목록으로</a></p>
  {f'<h2 class="notfound-h">최근 재작성본</h2><ul class="notfound-list">{recent}</ul>' if recent else ""}
</main>
"""
    return c.page(title="404 · PROBE", body=body, up=SITE_BASE,
                  extra_head=c.stylesheet(SITE_BASE, "index.css"))
