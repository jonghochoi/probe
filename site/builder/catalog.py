"""The corpus as records for agents. Standard library only: query.py runs without pip install."""

from __future__ import annotations

import re
from collections import Counter

from . import components as c
from . import corpus
from .corpus import PILLAR_GLOSS, PILLAR_NAMES, Paper

SITE = c.SITE
RAW = c.RAW_URL

CORPUS_JSON_BUDGET = 256 * 1024

CARD_FIELDS = ("summary", "keywords", "neighbours", "asks")

URLS = {
    "page": f"{SITE}p/{{id}}/",
    "card": f"{SITE}p/{{id}}/card.json",
    "sections": f"{SITE}p/{{id}}/sections.json",
    "source": f"{RAW}/tracks/analysis/{{id}}.md",
    "comparison_page": f"{SITE}c/{{slug}}/",
    "comparison_source": f"{RAW}/tracks/comparison/{{slug}}.md",
}
_URL_KEYS = ("page", "sections", "source")

NEIGHBOURS = 6

_HEAD = re.compile(r"^(#{2,4})[ \t]+(.+?)[ \t]*$", re.M)
_FENCE = re.compile(r"^```.*?^```[ \t]*$", re.S | re.M)
_ACT = re.compile(r"^(\d)\b")


def _headings(md: str) -> list[tuple[int, int, str]]:
    """`(offset, level, text)` for every H2–H4 outside a code fence."""
    fenced = [(m.start(), m.end()) for m in _FENCE.finditer(md)]
    return [
        (m.start(), len(m.group(1)), m.group(2))
        for m in _HEAD.finditer(md)
        if not any(a <= m.start() < b for a, b in fenced)
    ]


def keywords(paper: Paper) -> list[str]:
    seen: dict[str, None] = {}
    for _, level, text in _headings(paper.article or paper.body):
        if level != 3 or "|" not in text:
            continue
        for term in text.rsplit("|", 1)[1].split("·"):
            term = term.strip()
            if term and not corpus.DREF.fullmatch(term):
                seen.setdefault(term, None)
    return list(seen)


def _text(doc) -> str:
    return getattr(doc, "article", "") or doc.body


def outline(doc) -> list[tuple[int, str]]:
    return [(level, text) for _, level, text in _headings(_text(doc))]


def _spans(md: str) -> list[tuple[int, int, int, str]]:
    """`(start, end, level, text)` per heading; a section ends at the next one no deeper."""
    heads = _headings(md)
    return [(start, next((s for s, lv, _ in heads[i + 1:] if lv <= level), len(md)), level, text)
            for i, (start, level, text) in enumerate(heads)]


def section(doc, act: int | None = None, match: str = "") -> str:
    md = _text(doc)
    parts: list[str] = []
    covered = 0
    for start, end, level, text in _spans(md):
        if act is not None:
            m = _ACT.match(text)
            hit = level == 2 and m is not None and int(m.group(1)) == act
        else:
            hit = match.casefold() in text.casefold()
        if hit and start >= covered:
            parts.append(md[start:end].rstrip() + "\n")
            covered = end
    return "\n".join(parts)


def section_files(paper: Paper, toc: list[dict]) -> list[dict]:
    """One record per H3, named by the page's own anchors; empty when the two disagree."""
    md = _text(paper)
    spans = _spans(md)
    anchors = [e for e in toc if e["kind"] == "sec"]
    if sum(level == 3 for _, _, level, _ in spans) != len(anchors):
        return []
    entries = iter(anchors)
    out, act = [], 0
    for start, end, level, text in spans:
        if level == 2 and (m := _ACT.match(text)):
            act = int(m.group(1))
        if level != 3:
            continue
        entry = next(entries)
        out.append({
            "act": act,
            "heading": entry["label"],
            "keywords": [t.strip() for t in entry["en"].split("·") if t.strip()],
            "anchor": entry["id"],
            "text": md[start:end].rstrip() + "\n",
        })
    return out


def mentions(papers: list[Paper], cited: dict) -> dict[str, list[str]]:
    linked = {(q.stem, target) for target, qs in cited.items() for q in qs}
    patterns = [(p.stem, p.alias,
                 re.compile(rf"(?<![A-Za-z0-9]){re.escape(p.alias)}(?![A-Za-z0-9])"))
                for p in papers if p.alias and (len(p.alias) >= 3 or not p.alias.isascii())]
    return {p.stem: sorted(stem for stem, alias, pat in patterns
                           if stem != p.stem and (p.stem, stem) not in linked
                           and alias in p.body and pat.search(p.body))
            for p in papers}


def _inverted(links: dict[str, list[str]]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for source, targets in links.items():
        for target in targets:
            out.setdefault(target, []).append(source)
    return out


def _fields(doc, *names: str) -> dict:
    return {name: getattr(doc, name) for name in names}


def records(papers: list[Paper], comps: list, decisions: dict,
            cited: dict, retired: set[str] = frozenset()) -> dict:
    ordered = sorted(papers, key=lambda p: p.order_key, reverse=True)
    comps = sorted(comps, key=lambda x: x.order_key, reverse=True)
    weights = corpus.decision_weights(ordered, retired)
    named = mentions(ordered, cited)
    mentioned_by = _inverted(named)
    cited_by = {target: [q.stem for q in citers] for target, citers in cited.items()}
    cites = _inverted(cited_by)

    rows = []
    for p in ordered:
        near = sorted(
            ((corpus.score(p, o, weights), o.order_key, o) for o in ordered if o is not p),
            key=lambda t: (t[0], t[1]), reverse=True,
        )
        rows.append({
            "id": p.stem,
            **_fields(p, "alias", "title", "tagline", "authors", "pillars", "metric", "venue",
                      "proofread"),
            "summary": corpus.plain_text(p.summary_md, limit=10_000),
            "keywords": keywords(p),
            **_fields(p, "published", "date"),
            **{key: URLS[key].format(id=p.stem) for key in ("page", "source", "sections")},
            "compared_in": [x.slug for x in comps if p.stem in x.paper_ids],
            "cites": sorted(cites.get(p.stem, [])),
            "cited_by": cited_by.get(p.stem, []),
            "mentions": named[p.stem],
            "mentioned_by": sorted(mentioned_by.get(p.stem, [])),
            "decisions": [d for d in p.decisions if d not in retired],
            "asks": [vars(a) for a in p.asks],
            "retired_decisions": [d for d in p.decisions if d in retired],
            "neighbours": [{"id": o.stem, "score": s} for s, _, o in near[:NEIGHBOURS] if s],
        })

    df = Counter(d for p in ordered for d in p.decisions)

    return {
        "schema": 1,
        "site": SITE,
        "source": f"https://github.com/{c.REPO}",
        "pillars": {k: {"name": PILLAR_NAMES[k], "gloss": PILLAR_GLOSS[k]}
                    for k in PILLAR_NAMES},
        "decisions": {d: ({"pillar": f"P{decisions[d][0]}", "title": decisions[d][1]}
                          if d in decisions and d not in retired else
                          {"pillar": None, "title": "", "retired": True})
                         | {"rewrites": df[d]}
                      for d in sorted(df) if d in decisions or d in retired},
        "papers": rows,
        "comparisons": [
            {
                **_fields(x, "slug", "title", "tagline"),
                "compares": x.paper_ids,
                **_fields(x, "stances", "common", "pillars"),
                "summary": corpus.plain_text(x.summary_md, limit=10_000),
                "date": x.date,
                "page": URLS["comparison_page"].format(slug=x.slug),
                "source": URLS["comparison_source"].format(slug=x.slug),
            }
            for x in comps
        ],
    }


def tiers(cat: dict) -> tuple[dict, dict[str, dict]]:
    papers, cards = [], {}
    for r in cat["papers"]:
        papers.append({k: v for k, v in r.items()
                       if k not in CARD_FIELDS and k not in _URL_KEYS})
        cards[r["id"]] = {"id": r["id"]} | {k: r[k] for k in CARD_FIELDS}
    comps = [{k: v for k, v in x.items() if k not in ("page", "source")}
             for x in cat["comparisons"]]
    head = {k: v for k, v in cat.items() if k not in ("papers", "comparisons")}
    return head | {"urls": URLS, "papers": papers, "comparisons": comps}, cards


def llms_txt(cat: dict) -> str:
    site, src = cat["site"], cat["source"]
    lines = [
        "# PROBE",
        "",
        "> Korean re-tellings of dexterous-manipulation papers, each written from "
        "the paper's arXiv original, plus comparisons that set two or three "
        "of them against one question. Titles and section glosses are "
        "English; taglines, summaries and bodies are Korean.",
        "",
        "Every rewrite follows one four-part spine: `## 1 무엇이 문제인가` "
        "(the problem), `## 2 무엇을 바꿨나` (the method), `## 3 정말 되는가` "
        "(the evidence) and `## 4 연구축에 무엇이 걸리나` (what it means for this "
        "team's research pillars, citing open-question codes like `D9NB`). Each H3 "
        "ends `| English · Terms`, the section's vocabulary.",
        "",
        "## Data",
        "",
        "Read the data top down — each step is its own file, and only the "
        "first holds the whole corpus:",
        "",
        f"1. [corpus.json]({site}corpus.json): every paper and comparison as one "
        "record — front matter, pillars, and the relations kept apart: "
        "`cites` / `cited_by` (arXiv links), "
        "`mentions` / `mentioned_by` (named by alias without a link), "
        "`compared_in` and `decisions`. Each URL is a template under `urls`, "
        "filled with a record's `id` (or a comparison's `slug`). No bodies. "
        "Shortlist from it.",
        f"2. `{site}p/<arxiv-id>/card.json`: one paper's `summary`, English "
        "`keywords` (its section glosses), `asks` (each open question the paper "
        "changes, compares or uses as found, with the result) and "
        "`neighbours`, scored by the open-question codes both cite, rarer "
        "codes weighing more, plus shared pillars. Open it for each paper on "
        "the shortlist.",
        f"3. `{site}p/<arxiv-id>/sections.json`: the rewrite's H3 sections — "
        "act, Korean heading, English keywords, anchor — and each is `" + site
        + "p/<arxiv-id>/s/<anchor>.md`, a few KB instead of the whole rewrite.",
        f"4. Raw Markdown of any paper: `{RAW}/tracks/analysis/<arxiv-id>.md`; of a "
        f"comparison: `{RAW}/tracks/comparison/<slug>.md`. Far lighter than the HTML "
        "page.",
        "",
        f"- Research context the `## 4` parts argue against — pillars, the "
        f"open questions, anti-topics: {src}/tree/main/context",
        f"- In a checkout, `python3 site/query.py --help` answers the same "
        "questions from the repo, standard library only.",
        "",
        "## Pillars",
        "",
    ]
    for k, v in cat["pillars"].items():
        lines.append(f"- {k} — {v['name']}")
    lines += ["", "## Papers", ""]
    for r in cat["papers"]:
        alias = r["alias"]
        name = (f"{alias} — {r['title']}"
                if alias and not r["title"].startswith(alias) else r["title"])
        lines.append(f"- [{name}]({r['source']}): {r['id']} · "
                     f"{', '.join(r['pillars'])} · {r['tagline']}")
    lines += ["", "## Comparisons", ""]
    for x in cat["comparisons"]:
        lines.append(f"- [{x['title']}]({x['source']}): {' vs '.join(x['compares'])} · "
                     f"{x['tagline']}")
    return "\n".join(lines) + "\n"
