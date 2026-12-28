#!/usr/bin/env python3
"""Query the PROBE corpus from a checkout — for an agent, standard library only.

Reads the same records the build publishes as `corpus.json` and the per-paper
`card.json` (`builder/catalog.py`), whole and in one place, so an answer here
and the files on the site agree.
Tab-separated rows under a `# column` header line by default; `--json` prints
one JSON object per line, the same keys on every line of one command.

    python3 site/query.py catalog [--pillar P3] [--decision D9NB]
                                  [--match "지연|latency"]
    python3 site/query.py show <id|alias|comparison slug>
    python3 site/query.py related <id|alias>
    python3 site/query.py outline <id|alias|slug>
    python3 site/query.py section <id|alias|slug> (--act 1-4 | --match "Flow Matching")
    python3 site/query.py decision <D#>
    python3 site/query.py threads <P#>
    python3 site/query.py tracked <P#> [--seeds]
    python3 site/query.py pairs [--with <id|alias>] [--by score|contrast] [--limit 20]
    python3 site/query.py proofread [--by tag|rule|lens|month] [--min 2]
"""

from __future__ import annotations

import argparse
import json
import re
import signal
import subprocess
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from builder import catalog, comparisons, corpus  # noqa: E402
from builder.decisions import harvest_decisions, retired_decisions  # noqa: E402

ACTS = range(1, 5)


def load() -> tuple[dict, dict]:
    global WEIGHTS
    papers, _ = corpus.discover()
    by_id = {p.stem: p for p in papers}
    comps, _ = comparisons.discover(by_id)
    retired = retired_decisions()
    WEIGHTS = corpus.decision_weights(papers, retired)
    cat = catalog.records(papers, comps, harvest_decisions(),
                          corpus.citations(papers), retired)
    return cat, {**by_id, **{x.slug: x for x in comps}}


WEIGHTS: dict[str, float] = {}


def newest_first() -> list:
    papers, _ = corpus.discover()
    return sorted(papers, key=lambda p: p.order_key, reverse=True)


def known_pillar(key: str) -> str:
    pillar = key.upper()
    if pillar not in corpus.PILLAR_NAMES:
        sys.exit(f"query: no pillar {pillar} — {', '.join(corpus.PILLAR_NAMES)}")
    return pillar


def resolve(cat: dict, key: str) -> dict:
    fold = key.casefold()
    for r in cat["papers"]:
        if fold in (r["id"], r["alias"].casefold()):
            return r
    sys.exit(f"query: no rewrite with id or alias {key!r} — `catalog` lists them")


def resolve_doc(cat: dict, key: str) -> dict:
    return next((x for x in cat["comparisons"] if x["slug"] == key), None) or resolve(cat, key)


def load_doc(key: str):
    cat, docs = load()
    r = resolve_doc(cat, key)
    return docs[r.get("id") or r["slug"]]


def name(r: dict) -> str:
    return r["alias"] or r["title"]


def by_weight(codes) -> list[str]:
    return sorted(codes, key=lambda d: (-WEIGHTS.get(d, 0.0), d))


def emit(rows: list[list], as_json: bool, header: list[str]) -> None:
    if rows and header and not as_json:
        print("# " + "\t".join(header))
    for row in rows:
        if as_json:
            print(json.dumps(dict(zip(header, row)), ensure_ascii=False))
        else:
            print("\t".join(" ".join(v) if isinstance(v, list) else str(v) for v in row))


MATCH_FIELDS = ("title", "alias", "tagline", "keywords", "summary")


def cmd_catalog(a) -> None:
    cat, _ = load()
    pillar = a.pillar.upper() if a.pillar else ""
    code = a.decision.upper() if a.decision else ""
    if pillar and pillar not in cat["pillars"]:
        sys.exit(f"query: no pillar {pillar} — {', '.join(cat['pillars'])}")
    if code and code not in cat["decisions"]:
        sys.exit(f"query: no rewrite cites {code}")
    try:
        rx = re.compile(a.match, re.I) if a.match else None
    except re.error as exc:
        sys.exit(f"query: --match is a regular expression: {exc}")

    def hits(r: dict) -> list[str]:
        if not rx:
            return []
        return [f for f in MATCH_FIELDS
                if rx.search(" · ".join(r[f]) if isinstance(r[f], list) else r[f])]

    rows = [(r, fields) for r in cat["papers"]
            if (not pillar or pillar in r["pillars"])
            and (not code or code in r["decisions"] + r["retired_decisions"])
            and ((fields := hits(r)) or not rx)]
    if a.json:
        for r, fields in rows:
            print(json.dumps({**r, "matched": fields} if rx else r, ensure_ascii=False))
        return
    emit([[r["id"], name(r), r["pillars"]] + ([fields] if rx else []) + [r["tagline"]]
          for r, fields in rows],
         False, ["id", "name", "pillars"] + (["matched"] if rx else []) + ["tagline"])


def cmd_show(a) -> None:
    cat, _ = load()
    print(json.dumps(resolve_doc(cat, a.paper), ensure_ascii=False,
                     indent=None if a.json else 1))


def cmd_related(a) -> None:
    cat, docs = load()
    me = resolve(cat, a.paper)
    by_id = {r["id"]: r for r in cat["papers"]}
    # Tie-break must match `corpus.related` and the catalog's `neighbours`.
    near = sorted(
        ((corpus.score(docs[me["id"]], docs[r["id"]], WEIGHTS), r) for r in cat["papers"]
         if r is not me),
        key=lambda t: (t[0], docs[t[1]["id"]].order_key), reverse=True,
    )[:max(a.limit, 0)]
    rows = []
    for s, r in near:
        if not s:
            break
        codes = by_weight(set(me["decisions"]) & set(r["decisions"]))
        axes = [p for p in me["pillars"] if p in r["pillars"]]
        rows.append(["neighbour", r["id"], name(r), f"score {s}: {' '.join(codes + axes)}"])
    for kind in ("cites", "cited_by", "mentions", "mentioned_by"):
        rows += [[kind, i, name(by_id[i]), ""] for i in me[kind]]
    linked = {r["id"] for _, r in near}.union(
        me["cites"], me["cited_by"], me["mentions"], me["mentioned_by"])
    direct, nearby = [], []
    for x in cat["comparisons"]:
        mine = me["id"] in x["compares"]
        for pid, stance in zip(x["compares"], x["stances"]):
            row = [pid, name(by_id[pid]), f"{x['slug']}: {stance}"]
            if mine and pid != me["id"]:
                direct.append(["compared_with", *row])
            elif not mine and pid in linked:
                nearby.append(["nearby_comparison", *row])
    rows += direct + nearby
    emit(rows, a.json, ["relation", "id", "name", "detail"])


def cmd_outline(a) -> None:
    heads = catalog.outline(load_doc(a.paper))
    if a.json:
        emit(heads, True, ["level", "heading"])
        return
    for level, text in heads:
        print(f"{'  ' * (level - 2)}{'#' * level} {text}")


def cmd_section(a) -> None:
    paper = load_doc(a.paper)
    if a.act is not None and a.act not in ACTS:
        sys.exit("query: acts are 1–4 — the problem, the method, the evidence, the pillars")
    text = catalog.section(paper, act=a.act, match=a.match or "")
    if not text:
        heads = "\n".join(f"  {'#' * lv} {t}" for lv, t in catalog.outline(paper))
        sys.exit(f"query: no heading matched {a.match!r}; the headings are:\n{heads}")
    sys.stdout.write(text)


def asks_on(code: str, papers: list) -> list[list]:
    rank = list(corpus.ASK_VERBS)
    asked = [(ask, p) for p in papers for ask in p.asks if ask.code == code and ask.verb in rank]
    asked.sort(key=lambda t: rank.index(t[0].verb))
    return [[p.stem, p.alias or p.title, ask.verb, ask.what, ask.evidence] for ask, p in asked]


def emit_question(question: list[str], heading: str, rows: list[list], as_json: bool) -> None:
    if as_json:
        emit([[*question, *row] for row in rows], True,
             ["decision", "pillar", "title", "id", "name", "verb", "what", "evidence"])
        return
    print(f"# {heading}")
    emit(rows, False, [])


def cmd_decision(a) -> None:
    code = a.code.upper()
    citing = [p for p in newest_first() if code in p.decisions]
    if not citing:
        sys.exit(f"query: no rewrite cites {code}")
    owner, title = harvest_decisions().get(code, (None, ""))
    retired = code in retired_decisions()
    pillar = "retired" if retired or owner is None else f"P{owner}"
    heading = f"{code} (retired — context/MASTER.md)" if retired else f"{code} ({pillar}) {title}"
    rows = asks_on(code, citing)
    recorded = {row[0] for row in rows}
    rows += [[p.stem, p.alias or p.title, "cites", p.tagline, ""]
             for p in citing if p.stem not in recorded]
    emit_question([code, pillar, title], heading, rows, a.json)


def cmd_threads(a) -> None:
    pillar = known_pillar(a.pillar)
    papers = newest_first()
    for code, (owner, title) in harvest_decisions().items():
        if f"P{owner}" == pillar:
            emit_question([code, pillar, title], f"{code} ({pillar}) {title}",
                          asks_on(code, papers), a.json)


def cmd_tracked(a) -> None:
    pillar = known_pillar(a.pillar)
    papers, _ = corpus.discover()
    rows = corpus.tracked(papers).get(pillar, [])
    if a.seeds:
        rows = rows[:corpus.SEEDS]
    emit([[p.stem, p.alias or p.stem, p.generated_at[:10], int(i < corpus.SEEDS),
           p.title, p.tagline] for i, p in enumerate(rows)],
         a.json, ["id", "alias", "generated", "seed", "title", "tagline"])


def cmd_pairs(a) -> None:
    cat, docs = load()
    df = {d: v["rewrites"] for d, v in cat["decisions"].items()
          if not v.get("retired")}
    ranked = sorted(df.values())
    narrow_df = max(3, ranked[len(ranked) // 3]) if ranked else 3
    done = {frozenset(p) for x in cat["comparisons"]
            for p in combinations(x["compares"], 2)}
    papers = cat["papers"]
    if a.with_:
        me = resolve(cat, a.with_)
        pool = [(me, r) for r in papers if r is not me]
    else:
        pool = list(combinations(papers, 2))
    rows = []
    for x, y in pool:
        if frozenset((x["id"], y["id"])) in done:
            continue
        shared = by_weight(set(x["decisions"]) & set(y["decisions"]))
        narrow = [d for d in shared if df[d] <= narrow_df]
        px, py = set(x["pillars"]), set(y["pillars"])
        jaccard = len(px & py) / len(px | py) if px | py else 0.0
        if a.by == "contrast" and not narrow:
            continue
        link = ("cites" if y["id"] in x["cites"] or x["id"] in y["cites"] else
                "mentions" if y["id"] in x["mentions"] or x["id"] in y["mentions"] else "")
        rows.append({
            "score": corpus.score(docs[x["id"]], docs[y["id"]], WEIGHTS),
            "contrast": round(sum(WEIGHTS[d] for d in narrow) * (1 - jaccard), 2),
            "row": [x["id"], name(x), y["id"], name(y)],
            "tail": [[f"{d}({df[d]})" for d in narrow], shared, link,
                     [p for p in x["pillars"] if p in py]],
        })
    first, second = ("score", "contrast") if a.by == "score" else ("contrast", "score")
    rows.sort(key=lambda r: (-r[first], -r[second], r["row"][0], r["row"][2]))
    if not rows and a.by == "contrast":
        sys.exit(f"query: no uncovered pair shares an open-question code cited by "
                 f"{narrow_df} rewrites or fewer — `--by score` ranks the rest")
    emit(
        [r["row"] + [r["score"], r["contrast"]] + r["tail"] for r in rows[:max(a.limit, 0)]],
        a.json, ["a", "a_name", "b", "b_name", "score", "contrast",
                 "narrow_decisions", "shared_decisions", "link", "shared_pillars"],
    )


PAIRS_COLUMNS = """columns:
  score             corpus.score — log(n/df) per shared live open-question code + 1 per shared pillar
  contrast          narrow codes' weight x (1 - pillar Jaccard); 0 when none is narrow
  narrow_decisions  shared codes among the rarest third of live codes, (df) beside each
  shared_decisions  every live code both cite, rarest first
  link              cites | mentions, when one rewrite already reaches the other
  shared_pillars    pillars both are filed under
pairs a comparison already holds are never listed."""


# Parses the `Proofread:` block whose format `.claude/prompts/proofread.txt` step 8 defines.
_LANDS = re.compile(r"^analysis: (?:add|update) (\d{4}\.\d{4,5})\b")
_FIX = re.compile(r"^- ([A-G])/(R\d{1,2}|G\d|§\d(?:-\d+)?)\s+—", re.M)


def cmd_proofread(a) -> None:
    cat, _ = load()
    root = Path(__file__).resolve().parent.parent
    try:
        if subprocess.run(["git", "-C", str(root), "rev-parse", "--is-shallow-repository"],
                          capture_output=True, text=True, timeout=30).stdout.strip() == "true":
            sys.exit("query: the clone is shallow, so the proofread history is not "
                     "in it — run `git fetch --unshallow`")
        out = subprocess.run(
            ["git", "-C", str(root), "log", "--format=%x1e%cs%x1f%s%x1f%b",
             "--grep=^analysis: "],
            capture_output=True, text=True, timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"query: git could not be read ({exc})")

    names = {r["id"]: name(r) for r in cat["papers"]}
    found: dict[str, Counter[str]] = {}
    blocks = 0
    for rec in out.split("\x1e")[1:]:
        day, subject, body = (rec.split("\x1f") + ["", ""])[:3]
        m = _LANDS.match(subject)
        if not m or "\nProofread:" not in "\n" + body:
            continue
        blocks += 1
        for lens, rule in _FIX.findall(body):
            key = {"tag": f"{lens}/{rule}", "rule": rule, "lens": lens,
                   "month": day[:7]}[a.by]
            found.setdefault(key, Counter())[m.group(1)] += 1
    if not blocks:
        sys.exit("query: no `analysis:` commit carries a `Proofread:` block yet")

    rows = sorted(((k, v) for k, v in found.items() if len(v) >= a.min),
                  key=lambda kv: (-len(kv[1]), -kv[1].total(), kv[0]))
    if a.by == "month":
        rows.sort()
    emit([[k, len(v), v.total(), sorted(names.get(i, i) for i in v)]
          for k, v in rows],
         a.json, [a.by, "rewrites", "fixes", "papers"])


def main() -> int:
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="\n".join(__doc__.split("\n")[7:]))
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="one JSON object per line")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def command(cmd: str, run, text: str, **options) -> argparse.ArgumentParser:
        p = sub.add_parser(cmd, help=text, parents=[common], **options)
        p.set_defaults(run=run)
        return p

    p = command("catalog", cmd_catalog, "one row per paper, optionally filtered")
    p.add_argument("--pillar")
    p.add_argument("--decision")
    p.add_argument("--match", help="regex over title, alias, tagline, keywords, summary")
    p = command("show", cmd_show, "one paper's or comparison's full record")
    p.add_argument("paper")
    p = command("related", cmd_related, "every relation a paper has, by kind")
    p.add_argument("paper")
    p.add_argument("--limit", type=int, default=8, help="rows of neighbour")
    p = command("outline", cmd_outline, "a rewrite's or comparison's headings")
    p.add_argument("paper")
    p = command("section", cmd_section, "parts of a rewrite's or comparison's body")
    p.add_argument("paper")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--act", type=int, help="the numbered part, 1–4")
    g.add_argument("--match", help="a substring of any H2–H4 heading; every hit prints")
    p = command("decision", cmd_decision,
                "an open question: what each paper does to it, then the rewrites that only cite it")
    p.add_argument("code")
    p = command("threads", cmd_threads, "a pillar's questions, each with what every rewrite does to it")
    p.add_argument("pillar")
    p = command("tracked", cmd_tracked, "a pillar's tracked rewrites, newest first; the first are its seeds")
    p.add_argument("pillar")
    p.add_argument("--seeds", action="store_true", help="the seeds alone")
    p = command("pairs", cmd_pairs, "paper pairs no comparison covers yet", epilog=PAIRS_COLUMNS,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--with", dest="with_", metavar="PAPER")
    p.add_argument("--by", choices=("score", "contrast"), default="score")
    p.add_argument("--limit", type=int, default=20)
    p = command("proofread", cmd_proofread, "kinds of fix /proofread keeps making, from git log")
    p.add_argument("--by", choices=("tag", "rule", "lens", "month"), default="tag",
                   help="tag is lens/rule together, month the one the commit landed in")
    p.add_argument("--min", type=int, default=1, help="rewrites a kind is found in")
    a = ap.parse_args()

    a.run(a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
