#!/usr/bin/env python3
"""Build the PROBE reading site.

Renders every published track — `analysis/<id>.md`, `comparison/<slug>.md`
and each scouting run — with the first screen, 서재 and the 404 page into a
static page tree under `--out`, and beside the pages what an agent reads
instead — `llms.txt`, the `corpus.json` index, and per paper a `card.json`
and a `sections.json` with one Markdown file per section. Build-time dependencies only — the published site
ships no runtime Python, no CDN request and no math JavaScript.

    python3 site/build-site.py --out .site           # full build
    python3 site/build-site.py --only 2607.06559     # one rewrite
    python3 site/build-site.py --serve               # build + preview
    python3 site/build-site.py --check               # lint, write nothing
    python3 site/build-site.py --check --strict      # lint, fail on any warning
    python3 site/build-site.py --index chunks.jsonl  # search index, no pages

Requires `pip install -r site/requirements.txt`, plus Node with
`npm install --no-save --prefix site/builder katex@0.16.22` for the math,
rendered at build time.
"""

from __future__ import annotations

import argparse
import html as htmllib
import json
import os
import re
import shutil
import sys
from pathlib import Path

# Tag names and attribute values are never painted, so they must not drag
# glyphs into the subset; `<script>`/`<style>` bodies likewise.
_TEXT_ONLY = re.compile(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", re.S)

# Every code fence (R8) and pseudocode transcription lands inside a `<pre>` —
# `_code_box` wraps both the syntax-highlighted and the plain path in one.
# This is the text JetBrains Mono actually has to render, which is why its
# subset is cut from this narrower set instead of the whole-page `charset`
# below (fonts.mono_coverage_gap reports on it too).
_PRE_BLOCK = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.S)
_TAG = re.compile(r"<[^>]+>")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

try:
    import markdown_it  # noqa: F401
except ImportError:
    sys.stderr.write(
        "error: site build needs `pip install -r site/requirements.txt`\n"
        "       (build-time only — the generated site has no runtime deps)\n"
    )
    raise SystemExit(2)

from builder import (arxivtitles, assets_out, catalog, comparisons, corpus, events, lineage,
                     pages, scouting, scoutfigs)
from builder.decisions import harvest_decisions, pillar_cards, retired_decisions
from builder.katex import KatexRenderer, KatexUnavailable, TocOnlyRenderer
from builder.render import DocRenderer


def build(args) -> int:
    papers, problems = corpus.discover(partial=bool(args.only))

    if args.only:
        papers = [p for p in papers if p.stem in args.only]
        if not papers:
            sys.stderr.write(f"error: no rewrite matched {args.only}\n")
            return 2

    if args.index:
        return write_index(Path(args.index), papers, problems)

    papers_by_id = {p.stem: p for p in papers}
    # A partial build cannot judge a comparison: `--only` drops papers a
    # comparison names, and every one of those reads as a missing rewrite.
    comps: list = []
    if not args.only:
        comps, comp_problems = comparisons.discover(papers_by_id)
        problems += comp_problems
    # Scouting runs need nothing from the corpus but the ids it holds, which a
    # paper's detail links when the paper has a rewrite. A partial build skips
    # them, as it does the comparisons: its corpus would mark every other
    # rewrite missing.
    runs: list = []
    if not args.only:
        runs, scout_problems = scouting.discover()
        problems += scout_problems
    # The dates the first screen counts down to (`context/EVENTS.md`).
    sched, sched_problems = events.discover()
    problems += sched_problems

    # The agent's entry points: `corpus.json` and `llms.txt`. A full build
    # only — under `--only` the catalog would describe a corpus of one and its
    # relations would point at pages this build did not write. It needs no
    # rendering, so `--check` measures it too.
    decisions = harvest_decisions()
    retired = retired_decisions()
    weights = corpus.decision_weights(papers, retired)
    cited = corpus.citations(papers)
    agent_json = ""
    cards: dict[str, dict] = {}
    if not args.only:
        cat = catalog.records(papers, comps, decisions, cited, retired)
        index, cards = catalog.tiers(cat)
        agent_json = json.dumps(index, ensure_ascii=False, separators=(",", ":"))
        agent_size = len(agent_json.encode("utf-8"))
        if agent_size > catalog.CORPUS_JSON_BUDGET:
            problems.append(
                f"corpus.json: {agent_size / 1024:.0f} KB, over the "
                f"{catalog.CORPUS_JSON_BUDGET // 1024} KB budget — it exists to fit one "
                f"context window, so move a field into the per-paper card "
                f"(`catalog.CARD_FIELDS`) rather than raising the budget"
            )

    if args.check:
        for line in problems:
            print(line)
        if problems:
            print(f"\nbuild-site --check: {len(problems)} problem(s) "
                  f"across {len(papers)} rewrite(s) "
                  f"and {len(comps)} comparison(s)")
            return 1
        print(f"build-site --check: {len(papers)} rewrite(s), "
              f"{len(comps)} comparison(s), "
              f"{len(runs)} scouting run(s) clean")
        return 0

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    katex = KatexRenderer(corpus.REPO_ROOT / ".site-cache")

    # Before a page is rendered, because every asset URL a page prints carries
    # a token hashed over what this build ships (`assets_out.version`).
    index_js = pages.corpus_index(papers, comps, pillar_cards(), args.search_api)
    assets_out.register("corpus-index.js", index_js)

    rendered: dict[Path, str] = {}
    render_problems: list[str] = []
    # `cited` is one pass over every rewrite's source, made above before any
    # page is rendered: the backlinks on a paper's page are written by papers
    # that come later in the loop as often as earlier ones.
    # A partial build holds a corner of the corpus, and a 계보 drawn from it
    # would show most of every paper's ancestors as missing.
    graph = None if args.only else lineage.build(papers, pages.display_alias)
    for paper in papers:
        rendered[out / "p" / paper.stem / "index.html"] = pages.paper_page(
            paper, katex, decisions, render_problems,
            neighbours=corpus.related(paper, papers, weights),
            comparisons=comparisons.for_paper(paper.stem, comps),
            papers_by_id=papers_by_id,
            citers=cited.get(paper.stem, []),
            graph=graph,
        )
    for comp in comps:
        rendered[out / "c" / comp.slug / "index.html"] = pages.comparison_page(
            comp, papers_by_id, katex, decisions, render_problems)
    rendered[out / "c" / "index.html"] = pages.comparison_index_page(comps, papers_by_id)
    if not args.only:
        # Each written-up paper's overview figure, from its arXiv HTML edition
        # when the build is asked to fetch, from the cache either way.
        ids = [p.paper_id for run in runs for part in pages.scout_split(run) for p in part]
        figs = scoutfigs.figures(ids, corpus.REPO_ROOT / ".site-cache", fetch=args.scout_figures)
        for run in runs:
            rendered[out / "s" / run.date / "index.html"] = pages.scouting_run_page(
                run, runs, decisions, papers_by_id, figs, depth=2, katex=katex)
        rendered[out / "s" / "index.html"] = (
            pages.scouting_run_page(runs[0], runs, decisions, papers_by_id, figs, depth=1,
                                    katex=katex)
            if runs else pages.scouting_empty_page())
    problems += render_problems

    # The arXiv title of each paper 빈자리 prints, fetched when the build is
    # asked to, from the cache either way.
    gap_titles = arxivtitles.titles(
        [node.id for node, _ in lineage.gaps(graph)[:pages.GAP_ROWS]],
        corpus.REPO_ROOT / ".site-cache", fetch=args.gap_titles) if graph else {}
    # The analysis list indexes whatever was built — with `--only`, a subset.
    rendered[out / "p" / "index.html"] = pages.analysis_page(
        papers, katex, partial=bool(args.only),
        graph=graph, gap_titles=gap_titles)
    # The first screen, at the root: what came in lately, the axes, the dates.
    import datetime as _dt
    rendered[out / "index.html"] = pages.home_page(
        papers, comps, runs, sched, _dt.date.today().isoformat())
    rendered[out / "shelf" / "index.html"] = pages.shelf_page(papers)
    rendered[out / "404.html"] = pages.not_found_page(papers)

    try:
        katex.flush()
    except KatexUnavailable as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    katex.save_cache()

    final = {p: katex.splice(h) for p, h in rendered.items()}
    for path, html in final.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")

    # The font subset is cut from the *assembled* pages, so it must be computed
    # after the KaTeX splice — and from the asset sources too, since the JS
    # writes Korean UI strings that appear in no page's markup. The ⌘K palette
    # prints titles and taglines that no page's markup carries either — a paper
    # page names one paper and the index names them all — so the index counts
    # as asset text for the same reason.
    charset = set(assets_out.asset_text()) | set(index_js)
    # Metadata — dates, ids, counts, labels — is set in the mono face as well
    # as code, so the subset always carries printable ASCII and the few
    # separators a readout uses, whether or not any `<pre>` happens to.
    mono_charset: set[str] = {chr(c) for c in range(0x20, 0x7F)} | set("·→←↗×±–—%▸■●")
    for page_html in final.values():
        charset |= set(_TEXT_ONLY.sub(" ", page_html))
        for body in _PRE_BLOCK.findall(page_html):
            mono_charset |= set(htmllib.unescape(_TAG.sub("", body)))
    stats = assets_out.copy_all(out, charset, mono_charset=mono_charset)
    (out / "assets" / "corpus-index.js").write_text(index_js, encoding="utf-8")
    size = len(index_js.encode("utf-8"))
    if size > pages.CORPUS_INDEX_BUDGET:
        problems.append(
            f"assets/corpus-index.js: {size / 1024:.0f} KB for {len(papers)} "
            f"rewrite(s) and {len(comps)} comparison(s), over the "
            f"{pages.CORPUS_INDEX_BUDGET // 1024} KB budget — "
            f"every page carries it, so drop a field from `pages.corpus_index` "
            f"or raise the budget on purpose"
        )
    if agent_json:
        (out / "corpus.json").write_text(agent_json + "\n", encoding="utf-8")
        (out / "llms.txt").write_text(catalog.llms_txt(cat, args.search_api),
                                      encoding="utf-8")
        for stem, card in cards.items():
            (out / "p" / stem).mkdir(parents=True, exist_ok=True)
            (out / "p" / stem / "card.json").write_text(
                json.dumps(card, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Every built rewrite, cut at its H3s beside its page for an agent that
    # has only the site. The anchors come from the renderer the page is built
    # with, which is what lets a search hit name its section's file.
    for paper in papers:
        renderer = DocRenderer(TocOnlyRenderer())
        renderer.render(paper.article or paper.body)
        secs = catalog.section_files(paper, renderer.toc)
        if not secs:
            problems.append(f"analysis/{paper.stem}: its H3s and the page's "
                            f"contents disagree, so no section files were written")
            continue
        base = out / "p" / paper.stem
        (base / "s").mkdir(parents=True, exist_ok=True)
        for sec in secs:
            (base / "s" / f"{sec['anchor']}.md").write_text(sec["text"], encoding="utf-8")
        listing = [{k: v for k, v in sec.items() if k != "text"}
                   | {"path": f"s/{sec['anchor']}.md",
                      "bytes": len(sec["text"].encode("utf-8"))}
                   for sec in secs]
        (base / "sections.json").write_text(
            json.dumps(listing, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # An asset-pipeline failure is a page failure: a mangled KaTeX stylesheet
    # publishes every formula in the body font and no reader reports it.
    problems.extend(stats["problems"])

    warn = len(getattr(katex, "warnings", []))
    kb = (stats["pretendard"] + stats["mono"]) / 1024
    print(
        f"build-site: {len(rendered)} page(s) · {len(papers)} rewrite(s) · "
        f"{len(comps)} comparison(s) · "
        f"{katex.rendered} formula(s) rendered · "
        f"{stats['glyphs']} glyph(s) → {kb:.0f} KB of webfont · "
        f"{size / 1024:.0f} KB of corpus index · "
        f"{warn} katex warning(s) → {out}"
    )
    if not stats["pretendard"]:
        sys.stderr.write(
            "warning: no Pretendard subset written — install the build fonts with\n"
            "         npm install --no-save --prefix site/builder \\\n"
            "           katex@0.16.22 pretendard jetbrains-mono\n"
            "         (the site falls back to system fonts)\n"
        )
    for line in problems:
        sys.stderr.write(f"warning: {line}\n")
    for item in getattr(katex, "warnings", []):
        sys.stderr.write(f"warning: katex {item.get('code')}: "
                         f"{str(item.get('tex', ''))[:80]!r} — "
                         f"{htmllib.unescape(str(item.get('msg', '')))[:160]}\n")
    if args.strict and (problems or warn):
        sys.stderr.write("error: --strict and the build was not clean\n")
        return 1
    return 0


def write_index(path: Path, papers, problems: list[str]) -> int:
    """Cut the rewrites into chunks and write them as JSONL.

    Chunking needs the renderer — a chunk carries the anchor of the section it
    deep-links into, and that comes from the `DocRenderer` the page is built
    with rather than from a second slug parser. Nothing here reaches the
    network: embedding and upload are `site/search/indexer.py`, so this half
    runs in CI with no key.
    """
    from search import chunks as chunk_mod

    out = []
    for paper in papers:
        renderer = DocRenderer(TocOnlyRenderer())
        renderer.render(paper.article or paper.body)
        out += chunk_mod.from_rewrite(paper, renderer.toc)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for chunk in out:
            fh.write(json.dumps(chunk.as_dict(), ensure_ascii=False) + "\n")
    print(f"build-site --index: {len(out)} chunk(s) "
          f"across {len(papers)} rewrite(s) → {path}")
    for line in problems:
        sys.stderr.write(f"warning: {line}\n")
    return 0


def serve(out: Path, port: int) -> None:
    """Preview under the same `/probe/` prefix Pages will use.

    Serving the tree at `/` instead would make the local preview disagree with
    production for every root-anchored URL — which is exactly the case
    `404.html` needs, and exactly the bug a preview is supposed to catch.
    """
    import functools
    import http.server

    base = pages.SITE_BASE

    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            if path.startswith(base):
                path = "/" + path[len(base):]
            return super().translate_path(path)

        def send_head(self):
            if self.path == "/" or not self.path.startswith(base):
                self.send_response(302)
                self.send_header("Location", base)
                self.end_headers()
                return None
            return super().send_head()

    handler = functools.partial(Handler, directory=str(out))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"serving {out} at http://127.0.0.1:{port}{base}  (Ctrl-C to stop)")
        httpd.serve_forever()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=".site", help="output directory (default: .site)")
    ap.add_argument("--only", nargs="*", help="build only these arXiv ids")
    ap.add_argument("--check", action="store_true", help="lint only; write nothing")
    ap.add_argument("--index", metavar="FILE",
                    help="write the search index (JSONL) and build no pages")
    ap.add_argument("--strict", action="store_true", help="fail on any warning")
    ap.add_argument("--scout-figures", action="store_true",
                    help="fetch each scouted paper's overview figure from arXiv "
                         "(cached in .site-cache/)")
    ap.add_argument("--gap-titles", action="store_true",
                    help="fetch the arXiv title of each paper 빈자리 names "
                         "(cached in .site-cache/)")
    ap.add_argument("--serve", action="store_true", help="serve --out after building")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--search-api", default=os.environ.get("PROBE_SEARCH_API", ""),
                    metavar="URL",
                    help="semantic-search endpoint; omitted, the site makes no requests")
    args = ap.parse_args()

    code = build(args)
    if code == 0 and args.serve:
        serve(Path(args.out), args.port)
    return code


if __name__ == "__main__":
    sys.exit(main())
