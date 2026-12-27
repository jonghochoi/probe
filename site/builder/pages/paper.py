from __future__ import annotations

import json
import re

from .. import components as c
from .. import corpus, glance, lineage
from ..components import esc
from ..corpus import Paper
from ..render import DocRenderer
from .common import BLOB, arxiv_href, byline, display_alias, markdown_link

DISCUSSIONS_NEW = f"{c.REPO_URL}/discussions/new?category=paper-notes"
TABS = (("glance", "요약"), ("full", "상세"), ("cmp", "비교"), ("lin", "계보"))
FORK_ROW = 22          # px per branch; site.css repeats it as `grid-auto-rows`

_ACT4 = re.compile(r"^## 4 .*$", re.M)
_NO_GLANCE = ('<p class="corpus-empty">이 재작성본에는 아직 요약 섹션이 '
              '없습니다 — <code>/analyze &lt;id&gt;</code> 로 다시 씁니다.</p>')


def with_asks(paper: Paper, decisions: dict) -> str:
    body = paper.article or paper.body
    rows: list[str] = []
    titled: set[str] = set()
    for a in paper.asks:
        if a.code not in decisions or a.verb not in corpus.ASK_VERBS:
            continue
        question = a.code if a.code in titled else f"{decisions[a.code][1]} ({a.code})"
        titled.add(a.code)
        rows.append(f"| {question} | {corpus.ASK_VERBS[a.verb]} | {a.what} | {a.evidence or '—'} |")
    if not rows:
        return body
    table = "\n".join(["| 질문 | 이 논문은 | 무엇을 | 결과 |", "|---|---|---|---|", *rows])
    return _ACT4.sub(lambda m: f"{m.group(0)}\n\n{table}", body, count=1)


def paper_page(paper: Paper, katex, decisions: dict, problems: list[str], *,
               neighbours: list[Paper], comparisons: list, papers_by_id: dict,
               citers: list[Paper], graph: lineage.Graph | None) -> tuple[str, list[dict]]:
    """The page, and the contents its body rendered."""
    renderer = DocRenderer(
        katex, decisions=decisions,
        siblings={pid: p.title for pid, p in papers_by_id.items()},
        self_id=paper.stem,
    )
    # The tagline prints in the header; as the lead it still gets the body's literal-text checks.
    tagline = renderer.inline(paper.tagline) if paper.tagline else ""
    renderer.lead_html = tagline
    rendered = renderer.render(with_asks(paper, decisions))
    glance_html = glance.render(paper.glance, renderer, katex, corpus.figure_urls(paper.body))
    if glance_html:
        renderer.check_text(paper.body, glance_html)
    source = f"tracks/analysis/{paper.stem}.md"
    problems.extend(f"{source}: {p}" for p in renderer.problems)

    lin_html, lin_n = _lin_panel(paper, graph)
    body = f"""{_header(paper, tagline)}
{_tabstrip({"cmp": len(comparisons), "lin": lin_n}, _src_group(paper) + _acts(paper))}
<div class="panel wide" id="p-glance" role="tabpanel" aria-labelledby="t-glance">
  {glance_html or _NO_GLANCE}
</div>
<div class="panel" id="p-full" role="tabpanel" aria-labelledby="t-full" hidden>
  {act_strip(renderer.toc)}
  <div class="shell">
    <aside class="toc">{contents(renderer.toc)}</aside>
    <main class="article">
      <section class="view">{rendered}</section>
      {_related("같은 갈래의 다른 글", neighbours)}
      {_related("이 논문을 언급한 다른 글", citers)}
    </main>
  </div>
</div>
{_cmp_panel(paper, comparisons, papers_by_id)}
{lin_html}
{c.memo_panel(paper.stem, paper.title, f"{BLOB}/{source}", DISCUSSIONS_NEW)}
"""
    page = c.page(
        title=f"{paper.title} · PROBE",
        here="papers",
        description=paper.preview,
        body=body,
        up="../../",
        scripts=["paper.js", "memo.js", "highlight.js", "shelf.js"] + (["lineage.js"] if lin_n else []),
        extra_head=(markdown_link(source)
                    + (f'\n{c.stylesheet("../../", "lineage.css")}' if lin_n else "")),
    )
    return page, renderer.toc


def _header(paper: Paper, tagline: str) -> str:
    chips = c.pillar_chips([p for p in paper.filed if p != corpus.UNCLASSIFIED])
    venue = (f'<a class="ph-venue" href="{esc(paper.venue_source)}" target="_blank" '
             f'rel="noopener" title="게재처 — 출처 열기">{esc(paper.venue)}</a>'
             if paper.venue else "")
    dates = ([f"작성 {esc(paper.date)}"] if paper.date else []) + [
        f"교정 {paper.proofread}회" if paper.proofread else "교정 전"]
    names, orgs = byline(paper)
    authors = esc(names)
    if orgs:
        authors = f'<span class="au-n">{authors}</span><span class="au-a">{esc(orgs)}</span>'
    return f"""<header class="paper-head">
  <div class="paper-head-inner">
    <div class="ph-line">
      {chips}
      <a class="ph-id" href="{arxiv_href(paper.stem)}" target="_blank" rel="noopener">{esc(paper.stem)}</a>
      {venue}
      <span class="ph-date">{" · ".join(dates)}</span>
    </div>
    <h1 class="paper-title">{esc(paper.title)}</h1>
    {f'<p class="paper-tagline">{tagline}</p>' if tagline else ""}
    {f'<p class="paper-authors">{authors}</p>' if authors else ""}
  </div>
</header>"""


def _src_group(paper: Paper) -> str:
    items = "".join(
        f'<a href="{esc(url)}" target="_blank" rel="noopener">'
        f"{c.src_mark(kind)}<span>{esc(label)}</span></a>"
        for kind, label, url in paper.links
    )
    return f'<div class="src-group" role="group" aria-label="외부 링크">{items}</div>' if items else ""


def _acts(paper: Paper) -> str:
    stem, title = esc(paper.stem), esc(paper.title)
    return f"""<div class="paper-acts" data-paper-acts
     data-paper-id="{stem}" data-paper-title="{title}">
  <button type="button" class="act-btn" data-star="{stem}"
          data-star-title="{title}" aria-pressed="false"
          aria-label="즐겨찾기" title="즐겨찾기">{c.icon("star", 16)}</button>
  <button type="button" class="act-btn" data-read-toggle aria-pressed="false"
          aria-label="읽음으로 표시" title="읽음으로 표시">{c.icon("check", 16)}</button>
  <span class="acts-rule" aria-hidden="true"></span>
  {c.mark_button()}
  {c.memo_button()}
</div>"""


def _tabstrip(counts: dict[str, int], tools: str) -> str:
    """A tab `counts` names prints its count, and is left out at zero."""
    buttons = "".join(
        f'<button type="button" class="tab" role="tab" id="t-{key}" aria-controls="p-{key}" '
        f'aria-selected="{"true" if key == "glance" else "false"}" data-tab="{key}">{label}'
        + (f'<span class="cnt">{counts[key]}</span>' if key in counts else "") + "</button>"
        for key, label in TABS if counts.get(key) != 0)
    return ('<div class="tabs-wrap"><div class="tabs">'
            f'<div class="tab-list" role="tablist" aria-label="논문 보기 방식">{buttons}</div>'
            f'<div class="tab-tools">{tools}</div></div></div>')


def act_strip(entries: list[dict]) -> str:
    links = "".join(
        f'<a class="as-link" href="#act-{esc(e["n"])}">'
        f'<i class="as-dot" aria-hidden="true"></i>{esc(e["label"])}</a>'
        for e in entries if e["kind"] == "act"
    )
    return ('<nav class="actstrip" aria-label="막"><div class="actstrip-in">'
            f'<div class="as-links">{links}</div>'
            '<button type="button" class="as-toc" data-toc-open hidden '
            f'aria-label="목차" title="목차">{c.icon("list", 17)}</button></div></nav>' if links else "")


def contents(entries: list[dict]) -> str:
    if not entries:
        return ""
    # A section before the first act stands in a group of its own, under no act.
    groups: list[tuple[dict | None, list[str]]] = []
    num = 0
    for entry in entries:
        if entry["kind"] == "act":
            groups.append((entry, []))
            continue
        if not groups:
            groups.append((None, []))
        numbered = not entry.get("nonum")
        num += numbered
        # shelf.js hangs the bookmark button off this wrapper; a button inside the anchor is invalid HTML.
        groups[-1][1].append(
            f'<div class="toc-row"><a class="ms-sec" href="#{esc(entry["id"])}">'
            f'<span class="ms-num">{num if numbered else ""}</span>'
            f'<span class="ms-t">{esc(entry["label"])}</span></a></div>')
    out = ""
    for act, rows in groups:
        head = (f'<a class="ms-act" href="#act-{esc(act["n"])}">'
                f'<span class="ms-node">{esc(act["n"])}</span>'
                f'<span class="ms-at"><b>{esc(act["label"])}</b></span>'
                f'<span class="ms-cnt">{len(rows)}</span></a>' if act else "")
        out += f'<div class="ms-g">{head}<div class="ms-rows">{"".join(rows)}</div></div>'
    return f'<div class="toc-title">목차</div><nav class="ms" aria-label="목차">{out}</nav>'


def _related(heading: str, papers: list[Paper]) -> str:
    items = ""
    for p in papers:
        size = [f"본문 {p.read_minutes}분"]
        if p.term_count:
            size.append(f"용어 {p.term_count}")
        if p.figure_count:
            size.append(f"그림 {p.figure_count}")
        items += (f'<a class="rel-item" href="../{esc(p.stem)}/index.html">\n'
                  f'  <span class="rel-p">{"".join(f"{k} " for k in p.filed)}</span>\n'
                  f'  <span class="rel-title">{esc(p.title)}</span>\n'
                  f'  <span class="rel-tagline">{esc(p.tagline)}</span>\n'
                  f'  <span class="rel-size">{" · ".join(size)}</span>\n</a>')
    return (f'<section class="related"><h2 class="related-h">{heading}</h2>'
            f'<div class="rel-list">{items}</div></section>' if items else "")


def _cmp_panel(paper: Paper, comps: list, papers_by_id: dict) -> str:
    if not comps:
        return ""
    cards = "".join(
        f'<a class="incmp-item" href="../../c/{esc(x.slug)}/index.html">'
        f'<span class="incmp-when">{esc(x.date)}</span>'
        f'<span class="incmp-t">{esc(x.title)}</span>'
        f"{_fork(x, papers_by_id, paper.stem)}</a>"
        for x in comps)
    return f"""<div class="panel wide" id="p-cmp" role="tabpanel"
     aria-labelledby="t-cmp" hidden>
  <section class="incmp">
    <p class="incmp-lead">
      이 논문이 다른 논문과 <strong>한 질문 아래 놓인 자리</strong>입니다.
      비교문은 갈리는 자리만 쓰고, 각 논문이 무엇을 하는지는 그 논문의 페이지에
      두고 링크로 갑니다.
    </p>
    <div class="incmp-list">{cards}</div>
  </section>
</div>"""


def _fork(comp, papers_by_id: dict, here: str) -> str:
    n = len(comp.stances)
    if n != len(comp.paper_ids):
        ids = "".join(f'<span class="cmp-item-id">{esc(pid)}</span>' for pid in comp.paper_ids)
        return f'<span class="cmp-item-ids">{ids}</span>'
    branches = "".join(
        f'<span class="fork-n{" is-self" if pid == here else ""}">'
        f'{esc(display_alias(papers_by_id[pid]))}</span>'
        f'<span class="fork-id">{esc(pid)}</span>'
        f'<span class="fork-s">{esc(stance)}</span>'
        for pid, stance in zip(comp.paper_ids, comp.stances)
    )
    common = f'<span class="fork-l">공통</span>{esc(comp.common)}' if comp.common else ""
    height = FORK_ROW * n
    ticks = [FORK_ROW // 2 + FORK_ROW * i for i in range(n)]
    path = " ".join([f"M0 {height // 2} H13", f"M13 {ticks[0]} V{ticks[-1]}",
                     *(f"M13 {y} H25" for y in ticks)])
    return (f'<span class="fork"><span class="fork-trunk">{common}</span>'
            f'<svg class="fork-br" width="26" height="{height}" viewBox="0 0 26 {height}" '
            'aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.4" '
            f'stroke-linecap="round"><path d="{path}"/></svg>'
            f'<span class="fork-branches">{branches}</span></span>')


_EXT_ICON = ('<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" '
             'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
             '<path d="M6.5 3.5H3.5v9h9V9.5"/><path d="M9.5 3h3.5v3.5M13 3 7.5 8.5"/></svg>')


def _key_line(cls: str) -> str:
    return (f'<svg class="k-line{cls}" viewBox="0 0 34 10" width="34" height="10" aria-hidden="true">'
            '<path d="M1 5H26"/><path class="k-head" d="M25 1.5 32 5 25 8.5Z"/></svg>')


_LIN_KEY = (
    '<div class="lin-key" aria-label="범례">'
    '<p><span><span class="lt-ax">P#</span>재작성본</span>'
    f'<span><span class="lt-ext">{_EXT_ICON}</span>arXiv 원문</span></p>'
    f'<p data-walk-key><span>{_key_line("")}계보</span><span>{_key_line(" is-text")}언급</span></p>'
    '</div>')


def _lin_href(node: lineage.Node) -> str:
    return f"../../p/{node.id}/index.html#lin" if node.paper else f"https://arxiv.org/abs/{node.id}"


def _lin_panel(paper: Paper, graph: lineage.Graph | None) -> tuple[str, int]:
    if not graph:
        return "", 0
    me = paper.stem
    parents, children = graph.parents(me), graph.children(me)
    count = len(parents) + len(children)
    if not count:
        return "", 0

    def record(nid: str, **more) -> dict:
        node = graph.nodes[nid]
        return {"id": nid, "n": node.name, "l": node.lane, "h": _lin_href(node), **more,
                **({} if node.paper else {"x": 1})}

    data = json.dumps({
        "me": record(me, t=paper.tagline),
        "before": [record(n, r=int(graph.up[me][n] == lineage.RAIL)) for n in parents],
        "after": [record(n, r=int(graph.down[me][n] == lineage.RAIL)) for n in children],
    }, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""<div class="panel wide" id="p-lin" role="tabpanel" aria-labelledby="t-lin" hidden>
  <section class="lin-tab" data-walk>
    {_LIN_KEY}
    <div class="near-frame" data-walk-still>{lineage.near_svg(graph, me, _lin_href)}</div>
    <div class="lt-frame" hidden><div class="lt" id="lin-tree"></div></div>
    <script type="application/json" id="lin-data">{data}</script>
  </section>
</div>""", count
