from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html import escape

from .corpus import _ARXIV_IN_BODY, Paper

RAIL, TEXT = "rail", "text"
OUTSIDE = "outside"
_NEW_TAB = ' target="_blank" rel="noopener noreferrer"'

_FENCE = re.compile(r"^```probe-lineage\n(.*?)\n```", re.S | re.M)
_ABS = re.compile(r"arxiv\.org/abs/(\d{4}\.\d{4,5})")


@dataclass(frozen=True)
class Node:
    id: str
    name: str
    lane: str
    paper: Paper | None = None


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    up: dict[str, dict[str, str]] = field(default_factory=dict)
    down: dict[str, dict[str, str]] = field(default_factory=dict)

    def link(self, a: str, b: str, kind: str) -> None:
        parent, child = sorted((a, b))
        if self.up.setdefault(child, {}).get(parent) == RAIL:
            return
        self.up[child][parent] = kind
        self.down.setdefault(parent, {})[child] = kind

    def parents(self, nid: str) -> list[str]:
        return sorted(p for p in self.up.get(nid, {}) if p in self.nodes)

    def children(self, nid: str) -> list[str]:
        return sorted(c for c in self.down.get(nid, {}) if c in self.nodes)


def _rail_items(body: str) -> list[tuple[str, str]]:
    out = []
    for block in _FENCE.findall(body):
        try:
            items = json.loads(block).get("items", [])
        except (ValueError, AttributeError):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            m = _ABS.search(str(item.get("link", "")))
            if m:
                name = str(item.get("what", "")).split(" — ")[0].strip()
                out.append((m.group(1), name))
    return out


def build(papers: list[Paper], name) -> Graph:
    g = Graph()
    for p in papers:
        g.nodes[p.stem] = Node(p.stem, name(p), p.primary, p)
    for p in papers:
        railed = set()
        for aid, what in _rail_items(p.body):
            if aid == p.stem:
                continue
            railed.add(aid)
            if aid not in g.nodes and what:
                g.nodes[aid] = Node(aid, what, OUTSIDE)
            g.link(aid, p.stem, RAIL)
        for aid in set(_ARXIV_IN_BODY.findall(p.body)) - railed - {p.stem}:
            g.link(aid, p.stem, TEXT)
    return g


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _curve(a: tuple[float, float], b: tuple[float, float]) -> str:
    dx = b[0] - a[0]
    return (f"M{a[0]} {a[1]}C{a[0] + dx * .5:.1f} {a[1]} "
            f"{b[0] - dx * .5:.1f} {b[1]} {b[0]} {b[1]}")


NEAR_W, NEAR_ROW, NEAR_TOP = 640, 22, 34
NEAR_L, NEAR_C, NEAR_R = 232, 320, 408
NEAR_LABEL = 30


def near_svg(g: Graph, nid: str, href) -> str:
    parents, children = g.parents(nid), g.children(nid)
    if not parents and not children:
        return ""
    rows = max(len(parents), len(children))
    height = NEAR_TOP + rows * NEAR_ROW + 14
    mid = NEAR_TOP + rows * NEAR_ROW / 2

    def ys(n: int) -> list[float]:
        first = mid - (n - 1) * NEAR_ROW / 2
        return [first + i * NEAR_ROW for i in range(n)]

    def node(other: str, x: float, y: float, left: bool) -> str:
        n = g.nodes[other]
        outside = n.paper is None
        tx, anchor = (x - 9, "end") if left else (x + 9, "start")
        return (
            f'<a class="near-node{" is-out" if outside else ""}" href="{escape(href(n))}" '
            f'data-lane="{n.lane}"'
            f'{_NEW_TAB if outside else ""}>'
            f'<title>{escape(n.name)} · {other}</title>'
            f'<circle cx="{x}" cy="{y}" r="4"/>'
            f'<text x="{tx}" y="{y + 4}" text-anchor="{anchor}">'
            f'{escape(_clip(n.name, NEAR_LABEL))}</text></a>')

    me = g.nodes[nid]
    out = [f'<svg class="near-svg" width="{NEAR_W}" height="{height:.0f}" '
           f'viewBox="0 0 {NEAR_W} {height:.0f}" role="img" '
           f'aria-label="{escape(me.name)} 의 선행 {len(parents)}편과 '
           f'후속 {len(children)}편">',
           f'<text class="near-head" x="{NEAR_L}" y="16" text-anchor="end">'
           f'선행 {len(parents)}</text>',
           f'<text class="near-head" x="{NEAR_R}" y="16">후속 {len(children)}</text>']
    edges, dots = "", ""
    for others, x, kinds in ((parents, NEAR_L, g.up), (children, NEAR_R, g.down)):
        for other, y in zip(others, ys(len(others))):
            left = x == NEAR_L
            ends = ((x, y), (NEAR_C, mid)) if left else ((NEAR_C, mid), (x, y))
            text = " is-text" if kinds[nid][other] == TEXT else ""
            edges += f'<path class="near-edge{text}" d="{_curve(*ends)}"/>'
            dots += node(other, x, y, left)
    out += [edges, dots]
    out.append(f'<g class="near-me" data-lane="{me.lane}">'
               f'<circle cx="{NEAR_C}" cy="{mid}" r="7"/></g></svg>')
    return "".join(out)
