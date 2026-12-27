from __future__ import annotations

import html
import re
from collections import Counter

from .. import components as c
from .. import corpus, primers
from ..components import esc
from ..corpus import Paper
from ..render import DocRenderer
from .common import (axis_line, display_alias, even_columns, markdown_link, md_date, newest_first,
                     per_paper)
from .paper import act_strip, contents

RECENT_COMPARISONS = 5


def comparison_page(comp, papers_by_id: dict, katex, decisions: dict, problems: list[str]) -> str:
    papers = [papers_by_id[pid] for pid in comp.paper_ids]
    figures = {}
    for p in papers:
        sources = corpus.figure_sources(p.body)
        figures[p.stem] = {fid: (url, sources.get(fid, ""))
                           for fid, url in corpus.figure_urls(p.body).items()}
    renderer = DocRenderer(
        katex, decisions=decisions, kind="compare", figures=figures,
        matrix_heads=[(p.stem, display_alias(p), f"../../p/{p.stem}/index.html", c.paper_mark(i))
                      for i, p in enumerate(papers)],
        siblings={pid: p.title for pid, p in papers_by_id.items()})
    rendered, entries = _contents(renderer.render(comp.body), renderer.toc)
    source = f"tracks/comparison/{comp.slug}.md"
    problems.extend(f"{source}: {p}" for p in renderer.problems)

    background, bg_entries = _background(comp)
    entries = bg_entries + entries
    body = f"""{_header(comp)}
{_cards(comp, papers)}
<div class="cmp-read">
  {act_strip(entries)}
  <div class="shell">
    <aside class="toc">{contents(entries)}</aside>
    <main class="article">
      <section class="view">{background}{rendered}</section>
    </main>
  </div>
</div>
"""
    return c.page(
        title=f"{comp.title} · PROBE",
        here="compare",
        description=comp.preview,
        body=body,
        up="../../",
        scripts=["paper.js", "compare.js"],
        extra_head=markdown_link(source),
    )


_MARKS = re.compile(
    r'<(?:div class="pdiv pdiv-named"|h2 class="h-sec") id="(?P<id>[^"]+)"'
    r'|<(?P<tag>p|div) class="(?P<cls>figs-q|flow-title|box-head)">(?P<title>.*?)</(?P=tag)>',
    re.S)


def _contents(rendered: str, toc: list[dict]) -> tuple[str, list[dict]]:
    """The titled pieces between the headings join the contents, each given an anchor."""
    known = {f"act-{e['n']}" if e["kind"] == "act" else e["id"]: e for e in toc}
    entries: list[dict] = []
    pieces = 0

    def mark(m: re.Match) -> str:
        nonlocal pieces
        if m["id"]:
            if m["id"] in known:
                entries.append(known[m["id"]])
            return m[0]
        pieces += 1
        anchor = f"piece-{pieces}"
        label = html.unescape(re.sub(r"<[^>]+>", "", m["title"])).strip()
        entries.append({"kind": "sec", "id": anchor, "label": label})
        return f'<{m["tag"]} class="{m["cls"]}" id="{anchor}">{m["title"]}</{m["tag"]}>'

    return _MARKS.sub(mark, rendered), entries


def _background(comp) -> tuple[str, list[dict]]:
    ids = [pid for pid in comp.primer if pid in primers.PRIMERS]
    if not ids:
        return "", []
    noun = c.CMP_ACT_NAMES["0"]
    cards = "".join(primers.card(pid, anchor=f"bg-{pid}") for pid in ids)
    entries = [{"kind": "act", "n": "0", "label": noun},
               *({"kind": "sec", "id": f"bg-{pid}", "label": primers.PRIMERS[pid][0], "nonum": True}
                 for pid in ids)]
    return ('<div class="pdiv pdiv-named" id="act-0"><span class="pn">0</span>'
            f'<span class="pt">{noun}</span></div>\n'
            f'<div class="primer-row" data-n="{min(len(ids), 3)}">{cards}</div>\n',
            entries)


def _header(comp) -> str:
    under = ""
    if comp.problem:
        under = ('<p class="cmp-tagline cmp-problem"><span class="cmp-problem-l">'
                 f'같이 붙든 문제</span>{esc(comp.problem)}</p>')
    elif comp.tagline:
        under = f'<p class="cmp-tagline">{esc(corpus.plain_text(comp.tagline))}</p>'
    return f"""<header class="paper-head">
  <div class="paper-head-inner">
    <div class="ph-line">
      {c.pillar_chips(comp.pillars)}
      <span class="ph-count">논문 {len(comp.paper_ids)}편</span>
      <span class="ph-date">작성 {esc(comp.date)}</span>
    </div>
    <h1 class="paper-title">{esc(comp.title)}</h1>
    {under}
  </div>
</header>"""


def _cards(comp, papers: list[Paper]) -> str:
    stances = per_paper(comp.stances, papers)
    cards = "".join(
        f'<a class="cmp-card" data-paper="{esc(p.stem)}" '
        f'href="../../p/{esc(p.stem)}/index.html">'
        f'<span class="cmp-card-h">{c.paper_mark(i, 12)}'
        f'<span class="cmp-card-n">{esc(display_alias(p))}</span></span>'
        + (f'<span class="cmp-card-s">{esc(stance)}</span>' if stance else "")
        + (f'<span class="cmp-card-plain">{esc(plain)}</span>' if plain else "")
        + f'<span class="cmp-card-t">{esc(p.title)}</span>'
        f'<span class="cmp-card-foot"><span class="cmp-card-id">{esc(p.stem)}</span>'
        + (f'<span class="cmp-card-m">{c.glue_units(esc(p.metric))}</span>' if p.metric else "")
        + "</span></a>"
        for i, (p, stance, plain) in enumerate(zip(papers, stances, per_paper(comp.plain, papers)))
    )
    trunk = (f'<div class="cmp-trunk"><span class="fork-l">공통</span>'
             f'<span>{esc(comp.common)}</span></div>'
             if comp.common and any(stances) else "")
    return (f'<section class="cmp-cards{" has-trunk" if trunk else ""}" aria-label="읽은 논문">'
            f'{trunk}<div class="cmp-card-row" style="--n:{len(papers)}">{cards}</div></section>')


def _index_card(i: int, comp, papers: list[Paper], held: Counter) -> str:
    sides = ""
    for p, stance in zip(papers, per_paper(comp.stances, papers)):
        name = label = esc(display_alias(p))
        if (n := held[p.stem]) > 1:
            label = (f'<span class="cmp-pick" data-paper="{esc(p.stem)}" data-name="{name}" '
                     f'title="{name} 비교 {n}편 모아 보기">{name}<span class="cmp-pick-n">{n}</span></span>')
        fig = corpus.main_figure(p.body)
        figure = (f'<div class="cmp-fig"><img src="{esc(fig["url"])}" alt="" loading="lazy" '
                  'decoding="async" draggable="false"></div>' if fig else
                  f'<div class="cmp-fig" aria-hidden="true">{name}</div>')
        sides += f'<div class="cmp-st">{figure}<b>{label}</b><span>{esc(stance)}</span></div>'
    return (f'<a class="card cmp-q{"" if i else " is-front"}" style="--d:{i}" '
            f'href="{esc(comp.slug)}/index.html" draggable="false" '
            f'data-papers="{esc(" ".join(comp.paper_ids))}" data-pillars="{" ".join(comp.pillars)}"'
            f'{" hidden" if i >= RECENT_COMPARISONS else ""}>'
            f'<div class="card-h"><div class="card-top"><p class="card-chips">{c.pillar_chips(comp.pillars)}</p>'
            f'<span class="card-id">{md_date(comp.date)}</span></div>'
            f'<h3>{esc(comp.title)}</h3></div><div class="card-b">'
            + (f'<p class="cmp-thesis">{esc(comp.thesis)}</p>' if comp.thesis else "")
            + (f'<p class="cmp-common"><b>공통</b>{esc(comp.common)}</p>' if comp.common else "")
            + f'<div class="cmp-sts">{sides}</div></div></a>')


def _index_row(i: int, comp, papers: list[Paper]) -> str:
    names = " · ".join(map(display_alias, papers))
    return (f'<li class="tl-row" data-row{" hidden" if i < RECENT_COMPARISONS else ""}>'
            f'<span class="tl-id">{esc(md_date(comp.date))}</span>'
            f'<a class="tl-main" href="{esc(comp.slug)}/index.html" title="{esc(comp.title)}">'
            f'<span class="tl-t">{esc(comp.title)}<span class="tl-full">{esc(names)}</span></span>'
            + (f'<span class="tl-g">{esc(comp.thesis)}</span>' if comp.thesis else "")
            + f'</a><span class="tl-p">{c.pillar_chips(comp.pillars)}</span></li>')


def _index_list(comps: list, papers_by_id: dict) -> str:
    n = len(comps)
    counts = Counter(k for x in comps for k in x.pillars)
    held = Counter(pid for x in comps for pid in x.paper_ids)
    rows = [(i, x, [papers_by_id[pid] for pid in x.paper_ids]) for i, x in enumerate(comps)]
    stood = min(n, RECENT_COMPARISONS)
    tail = (f'<span class="pline-stat"><span data-result-count>{n}편</span>'
            f' · 최근 {esc(comps[0].date)}</span>')
    cards = "".join(_index_card(*row, held) for row in rows)
    older = ('<div class="tframe cmp-list" data-cmp-list><div class="tl-head" aria-hidden="true">'
             '<span>날짜</span><span>비교 · 한 줄</span><span>연구 축</span></div>'
             f'<ul class="tl">{"".join(_index_row(*row) for row in rows)}</ul></div>'
             if n > RECENT_COMPARISONS else "")
    return (f'{axis_line(counts, tail)}<div class="crate" style="--n:{stood}" '
            f'data-crate data-recent="{RECENT_COMPARISONS}"><div class="crate-sc" data-crate-sc>'
            f'<div class="cards" style="--cols:{even_columns(stood, 3)}" data-cards>{cards}</div></div></div>{older}'
            '<p class="corpus-empty" data-empty hidden>이 연구 축의 비교가 아직 없습니다.</p>')


def comparison_index_page(comps: list, papers_by_id: dict) -> str:
    listing = (_index_list(newest_first(comps), papers_by_id) if comps
               else '<p class="corpus-empty">아직 비교한 글이 없습니다.</p>')
    body = f"""<div class="deck"><main class="cmps">
  {c.page_name("비교")}
  {listing}
</main></div>
"""
    return c.page(
        title="비교 · PROBE",
        here="compare",
        description="재작성본이 있는 논문 두세 편을 한 질문 아래 놓고, 갈리는 자리만 원문에서 확인한 비교",
        body=body,
        up="../",
        scripts=["leaf.js", "cards.js"],
        extra_head=c.stylesheet("../", "index.css"),
    )
