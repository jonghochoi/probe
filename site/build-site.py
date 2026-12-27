#!/usr/bin/env python3
"""Build the PROBE reading site from the published tracks (site/README.md)."""

from __future__ import annotations

import argparse
import datetime as dt
import html as htmllib
import json
import re
import shutil
import sys
from pathlib import Path

_TEXT_ONLY = re.compile(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", re.S)

_PRE_BLOCK = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.S)
_TAG = re.compile(r"<[^>]+>")
_CLUSTER = re.compile(r"[^\s<>][\u0300-\u036f]+")
_MONO_BASE = {chr(c) for c in range(0x20, 0x7F)} | set("·→←↗×±–—%▸■●")

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

try:
    import markdown_it
except ImportError:
    sys.stderr.write(
        "error: site build needs `pip install -r site/requirements.txt`\n"
        "       (build-time only — the generated site has no runtime deps)\n"
    )
    raise SystemExit(2)

from builder import (assets_out, catalog, comparisons, corpus, events, lineage,
                     pages, scouting, scoutfigs)
from builder.decisions import harvest_decisions, pillar_cards, retired_decisions
from builder.katex import KatexRenderer, KatexUnavailable


def _compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_json(path: Path, value) -> None:
    _write(path, json.dumps(value, ensure_ascii=False, indent=1) + "\n")


def _write_sections(base: Path, secs: list[dict]) -> None:
    listing = []
    for sec in secs:
        text = sec.pop("text")
        path = f"s/{sec['anchor']}.md"
        _write(base / path, text)
        listing.append(sec | {"path": path, "bytes": len(text.encode("utf-8"))})
    _write_json(base / "sections.json", listing)


def build(args) -> int:
    papers, problems = corpus.discover(partial=bool(args.only))

    if args.only:
        papers = [p for p in papers if p.stem in args.only]
        if not papers:
            sys.stderr.write(f"error: no rewrite matched {args.only}\n")
            return 2

    papers_by_id = {p.stem: p for p in papers}
    comps, runs, cards = [], [], {}
    if not args.only:
        comps, found = comparisons.discover(papers_by_id)
        problems += found
        runs, found = scouting.discover()
        problems += found
    sched, sched_problems = events.discover()
    problems += sched_problems

    decisions = harvest_decisions()
    retired = retired_decisions()
    weights = corpus.decision_weights(papers, retired)
    cited = corpus.citations(papers)
    if not args.only:
        cat = catalog.records(papers, comps, decisions, cited, retired)
        index, cards = catalog.tiers(cat)
        agent_json = _compact(index)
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

    index_js = pages.corpus_index(papers, comps, pillar_cards([] if args.only else papers))
    assets_out.register("corpus-index.js", index_js)
    assets_out.register("haystack.js", pages.haystack(papers))

    rendered: dict[Path, str] = {}
    tocs: dict[str, list[dict]] = {}
    render_problems: list[str] = []
    graph = None if args.only else lineage.build(papers, pages.display_alias)
    for paper in papers:
        html, tocs[paper.stem] = pages.paper_page(
            paper, katex, decisions, render_problems,
            neighbours=corpus.related(paper, papers, weights),
            comparisons=comparisons.for_paper(paper.stem, comps),
            papers_by_id=papers_by_id,
            citers=cited.get(paper.stem, []),
            graph=graph,
        )
        rendered[out / "p" / paper.stem / "index.html"] = html
    for comp in comps:
        rendered[out / "c" / comp.slug / "index.html"] = pages.comparison_page(
            comp, papers_by_id, katex, decisions, render_problems)
    rendered[out / "c" / "index.html"] = pages.comparison_index_page(comps, papers_by_id)
    if not args.only:
        ids = [p.paper_id for run in runs for part in pages.scout_split(run) for p in part]
        figs = scoutfigs.figures(ids, corpus.REPO_ROOT / ".site-cache", fetch=args.scout_figures)

        def run_page(run, depth: int) -> str:
            return pages.scouting_run_page(run, runs, decisions, papers_by_id, figs,
                                           depth=depth, katex=katex)
        for run in runs:
            rendered[out / "s" / run.date / "index.html"] = run_page(run, 2)
        rendered[out / "s" / "index.html"] = (
            run_page(runs[0], 1) if runs else pages.scouting_empty_page())
    problems += render_problems

    rendered[out / "p" / "index.html"] = pages.analysis_page(
        papers, katex, partial=bool(args.only), comps=comps)
    rendered[out / "index.html"] = pages.home_page(
        papers, comps, runs, sched, dt.date.today().isoformat())
    rendered[out / "shelf" / "index.html"] = pages.shelf_page(papers)
    rendered[out / "404.html"] = pages.not_found_page(papers)

    try:
        katex.flush()
    except KatexUnavailable as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2
    katex.save_cache()

    charset: set[str] = set()
    mono_charset = set(_MONO_BASE)
    clusters: set[str] = set()
    for path, page in rendered.items():
        page = katex.splice(page)
        _write(path, page)
        text = _TEXT_ONLY.sub(" ", page)
        charset |= set(text)
        clusters |= set(_CLUSTER.findall(text))
        for body in _PRE_BLOCK.findall(page):
            mono_charset |= set(htmllib.unescape(_TAG.sub("", body)))
    stats = assets_out.copy_all(out, charset, mono_charset, clusters)
    size = len(index_js.encode("utf-8"))
    if size > pages.CORPUS_INDEX_BUDGET:
        problems.append(
            f"assets/corpus-index.js: {size / 1024:.0f} KB for {len(papers)} "
            f"rewrite(s) and {len(comps)} comparison(s), over the "
            f"{pages.CORPUS_INDEX_BUDGET // 1024} KB budget — "
            f"every page carries it, so drop a field from `pages.corpus_index` "
            f"or raise the budget on purpose"
        )
    if not args.only:
        _write(out / "corpus.json", agent_json + "\n")
        _write(out / "llms.txt", catalog.llms_txt(cat))
        for stem, card in cards.items():
            _write_json(out / "p" / stem / "card.json", card)
    for paper in papers:
        secs = catalog.section_files(paper, tocs[paper.stem])
        if secs:
            _write_sections(out / "p" / paper.stem, secs)
        else:
            problems.append(f"tracks/analysis/{paper.stem}: its H3s and the page's "
                            f"contents disagree, so no section files were written")
    problems.extend(stats["problems"])

    warn = len(katex.warnings)
    kb = (stats["text"] + stats["mono"]) / 1024
    print(
        f"build-site: {len(rendered)} page(s) · {len(papers)} rewrite(s) · "
        f"{len(comps)} comparison(s) · "
        f"{katex.rendered} formula(s) rendered · "
        f"{stats['glyphs']} glyph(s) → {kb:.0f} KB of webfont · "
        f"{size / 1024:.0f} KB of corpus index · "
        f"{warn} katex warning(s) → {out}"
    )
    if not stats["text"]:
        sys.stderr.write(
            "warning: no text font written — install the build fonts with\n"
            "         the npm command in site/README.md\n"
            "         (the site falls back to system fonts)\n"
        )
    for line in problems:
        sys.stderr.write(f"warning: {line}\n")
    for item in katex.warnings:
        sys.stderr.write(f"warning: katex {item.get('code')}: "
                         f"{str(item.get('tex', ''))[:80]!r} — "
                         f"{htmllib.unescape(str(item.get('msg', '')))[:160]}\n")
    if args.strict and (problems or warn):
        sys.stderr.write("error: --strict and the build was not clean\n")
        return 1
    return 0


def serve(out: Path, port: int) -> None:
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
    ap.add_argument("--strict", action="store_true", help="fail on any warning")
    ap.add_argument("--scout-figures", action="store_true",
                    help="fetch each scouted paper's overview figure from arXiv "
                         "(cached in .site-cache/)")
    ap.add_argument("--serve", action="store_true", help="serve --out after building")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    code = build(args)
    if code == 0 and args.serve:
        serve(Path(args.out), args.port)
    return code


if __name__ == "__main__":
    sys.exit(main())
