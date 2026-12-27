from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import groupby, zip_longest

from . import components as c
from .mdext import probefence

STANZA_MIN, STANZA_MAX = 8, 10
CHARS_MIN, CHARS_MAX = 750, 1350

RAIL_MIN, RAIL_MAX = 5, 7

SPINE = ["probe-hub", "prose", "probe-rail"]
MOVES = ("문제", "방법", "결과", "한계")

_FENCE = re.compile(r"^```(probe-[a-z]+)[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
_SPACE = re.compile(r"\s")
_DREF = re.compile(r"(?<![A-Za-z0-9_])D\d[A-Z]{2}(?![A-Za-z0-9])")
_CONTEXT = re.compile(r"\bcontext/[A-Za-z0-9_]+\.md")
_LISTY = re.compile(r"^\s*(?:[-*+•]\s|\d+[.)]\s|#{1,6}\s|>\s)")
_MOVE = re.compile(r"^\[([^\]\s]{1,4})\]\s+")


@dataclass
class Glance:
    hub: dict = field(default_factory=dict)
    narrative: list[str] = field(default_factory=list)   # stanzas, tags stripped
    moves: list[tuple[str, int]] = field(default_factory=list)  # (name, first stanza)
    rail: list[dict] = field(default_factory=list)


def parse(source: str) -> tuple[Glance, list[str]]:
    problems: list[str] = []
    kinds: list[str] = []
    prose: list[str] = []
    payloads: dict[str, list[dict]] = {}
    chunks = _FENCE.split(source)
    for text, kind, raw in zip_longest(chunks[::3], chunks[1::3], chunks[2::3]):
        if text.strip():
            kinds.append("prose")
            prose.append(text.strip())
        if kind:
            kinds.append(kind)
            try:
                payloads.setdefault(kind, []).append(probefence.parse(kind, raw))
            except probefence.FenceError as exc:
                problems.append(f"glance: {exc}")

    problems += [f"glance: ```{kind} does not belong on this surface — the glance "
                 f"is probe-hub, prose and probe-rail (G2)"
                 for kind in kinds if kind not in SPINE]
    shape = [kind for kind, _ in groupby(k for k in kinds if k in SPINE)]
    if shape != SPINE:
        problems.append("glance: the spine is 중심 주장 카드 → 내러티브 → 팩트 레일 "
                        f"(G2) — got {' → '.join(shape) or 'nothing'}")
    hub, found = _hub(payloads.get("probe-hub", []))
    problems += found
    narrative, moves, found = _narrative(prose)
    problems += found
    rail, found = _rail(payloads.get("probe-rail", []))
    problems += found + _check_our_view(source)
    return Glance(hub, narrative, moves, rail), problems


def _hub(cards: list[dict]) -> tuple[dict, list[str]]:
    if len(cards) != 1:
        return {}, [f"glance: expected exactly one ```probe-hub, got {len(cards)} (G3)"]
    hub = cards[0]
    problems = []
    for key in ("thesis", "line"):
        if not str(hub.get(key, "")).strip():
            problems.append(f"glance: probe-hub is missing `{key}` (G3)")
    facts = hub.get("facts") or []
    if not isinstance(facts, list) or not 2 <= len(facts) <= 4:
        problems.append(
            f"glance: probe-hub `facts` must be 2–4 numbers the paper states — got "
            f"{len(facts) if isinstance(facts, list) else type(facts).__name__} (G3)"
        )
    else:
        for fact in facts:
            if not isinstance(fact, dict) or not fact.get("k") or not fact.get("v"):
                problems.append(f"glance: probe-hub fact needs `k` and `v` (got {fact!r})")
    return hub, problems


def _narrative(prose: list[str]) -> tuple[list[str], list[tuple[str, int]], list[str]]:
    if not prose:
        return [], [], ["glance: no narrative between the hub card and the rail (G4)"]
    text = "\n\n".join(prose)
    stanzas = [s.strip() for s in re.split(r"\n\s*\n", text) if s.strip()]
    moves, stanzas, problems = _moves(stanzas)
    text = "\n\n".join(stanzas)
    if not STANZA_MIN <= len(stanzas) <= STANZA_MAX:
        problems.append(
            f"glance: the narrative is {len(stanzas)} 연 — G4 asks for "
            f"{STANZA_MIN}–{STANZA_MAX}, one move per stanza"
        )
    size = len(_SPACE.sub("", text))
    if not CHARS_MIN <= size <= CHARS_MAX:
        problems.append(
            f"glance: the narrative is {size} chars — G4's band is "
            f"{CHARS_MIN}–{CHARS_MAX} (printed target 900–1,100). "
            f"{'Under it this is the summary again' if size < CHARS_MIN else 'Over it this is the body again'}"
        )
    listy = [s.splitlines()[0][:40] for s in stanzas if _LISTY.search(s)]
    if listy:
        problems.append(
            "glance: the narrative uses bullets, a heading or a quote "
            f"({', '.join(repr(x) for x in listy[:3])}) — G4 is flowing prose, and "
            f"a list here is a summary wearing prose clothes"
        )
    return stanzas, moves, problems


def _moves(stanzas: list[str]) -> tuple[list[tuple[str, int]], list[str], list[str]]:
    moves, plain = [], []
    for i, stanza in enumerate(stanzas):
        m = _MOVE.match(stanza)
        if m:
            moves.append((m.group(1), i))
            stanza = stanza[m.end():]
        plain.append(stanza)
    names = [name for name, _ in moves]
    problems = []
    if names != list(MOVES):
        problems.append(
            f"glance: the narrative's moves are {' → '.join(names) or 'untagged'} — "
            f"G4 asks for {' → '.join(f'[{m}]' for m in MOVES)}, each tag opening "
            f"the stanza its move starts on"
        )
    elif moves[0][1] != 0:
        problems.append("glance: the narrative must open on its [문제] stanza (G4)")
    elif moves[-1][1] < len(stanzas) - 2:
        problems.append(
            "glance: [한계] starts more than two stanzas before the end — G4 closes "
            "on the author-stated limits, not on a section of them"
        )
    return (moves if not problems else []), plain, problems


def _rail(rails: list[dict]) -> tuple[list[dict], list[str]]:
    if len(rails) != 1:
        return [], [f"glance: expected exactly one ```probe-rail, got {len(rails)} (G5)"]
    items = rails[0].get("items")
    if not isinstance(items, list) or not RAIL_MIN <= len(items) <= RAIL_MAX:
        return [], [
            f"glance: probe-rail carries "
            f"{len(items) if isinstance(items, list) else type(items).__name__} items — "
            f"G5 asks for {RAIL_MIN}–{RAIL_MAX}, keyed by the questions the "
            f"narrative raises"
        ]
    problems = [
        f"glance: rail item needs `k` and `v` (got {item!r})"
        for item in items
        if not isinstance(item, dict) or not item.get("k") or not item.get("v")
    ]
    return items, problems


def _check_our_view(source: str) -> list[str]:
    problems = []
    refs = sorted(set(_DREF.findall(source)))
    if refs:
        problems.append(
            f"glance: our open questions appear here ({', '.join(refs)}) — G6 keeps "
            f"this surface to the paper. Our view is act 4 of the body"
        )
    if _CONTEXT.search(source):
        problems.append("glance: a `context/` reference appears here — G6 forbids it")
    return problems


def render(model: Glance, renderer, katex, figure_urls: dict[str, str]) -> str:
    if not model or not model.hub:
        return ""
    md = renderer.inline
    esc = c.esc

    facts = "".join(
        f'<div class="gh-fact"><span class="gh-k">{esc(f.get("k", ""))}</span>'
        f'<span class="gh-v">{c.glue_units(esc(f.get("v", "")))}</span></div>'
        for f in model.hub.get("facts", []) if isinstance(f, dict)
    )
    url = figure_urls.get(str(model.hub.get("figure")).strip())
    fig = _figure(url, esc(model.hub.get("caption") or "")) if url else ""
    hub = (
        '<section class="g-hub">'
        + c.card_head("주장")
        + '<div class="gh-text">'
        f'<h2 class="gh-thesis">{md(str(model.hub.get("thesis", "")))}</h2>'
        f'<p class="gh-line">{md(str(model.hub.get("line", "")))}</p>'
        f'<div class="gh-facts">{facts}</div></div>'
        + fig
        + "</section>"
    )

    stanzas = _render_moves(model, md)
    rail = "".join(
        f'<div class="g-rail-item"><span class="gr-k">{esc(i.get("k", ""))}</span>'
        f'<p class="gr-v">{md(str(i.get("v", "")))}</p>'
        + (f'<p class="gr-n">{md(str(i["note"]))}</p>' if i.get("note") else "")
        + "</div>"
        for i in model.rail if isinstance(i, dict)
    )
    narrative = (
        '<section class="g-narr">'
        f'<div class="g-narr-h">{c.card_head("이야기")}</div>'
        f'<div class="g-narr-body">{stanzas}</div>'
        f'<aside class="g-rail">{rail}</aside>'
        "</section>"
    )

    return f'<div class="glance">{hub}{narrative}</div>'


def _render_moves(model: Glance, md) -> str:
    para = lambda s: f"<p>{_lead(md(s))}</p>"
    if not model.moves:
        return "".join(para(s) for s in model.narrative)
    out = []
    bounds = [i for _, i in model.moves] + [len(model.narrative)]
    for k, (name, start) in enumerate(model.moves):
        body = "".join(para(s) for s in model.narrative[start:bounds[k + 1]])
        out.append(
            f'<section class="gn-move" data-move="{k + 1}">'
            f'<span class="gn-mark">{c.esc(name)}</span>'
            f'<div class="gn-st">{body}</div></section>'
        )
    return "".join(out)


_TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(/?)>")
_VOID = {"br", "img", "wbr", "hr", "input", "col", "source"}
_STOP = re.compile(r"[.?!](?=\s)")
_LAST = re.compile(r"[.?!](?=\s|$)")


def _lead(html: str) -> str:
    depth, pos = 0, 0
    for m in list(_TAG.finditer(html)) + [None]:
        end = m.start() if m else len(html)
        if depth == 0:
            hit = (_LAST if m is None else _STOP).search(html, pos, end)
            if hit:
                cut = hit.end()
                return f'<span class="gn-lead">{html[:cut]}</span>{html[cut:]}'
        if m is None:
            break
        if m.group(2).lower() not in _VOID and not m.group(3):
            depth = max(0, depth + (-1 if m.group(1) else 1))
        pos = m.end()
    return html


def _figure(url: str, cap: str) -> str:
    return (
        f'<div class="gh-fig"><a href="{c.esc(url)}" target="_blank" rel="noopener noreferrer" '
        'title="원본 크기로 보기">'
        f'<figure class="fig"><img src="{c.esc(url)}" alt="{cap}" '
        f'loading="lazy" decoding="async" referrerpolicy="no-referrer">'
        + (f"<figcaption>{cap}</figcaption>" if cap else "")
        + "</figure></a></div>"
    )
