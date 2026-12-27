"""Stdlib and `components` only: render-distinction.py and check-distinction-format.py import this
without the site's dependencies.
"""

from __future__ import annotations

import re
from itertools import groupby, pairwise

from . import components as c

W0 = 1000

RATIO = 2.6

_MINUS = "−"


def _tw(text: str, size: float) -> float:
    return sum(1.0 if ord(ch) > 0x2000 and not 0x2080 <= ord(ch) <= 0x209F else 0.6
               for ch in text) * size


def _t(x: float, y: float, text: str, cls: str, anchor: str = "start") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" '
            f'text-anchor="{anchor}">{c.esc(text)}</text>')


def _written(v: int | float) -> int:
    """JSON keeps `80.0` a float and `80` an int, so the author's written precision survives parsing."""
    s = repr(v)
    return 0 if "e" in s else len(s.partition(".")[2])


def _pct(axis: dict) -> bool:
    return axis.get("fmt") == "pct"


_LABEL_DEC = re.compile(r"\d+\.(\d+)")


def _decimals(axis: dict, series: list, key: str = "values") -> int:
    if isinstance(axis.get("decimals"), int):
        return axis["decimals"]
    shift = 2 if _pct(axis) else 0
    dec = 0
    for s in series:
        labels = " ".join(str(lab or "") for lab in s.get("labels") or [])
        dec = max([dec, *(_written(v) - shift for v in _flat(s, key)),
                   *map(len, _LABEL_DEC.findall(labels))])
    return min(dec, 4)


def _flat(s: dict, key: str) -> list:
    if key == "points":
        return [p.get(a) for p in s.get("points", []) for a in ("x", "y")
                if isinstance(p.get(a), (int, float))]
    return [v for v in s.get(key, []) if isinstance(v, (int, float))]


def _num(v: float, dec: int) -> str:
    return f"{v:.{dec}f}".replace("-", _MINUS)


def _fmt(v: float, axis: dict, dec: int) -> str:
    if _pct(axis):
        return f"{_num(v * 100, dec)}%"
    return _num(v, dec) + axis.get("unit", "")


def _delta(d: float, axis: dict, dec: int) -> str:
    v, unit = (d * 100, "%p") if _pct(axis) else (d, axis.get("unit", ""))
    if round(v, dec) == 0:
        return "±" + _num(0, dec) + unit
    return ("+" if v > 0 else _MINUS) + _num(abs(v), dec) + unit


def _tick(v: float, axis: dict) -> str:
    if _pct(axis):
        return f"{v * 100:g}%"
    return f"{v:g}".replace("-", _MINUS)


def _marker(shape: str, x: float, y: float, r: float, cls: str, tip: str) -> str:
    title = f"<title>{c.esc(tip)}</title>"
    if shape == "square":
        s = r * .9
        return (f'<rect x="{x - s:.1f}" y="{y - s:.1f}" width="{2 * s:.1f}" '
                f'height="{2 * s:.1f}" rx="1.5" class="{cls}">{title}</rect>')
    if shape == "diamond":
        s = r * 1.2
        return (f'<path d="M{x:.1f} {y - s:.1f} L{x + s:.1f} {y:.1f} L{x:.1f} '
                f'{y + s:.1f} L{x - s:.1f} {y:.1f} Z" class="{cls}">{title}</path>')
    if shape == "triangle":
        s = r * 1.15
        return (f'<path d="M{x:.1f} {y - s:.1f} L{x + s:.1f} {y + s * .8:.1f} '
                f'L{x - s:.1f} {y + s * .8:.1f} Z" class="{cls}">{title}</path>')
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" class="{cls}">{title}</circle>'


_SHAPES = ("circle", "square", "diamond", "triangle")


def _style(i: int, s: dict, ref: str | None,
           subj: str | None = None) -> tuple[str, str]:
    if s.get("us"):
        return "circle", "pc-us"
    tone = "pc-subj" if s["name"] == subj else "pc-ref" if s["name"] == ref else "pc-ctx"
    return _SHAPES[i % len(_SHAPES)], tone


def _scale(axis: dict, a: float, b: float):
    lo, hi = axis["min"], axis["max"]
    return lambda v: a + (v - lo) / (hi - lo) * (b - a)


def _us(series: list) -> dict | None:
    return next((s for s in series if s.get("us")), None)


def _us_last(series: list) -> list[int]:
    return sorted(range(len(series)), key=lambda k: series[k].get("us", False))


def _y_axis(axis: dict, py, left: float, right: float) -> list[str]:
    out = []
    for v in _ticks(axis["min"], axis["max"], axis["step"]):
        out.append(f'<line x1="{left}" x2="{right:.1f}" y1="{py(v):.1f}" y2="{py(v):.1f}" '
                   f'class="pc-grid{" pc-base" if v == axis["min"] else ""}"/>')
        out.append(_t(left - 14, py(v) + 6, _tick(v, axis), "pc-tick", "end"))
    return out


def _subject(ch: dict) -> str | None:
    if _us(ch["series"]):
        return None
    note = ch.get("note") or {}
    name = note.get("of") or note.get("series")
    return name if any(s["name"] == name for s in ch["series"]) else None


def _legend(series: list, ref: str | None, y: float, x: float, line: bool,
            subj: str | None = None) -> str:
    out = []
    for i, s in enumerate(series):
        shape, cls = _style(i, s, ref, subj)
        if line:
            out.append(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + 24:.1f}" '
                       f'y2="{y:.1f}" class="{cls} pc-ln"/>')
        at, r, room = (12, 5.5, 32) if line else (7, 7, 20)
        out.append(_marker(shape, x + at, y, r, cls, s["name"]))
        x += room
        out.append(_t(x, y + 6, s["name"], "pc-key" + (
            " pc-key-us" if s.get("us") or s["name"] == subj else "")))
        x += _tw(s["name"], 17) + 30
    return "".join(out)


def _legend_width(series: list, line: bool) -> float:
    return sum((32 if line else 20) + _tw(s["name"], 17) + 30 for s in series) - 30


def _ticks(lo: float, hi: float, step: float) -> list[float]:
    n = int(round((hi - lo) / step))
    return [round(lo + k * step, 10) for k in range(n + 1)]


def _fit(fixed: float, per: float, lo: float, hi: float,
         ratio: float | None) -> tuple[float, float]:
    ratio = ratio or RATIO
    dim = max(lo, min(hi, (W0 / ratio - fixed) / per))
    return dim, max(W0, (fixed + per * dim) * ratio)


def line(ch: dict, ratio: float | None = None) -> str:
    xs = ch["x"]["ticks"]
    subs = ch["x"].get("sub", [])
    xv = ch["x"].get("values")
    y = ch["y"]
    series = ch["series"]
    ref = ch.get("vs")
    subj = _subject(ch)
    dec = _decimals(y, series)

    def last(s: dict) -> int:
        idx = [i for i, v in enumerate(s["values"]) if v is not None]
        return idx[-1] if idx else 0

    def end_text(s: dict) -> str:
        labs = s.get("labels") or []
        k = last(s)
        return labs[k] if k < len(labs) and labs[k] else _fmt(s["values"][k], y, dec)

    label_w = max(_tw(s["name"], 17) + _tw(end_text(s), 20) + 18 for s in series)
    T = 66
    has_x_label = bool(ch["x"].get("label"))

    def blockw(i: int) -> float:
        return max(_tw(xs[i], 20), _tw(subs[i], 15) if i < len(subs) and subs[i] else 0)

    below = (60 if subs else 36) + (26 if has_x_label else 0) + 10
    plot, W = _fit(T + below, 1, 150, 330, ratio)

    def layout(W: float):
        L, R = 76, W - label_w - 30
        if xv:
            vlo = ch["x"].get("min", min(xv))
            span = (ch["x"].get("max", max(xv)) - vlo) or 1
            pad, along = .05, [(v - vlo) / span for v in xv]
        else:
            pad, along = .08, [i / max(1, len(xs) - 1) for i in range(len(xs))]
        pad *= R - L

        def px(i: int) -> float:
            return L + pad + (R - L - 2 * pad) * along[i]

        level, edge = [], [-1e9, -1e9]
        for i in range(len(xs)):
            w = blockw(i)
            lv = 0 if px(i) - w / 2 > edge[0] + 8 else 1
            level.append(lv)
            edge[lv] = px(i) + w / 2
        return L, R, px, level

    L, R, px, level = layout(W)
    if any(level):
        below += 50 if subs else 24
        plot, W = _fit(T + below, 1, 150, 330, ratio)
        L, R, px, level = layout(W)
    B = T + plot
    py = _scale(y, B, T)

    out = [_legend(series, ref, 18, W - _legend_width(series, True), line=True, subj=subj)]
    out += _y_axis(y, py, L, R + 20)
    out.append(_t(0, 24, y.get("label", ""), "pc-axis"))
    step_y = 50 if subs else 24
    for i, lab in enumerate(xs):
        off = level[i] * step_y
        tick = _t(px(i), B + 30 + off, lab, "pc-xt", "middle")
        if i < len(subs) and subs[i]:
            tick += _t(px(i), B + 56 + off, subs[i], "pc-xs", "middle")
        out.append(tick)
    bottom = B + (60 if subs else 36) + (step_y if any(level) else 0)
    if has_x_label:
        bottom += 26
        out.append(_t((px(0) + px(len(xs) - 1)) / 2, bottom, ch["x"]["label"],
                      "pc-axis", "middle"))

    us = _us(series)
    names = {s["name"]: s for s in series}
    ours: list[str] = []

    note = ch.get("note")
    if note:
        i = note["at"]
        a = names.get(note.get("of")) or us
        b = names.get(note.get("from", ref))
        side = note.get("side", "left")
        sub = note.get("sub")
        va = a["values"][i] if a else None
        vb = b["values"][i] if b else None
        if va is not None and vb is not None:
            outward = 1 if side == "right" else -1
            x = px(i) + 34 * outward
            top, bot = sorted((py(va), py(vb)))
            tick = 7 if side == "left" else -7
            ours.append(f'<path d="M{x + tick:.1f} {top - 10:.1f} H{x:.1f} V{bot + 10:.1f} '
                        f'H{x + tick:.1f}" class="pc-brace"/>')
            place = note.get("place") or ("above" if py(va) < py(vb) else "below")
            anchor = "start" if side == "right" else "end"
            tx = x + 14 * outward
            if place == "above":
                ty = top - (46 if sub else 18)
            elif place == "below":
                ty = bot + 40
            else:
                ty = (top + bot) / 2 - (6 if sub else -8)
        else:
            tx, anchor = px(i), "middle"
            ty = T + 8
        ours.append(_t(tx, ty, note["text"], "pc-note", anchor))
        if sub:
            ours.append(_t(tx, ty + 24, sub, "pc-nsub", anchor))

    ends = []
    early = []
    order = _us_last(series)
    drawn: dict[int, list[str]] = {}
    for k in order:
        s = series[k]
        shape, cls = _style(k, s, ref, subj)
        marks = []
        for missing, run in groupby(enumerate(s["values"]), key=lambda point: point[1] is None):
            points = [] if missing else [f"{px(i):.1f},{py(v):.1f}" for i, v in run]
            if len(points) > 1:
                marks.append(f'<polyline points="{" ".join(points)}" class="{cls} pc-ln"/>')
        for i, v in enumerate(s["values"]):
            if v is None:
                continue
            tip = f'{s["name"]} · {xs[i]} · {_fmt(v, y, dec)}'
            marks.append(_marker(
                shape, px(i), py(v), 8 if s.get("us") or s["name"] == subj else 6,
                cls, tip))
        drawn[k] = marks
        (ends if last(s) == len(xs) - 1 else early).append([py(s["values"][last(s)]), k])

    ends.sort()
    gap = 34
    for above, below_it in pairwise(ends):
        if below_it[0] - above[0] < gap:
            below_it[0] = above[0] + gap
    over = ends[-1][0] - (B + 4) if ends else 0
    if over > 0:
        for e in ends:
            e[0] -= over

    def end_label(s: dict, x: float, y: float, bold: bool) -> str:
        return (f'<text x="{x:.1f}" y="{y + 7:.1f}" class="pc-end{" pc-end-us" if bold else ""}">'
                f'<tspan class="pc-endv">{c.esc(end_text(s))}</tspan>'
                f'<tspan dx="8">{c.esc(s["name"])}</tspan></text>')

    lx = px(len(xs) - 1) + 22
    for ly, k in ends:
        s = series[k]
        li = last(s)
        vy = py(s["values"][li])
        if abs(ly - vy) > 3:
            drawn[k].append(f'<path d="M{px(li) + 10:.1f} {vy:.1f} '
                            f'L{lx - 4:.1f} {ly:.1f}" class="pc-lead"/>')
        drawn[k].append(end_label(s, lx + 4, ly, s.get("us") or s["name"] == subj))
    for vy, k in early:
        s = series[k]
        drawn[k].append(end_label(s, px(last(s)) + 16, vy, s.get("us")))
    for k in order:
        body = "".join(drawn[k])
        if series[k] is us:
            body += "".join(ours)
        out.append(body)
    if us is None:
        out += ours

    return _svg(W, bottom + 10, "".join(out), ch)


def dots(ch: dict, ratio: float | None = None) -> str:
    rows = ch["rows"]
    series = ch["series"]
    ref = ch.get("vs")
    x = ch["x"]
    higher = x.get("better", "higher") != "lower"
    dec = _decimals(x, series)
    T = 70
    tail = 66 if x.get("label") else 40
    row_h, W = _fit(T + tail, len(rows), 54, 96, ratio)
    L = max(max(_tw(r["name"], 20), _tw(r.get("sub", ""), 15)) for r in rows) + 30
    group = ch.get("group")
    gw = (max(_tw(group["text"], 30), _tw(group.get("sub", ""), 15)) + 40) if group else 0
    R = W - gw - 150
    px = _scale(x, L, R)

    out = [_legend(series, ref, 22, 0, line=False)]
    B = T + row_h * len(rows)
    for v in _ticks(x["min"], x["max"], x["step"]):
        out.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{T - 8}" '
                   f'y2="{B:.1f}" class="pc-grid"/>')
        out.append(_t(px(v), B + 28, _tick(v, x), "pc-tick", "middle"))
    if x.get("label"):
        out.append(_t(R, B + 56, x["label"], "pc-axis", "end"))

    us = _us(series)
    gaps = us is not None and ch.get("gap", True) is not False
    ours: list[str] = []
    for j, r in enumerate(rows):
        cy = T + row_h * j + row_h / 2
        out.append(_t(0, cy + (-2 if r.get("sub") else 7), r["name"], "pc-row"))
        if r.get("sub"):
            out.append(_t(0, cy + 22, r["sub"], "pc-xs"))
        out.append(f'<line x1="{L}" x2="{R:.1f}" y1="{cy:.1f}" y2="{cy:.1f}" '
                   f'class="pc-track"/>')
        vals = {s["name"]: s["values"][j] for s in series
                if s["values"][j] is not None}
        texts = {s["name"]: (s.get("labels") or [None] * len(rows))[j] for s in series}
        against = None
        if gaps and us["name"] in vals:
            rivals = {n: v for n, v in vals.items() if n != us["name"]}
            against = r.get("vs") or (
                (max if higher else min)(rivals, key=rivals.get) if rivals else None)
            if against in vals:
                a, b = px(vals[against]), px(vals[us["name"]])
                lo_x, hi_x = min(a, b), max(a, b)
                through = any(lo_x + 6 < px(v) < hi_x - 6 for n, v in vals.items()
                              if n not in (against, us["name"]))
                if through:
                    ly = cy - 17
                    ours.append(f'<path d="M{a:.1f} {cy - 9:.1f} V{ly:.1f} H{b:.1f} '
                                f'V{cy - 11:.1f}" class="pc-gap-over"/>')
                else:
                    ours.append(f'<line x1="{a:.1f}" x2="{b:.1f}" y1="{cy:.1f}" '
                                f'y2="{cy:.1f}" class="pc-gap"/>')
        order = sorted(range(len(series)), key=lambda k: (
            series[k].get("us", False), series[k]["name"] == ref))
        for k in order:
            s = series[k]
            v = s["values"][j]
            if v is None:
                continue
            shape, cls = _style(k, s, ref)
            shown = texts[s["name"]] or _fmt(v, x, dec)
            mark = _marker(shape, px(v), cy, 10 if s.get("us") else 7.5, cls,
                           f'{r["name"]} · {s["name"]} · {shown}')
            if s is us:
                ours.append(mark)
            else:
                out.append(mark)
        if us is None or us["name"] not in vals:
            continue
        right = max(vals.values())
        lx = px(right) + 18
        shown = texts[us["name"]] or _fmt(vals[us["name"]], x, dec)
        delta = (_delta(vals[us["name"]] - vals[against], x, dec)
                 if against in vals else "")
        tail_t = (f'<tspan dx="8" class="pc-dim">{c.esc(shown)}</tspan>' if delta
                  else f'<tspan class="pc-endv">{c.esc(shown)}</tspan>')
        ours.append(f'<text x="{lx:.1f}" y="{cy + 7:.1f}" class="pc-end pc-end-us">'
                    + (f'<tspan class="pc-endv">{c.esc(delta)}</tspan>' if delta else "")
                    + tail_t + '</text>')

    if group:
        j0, j1 = min(group["rows"]), max(group["rows"])
        y0 = T + row_h * j0 + 12
        y1 = T + row_h * (j1 + 1) - 12
        gx = W - gw + 6
        ours.append(f'<path d="M{gx - 10:.1f} {y0:.1f} H{gx:.1f} V{y1:.1f} '
                    f'H{gx - 10:.1f}" class="pc-brace"/>')
        mid = (y0 + y1) / 2
        ours.append(_t(gx + 16, mid + 2, group["text"], "pc-note pc-big"))
        if group.get("sub"):
            ours.append(_t(gx + 16, mid + 28, group["sub"], "pc-nsub"))
    out.append("".join(ours))
    return _svg(W, B + tail, "".join(out), ch)


_LABEL_AT = {"right": (14, 6, "start"), "left": (-14, 6, "end"),
             "above": (0, -16, "middle"), "below": (0, 30, "middle")}


def scatter(ch: dict, ratio: float | None = None) -> str:
    xa, ya = ch["x"], ch["y"]
    series = ch["series"]
    ref = ch.get("vs")
    subj = _subject(ch)
    dx, dy = _decimals(xa, series, "points"), _decimals(ya, series, "points")
    T, bottom_pad = 66, 36 + (30 if xa.get("label") else 0) + 10
    plot, W = _fit(T + bottom_pad, 1, 200, 420, ratio)
    B = T + plot
    L = 76
    label_room = max((_tw(p.get("label", ""), 16) for s in series
                      for p in s["points"] if p.get("place", "right") == "right"),
                     default=0)
    R = W - min(label_room, 220) - 24
    px, py = _scale(xa, L, R), _scale(ya, B, T)

    out = [_legend(series, ref, 18, W - _legend_width(series, False), line=False, subj=subj)]
    out += _y_axis(ya, py, L, R)
    for v in _ticks(xa["min"], xa["max"], xa["step"]):
        out.append(f'<line x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{T}" y2="{B:.1f}" '
                   f'class="pc-grid"/>')
        out.append(_t(px(v), B + 28, _tick(v, xa), "pc-tick", "middle"))
    out.append(_t(0, 24, ya.get("label", ""), "pc-axis"))
    if xa.get("label"):
        out.append(_t(R, B + 60, xa["label"], "pc-axis", "end"))

    for g in ch.get("guides", []):
        if "y" in g:
            gy = py(g["y"])
            out.append(f'<line x1="{L}" x2="{R:.1f}" y1="{gy:.1f}" y2="{gy:.1f}" class="pc-guide"/>')
            at, anchor = (L + 8, "start") if g.get("place") == "start" else (R, "end")
            out.append(_t(at, gy - 8, g.get("label", ""), "pc-xs pc-glab", anchor))
        elif "x" in g:
            gx = px(g["x"])
            out.append(f'<line x1="{gx:.1f}" x2="{gx:.1f}" y1="{T}" y2="{B:.1f}" class="pc-guide"/>')
            out.append(_t(gx + 8, T + 16, g.get("label", ""), "pc-xs"))

    for k in _us_last(series):
        s = series[k]
        shape, cls = _style(k, s, ref, subj)
        drawn = []
        pts = s["points"]
        if s.get("frontier") and len(pts) > 1:
            path = " ".join(f"{px(p['x']):.1f},{py(p['y']):.1f}"
                            for p in sorted(pts, key=lambda p: p["x"]))
            drawn.append(f'<polyline points="{path}" class="{cls} pc-ln pc-front"/>')
        for p in pts:
            x, y = px(p["x"]), py(p["y"])
            lab = p.get("label", "")
            tip = f'{s["name"]} · {lab} · {_fmt(p["x"], xa, dx)}, {_fmt(p["y"], ya, dy)}'
            drawn.append(_marker(shape, x, y, 9 if s.get("us") else 7, cls, tip))
            off_x, off_y, anchor = _LABEL_AT.get(p.get("place"), _LABEL_AT["right"])
            drawn.append(_t(x + off_x, y + off_y, lab, "pc-plab" + (" pc-plab-us" if s.get("us") else ""),
                            anchor))
        out.append("".join(drawn))

    note = ch.get("note")
    if note:
        pool = ([s for s in series if s["name"] == note.get("series")]
                or sorted(series, key=lambda s: not s.get("us")))
        hit = next(((s, p) for s in pool for p in s["points"]
                    if p.get("label") == note.get("point")), None)
        if hit:
            x, y = px(hit[1]["x"]), py(hit[1]["y"])
            place = note.get("place", "above")
            anchor = {"left": "end", "right": "start"}.get(place, "middle")
            tx = x + {"left": -18, "right": 18}.get(place, 0)
            ty = {"above": y - 64, "below": y + 70}.get(place, y - 20)
        else:
            tx, ty, anchor = (L + R) / 2, T + 10, "middle"
        body = _t(tx, ty, note["text"], "pc-note", anchor)
        if note.get("sub"):
            body += _t(tx, ty + 24, note["sub"], "pc-nsub", anchor)
        out.append(body)
    return _svg(W, B + bottom_pad, "".join(out), ch)


def _svg(width: float, height: float, body: str, spec: dict) -> str:
    marks = "".join(f'<span class="{cls}">{prefix}{c.esc(spec[key])}</span>'
                    for key, cls, prefix in (("clock", "pc-clock", ""), ("illustrative", "pc-ill", "예시 · "))
                    if spec.get(key))
    cap = (f'<figcaption>{marks}{c.esc(spec.get("source", ""))}</figcaption>'
           if marks or spec.get("source") else "")
    return (f'<figure class="pc-fig">'
            f'<svg viewBox="0 0 {width:.0f} {height:.0f}" preserveAspectRatio="xMidYMid meet" '
            f'role="img" aria-label="{c.esc(spec.get("alt", ""))}">{body}</svg>'
            f'{cap}</figure>')


KINDS = {"line": line, "dots": dots, "scatter": scatter}


def chart(ch: dict, ratio: float | None = None) -> str:
    return KINDS[ch["kind"]](ch, ratio)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def problems(where: str, fence: str, spec) -> list[str]:
    out: list[str] = []

    def say(message: str) -> None:
        out.append(f"{where}: ```probe-{fence} {message}")

    if not isinstance(spec, dict):
        say("is not an object")
        return out
    gone = [k for k in ("source", "why") if not str(spec.get(k, "")).strip()]
    if gone:
        say("has no `" + "`, `".join(gone) + "` — a data figure names where every number is stated "
            "and which of the paper's own figures it redraws")
    om = spec.get("omitted")
    if om is not None and not (isinstance(om, list) and all(isinstance(o, str) for o in om)):
        say("`omitted` is not a list of strings — one entry per source row the figure leaves out")
    kind = spec.get("kind")
    if kind not in KINDS:
        say(f"`kind` is {kind!r} — one of {' '.join(KINDS)}")
        return out
    series = spec.get("series") or []
    n_us = sum(1 for s in series if s.get("us"))
    if n_us > 1:
        say(f"marks {n_us} series `us` — at most one series is the point of the chart")
    names = {s.get("name") for s in series}
    if kind == "scatter":
        for s in series:
            pts = s.get("points")
            if not isinstance(pts, list) or not pts:
                say(f"scatter series {s.get('name')!r} has no `points`")
                continue
            for p in pts:
                if not (isinstance(p, dict) and _is_num(p.get("x")) and _is_num(p.get("y"))):
                    say(f"scatter point {p!r} needs numeric `x` and `y`")
                elif p.get("place") not in (None, *_LABEL_AT):
                    say(f"scatter point {p.get('label')!r}: `place` is right, left, above or below")
        for ax in ("x", "y"):
            a = spec.get(ax) or {}
            if not all(_is_num(a.get(k)) for k in ("min", "max", "step")):
                say(f"scatter `{ax}` needs `min`, `max` and `step`")
    else:
        xa = spec.get("x") or {}
        n = len(xa.get("ticks", [])) if kind == "line" else len(spec.get("rows", []))
        for s in series:
            name, vals = s.get("name"), s.get("values", [])
            if len(vals) != n:
                say(f"series {name!r} has {len(vals)} values for {n} positions")
            if any(v is not None and not _is_num(v) for v in vals):
                say(f"series {name!r} has a value that is neither a number nor null")
            if vals and all(v is None for v in vals):
                say(f"series {name!r} has no values at all")
        if kind == "line" and "values" in xa:
            xv = xa["values"]
            if not isinstance(xv, list) or len(xv) != n or not all(map(_is_num, xv)):
                say("`x.values` needs one number per tick")
            elif any(b <= a for a, b in pairwise(xv)):
                say("`x.values` must increase")
        if kind == "dots":
            for r in spec.get("rows", []):
                if r.get("vs") and r["vs"] not in names:
                    say(f"row {r.get('name')!r} measures against {r['vs']!r}, which is not a series")
        note = spec.get("note") or {}
        for k in ("of", "from"):
            if note.get(k) and note[k] not in names:
                say(f"`note.{k}` names {note[k]!r}, which is not a series")
        if note.get("side") not in (None, "left", "right"):
            say("`note.side` is left or right")
        if note.get("place") not in (None, "above", "below", "middle"):
            say("`note.place` is above, below or middle")
    if spec.get("vs") and spec["vs"] not in names:
        say(f"`vs` names {spec['vs']!r}, which is not a series")
    return out
