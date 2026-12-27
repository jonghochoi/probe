"""Fence schemas are also stated in the `AUTHORING.md` of tracks/analysis and tracks/comparison."""

from __future__ import annotations

import hashlib
import html
import json
import re
from collections import Counter

FENCES = (
    "probe-term", "probe-figure", "probe-quiz", "probe-eq", "probe-flow",
    "probe-lineage", "probe-scale", "probe-split", "probe-parts",
)

SURFACE_FENCES = ("probe-hub", "probe-rail")

COMPARE_FENCES = ("probe-matrix", "probe-figs", "probe-timeline")
COMPARE_BANNED = ("probe-figure", "probe-eq", "probe-quiz")


class FenceError(ValueError):
    pass


def _need(ok, message: str) -> None:
    if not ok:
        raise FenceError(message)


def _esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def _text(data: dict, key: str) -> str:
    value = data.get(key)
    return "" if value is None else str(value).strip()


def _size(value) -> int | str:
    return len(value) if isinstance(value, list) else type(value).__name__


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _items(data: dict, fence: str, key: str) -> list:
    items = data.get(key)
    _need(isinstance(items, list) and items, f"{fence}: `{key}` must be a non-empty list")
    return items


def _head(data: dict, tag: str = "div", cls: str = "box-head") -> str:
    title = _text(data, "title")
    return f'<{tag} class="{cls}">{_esc(title)}</{tag}>' if title else ""


def _why(why: str) -> str:
    return f'<p class="flow-why"><em class="fig-src">{_esc(why)}</em></p>'


def _names(heads) -> dict[str, tuple[str, str]]:
    """`heads` is `(id, label, href, mark)` per compared paper, in order."""
    return {pid: (label, mark) for pid, label, _, mark in heads or []}


def parse(info: str, content: str) -> dict:
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise FenceError(f"{info}: invalid JSON — {exc.msg} (line {exc.lineno})") from exc
    _need(isinstance(data, dict), f"{info}: expected a JSON object, got {type(data).__name__}")
    return data


def term(data: dict, inline_md) -> tuple[str, str]:
    """Panel must stay a `<span>`: it sits inside a `<p>`."""
    tid = data.get("id", "").strip()
    _need(tid, "probe-term: missing `id`")
    title = data.get("title", "").strip()
    body = data.get("body", "").strip()
    _need(body, f"probe-term[{tid}]: missing `body`")
    return tid, (
        f'<span class="tbox" data-term="{_esc(tid)}" hidden>'
        f'<span class="tdef">'
        # Not a bare `b`: its `display:block` would also hit every `<b>` in the body.
        f'<span class="th">{_esc(title) or _esc(tid)}</span>'
        f'<span class="tbody">{inline_md(body)}</span>'
        f"</span></span>"
    )


def figure(data: dict) -> str:
    where = f"probe-figure[{data.get('id', '?')}]"
    url = data.get("url", "").strip()
    _need(url, f"{where}: missing `url`")
    _need(url.startswith(("http://", "https://")),
          f"{where}: `url` must be absolute — figures are hotlinked, never mirrored")
    caption = data.get("caption", "").strip()
    source = data.get("source", "").strip()
    num, _, origin = (part.strip() for part in source.partition(","))
    cap = ""
    if caption or source:
        cap = (
            "<figcaption>"
            + (f'<span class="fig-num">{_esc(num)}</span> — ' if num else "")
            + _esc(caption)
            + (f' <em class="fig-src">({_esc(origin)})</em>' if origin else "")
            + "</figcaption>"
        )
    return (
        f'<figure class="fig" id="fig-{_esc(data.get("id", ""))}">'
        f'<img src="{_esc(url)}" alt="{_esc(caption)}" loading="lazy" '
        f'decoding="async" referrerpolicy="no-referrer">{cap}</figure>'
    )


def quiz(data: dict, index: int, inline_md) -> str:
    options, answer = data.get("options"), data.get("answer")
    question = (data.get("q") or "").strip()
    why = (data.get("why") or "").strip()
    _need(question, "probe-quiz: missing `q`")
    where = f"probe-quiz[{question[:32]}…]"
    _need(isinstance(options, list) and len(options) == 3,
          f"{where}: `options` must be a list of 3, got {_size(options)}")
    _need(isinstance(answer, int) and 0 <= answer < 3,
          f"{where}: `answer` must be an index 0–2, got {answer!r}")
    _need(why, f"{where}: missing `why`")

    choices = "".join(
        f'<button type="button" class="qopt" data-correct="{int(i == answer)}">'
        f"{inline_md(str(opt).strip())}</button>"
        for i, opt in enumerate(options)
    )
    return (
        f'<details class="quiz" data-quiz="{index}">'
        f'<summary class="q-sum"><span class="q-label">확인</span>'
        f'<span class="qq">{inline_md(question)}</span></summary>'
        f'<div class="qopts">{choices}</div>'
        f'<div class="qwhy" hidden>{inline_md(why)}</div>'
        f"</details>"
    )


def equation(data: dict, katex_block, inline_md) -> str:
    tex = (data.get("tex") or "").strip()
    read = (data.get("read") or "").strip()
    symbols = data.get("symbols") or []
    _need(tex, "probe-eq: missing `tex`")
    where = f"probe-eq[{tex[:32]}…]"
    _need(read, f"{where}: missing `read` — a display equation without its one-line "
                f"reading is R7's whole point")
    _need(isinstance(symbols, list), f"{where}: `symbols` must be a list")

    rows = ""
    for entry in symbols:
        _need(isinstance(entry, dict) and entry.get("sym"),
              f"{where}: each symbol needs at least `sym` (got {entry!r})")
        sym = str(entry["sym"])
        _need("$" not in sym and "`" not in sym,
              f"probe-eq: the `sym` of {entry.get('name', '')!r} carries its own math "
              f"delimiters — write it as raw LaTeX like `tex`; the build adds the delimiters")
        rows += (
            '<div class="sym-row">'
            f'<span class="sym-k">{inline_md(f"$`{sym}`$")}</span>'
            f'<span class="sym-n">{_esc(entry.get("name", ""))}</span>'
            f'<span class="sym-d">{inline_md(str(entry.get("note", "")))}</span>'
            "</div>"
        )
    table = f'<div class="symtab">{rows}</div>' if rows else ""
    return (
        '<div class="eqblock">'
        f'<p class="eqread">읽으면 — <em>{_esc(read)}</em></p>'
        f"{katex_block(tex)}{table}</div>"
    )


FLOW_ROWS = 9
FLOW_LANES = (2, 3)
FLOW_HOT = 2
FLOW_LOOP_LABEL = 16
FLOW_MARK_MAX = 30


def flow(data: dict, inline_md, heads: list | None = None) -> str:
    steps = [_flow_step(s) for s in _items(data, "probe-flow", "steps")]
    why = _text(data, "why")
    _need(why, "probe-flow: `why` is required — state which figure of the paper "
               "would have covered this point and why it cannot be used "
               "(no such figure / inline SVG with no file to hotlink). "
               "If the paper does illustrate it, use `probe-figure` instead")
    names = _names(heads)
    boxes = [box for s in steps
             for box in (s["lanes"] if isinstance(s.get("lanes"), list) else [s])]
    marked = [n for n in (_flow_marks(b, names) for b in boxes) if n]
    title = (data.get("title") or "").strip()
    head = f'<p class="flow-title">{_esc(title)}</p>' if title else ""
    if max(marked, default=0) >= 2:
        head += ('<p class="flow-verdict"><span class="flow-tag">경쟁형</span>'
                 '둘 이상이 같은 칸을 서로 다르게 메운다</p>')
    elif len(marked) >= 2:
        head += ('<p class="flow-verdict"><span class="flow-tag">보완형</span>'
                 '저마다 다른 칸을 메운다</p>')
    hot = sum(bool(b.get("hot")) for b in boxes)
    _need(hot <= FLOW_HOT,
          f"probe-flow: {hot} steps are `hot` — at most {FLOW_HOT}; the accent "
          "marks what to look at first, and on every step it marks nothing")
    return f'<div class="flow">{head}{_flow_grid(steps, inline_md, names)}{_why(why)}</div>'


def _flow_step(s) -> dict:
    step = s if isinstance(s, dict) else {"label": s}
    if isinstance(step.get("lanes"), list):
        return {**step, "lanes": [_flow_step(b) for b in step["lanes"]]}
    return step


def _flow_marks(s: dict, names: dict) -> int:
    marks, blind, label = s.get("marks"), s.get("blind"), _text(s, "label")
    _need(names or not (marks or blind),
          "probe-flow: `marks` and `blind` belong to a comparison — "
          "a rewrite describes one paper, so it has no papers to mark")
    fits = lambda text: str(text).strip() and len(str(text)) <= FLOW_MARK_MAX
    _need(blind is None or fits(blind),
          f"probe-flow: `blind` on {label!r} says what every paper leaves here, "
          f"in {FLOW_MARK_MAX} characters or fewer")
    if marks is None:
        return 0
    _need(blind is None, f"probe-flow: {label!r} is both marked and `blind`")
    _need(isinstance(marks, dict) and marks,
          f"probe-flow: `marks` on {label!r} must map paper ids to what each does there")
    for pid, text in marks.items():
        _need(pid in names, f"probe-flow: `marks` names {pid!r}, which is not one of "
                            f"the compared papers ({', '.join(names)})")
        _need(fits(text), f"probe-flow: the mark of {pid} on {label!r} is what it does "
                          f"there, in {FLOW_MARK_MAX} characters or fewer")
    return len(marks)


def _flow_box(s: dict, inline_md, names: dict, cls: str, attrs: str = "", back: str = "") -> str:
    note = f'<span class="fs-note">{inline_md(str(s["note"]))}</span>' if s.get("note") else ""
    marks = s.get("marks")
    if s.get("hot"):
        cls += " hot"
    if marks:
        cls += " has-marks" + (" is-contested" if len(marks) >= 2 else "")
        note += '<span class="fs-marks">' + "".join(
            f'<span class="fs-mark" data-paper="{_esc(pid)}">{mark}'
            f'<span>{inline_md(str(marks[pid]))}</span></span>'
            for pid, (_, mark) in names.items() if pid in marks) + "</span>"
    if s.get("blind"):
        cls += " is-blind"
        note += f'<span class="fs-blind">{inline_md(str(s["blind"]))}</span>'
    return (f'<li{attrs} class="{cls}"><span class="fs-label">{inline_md(_text(s, "label"))}</span>'
            f'{note}{back}</li>')


def _flow_width(text: str) -> float:
    em = sum(1.0 if "\uac00" <= ch <= "\ud7a3" else 0.56 for ch in text)
    return em * 0.74


def _flow_loop(steps: list[dict], row: int, inline_md) -> tuple[str, str, str]:
    """The step's spoken note, the grid's opening tag and the gutter drawn beside the rows."""
    loop = steps[row - 1]["loop"]
    where = f"probe-flow: row {row} `loop"
    _need(isinstance(loop, dict),
          where + '` must be {"to": "<an earlier step\'s label>", "label": "…"}')
    to, label = _text(loop, "to"), _text(loop, "label")
    hits = [r for r, s in enumerate(steps[:row - 1], 1)
            if "lanes" not in s and _text(s, "label") == to]
    _need(len(hits) == 1, f"{where}.to` must be the label of exactly one earlier step, "
                          f"written as it is — {to!r} matches {len(hits)}")
    _need("lanes" not in steps[row - 1], f"{where}` — a loop leaves a single step, not lanes")
    _need(0 < len(label) <= FLOW_LOOP_LABEL,
          f"{where}.label` is required and at most {FLOW_LOOP_LABEL} characters — what "
          "repeats and how often; the rest goes in the step's `note`")
    line = min(max(_flow_width(label) / 2 + 0.4, 2.5), 5.25)
    span = f'style="grid-row:{hits[0]} / {row + 1}" aria-hidden="true"'
    return (f'<span class="sr"> 여기서 「{_esc(to)}」 단계로 돌아가 반복합니다 — {_esc(label)}.</span>',
            f'<ol class="fgrid has-loop" style="--fl-lw:{line:.2f}rem">',
            f'<li class="fl-loop" {span}></li>'
            f'<li class="fl-loopnote" {span}>{inline_md(label)}</li>')


def _flow_grid(steps: list[dict], inline_md, names: dict) -> str:
    _need(len(steps) <= FLOW_ROWS, f"probe-flow: {len(steps)} rows — at most {FLOW_ROWS}; "
                                   "past that it is two flows")
    loops = [i for i, s in enumerate(steps, 1) if "loop" in s]
    _need(len(loops) <= 1, "probe-flow: one `loop` per flow — two loops cross "
                           "or nest, and either is two flows")
    back, grid, gutter = (_flow_loop(steps, loops[0], inline_md) if loops
                          else ("", '<ol class="fgrid">', ""))
    rows = ""
    for i, s in enumerate(steps, 1):
        if "lanes" not in s:
            rows += _flow_box(s, inline_md, names, "fg-step" + (" fg-in" if i > 1 else ""),
                              f' style="grid-row:{i}"', back if i in loops else "")
            continue
        lanes = s["lanes"]
        _need(isinstance(lanes, list) and FLOW_LANES[0] <= len(lanes) <= FLOW_LANES[1],
              f"probe-flow: row {i} `lanes` must list {FLOW_LANES[0]}–{FLOW_LANES[1]} steps")
        _need(not any("lanes" in b or "loop" in b for b in lanes),
              f"probe-flow: row {i} — a lane is one step, with no lanes or loop of its own")
        cls, tip, wires = f"fg-lanes n{len(lanes)}", "", ""
        if i > 1:
            cls, tip = cls + " fg-split", " fg-tip"
            wires = '<span class="fl-fork" aria-hidden="true"></span>'
        if i < len(steps):
            cls += " fg-join"
            wires += '<span class="fl-merge" aria-hidden="true"></span>'
        boxes = "".join(_flow_box(b, inline_md, names, "fg-step" + tip) for b in lanes)
        rows += (f'<li class="{cls}" style="grid-row:{i};--n:{len(lanes)}">{wires}'
                 f'<span class="sr">{len(lanes)} 갈래로 나뉨:</span>'
                 f'<ul class="fl-par">{boxes}</ul></li>')
    return f'{grid}{rows}{gutter}</ol>'


def lineage(data: dict, inline_md, sibling) -> str:
    items = _items(data, "probe-lineage", "items")
    current = sum(isinstance(i, dict) and bool(i.get("current")) for i in items)
    _need(current <= 1, f"probe-lineage: {current} entries marked `current` — "
                        f"exactly one (the paper being read) or none")
    rows = ""
    for item in items:
        _need(isinstance(item, dict) and item.get("what"),
              f"probe-lineage: each item needs `what` (got {item!r})")
        note, link = _text(item, "note"), _text(item, "link")
        _need(not link or link.startswith(("http://", "https://")),
              f"probe-lineage[{str(item['what'])[:32]}…]: `link` must be absolute")
        tail = (
            f' <a href="{_esc(link)}" target="_blank" rel="noopener">'
            f"{_esc(item.get('link_label') or link)}</a>{sibling(link)}"
            if link else ""
        )
        rows += (
            f'<li class="ln-item{" cur" if item.get("current") else ""}">'
            f'<span class="ln-when">{_esc(item.get("when", ""))}</span>'
            f'<span class="ln-text">'
            f'<span class="ln-what">{inline_md(str(item["what"]))}</span>'
            + (f'<span class="ln-note">{inline_md(note)}{tail}</span>' if note else "")
            + "</span></li>"
        )
    return (f'<div class="lineage">{_head(data)}'
            f'<div class="box-body"><ol class="ln-list">{rows}</ol></div></div>')


def scale(data: dict, inline_md) -> str:
    rows_in = _items(data, "probe-scale", "rows")
    numbers = []
    for row in rows_in:
        _need(isinstance(row, dict) and row.get("label"),
              f"probe-scale: each row needs `label` (got {row!r})")
        where = f"probe-scale[{row['label']}]"
        _need("n" in row, f"{where}: missing `n` — the numeric value the bar is drawn "
                          f"from (`value` is only its printed form)")
        try:
            numbers.append(float(row["n"]))
        except (TypeError, ValueError):
            raise FenceError(f"{where}: `n` must be a number, got {row['n']!r}") from None
    top = max(numbers) or 1.0

    rows = "".join(
        f'<div class="sc-row{" us" if row.get("us") else ""}">'
        f'<span class="sc-label">{inline_md(str(row["label"]))}</span>'
        f'<span class="sc-bar"><i style="width:{max(n / top * 100.0, 0.0):.4g}%"></i></span>'
        f'<span class="sc-v">{_esc(row.get("value", row["n"]))}</span>'
        "</div>"
        for row, n in zip(rows_in, numbers)
    )
    return f'<div class="scale">{_head(data)}<div class="box-body">{rows}</div></div>'


def split(data: dict, inline_md) -> str:
    cards = data.get("cards")
    _need(isinstance(cards, list) and 2 <= len(cards) <= 3,
          f"probe-split: `cards` must be a list of 2–3, got {_size(cards)}")
    out = marked = ""
    for card in cards:
        _need(isinstance(card, dict) and card.get("title") and card.get("body"),
              f"probe-split: each card needs `title` and `body` (got {card!r})")
        us = bool(card.get("us"))
        _need(not (us and marked),
              f"probe-split[{card['title']}]: `us` is already on "
              f"[{marked}] — one card is the position this paper takes and "
              f"the rest are what it is held against, so only one carries it")
        if us:
            marked = str(card["title"])
        tag, note = _text(card, "tag"), _text(card, "note")
        out += (
            f'<div class="sp-card{" sp-us" if us else ""}">'
            f'<p class="sp-head">{inline_md(str(card["title"]))}'
            + (f' <span class="sp-tag">{inline_md(tag)}</span>' if tag else "")
            + "</p>"
            f'<div class="sp-body">{inline_md(str(card["body"]))}</div>'
            + (f'<p class="sp-note">{inline_md(note)}</p>' if note else "")
            + "</div>"
        )
    return f'<div class="split">{out}</div>'


PART_STATE_SLOTS = 4


def parts(data: dict, inline_md) -> str:
    rows = _items(data, "probe-parts", "rows")
    states = [_text(row, "state") if isinstance(row, dict) else "" for row in rows]
    missing = [str(r.get("label", "?")) if isinstance(r, dict) else "?"
               for r, state in zip(rows, states) if not state]
    _need(not missing or not any(states),
          f"probe-parts: `state` is on some rows but not {', '.join(missing)} — "
          f"give every row a state or none of them")
    slots = {state: i for i, state in enumerate(dict.fromkeys(filter(None, states)), 1)}
    _need(len(slots) <= PART_STATE_SLOTS,
          f"probe-parts: {len(slots)} distinct states "
          f"({', '.join(slots)}) — at most {PART_STATE_SLOTS} carry a color; "
          f"merge the ones that mean the same thing, or use a table")

    out = ""
    for row, state in zip(rows, states):
        _need(isinstance(row, dict) and row.get("label") and row.get("body"),
              f"probe-parts: each row needs `label` and `body` (got {row!r})")
        rng = _text(row, "range")
        out += (
            f'<div class="pt-row pt-s{slots.get(state, 0)}">'
            f'<div class="pt-label"><code>{inline_md(str(row["label"]))}</code>'
            + (f'<span class="pt-range">{inline_md(rng)}</span>' if rng else "")
            + (f'<span class="pt-state">{inline_md(state)}</span>' if state else "")
            + "</div>"
            f'<div class="pt-body">{inline_md(str(row["body"]))}</div>'
            "</div>"
        )
    return f'<div class="parts">{_head(data)}{out}</div>'


def error_block(message: str) -> str:
    return f'<div class="fence-error">⚠️ {_esc(message)}</div>'


MATRIX_MIN, MATRIX_MAX = 3, 7
MATRIX_TYPES = ("text", "stops", "mark", "measure")
MATRIX_STOPS = (3, 5)
MATRIX_STOP_MAX = 16
MATRIX_METRIC_MAX = 20
MATRIX_MARKS = {"●": ("full", "한다"), "◐": ("half", "일부"),
                "○": ("none", "못 한다"), "–": ("na", "원문 언급 없음")}


def matrix(data: dict, inline_md, heads: list[tuple[str, str, str, str]]) -> str:
    axes = data.get("axes")
    _need(isinstance(axes, list) and MATRIX_MIN <= len(axes) <= MATRIX_MAX,
          f"probe-matrix: `axes` must be a list of {MATRIX_MIN}–{MATRIX_MAX}, got {_size(axes)} — "
          f"fewer than {MATRIX_MIN} is a sentence, more than {MATRIX_MAX} is a spreadsheet")
    names = _names(heads)

    rows = ""
    for axis in axes:
        _need(isinstance(axis, dict) and _text(axis, "k"),
              f"probe-matrix: each axis needs `k`, the question it asks (got {axis!r})")
        key, cells = _text(axis, "k"), axis.get("cells")
        where = f"probe-matrix[{key}]"
        _need(isinstance(cells, list), f"{where}: `cells` must be a list")

        by_id: dict[str, dict] = {}
        for cell in cells:
            _need(isinstance(cell, dict), f"{where}: each cell must be an object (got {cell!r})")
            of = _text(cell, "of")
            _need(of in names, f"{where}: `of` is {of!r}, which is not one of the "
                               f"compared papers ({', '.join(names)})")
            _need(of not in by_id, f"{where}: two cells claim {of} — one per paper")
            _need(_text(cell, "v"), f"{where} · {of}: missing `v`")
            by_id[of] = cell
        missing = [pid for pid in names if pid not in by_id]
        _need(not missing, f"{where}: no cell for {', '.join(missing)} — an axis "
                           f"answers for every compared paper or it is not an axis")

        kind = str(axis.get("type", "text")).strip() or "text"
        _need(kind in MATRIX_TYPES,
              f"{where}: `type` is {kind!r} — one of {', '.join(MATRIX_TYPES)}")
        if kind == "stops":
            rows += _stops_row(where, axis, by_id, names, inline_md)
            continue
        flag, leads = "", {}
        if kind == "mark":
            leads = _mark_leads(where, by_id, names)
        elif kind == "measure":
            flag, leads = _measure_leads(where, by_id, names)
        tds = "".join(f'<td data-paper="{_esc(pid)}">{leads.get(pid, "")}'
                      f'{_cell_text(by_id[pid], inline_md)}</td>' for pid in names)
        rows += f'<tr><th scope="row" class="mx-k">{inline_md(key)}{flag}</th>{tds}</tr>'

    cols = "".join(
        f'<th scope="col" data-paper="{_esc(pid)}"><a href="{_esc(href)}">{mark}{_esc(label)}</a>'
        f'<span class="mx-id">{_esc(pid)}</span></th>'
        for pid, label, href, mark in heads
    )
    return (
        f'<div class="matrix">{_head(data)}'
        f'<div class="mx-wrap"><table class="mx">'
        f'<thead><tr><td class="mx-corner"></td>{cols}</tr></thead>'
        f"<tbody>{rows}</tbody>"
        "</table></div></div>"
    )


def _cell_text(cell: dict, inline_md) -> str:
    note = _text(cell, "note")
    return (f'<span class="mx-v">{inline_md(str(cell["v"]))}</span>'
            + (f'<span class="mx-note">{inline_md(note)}</span>' if note else ""))


def _mark_leads(where: str, by_id: dict, names: dict) -> dict[str, str]:
    leads = {}
    for pid in names:
        mark = _text(by_id[pid], "mark")
        _need(mark in MATRIX_MARKS, f"{where} · {pid}: a `mark` axis needs "
                                    f"`mark`, one of {' '.join(MATRIX_MARKS)}")
        cls, word = MATRIX_MARKS[mark]
        leads[pid] = f'<span class="mx-mk mx-mk-{cls}">{word}</span>'
    return leads


def _measure_leads(where: str, by_id: dict, names: dict) -> tuple[str, dict[str, str]]:
    metrics = {pid: _text(by_id[pid], "metric") for pid in names}
    for pid, metric in metrics.items():
        _need(0 < len(metric) <= MATRIX_METRIC_MAX,
              f"{where} · {pid}: a `measure` axis needs `metric`, what the number "
              f"measures, in {MATRIX_METRIC_MAX} characters or fewer")
    top, n = Counter(metrics.values()).most_common(1)[0]
    majority = n * 2 > len(metrics)
    flag = "" if majority else '<span class="mx-flag">잣대가 모두 다름</span>'
    leads = {}
    for pid, metric in metrics.items():
        cls, tag = (" is-off", "다른 잣대 · ") if majority and metric != top else ("", "")
        leads[pid] = f'<span class="mx-metric{cls}">{tag}{_esc(metric)}</span>'
    return flag, leads


def _plain(md: str) -> str:
    return re.sub(r"[*`$\\]", "", md)


def _stops_row(where: str, axis: dict, by_id: dict, names: dict, inline_md) -> str:
    stops = axis.get("stops")
    lo, hi = MATRIX_STOPS
    _need(isinstance(stops, list) and lo <= len(stops) <= hi
          and all(isinstance(t, str) and t.strip() for t in stops),
          f"{where}: a `stops` axis needs `stops`, {lo}–{hi} names for the places on it")
    for t in stops:
        _need(len(t) <= MATRIX_STOP_MAX, f"{where}: stop {t!r} is {len(t)} chars — "
                                         f"keep a stop's name to {MATRIX_STOP_MAX}")
    pins = [""] * len(stops)
    lines = ""

    def pin(pid: str, item: dict, who: str, cls: str, tag: str, text: str) -> None:
        nonlocal lines
        label, mark = names[pid]
        at = item.get("at")
        _need(isinstance(at, int) and _is_number(at) and 0 <= at < len(stops),
              f"{where} · {who}: `at` must be the index of a stop, 0–{len(stops) - 1}")
        pins[at] += (f'<span class="mx-pin{cls}" data-paper="{_esc(pid)}" '
                     f'title="{_esc(label)}{tag} — {_esc(_plain(str(item["v"])))}">{mark}</span>')
        lines += f'<li data-paper="{_esc(pid)}">{mark}<span>{text}</span></li>'

    for pid in names:
        pin(pid, by_id[pid], pid, "", "", _cell_text(by_id[pid], inline_md))
    probes = axis.get("probes", [])
    _need(isinstance(probes, list), f"{where}: `probes` must be a list")
    for probe in probes:
        pid = _text(probe, "of") if isinstance(probe, dict) else ""
        _need(pid in names and _text(probe, "v"),
              f"{where}: each probe needs `of` (a compared paper), `at` and `v`, "
              f"what the ablation found")
        pin(pid, probe, f"probe of {pid}", " is-probe", " 절제 실험",
            f'<span class="mx-v"><span class="mx-probe-l">절제 실험</span> '
            f'{inline_md(str(probe["v"]))}</span>')
    strip = "".join(
        f'<div class="mx-stop"><span class="mx-pins">{p}</span>'
        f'<span class="mx-stop-l">{_esc(t.strip())}</span></div>'
        for t, p in zip(stops, pins))
    return (f'<tr class="mx-row-stops"><th scope="row" class="mx-k">{inline_md(_text(axis, "k"))}</th>'
            f'<td colspan="{len(names)}"><div class="mx-stops" style="--k:{len(stops)}">{strip}</div>'
            f'<details class="mx-why"><summary>칸마다 근거</summary><ul>{lines}</ul></details>'
            "</td></tr>")


FIGS_Q_MAX, FIGS_LOOK_MAX = 40, 60


def figs(data: dict, inline_md, heads: list, figures: dict) -> str:
    """`figures` is `{paper id: {figure id: (url, source)}}`."""
    q, items, names = _text(data, "q"), data.get("figs"), _names(heads)
    _need(0 < len(q) <= FIGS_Q_MAX,
          f"probe-figs: `q` is required — the one question every "
          f"figure here answers, in {FIGS_Q_MAX} characters or fewer")
    _need(isinstance(items, list) and len(items) >= 2,
          "probe-figs: `figs` needs a figure from at least two of "
          "the compared papers — one paper's figure is its own page's")
    chosen: dict[str, tuple[str, str]] = {}
    for item in items:
        pid = _text(item, "of") if isinstance(item, dict) else ""
        _need(pid in names, f"probe-figs: `of` is {pid!r}, which is not one of the "
                            f"compared papers ({', '.join(names)})")
        _need(pid not in chosen, f"probe-figs: two figures for {pid} — one per paper")
        fid, look, have = _text(item, "fig"), _text(item, "look"), figures.get(pid, {})
        _need(fid in have, f"probe-figs · {pid}: `fig` is {fid!r}, which its rewrite "
                           f"does not carry — one of {', '.join(have) or 'none'}")
        _need(0 < len(look) <= FIGS_LOOK_MAX,
              f"probe-figs · {pid}: `look` is required — where in the "
              f"figure to look, in {FIGS_LOOK_MAX} characters or fewer")
        chosen[pid] = fid, look
    tabs = panels = ""
    for pid, (label, mark) in names.items():
        if pid not in chosen:
            continue
        fid, look = chosen[pid]
        url, source = figures[pid][fid]
        tabs += (f'<button type="button" role="tab" data-paper="{_esc(pid)}" '
                 f'data-figs-tab="{_esc(pid)}" aria-selected="{"false" if tabs else "true"}">'
                 f'{mark}{_esc(label)}</button>')
        panels += (f'<figure class="figs-panel" data-figs-panel="{_esc(pid)}">'
                   f'<div class="figs-frame"><img src="{_esc(url)}" loading="lazy" '
                   f'alt="{_esc(label)} 원문 그림 — {_esc(_plain(look))}"></div>'
                   f'<figcaption>{mark}<span class="figs-look">{inline_md(look)}</span>'
                   f'<span class="figs-src">{_esc(label)} · {_esc(source)}</span></figcaption></figure>')
    return (f'<div class="figs" data-figs><p class="figs-q">{_esc(q)}</p>'
            f'<div class="figs-tabs" role="tablist" aria-label="논문 고르기" hidden>{tabs}</div>'
            f'<div class="figs-panels">{panels}</div></div>')


TL_STYLES = ("solid", "part", "faint", "over")
TL_LEVELS = 4
TL_LABEL_MAX, TL_NOTE_MAX, TL_UNIT_MAX, TL_CUT_MAX = 12, 60, 6, 40
TL_EVENTS_MAX = 64
TL_X0, TL_X1, TL_W = 170.0, 880.0, 900


def _check_timeline_row(r, names: dict, seen: set, on_ruler, span) -> None:
    pid = _text(r, "of") if isinstance(r, dict) else ""
    _need(pid in names and pid not in seen,
          f"probe-timeline: a row's `of` is {pid!r} — each row is one "
          f"compared paper, once ({', '.join(names)})")
    seen.add(pid)
    where = f"probe-timeline · {pid}"
    _need(0 < len(_text(r, "label")) <= TL_LABEL_MAX,
          f"{where}: `label` is what this paper does, {TL_LABEL_MAX} characters or fewer")
    _need(len(_text(r, "note")) <= TL_NOTE_MAX,
          f"{where}: `note` is one line, {TL_NOTE_MAX} characters or fewer")
    spans, every = r.get("spans", []), r.get("every")
    _need(isinstance(spans, list) and (spans or every),
          f"{where}: a row needs `spans`, `every` or both")
    for sp in spans:
        _need(isinstance(sp, dict) and sp.get("style", "solid") in TL_STYLES,
              f"{where}: a span's `style` is one of {', '.join(TL_STYLES)}")
        a, b = on_ruler(f"{pid} `from`", sp.get("from")), on_ruler(f"{pid} `to`", sp.get("to"))
        _need(a < b, f"{where}: a span runs `from` before `to`")
        lv = sp.get("level", 0)
        _need(isinstance(lv, int) and _is_number(lv) and 0 <= lv < TL_LEVELS,
              f"{where}: `level` is 0–{TL_LEVELS - 1}")
    if every is not None:
        at = every.get("at") if isinstance(every, dict) else None
        _need(_is_number(at) and at > 0 and span / at <= TL_EVENTS_MAX,
              f'{where}: `every` is {{"at": <period>, "label": "…"}}, at most {TL_EVENTS_MAX} ticks')


def timeline(data: dict, heads: list) -> str:
    names = _names(heads)
    span, unit, why = data.get("span"), _text(data, "unit"), _text(data, "why")
    _need(_is_number(span) and span > 0,
          "probe-timeline: `span` is the ruler's length, a positive number")
    _need(0 < len(unit) <= TL_UNIT_MAX, f"probe-timeline: `unit` names the ruler's unit "
                                        f"(스텝, 초, ms), {TL_UNIT_MAX} characters or fewer")
    _need(why, "probe-timeline: `why` is required — which figure of the "
               "papers would have covered this and why none can")

    def on_ruler(where: str, v) -> float:
        _need(_is_number(v) and 0 <= v <= span,
              f"probe-timeline: {where} must be a value on the ruler, 0–{span}")
        return float(v)

    ticks = data.get("ticks")
    if ticks is None:
        ticks = [span * k / 4 for k in range(5)]
    _need(isinstance(ticks, list) and ticks,
          "probe-timeline: `ticks` must be a list of values on the ruler")
    ticks = [on_ruler("a tick", t) for t in ticks]
    cuts = [on_ruler("a cut", c) for c in (data.get("cuts") or [])]
    cut_label = _text(data, "cut_label")
    _need(not cuts or 0 < len(cut_label) <= TL_CUT_MAX,
          f"probe-timeline: `cuts` need `cut_label`, what the shared "
          f"places are, in {TL_CUT_MAX} characters or fewer")
    rows = data.get("rows")
    _need(isinstance(rows, list) and len(rows) >= 2,
          "probe-timeline: `rows` needs at least two compared papers")
    seen: set[str] = set()
    for r in rows:
        _check_timeline_row(r, names, seen, on_ruler, span)

    uid = hashlib.md5(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:6]
    px = lambda v: TL_X0 + (TL_X1 - TL_X0) * v / span

    def line(x: float, y0: float, y1: float, cls: str) -> str:
        return f'<line x1="{x:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{y1:.1f}" class="{cls}"/>'

    out = ["<defs>"] + [
        f'<pattern id="tl{uid}-{i}" class="pm-{i + 1}" width="6" height="6" '
        f'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<line x1="0" y1="0" x2="0" y2="6" class="tl-hatch"/></pattern>'
        for i in range(len(heads))] + ["</defs>"]
    out.append(f'<line x1="{TL_X0}" y1="26" x2="{TL_X1}" y2="26" class="tl-axis"/>')
    for t in ticks:
        out.append(f'<line x1="{px(t):.1f}" y1="22" x2="{px(t):.1f}" y2="30" class="tl-axis"/>'
                   f'<text x="{px(t):.1f}" y="16" text-anchor="middle" class="tl-tick">{t:g}</text>')
    out.append(f'<text x="{TL_X1:.0f}" y="44" text-anchor="end" class="tl-unit">{_esc(unit)}</text>')
    y = 52.0
    by_id = {_text(r, "of"): r for r in rows}
    for i, (pid, (label, mark)) in enumerate(names.items()):
        if pid not in by_id:
            continue
        r = by_id[pid]
        spans, every = r.get("spans", []), r.get("every")
        levels = max([sp.get("level", 0) for sp in spans] + [0]) + 1
        top = y + (10 if any(sp.get("style") == "over" for sp in spans) else 2)
        bar = 24.0 if levels == 1 else 10.0
        band = bar * levels + 3 * (levels - 1)
        out += [f'<g class="tl-row pm-{i + 1}" data-paper="{_esc(pid)}">',
                f'<g transform="translate(0 {top + band / 2 - 12:.1f})">{mark}</g>',
                f'<text x="18" y="{top + band / 2 - 2:.1f}" class="tl-label">{_esc(label)}</text>',
                f'<text x="18" y="{top + band / 2 + 13:.1f}" class="tl-verb">{_esc(_text(r, "label"))}</text>']
        for sp in spans:
            style = sp.get("style", "solid")
            a, b = px(float(sp["from"])), px(float(sp["to"]))
            if style == "over":
                out.append(f'<rect x="{a + 2:.1f}" y="{top - 8:.1f}" width="{b - a - 4:.1f}" '
                           f'height="5" rx="2" class="tl-over"/>')
                continue
            fill = f' fill="url(#tl{uid}-{i})"' if style == "part" else ""
            out.append(f'<rect x="{a + 1:.1f}" y="{top + sp.get("level", 0) * (bar + 3):.1f}" '
                       f'width="{b - a - 2:.1f}" height="{bar:.0f}" rx="3" class="tl-{style}"{fill}/>')
        foot = _text(r, "note")
        if every:
            per, k = float(every["at"]), 0
            while k * per <= span + 1e-9:
                out.append(line(px(k * per), top - 2, top + band + 2, "tl-every"))
                k += 1
            foot = " · ".join(filter(None, (foot, _text(every, "label"))))
        out += [line(px(c), top - 6, top + band + 4, "tl-cut") for c in cuts]
        if foot:
            out.append(f'<text x="{TL_X0}" y="{top + band + 20:.1f}" class="tl-note">{_esc(foot)}</text>')
        out.append("</g>")
        y = top + band + (34 if foot else 16)
    if cuts:
        out.append(f'<text x="{TL_X0}" y="{y + 6:.1f}" class="tl-cutl">점선 — {_esc(cut_label)}</text>')
        y += 14
    label = _esc(_text(data, "title") or "시간축")
    return (f'<div class="timeline">{_head(data, "p", "flow-title")}<div class="tl-scroll">'
            f'<svg viewBox="0 0 {TL_W} {y + 6:.0f}" role="img" aria-label="{label}">'
            + "".join(out) + f"</svg></div>{_why(why)}</div>")
