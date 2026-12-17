"""The masthead scenes: sheets of paper laid in a pile, a red pen through them.

Every scene is the same three things. A pile of sheets is the corpus as it
arrives — code, prose, tables, grids, all abstract, never a real paper's
content. A gray pencil line enters from the left, under the masthead's
title, and turns into the red pen when it reaches the pile: the reader's
attention, which circles what matters and ticks what is done. What the pen
does there is what the list does.

Everything is seeded, so a masthead draws the same scene on every build.
Colour is never written here. Each shape carries a class (`q0`–`q4`, `g`,
`pen` …) and `site.css` paints the classes from the palette's own tokens, so
four palettes in two themes come out of one markup.
"""

from __future__ import annotations

import math
import random

# The fills a sheet takes: five paper tones and the front sheet.
PAPERS = ("q0", "q1", "q2", "q3", "q4")
FRONT = "qf"


def _n(v: float) -> str:
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def _catmull(pts) -> str:
    d = f"M{_n(pts[0][0])} {_n(pts[0][1])}"
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else pts[i + 1]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += (f" C{_n(c1[0])} {_n(c1[1])} {_n(c2[0])} {_n(c2[1])}"
              f" {_n(p2[0])} {_n(p2[1])}")
    return d


def _rot(px, py, cx, cy, deg):
    a = math.radians(deg)
    dx, dy = px - cx, py - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


class Sheet:
    """One sheet: its box before rotation, and where its content bars landed.

    `bars` holds the world-space centre and width of every bar drawn on it, so
    a pen mark can aim at a line of the sheet after it has been turned.
    """

    def __init__(self, x, y, w, h, deg=0.0):
        self.x, self.y, self.w, self.h, self.deg = x, y, w, h, deg
        self.bars: list[tuple[float, float, float]] = []

    @property
    def c(self):
        return (self.x + self.w / 2, self.y + self.h / 2)

    def world(self, px, py):
        return _rot(px, py, *self.c, self.deg)


def _brace(x, y, fs, cls, close=False):
    """A `{` or `}` drawn as a stroke, so no font is involved anywhere."""
    s = -1 if close else 1
    k = fs * .5
    d = (f"M{_n(x + s * .45 * k)} {_n(y)} q{_n(-s * .25 * k)} 0 {_n(-s * .25 * k)} {_n(.2 * fs)}"
         f" v{_n(.18 * fs)} q0 {_n(.12 * fs)} {_n(-s * .2 * k)} {_n(.12 * fs)}"
         f" q{_n(s * .2 * k)} 0 {_n(s * .2 * k)} {_n(.12 * fs)} v{_n(.18 * fs)}"
         f" q0 {_n(.2 * fs)} {_n(s * .25 * k)} {_n(.2 * fs)}")
    return (f'<path class="{cls}" d="{d}" fill="none" stroke-width="{_n(max(.7, fs * .09))}" '
            'stroke-linecap="round"/>')


def _content(s: Sheet, kind, rnd, out, focus=False, edits=0):
    """What is printed on a sheet. The draws from `rnd` do not depend on
    `edits`, so a sheet with red bars lays the same lines as one without.

    Bars of one colour on one sheet are one path — a round-capped stroke per
    bar — so a pile of thirty sheets stays a few kilobytes."""
    x, y, w, h = s.x, s.y, s.w, s.h
    u = max(2.0, min(5.0, min(w, h) / 34))
    pad = max(6, w * .08)
    if kind == "code":
        fs = max(7, min(16, u * 3.2))
        tone = "ks" if focus else "gs"
        out.append(_brace(x + pad, y + pad, fs * .9, tone))
        yy = y + pad + fs * 1.5
        bh, gap = u * .8, u * 2.3
        runs = {"ks": "", "gs": "", "rs": ""}
        while yy < y + h - pad - fs * 1.3:
            ind = rnd.choice([0, 1, 1, 1, 2]) * u * 2.6 + fs * .5
            xx = x + pad + ind
            for k in range(rnd.choice([1, 1, 2])):
                bw = (w - pad * 2 - ind) * rnd.uniform(.15, .55 if k == 0 else .3)
                if xx + bw > x + w - pad:
                    break
                cls = "ks" if focus and rnd.random() < .7 else "gs"
                if rnd.random() < .22 and edits:
                    cls = "rs"
                    edits -= 1
                c = bh / 2
                runs[cls] += f"M{_n(xx + c)} {_n(yy + c)}h{_n(max(.1, bw - bh))}"
                s.bars.append((*s.world(xx + bw / 2, yy + bh / 2), bw))
                xx += bw + u * 1.4
            yy += gap
        for cls, d in runs.items():
            if d:
                op = ' stroke-opacity=".75"' if cls == "gs" else ""
                out.append(f'<path class="{cls}" d="{d}" stroke-width="{_n(bh)}" '
                           f'stroke-linecap="round"{op}/>')
        out.append(_brace(x + pad, min(yy, y + h - pad - fs * .9), fs * .9, tone, close=True))
    elif kind == "text":
        yy = y + pad
        bh, gap = max(.8, u * .38), u * 1.5
        d = ""
        while yy < y + h - pad:
            bw = (w - pad * 2) * (rnd.uniform(.35, .8) if rnd.random() < .18 else rnd.uniform(.85, 1))
            d += f"M{_n(x + pad)} {_n(yy + bh / 2)}h{_n(bw)}"
            s.bars.append((*s.world(x + pad + bw / 2, yy), bw))
            yy += gap
        if d:
            out.append(f'<path class="fs" d="{d}" stroke-width="{_n(bh)}"/>')
    elif kind == "grid":
        # Registration crosses on a square step, drawn as dashed rows and
        # columns whose dashes meet at the crossings.
        step = u * 5
        cols = int((w - pad * 2) // step) + 1
        rows = int((h - pad * 2) // step) + 1
        d = "".join(f"M{_n(x + pad - 1.6)} {_n(y + pad + r * step)}h{_n((cols - 1) * step + 3.2)}"
                    for r in range(rows))
        d += "".join(f"M{_n(x + pad + c * step)} {_n(y + pad - 1.6)}v{_n((rows - 1) * step + 3.2)}"
                     for c in range(cols))
        rnd.random()
        out.append(f'<path class="gs" d="{d}" stroke-width=".6" '
                   f'stroke-dasharray="3.2 {_n(step - 3.2)}"/>')
    elif kind == "table":
        yy = y + pad
        out.append(f'<rect class="g" x="{_n(x + pad)}" y="{_n(yy)}" width="{_n(w - pad * 2)}" '
                   f'height="{_n(u * 1.1)}" opacity=".6"/>')
        yy += u * 3
        cols = rnd.choice([3, 4])
        cw = (w - pad * 2) / cols
        cells = rules = ""
        while yy < y + h - pad:
            for col in range(cols):
                bw = cw * rnd.uniform(.3, .75)
                cells += f"M{_n(x + pad + col * cw)} {_n(yy + u * .275)}h{_n(bw)}"
            rules += f"M{_n(x + pad)} {_n(yy + u * 1.3)}h{_n(w - pad * 2)}"
            s.bars.append((*s.world(x + w / 2, yy), w - pad * 2))
            yy += u * 2.4
        if cells:
            out.append(f'<path class="fs" d="{cells}" stroke-width="{_n(u * .55)}"/>')
            out.append(f'<path class="fs" d="{rules}" stroke-width=".4" stroke-dasharray="1 2"/>')
    elif kind == "dots":
        # Rows of dots: a zero-length dash with a round cap is a dot.
        yy = y + pad
        d = ""
        while yy < y + h - pad:
            d += f"M{_n(x + pad)} {_n(yy)}h{_n(w - pad * 2)}"
            yy += u * rnd.choice([3, 4, 6])
        if d:
            out.append(f'<path class="gs" d="{d}" stroke-width="1.1" stroke-linecap="round" '
                       f'stroke-dasharray="0 {_n(u * 1.6)}"/>')


def _poly(s: Sheet, rnd) -> str:
    """The sheet's outline — a rectangle whose corners and edges wander a
    little, so a pile reads as torn and handled rather than ruled."""
    def j(a=1.2):
        return rnd.uniform(-a, a)
    x, y, w, h = s.x, s.y, s.w, s.h
    pts = [(x + j(), y + j()), (x + w * .45 + j(), y + j(.6)), (x + w + j(), y + j()),
           (x + w + j(.6), y + h * .55 + j()), (x + w + j(), y + h + j()),
           (x + w * .5 + j(), y + h + j(.6)), (x + j(), y + h + j()), (x + j(.6), y + h * .4 + j())]
    return "M" + " L".join(f"{_n(a)} {_n(b)}" for a, b in pts) + "Z"


def sheet(s: Sheet, rnd, kind, fill, focus=False, edits=0, extra="") -> str:
    """One sheet with its shadow and its content, turned about its centre."""
    out: list[str] = []
    cx, cy = s.c
    path = _poly(s, rnd)
    out.append(f'<g transform="rotate({_n(s.deg)} {_n(cx)} {_n(cy)})"{extra}>')
    out.append(f'<path class="sd" d="{path}" transform="translate(1.4 2)"/>')
    out.append(f'<path class="pa {fill}" d="{path}" stroke-width=".6"/>')
    _content(s, kind, rnd, out, focus, edits)
    out.append("</g>")
    return "".join(out)


# ── The pen ─────────────────────────────────────────────────────────────────
def thread(way, seed=1) -> str:
    """A path through waypoints: `('p', x, y)` passes a point, and
    `('loop', cx, cy, rx, ry[, frac])` goes round an ellipse from its bottom,
    `frac` of a turn — the lasso the pen throws round what it picks."""
    rnd = random.Random(seed)
    pts = []
    for wp in way:
        if wp[0] == "p":
            pts.append((wp[1], wp[2]))
        else:
            _, cx, cy, rx, ry = wp[:5]
            frac = wp[5] if len(wp) > 5 else .9
            k = 11
            for j in range(k + 1):
                th = math.pi / 2 - 2 * math.pi * frac * j / k
                pts.append((cx + rx * math.cos(th) + rnd.uniform(-.8, .8),
                            cy + ry * math.sin(th) + rnd.uniform(-.8, .8)))
    return _catmull(pts)


def ring(cx, cy, rx, ry, seed=1, deg=-6) -> str:
    """A hand-drawn ellipse: a little more than one turn, opening as it goes."""
    rnd = random.Random(seed)
    start = rnd.uniform(0, 2 * math.pi)
    pts = []
    k = 16
    for j in range(k + 1):
        th = start + 2 * math.pi * 1.13 * j / k
        g = 1 + .1 * j / k + rnd.uniform(-.03, .03)
        pts.append(_rot(cx + rx * g * math.cos(th), cy + ry * g * math.sin(th), cx, cy, deg))
    return _catmull(pts)


def pen(d, w=2.0, cls="pen", extra="") -> str:
    """A red stroke. `pathLength="1"` is what lets one keyframe draw any of
    them on: `pen` is the thread, `pen2` the marks it leaves after, and
    `pdash` a dotted mark, which keeps its own dashes and fades in instead."""
    return (f'<path class="{cls}" d="{d}" pathLength="1" fill="none" stroke-width="{_n(w)}" '
            f'stroke-linecap="round" stroke-linejoin="round"{extra}/>')


def pencil(d, w=1.0) -> str:
    return (f'<path class="pc" d="{d}" fill="none" stroke-width="{_n(w)}" '
            'stroke-linecap="round" opacity=".9"/>')


def check(x, y, s, cls="ck") -> str:
    """The green tick with its two rules under it — done, and signed off."""
    return (f'<g class="{cls}" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="M{_n(x)} {_n(y)} l{_n(5 * s)} {_n(5.5 * s)} l{_n(12 * s)} {_n(-14 * s)}" '
            f'stroke-width="{_n(2.6 * s)}"/>'
            f'<path d="M{_n(x - 6 * s)} {_n(y + 12 * s)} h{_n(30 * s)}" stroke-width="{_n(1.6 * s)}"/>'
            f'<path d="M{_n(x - 6 * s)} {_n(y + 16 * s)} h{_n(30 * s)}" stroke-width="{_n(1.2 * s)}" '
            'stroke-dasharray="1.5 3"/></g>')


def dot(x, y, r=2.4) -> str:
    return f'<circle class="dot" cx="{_n(x)}" cy="{_n(y)}" r="{_n(r)}"/>'


def plus(x, y, k, w=.9) -> str:
    return (f'<path class="gs" d="M{_n(x - k)} {_n(y)}h{_n(2 * k)}M{_n(x)} {_n(y - k)}v{_n(2 * k)}" '
            f'stroke-width="{_n(w)}"/>')


def _bar(x, y, w, cls, h=2.2, op=1.0) -> str:
    o = "" if op == 1 else f' opacity="{op:g}"'
    return f'<rect class="{cls}" x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(h / 2)}"{o}/>'


def wrap(w, h, uid, paper, ink, *, fade=None, cls="il") -> str:
    """The `<svg>` around a drawing: `paper` under the grain, `ink` over it.

    `fade=(x0, x1)` fades the paper in from the left between the two x's, so
    the pile thins out under the words a card sets on its left. The ink is
    never faded: the pencil is what enters there. Ids carry `uid`, so two
    drawings on one page never resolve each other's filter or mask. Sliced
    from the right, so a narrower card loses the pile's thin left edge first.
    """
    defs = (f'<filter id="{uid}g" x="0" y="0" width="100%" height="100%">'
            '<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7" result="n"/>'
            '<feColorMatrix in="n" type="matrix" values="0 0 0 0 .35 0 0 0 0 .3 0 0 0 0 .25 0 0 0 -.6 .27" result="a"/>'
            '<feComposite in="a" in2="SourceGraphic" operator="in" result="t"/>'
            '<feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="t"/></feMerge></filter>')
    paper = f'<g class="gr" filter="url(#{uid}g)">{paper}</g>'
    if fade:
        defs += (f'<linearGradient id="{uid}f" x1="0" x2="{w}" y1="0" y2="0" gradientUnits="userSpaceOnUse">'
                 f'<stop offset="{fade[0] / w:.3f}" stop-color="#fff" stop-opacity="0"/>'
                 f'<stop offset="{fade[1] / w:.3f}" stop-color="#fff"/></linearGradient>'
                 f'<mask id="{uid}m"><rect width="{w}" height="{h}" fill="url(#{uid}f)"/></mask>')
        paper = f'<g mask="url(#{uid}m)">{paper}</g>'
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="xMaxYMid slice" '
            f'focusable="false" aria-hidden="true"><defs>{defs}</defs>{paper}{ink}</svg>')


# ── Mastheads: one frame, one scene per list ───────────────────────────────
# Every scene shares the frame: 1200 × 108, the pile fading in from x 500,
# the pencil entering from under the title and becoming the pen at `_ENTRY`.
# What each scene does with the pen after that is what its list does.
MW, MH = 1200, 108
_ENTRY = (610, 76)


def _entry() -> str:
    return pencil(thread([("p", 470, 92), ("p", 520, 86), ("loop", 560, 80, 14, 10, .92),
                          ("p", *_ENTRY)], 2), 1)


def _clutter(rnd, k, box, size=(30, 60), op=.7, kinds=("text", "table", "grid")) -> str:
    x0, y0, x1, y1 = box
    out = ""
    for _ in range(k):
        w = rnd.uniform(*size)
        s = Sheet(rnd.uniform(x0, x1) - w / 2, rnd.uniform(y0, y1) - w * .6, w,
                  w * rnd.uniform(.9, 1.4), rnd.uniform(-6, 6))
        out += sheet(s, rnd, rnd.choice(kinds), rnd.choice(PAPERS), extra=f' opacity="{op:g}"')
    return out


def _scene_scout():
    """탐색 — a flood of small sheets, and three lassoed out of it."""
    rnd = random.Random(31)
    sh = ""
    for _ in range(70):
        w = rnd.uniform(18, 34)
        x = rnd.uniform(560, 1215)
        y = rnd.uniform(-20, 112) + (x - 900) * -.04
        s = Sheet(x - w / 2, y - w * .65, w, w * rnd.uniform(1.15, 1.45), rnd.uniform(-16, 16))
        sh += sheet(s, rnd, rnd.choice(["text", "text", "table", "dots"]), rnd.choice(PAPERS),
                    extra=f' opacity="{rnd.uniform(.55, .9):.2f}"')
    picks = []
    for cx, cy, deg in [(745, 46, -5), (905, 62, 4), (1065, 40, -3)]:
        s = Sheet(cx - 21, cy - 27, 42, 54, deg)
        sh += sheet(s, rnd, "code", FRONT, focus=True)
        picks.append(s)
    ink = _entry()
    way = [("p", *_ENTRY), ("p", 660, 82)]
    for s in picks:
        cx, cy = s.c
        way += [("p", cx - 40, cy + 34), ("loop", cx, cy + 2, 32, 38, .97)]
    way += [("p", 1140, 70), ("p", 1215, 54)]
    ink += pen(thread(way, 3), 1.6)
    for s in picks:
        cx, cy = s.c
        ink += dot(cx + 24, cy - 30, 2.2)
    return sh, ink


def _scene_analysis(uid):
    """분석 — one dense original opened out into a spread, its lines marked."""
    rnd = random.Random(41)
    sh = _clutter(rnd, 7, (580, 0, 760, 108), (28, 52), .6)
    sh += sheet(Sheet(650, 16, 80, 86, -5), rnd, "text", "q2")
    for (ax, ay), (bx, by) in [((728, 18), (842, 8)), ((732, 100), (842, 102))]:
        sh += f'<path class="gs" d="M{ax} {ay} L{bx} {by}" stroke-width=".7" stroke-dasharray="2 3"/>'
    L = Sheet(842, 8, 112, 94)
    R = Sheet(954, 8, 112, 94)
    for s in (L, R):
        sh += sheet(s, rnd, "code", FRONT, focus=True, edits=2 if s is R else 0)
    sh += (f'<linearGradient id="{uid}gut"><stop offset="0" stop-color="#000" stop-opacity="0"/>'
           '<stop offset=".5" stop-color="#000" stop-opacity=".12"/>'
           '<stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient>'
           f'<rect x="948" y="8" width="12" height="94" fill="url(#{uid}gut)" opacity=".5"/>')
    slip = Sheet(1070, 50, 58, 40, 6)
    sh += sheet(slip, rnd, "text", FRONT)
    sh += (f'<path class="ks" d="M{_n(slip.x + 6)} {_n(slip.y + 4)} v32" stroke-width="2.2" '
           f'transform="rotate(6 {_n(slip.c[0])} {_n(slip.c[1])})"/>')
    ink = _entry()
    ink += pen(thread([("p", *_ENTRY), ("p", 650, 86), ("loop", 690, 58, 26, 34), ("p", 760, 50),
                       ("p", 812, 56), ("p", 836, 60)], 3), 1.6)
    for b in L.bars[1:6:2]:
        ink += pen(f"M{_n(b[0] - b[2] / 2 - 2)} {_n(b[1] + 3.5)} q{_n(b[2] / 2)} 1.6 {_n(b[2] + 4)} -.8",
                   1.3, "pen2")
    ink += pen("M836 22 q-7 16 0 32", 1.5, "pen2")
    rb = R.bars[2]
    ink += pen(ring(rb[0], rb[1], min(rb[2], 60) / 2 + 7, 6, 8), 1.3, "pen2")
    ink += pen(f"M{_n(rb[0] + 30)} {_n(rb[1] + 4)} C1060 40 1080 52 1092 58", 1, "pdash",
               ' stroke-dasharray=".03 .03"')
    return sh, ink


def _scene_compare():
    """비교 — the thread forks onto two aligned sheets, and only the rows
    where they differ are ringed; the rows they share are tied across."""
    rnd = random.Random(51)
    sh = _clutter(rnd, 9, (600, 0, 1210, 108), (30, 58), .45)
    A = Sheet(842, 6, 108, 96)
    B = Sheet(1000, 6, 108, 96)
    rows = [(.8, .8), (.55, .55), (.7, .3), (.6, .6), (.45, .45), (.35, .75), (.6, .6)]
    for s in (A, B):
        sh += sheet(s, rnd, "blank", FRONT)
    ties, diff = "", []
    for i, (la, lb) in enumerate(rows):
        y = 20 + i * 11.5
        differs = abs(la - lb) > .1
        for s, ln in ((A, la), (B, lb)):
            sh += _bar(s.x + 10, y, (s.w - 20) * ln, "k" if differs else "g", 2.4, 1 if differs else .8)
        if differs:
            diff.append((y, la, lb))
        else:
            ties += (f'<path class="fs" d="M{_n(A.x + A.w - 6)} {_n(y + 1.2)} H{_n(B.x + 6)}" '
                     'stroke-width=".8" stroke-dasharray="1.5 3"/>')
    sh += ties
    ink = _entry()
    fork = (790, 56)
    ink += pen(thread([("p", *_ENTRY), ("p", 660, 84), ("loop", 705, 66, 18, 22), ("p", 760, 60),
                       ("p", *fork)], 3), 1.6)
    ink += pen(f"M{fork[0]} {fork[1]} C812 52 826 36 {_n(A.x + 2)} 30", 1.6, "pen2")
    ink += pen(f"M{fork[0]} {fork[1]} C820 80 880 106 940 105 C970 104 976 66 {_n(B.x + 3)} 56",
               1.6, "pen2")
    ink += dot(*fork, 2.6)
    for y, la, lb in diff:
        for s, ln in ((A, la), (B, lb)):
            w = (s.w - 20) * ln
            ink += pen(ring(s.x + 10 + w / 2, y + 1.2, w / 2 + 7, 6, int(y)), 1.3, "pen2")
    return sh, ink


def _scene_shelf():
    """서재 — a memo pile, and a bundle with a ribbon in it, tied with the
    thread and ticked."""
    rnd = random.Random(61)
    sh = _clutter(rnd, 5, (600, 10, 780, 100), (30, 50), .45)
    sh += _clutter(rnd, 4, (1110, 10, 1200, 100), (34, 54), .5)
    for i in range(4):
        s = Sheet(790 - i * 3, 30 + i * 3, 74, 66, rnd.uniform(-5, 4))
        sh += sheet(s, rnd, "text", PAPERS[i % 4])
    note = Sheet(814, 22, 36, 34, -8)
    sh += sheet(note, rnd, "text", FRONT)
    sh += (f'<path class="ks" d="M{_n(note.x + 4)} {_n(note.y + 4)} h28" stroke-width="1.6" '
           f'transform="rotate(-8 {_n(note.c[0])} {_n(note.c[1])})"/>')
    top = None
    for i in range(5):
        s = Sheet(962 - i * 3.5, 14 + i * 3.2, 118, 86, rnd.uniform(-2.5, 2.5) if i < 4 else -.6)
        sh += sheet(s, rnd, "code" if i == 4 else "text", FRONT if i == 4 else PAPERS[i % 4],
                    focus=(i == 4))
        top = s
    rx = top.x + 84
    sh += f'<path class="k" d="M{_n(rx)} -4 V{_n(top.y + 26)} l5 -5 l5 5 V-4 Z" opacity=".78"/>'
    ink = _entry()
    ty = top.y + top.h * .58
    kx, ky = top.x + 36, ty
    ink += pen(thread([("p", *_ENTRY), ("p", 660, 84), ("loop", 700, 70, 16, 20), ("p", 770, 96),
                       ("p", 880, 100), ("p", top.x - 6, ty + 4), ("p", kx, ky)], 3), 1.6)
    ink += pen(f"M{_n(top.x - 4)} {_n(ty + 1)} C{_n(top.x + 40)} {_n(ty - 3)} {_n(top.x + 80)} "
               f"{_n(ty + 3)} {_n(top.x + top.w + 4)} {_n(ty)}", 1.6, "pen2")
    ink += pen(f"M{_n(kx)} {_n(ky)} c-10 -14 -22 -8 -14 2 c4 4 10 1 14 -2 c10 -14 22 -8 14 2 "
               "c-4 4 -10 1 -14 -2 m0 0 l-8 14 m8 -14 l6 14", 1.4, "pen2")
    ink += check(top.x + top.w - 34, top.y + top.h - 26, .9)
    return sh, ink


MAST_SCENES = ("scout", "analysis", "compare", "shelf")


def mast_art(scene: str, uid: str = "ma") -> str:
    """The masthead's picture for one of the four lists."""
    if scene == "scout":
        sh, ink = _scene_scout()
    elif scene == "analysis":
        sh, ink = _scene_analysis(uid)
    elif scene == "compare":
        sh, ink = _scene_compare()
    elif scene == "shelf":
        sh, ink = _scene_shelf()
    else:
        raise ValueError(f"no masthead scene {scene!r}")
    sh += "".join(plus(x, y, 4, .8) for x, y in [(640, 14), (1180, 96), (820, 100)])
    return wrap(MW, MH, uid, sh, ink, fade=(500, 760), cls="il il-mast")
