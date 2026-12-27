#!/usr/bin/env python3
"""Check scouting reports and run files against tracks/scouting/AUTHORING.md (§ = its sections).
§2 emoji set, section order, medals, paper header, (b) labels, headline length.  §3-1 badge legend.
§4-6 – §4-8 render traps.  §5 gate, score sums, code label, 🔍 near misses, `새 갈래`.
§6 metadata block and surfaced count.  §7 one paper per 🔍 / 📋 row.
§8 run file, pillar reports, and 📐 rows against reports and earlier judgements.
`--badge` prints a legend row's opening cell.
Exit codes: 0 clean, 1 violations, 2 nothing to scan.
"""
from __future__ import annotations

import argparse
import datetime
import glob
import math
import os
import re
import sys
from typing import NamedTuple

from lintlib import REPO_ROOT, give_up, repo_glob, report, scan

_OUT_OF_SET = {
    "💡": "a paper's questions are its (a) badges, and `context/` edits are the human's",
    "🚫": "a dropped candidate is part of the 🔄 filter count, not a row",
    "📊": "each paper section carries its scores on its own score line (AUTHORING §5-1)",
}

_SCORE_LINE = re.compile(
    r"^\*\*점수 (?P<total>\d{1,2})/15\*\* · R(?P<R>\d) · N(?P<N>\d) · M(?P<M>\d) · "
    r"Real(?P<Real>\d) · Repro(?P<Repro>\d) — (?P<evidence>\S.*)$"
)
_ROW_SCORES = re.compile(r"(\d)·(\d)·(\d)·(\d)")
_SCORES = ("R", "N", "M", "Real", "Repro")
_GATE = {"R": "Relevance", "N": "Novelty", "M": "Methodology"}
_PAPER_DIMENSIONS = ("M", "Real", "Repro")
_CARRY_WINDOW_DAYS = 14

_CODE_LABELS = ("코드 공개 예정", "코드 미공개", "코드 공개")
_LABEL_OF_REPRO = {1: "코드 공개 예정", 2: "코드 공개", 3: "코드 공개"}
_UNCONFIRMED = re.compile(r"미확인|확인 필요|확인 불가|공개 여부 불명|불명확")

_MEDAL_HEADER = re.compile(r"^\S+ 논문 \d+$")
_PICK_HEADER = re.compile(r"^🌱 논문 \d+ — 인접 분야 픽$")

_SCANNED_MAX_CHARS = 400
_RETRY = re.compile(r"재시도|백오프|retry|backoff", re.IGNORECASE)
_FINAL_FAILURE = "최종 실패"

_H1 = re.compile(r"^# Probe 스카우트 리포트 — (\d{4}-\d{2}-\d{2}) · Pillar (P\d)\s*$")
_SCANNED = re.compile(r"^\*\*Papers scanned:\*\*\s*(.*)$")
_SURFACED = re.compile(r"^\*\*Papers surfaced \(게이트 통과\):\*\*\s*(.*)$")
_BANNED_META = re.compile(r"^\*\*(Run date|Agent version):\*\*")
_FILENAME_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})\.md$")

_SECTION_ORDER = "🔑🥇🥈🥉🌱📋📊🔍💡🔄🚫"
_MEDALS = ("🥇", "🥈", "🥉")
_PAPER_SECTIONS = (*_MEDALS, "🌱")

_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0001F000-\U0001F2FF️]"
)

_ARXIV_ID = re.compile(r"arxiv\.org/abs/(\d{4}\.\d{4,5})")
_PAPER_LINK_LINE = re.compile(r"^\[(?:arXiv:[^\]]+|DOI)\]\(https?://[^)]+\)\s*·")
_BUNDLED = re.compile(r"외\s*\d+\s*편")

_EXPLORE = "새 갈래"
_EXPLORE_AFTER = re.compile(r"· source: keyword-sweep · 새 갈래(?: ·|\s*$)")

_HEADLINE_MAX = 50
_BRIEF_LABELS = ("문제", "기존 한계", "핵심 방법", "차별점", "핵심 기여", "가치")
_BRIEF_HEADER = "### (b) 논문 요지"
_BRIEF_LABEL = re.compile(r"^- \*\*(?P<label>[^*]+)\*\* — \S")

_QUESTION_HEX = "d97706"
_LEGEND_HEADER = "🔑 참조 약어 풀이"
_LEGEND_ROW = re.compile(r'^\| <a id="ref-(?P<anchor>[A-Za-z0-9]+)"></a>!\[(?P<code>[A-Z0-9]+)\]\(https://img\.shields\.io/badge/(?P<badge>[A-Z0-9]+)-[0-9a-f]{6}\.svg\) \|')
_LINKED_BADGE = re.compile(r"\[!\[(?P<code>[A-Z0-9]+)\]\([^)]*\)\]\(#ref-(?P<anchor>[A-Za-z0-9]+)\)")
_CODE_SPAN = re.compile(r"`[^`]*`")

_RUN_H1 = re.compile(r"^# Probe 스카우트 회차 — (\d{4}-\d{2}-\d{2})\s*$")
_RUN_PILLARS = re.compile(r"^\*\*Pillars:\*\*\s*((?:P\d\s*)+)$")
_RUN_FAILED = re.compile(r"^\*\*Failed:\*\*\s*(P\d) — (\S.*)$")


class Section(NamedTuple):
    emoji: str
    header: str
    start: int
    body: list[tuple[int, str]]


def _split_sections(lines: list[str]) -> list[Section]:
    out: list[Section] = []
    for lineno, line in enumerate(lines, start=1):
        if line.startswith("## "):
            header = line[3:].strip()
            out.append(Section(header[:1] or "?", header, lineno, []))
        elif out:
            out[-1].body.append((lineno, line))
    return out


def _only(sections: list[Section], emojis) -> list[Section]:
    return [s for s in sections if s.emoji in emojis]


def _table_rows(section: Section, skip_header: bool = True):
    for lineno, line in section.body:
        stripped = line.strip()
        if stripped.startswith("|") and not stripped.startswith("|--"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not (skip_header and cells[0] == "Paper"):
                yield lineno, cells


def _score_cell(cells: list[str]) -> str | None:
    return next((c for c in cells if _ROW_SCORES.fullmatch(c)), None)


def _row_scores(cells: list[str]) -> dict[str, int]:
    """The scores a 🔍 or 📋 row states, empty when it has no score cell."""
    score_cell = _score_cell(cells)
    if score_cell is None:
        return {}
    dims = dict(zip(_SCORES, map(int, score_cell.split("·"))))
    after = cells[cells.index(score_cell) + 1:]
    if after and re.fullmatch(r"\d", after[0]):
        dims["Repro"] = int(after[0])
    return dims


def _short_of_gate(dims: dict[str, int]) -> list[str]:
    return [d for d in _GATE if dims[d] < 2]


def _lacks_focus(dims: dict[str, int]) -> bool:
    return max(dims["R"], dims["N"]) < 3


def _row_paper(cells: list[str]) -> str | None:
    return next((m.group(1) for c in cells if (m := _ARXIV_ID.search(c))), None)


def _scored(sections: list[Section], tables: str):
    """Every paper with scores: its line, arXiv id and scores."""
    for section in sections:
        if section.emoji in _PAPER_SECTIONS:
            pid = None
            for lineno, line in section.body:
                s = line.strip()
                if pid is None:
                    if _PAPER_LINK_LINE.match(s) and (m := _ARXIV_ID.search(s)):
                        pid = m.group(1)
                elif (m := _SCORE_LINE.match(s)):
                    yield lineno, pid, {k: int(m[k]) for k in _SCORES}
                    break
        elif section.emoji in tables:
            for lineno, cells in _table_rows(section):
                pid, dims = _row_paper(cells), _row_scores(cells)
                if pid and dims:
                    yield lineno, pid, dims


def _report_date(path: str) -> str | None:
    m = _FILENAME_DATE.search(os.path.basename(path))
    return m.group(1) if m else None


def _check_h1(lines: list[str], h1: re.Pattern, date: str, message: str):
    m = h1.match(lines[0])
    if not m:
        yield 1, message
    elif m.group(1) != date:
        yield 1, f"H1 date {m.group(1)} disagrees with the filename date {date}"


def _check_metadata(lines: list[str]):
    end = next((i for i, line in enumerate(lines) if i and line.strip() == "---"), len(lines))
    block = list(enumerate(lines[1:end], start=2))
    for lineno, line in block:
        if (m := _BANNED_META.match(line)):
            yield lineno, f"`{m.group(1)}:` line is dropped from the metadata block (AUTHORING §6)"

    scanned = next(((n, m.group(1).strip()) for n, line in block if (m := _SCANNED.match(line))), None)
    if not scanned:
        yield 2, "metadata block is missing the `**Papers scanned:**` line (AUTHORING §6)"
    else:
        lineno, value = scanned
        if len(value) > _SCANNED_MAX_CHARS:
            yield lineno, (f"`Papers scanned:` is {len(value)} chars, over the {_SCANNED_MAX_CHARS}-char cap — "
                           "drop the funnel arithmetic and the retry narration (AUTHORING §6)")
        if _RETRY.search(value) and _FINAL_FAILURE not in value:
            yield lineno, ("`Papers scanned:` narrates a retry that succeeded — only a call that ends in "
                           f"`{_FINAL_FAILURE}` is disclosed (AUTHORING §6)")

    surfaced = next(((n, m.group(1).strip()) for n, line in block if (m := _SURFACED.match(line))), None)
    if not surfaced:
        yield 2, "metadata block is missing the `**Papers surfaced (게이트 통과):**` line (AUTHORING §6)"
    elif not re.fullmatch(r"\d+", surfaced[1]):
        yield surfaced[0], (f"`Papers surfaced` must be a bare integer, got {surfaced[1]!r} — "
                            "the reasoning belongs in 🔄 (AUTHORING §6)")


def _check_order(lines: list[str]):
    last = _SECTION_ORDER[0]
    in_fence = False
    for lineno, line in enumerate(lines, start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif in_fence:
            continue
        elif line.startswith("###"):
            if _EMOJI.search(line):
                yield lineno, "emoji belongs on `##` headers only, not `###` (AUTHORING §2-3)"
        elif line.startswith("## "):
            text = line[3:].strip()
            emoji = text[:1]
            if not emoji or emoji not in _SECTION_ORDER:
                yield lineno, f"`##` header must open with a canonical emoji (AUTHORING §2-1): {text!r}"
                continue
            if _SECTION_ORDER.index(emoji) < _SECTION_ORDER.index(last):
                yield lineno, f"section {emoji} is out of canonical order — it follows {last} (AUTHORING §2-1)"
            last = emoji


def _pillar_hex() -> dict[str, str]:
    with open(os.path.join(REPO_ROOT, "site", "builder", "assets", "site.css"), encoding="utf-8") as fh:
        css = fh.read()
    out: dict[str, str] = {}
    for n, lum, chroma, hue in re.findall(r"--p(\d): oklch\(([\d.]+)% ([\d.]+) ([\d.]+)\)", css):
        if f"P{n}" in out:  # site.css repeats the tokens for the dark theme; the light set comes first
            continue
        L, C, h = float(lum) / 100, float(chroma), math.radians(float(hue))
        a, b = C * math.cos(h), C * math.sin(h)
        l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
        out[f"P{n}"] = "".join(f"{round(255 * min(1.0, max(0.0, enc(x)))):02x}" for x in rgb)
    return out


def badge(code: str, pillars: dict[str, str]) -> str:
    hexv = pillars.get(code, _QUESTION_HEX)
    return f'<a id="ref-{code}"></a>![{code}](https://img.shields.io/badge/{code}-{hexv}.svg)'


def _check_legend(sections: list[Section]):
    legend: dict[str, int] = {}
    cited: dict[str, int] = {}
    mentioned: set[str] = set()
    for section in sections:
        if section.header == _LEGEND_HEADER:
            for i, line in section.body:
                m = _LEGEND_ROW.match(line)
                if m:
                    if not (m["anchor"] == m["code"] == m["badge"]):
                        yield i, (f"legend row names `{m['anchor']}`, `{m['code']}` and `{m['badge']}` — "
                                  "one code throughout (AUTHORING §3-1)")
                    legend.setdefault(m["code"], i)
                elif line.startswith("| <a"):
                    yield i, ('legend row must open `| <a id="ref-<CODE>"></a>![<CODE>]'
                              "(https://img.shields.io/badge/<CODE>-<hex>.svg) |` (AUTHORING §3-1)")
            continue
        for i, line in section.body:
            prose = _CODE_SPAN.sub("", line)
            mentioned.update(re.findall(r"\b[PD][0-9][A-Z0-9]{0,3}\b", prose))
            for m in _LINKED_BADGE.finditer(prose):
                if m["code"] != m["anchor"]:
                    yield i, f"badge `{m['code']}` links `#ref-{m['anchor']}` (AUTHORING §3-1)"
                cited.setdefault(m["code"], i)
    for code, i in cited.items():
        if code not in legend:
            yield i, f"`{code}` is linked but has no legend row (AUTHORING §3-1)"
    for code, i in legend.items():
        if code not in cited and code not in mentioned:
            yield i, f"legend lists `{code}`, which the body never cites (AUTHORING §3-1)"


_MASKS = (
    _CODE_SPAN,
    re.compile(r"\$`[^`]*`\$|\$[^$\n]+\$"),
    re.compile(r"<!--.*?-->"),
    re.compile(r"~~[^~]+~~"),
    re.compile(r"\]\([^)\s]*\)"),
    re.compile(r"<https?://[^>]*>"),
)
_BARE_URL = re.compile(r"https?://\S+")
_HANGUL = re.compile(r"[\uac00-\ud7a3]")
_PUNCT = set(")]}.,:;!?'\"…·")


def _prose_lines(lines: list[str]):
    fence = math = comment = False
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            fence = not fence
            continue
        if stripped == "$$":
            math = not math
            continue
        if comment:
            comment = "-->" not in line
            continue
        if "<!--" in line and "-->" not in line.split("<!--", 1)[1]:
            comment = True
            line = line.split("<!--", 1)[0]
        if fence or math or stripped.startswith(">"):
            continue
        for mask in _MASKS:
            line = mask.sub(" ", line)
        yield lineno, line


def _check_render_traps(lines: list[str]):
    for lineno, line in _prose_lines(lines):
        if "~" in line:
            yield lineno, ("raw `~` in prose strikes text out on GitHub — `–` for a range, `약` for an "
                           "approximation (AUTHORING §4-6)")
        url = next((u for u in _BARE_URL.findall(line) if _HANGUL.search(u)), None)
        if url:
            yield lineno, (f"bare URL `{url[:60]}` runs into Hangul, which joins the href — write "
                           "`[텍스트](…)` (AUTHORING §4-7)")
        closers = [m.start() for m in re.finditer(r"\*\*", line)][1::2]
        if any(line[pos - 1] in _PUNCT and line[pos + 2:pos + 3].isalnum() for pos in closers):
            yield lineno, ("`**` closes after punctuation before a letter and publishes as asterisks — bold "
                           "the phrase, not its parenthesis (AUTHORING §4-8)")


def _check_near_misses(sections: list[Section]):
    for section in _only(sections, "🔍"):
        for lineno, cells in _table_rows(section, skip_header=False):
            row = f"🔍 row `{cells[0]}`"
            score_cell, dims = _score_cell(cells), _row_scores(cells)
            if not dims:
                if not any(c.startswith("R·N") for c in cells):
                    yield lineno, (f"{row} carries no `R·N·M·Real` score cell — the gate "
                                   "scores are what place a paper in this table (AUTHORING §5-5)")
                continue
            short = _short_of_gate(dims)
            names = ", ".join(_GATE[d] for d in short)
            if not short:
                yield lineno, (f"{row} scores {score_cell} — every gate dimension clears, so the "
                               "paper is surfaced, not held for its repository (AUTHORING §5-1, §5-5)")
            elif len(short) > 1:
                yield lineno, (f"{row} scores {score_cell}, short on {names} — 🔍 is "
                               "exactly one axis short, two or more is dropped (AUTHORING §5-5)")
            elif _lacks_focus({**dims, short[0]: 2}):
                yield lineno, (f"{row} scores {score_cell} — with {names} at 2 it still "
                               "scores no 3 on Relevance or Novelty, so it would not clear the gate "
                               "and is dropped (AUTHORING §5-1, §5-5)")


def _check_ranks(sections: list[Section]):
    seen: dict[str, int] = {}
    for section in _only(sections, _MEDALS):
        first = seen.setdefault(section.emoji, section.start)
        if first != section.start:
            yield section.start, (f"{section.emoji} is used again (first at line {first}) — each medal marks one "
                                  "rank, and papers below 🥉 are 📋 rows (AUTHORING §5-1)")
    for section in _only(sections, "📋"):
        if len(seen) < len(_MEDALS):
            yield section.start, ("📋 holds papers ranked below 🥉, so it needs all three medal sections "
                                  "above it (AUTHORING §5-1)")
        for lineno, cells in _table_rows(section):
            row = f"📋 row `{cells[0]}`"
            score_cell, dims = _score_cell(cells), _row_scores(cells)
            if not dims:
                yield lineno, f"{row} carries no `R·N·M·Real` score cell (AUTHORING §5-1)"
                continue
            short = _short_of_gate(dims)
            if short:
                yield lineno, (f"{row} scores {score_cell}, short on {', '.join(_GATE[d] for d in short)} — a 📋 "
                               "row is a surfaced paper and clears the gate (AUTHORING §5-1, §5-5)")
            elif _lacks_focus(dims):
                yield lineno, (f"{row} scores {score_cell} — the gate asks Relevance or "
                               "Novelty to score 3 (AUTHORING §5-1)")


def _check_surfaced_count(lines: list[str], sections: list[Section]):
    lineno, value = next(((n, m.group(1).strip()) for n, line in enumerate(lines, start=1)
                          if (m := _SURFACED.match(line))), (0, ""))
    if not re.fullmatch(r"\d+", value):
        return
    n_sections = len(_only(sections, _PAPER_SECTIONS))
    n_rows = sum(len(list(_table_rows(s))) for s in _only(sections, "📋"))
    if int(value) != n_sections + n_rows:
        yield lineno, (f"`Papers surfaced` is {value} but the report carries {n_sections} "
                       f"🥇 / 🥈 / 🥉 / 🌱 section(s) and {n_rows} 📋 row(s) (AUTHORING §6)")


def _check_section_set(sections: list[Section]):
    for emoji, header, start, _body in sections:
        if emoji in _OUT_OF_SET:
            yield start, f"{emoji} is not a §2-1 section — {_OUT_OF_SET[emoji]} (AUTHORING §2-1, §7-1)"
        elif emoji in _MEDALS and not _MEDAL_HEADER.match(header):
            yield start, (f"paper header {header!r} carries something after `논문 N` — the medal is the "
                          "rank and the code label the only priority marker (AUTHORING §2-1, §5-3)")
        elif emoji == "🌱" and not _PICK_HEADER.match(header):
            yield start, f"🌱 header {header!r} must read `## 🌱 논문 N — 인접 분야 픽` (AUTHORING §2-1)"


def _check_explore(sections: list[Section]):
    links = [(section.emoji, lineno, line.strip(), [f.strip() for f in line.split("·")])
             for section in sections for lineno, line in section.body if _PAPER_LINK_LINE.match(line.strip())]
    sweep_medal = any(emoji in ("🥇", "🥈") and "source: keyword-sweep" in fields
                      for emoji, _, _, fields in links)
    for emoji, lineno, text, fields in links:
        if _EXPLORE not in fields:
            continue
        if emoji != "🥉":
            yield lineno, f"`{_EXPLORE}` stands only on a 🥉 header line (AUTHORING §5-3)"
        elif not _EXPLORE_AFTER.search(text):
            yield lineno, f"`{_EXPLORE}` stands right after `source: keyword-sweep` (AUTHORING §5-3)"
        elif sweep_medal:
            yield lineno, (f"`{_EXPLORE}` marks a slot that did not open — a 🥇 or 🥈 already holds a "
                           "keyword-sweep paper (AUTHORING §5-3)")


def _check_bundles(sections: list[Section]):
    for section in _only(sections, ("🔍", "📋")):
        for lineno, cells in _table_rows(section):
            if _BUNDLED.search(cells[0]):
                yield lineno, (f"{section.emoji} table row bundles several papers behind one link "
                               f"({cells[0]!r}) — one row per paper (AUTHORING §7-2)")


def _check_headlines(sections: list[Section]):
    for section in _only(sections, _PAPER_SECTIONS):
        sub = None
        seen: set[str] = set()
        for lineno, line in section.body:
            s = line.strip()
            if s.startswith("### "):
                sub = s[4:7]
            elif sub in ("(b)", "(c)") and sub not in seen and s.startswith("- "):
                seen.add(sub)
                length = len(re.sub(r"\*\*|`", "", s[2:]).strip())
                if length > _HEADLINE_MAX:
                    yield lineno, (f"{sub} headline is {length} characters, over {_HEADLINE_MAX} — one line, "
                                   "the detail in the next bullet (AUTHORING §2-2)")


def _check_brief(sections: list[Section]):
    for section in _only(sections, _PAPER_SECTIONS):
        at = next((i for i, (_, line) in enumerate(section.body) if line.strip().startswith("### (b)")), None)
        if at is None:
            continue
        lineno, header = section.body[at]
        if header.strip() != _BRIEF_HEADER:
            yield lineno, f"(b) header must read `{_BRIEF_HEADER}` (AUTHORING §2-2)"
        brief = [line for _, line in section.body[at + 1:]]
        end = next((i for i, line in enumerate(brief) if line.startswith("### ")), len(brief))
        bullets = [_BRIEF_LABEL.match(line.rstrip()) for line in brief[:end] if line.startswith("- ")]
        labels = [m["label"].strip() if m else "" for m in bullets[1:]]
        if labels != list(_BRIEF_LABELS):
            got = ", ".join(label or "<unlabelled>" for label in labels) or "none"
            yield lineno, (f"{section.header}: (b) carries a headline and then `{' / '.join(_BRIEF_LABELS)}` "
                           f"once each, in order, as `- **<label>** — …` — found {got} (AUTHORING §2-2)")


def _check_score_lines(sections: list[Section]):
    for emoji, _header, _start, body in _only(sections, _PAPER_SECTIONS):
        link_at = next((i for i, (_, line) in enumerate(body) if _PAPER_LINK_LINE.match(line.strip())), None)
        if link_at is None:
            continue
        link_line, link = body[link_at]
        label = next((lb for lb in _CODE_LABELS if lb in link), None)
        lineno, text = next(((n, line.strip()) for n, line in body[link_at + 1:] if line.strip()), (link_line, ""))
        m = _SCORE_LINE.match(text)
        if not m:
            yield lineno, (f"{emoji} section has no score line under its header line — "
                           "`**점수 N/15** · R# · N# · M# · Real# · Repro# — <evidence>` (AUTHORING §5-1)")
            continue
        dims = {k: int(m[k]) for k in _SCORES}
        if sum(dims.values()) != int(m["total"]):
            yield lineno, (f"score line states {m['total']}/15 but its five scores sum to "
                           f"{sum(dims.values())} (AUTHORING §5-1)")
        short = _short_of_gate(dims)
        if short:
            yield lineno, (f"surfaced with {', '.join(f'{k}{dims[k]}' for k in short)} — the three gate "
                           "dimensions are each >= 2, and a paper short of one belongs in 🔍 "
                           "(AUTHORING §5-1, §5-5)")
        elif emoji in _MEDALS and _lacks_focus(dims):
            yield lineno, (f"surfaced with R{dims['R']} · N{dims['N']} — the gate asks Relevance or Novelty "
                           "to score 3, the 🌱 pick alone excepted (AUTHORING §5-1)")
        if dims["Repro"] >= 2 and _UNCONFIRMED.search(m["evidence"]):
            yield lineno, ("Repro scores >= 2 while its evidence says the signal is unconfirmed — an absent "
                           "signal scores 0 (AUTHORING §5-2)")
        implied = _LABEL_OF_REPRO.get(dims["Repro"])
        if label != implied:
            yield lineno, (f"Repro{dims['Repro']} implies {implied or 'no code label'}, the header line has "
                           f"{label or 'none'} (AUTHORING §5-3)")
    for section in _only(sections, "📋"):
        for lineno, cells in _table_rows(section):
            dims = _row_scores(cells)
            total = next((c for c in cells if re.fullmatch(r"\d{1,2}/15", c)), None)
            if "Repro" not in dims or total is None:
                continue
            if sum(dims.values()) != int(total.split("/")[0]):
                yield lineno, (f"📋 row `{cells[0]}` states {total} but its scores sum to "
                               f"{sum(dims.values())} (AUTHORING §5-1)")
            label = next((c for c in cells if c in _CODE_LABELS), None)
            if label != _LABEL_OF_REPRO.get(dims["Repro"]):
                yield lineno, (f"📋 row `{cells[0]}` scores Repro {dims['Repro']} but reads "
                               f"{label or 'no code label'} (AUTHORING §5-3)")


def _read_sections(path: str) -> list[Section]:
    with open(path, encoding="utf-8") as fh:
        return _split_sections(fh.read().split("\n"))


def _judged(sections: list[Section]) -> dict[str, tuple[int, dict[str, int]]]:
    """A run file's 📐 rows by arXiv id."""
    out: dict[str, tuple[int, dict[str, int]]] = {}
    for section in _only(sections, "📐"):
        for lineno, cells in _table_rows(section):
            pid = _row_paper(cells)
            digits = [int(c) for c in cells if re.fullmatch(r"[0-3]", c)]
            if pid and len(digits) >= 3:
                out[pid] = (lineno, dict(zip(_PAPER_DIMENSIONS, digits)))
    return out


def _earlier_sources(root: str, date: str) -> dict[str, tuple[str, str, dict[str, int]]]:
    """Each paper's latest judgement in the window before `date`, the lowest pillar of that day's."""
    floor = (datetime.date.fromisoformat(date) - datetime.timedelta(days=_CARRY_WINDOW_DAYS)).isoformat()
    best: dict[str, tuple[str, str, dict[str, int]]] = {}
    for other in sorted(glob.glob(os.path.join(root, "P[0-9]", "*.md"))):
        odate = _report_date(other)
        if odate is None or not (floor <= odate < date):
            continue
        pillar = os.path.basename(os.path.dirname(other))
        for _lineno, pid, dims in _scored(_read_sections(other), tables="📋"):
            if pid not in best or odate > best[pid][0]:
                best[pid] = (odate, pillar, dims)
    return best


def _disagreements(ours: dict[str, int], theirs: dict[str, int]) -> str:
    return ", ".join(f"{k} {ours[k]} vs {theirs[k]}" for k in _PAPER_DIMENSIONS
                     if k in ours and k in theirs and ours[k] != theirs[k])


def _check_against_run(root: str, date: str, sections: list[Section]):
    run = os.path.join(root, "runs", f"{date}.md")
    if not os.path.exists(run):
        yield 1, f"no run file `tracks/scouting/runs/{date}.md` beside this report (AUTHORING §8)"
        return
    judged = _judged(_read_sections(run))
    for lineno, pid, dims in _scored(sections, tables="📋🔍"):
        if pid not in judged:
            yield lineno, f"{pid} has no 📐 row in `tracks/scouting/runs/{date}.md` (AUTHORING §8)"
        elif off := _disagreements(dims, judged[pid][1]):
            yield lineno, (f"{pid} disagrees with the run file on {off} — Methodology, Real and "
                           "Reproducibility are judged once per run (AUTHORING §5-4)")


def check_run_file(lines: list[str], root: str, date: str):
    yield from _check_h1(lines, _RUN_H1, date, "H1 must read `# Probe 스카우트 회차 — YYYY-MM-DD` (AUTHORING §8)")
    pillars: list[str] = []
    failed: set[str] = set()
    for line in lines:
        if line.strip() == "---":
            break
        if (m := _RUN_PILLARS.match(line)):
            pillars = m.group(1).split()
        elif (m := _RUN_FAILED.match(line)):
            failed.add(m.group(1))
    if not pillars:
        yield 2, "the run file is missing its `**Pillars:**` line (AUTHORING §8)"
    for p in pillars:
        reported = os.path.exists(os.path.join(root, p, f"{date}.md"))
        if p not in failed and not reported:
            yield 2, (f"{p} is listed and not `Failed:`, but `tracks/scouting/{p}/{date}.md` "
                      "does not exist (AUTHORING §8)")
        if p in failed and reported:
            yield 2, f"{p} is `Failed:` but `tracks/scouting/{p}/{date}.md` exists (AUTHORING §8)"
    sections = _split_sections(lines)
    emojis = [s.emoji for s in sections]
    if emojis != ["📐"]:
        yield 1, (f"the run file's sections are {' '.join(emojis) or 'none'}, and must be "
                  "📐 alone (AUTHORING §8)")
    earlier = _earlier_sources(root, date)
    for pid, (lineno, dims) in _judged(sections).items():
        if pid not in earlier:
            continue
        sdate, spillar, sdims = earlier[pid]
        if off := _disagreements(dims, sdims):
            yield lineno, (f"{pid} disagrees with {spillar} {sdate} on {off} — a "
                           "paper scored in the window keeps that judgement (AUTHORING §5-4)")


def check_report(lines: list[str], root: str, date: str):
    yield from _check_h1(lines, _H1, date,
                         "H1 must read `# Probe 스카우트 리포트 — YYYY-MM-DD · Pillar P#` (AUTHORING §6)")
    sections = _split_sections(lines)
    for check in (_check_metadata, _check_order, _check_render_traps):
        yield from check(lines)
    for check in (_check_bundles, _check_explore, _check_near_misses, _check_ranks, _check_section_set,
                  _check_score_lines, _check_headlines, _check_brief, _check_legend):
        yield from check(sections)
    yield from _check_surfaced_count(lines, sections)
    yield from _check_against_run(root, date, sections)


def check_file(path: str, lines: list[str]) -> list[tuple[int, str]]:
    date = _report_date(path)
    if date is None:
        return [(0, "filename must be `YYYY-MM-DD.md`")]
    folder = os.path.dirname(path)
    check = check_run_file if os.path.basename(folder) == "runs" else check_report
    return sorted(check(lines, os.path.dirname(folder), date))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check scouting reports against the tracks/scouting/AUTHORING.md output contract."
    )
    parser.add_argument("paths", nargs="*",
                        help="reports and run files to scan (default: tracks/scouting/P*/*.md, tracks/scouting/runs/*.md)")
    parser.add_argument("--badge", nargs="+", metavar="CODE",
                        help="print the legend cell for each P#/D# code, colored from site.css, and exit")
    args = parser.parse_args()

    if args.badge:
        pillars = _pillar_hex()
        for code in args.badge:
            print(badge(code, pillars))
        return 0

    reports = args.paths or repo_glob("tracks/scouting/P[0-9]/*.md", "tracks/scouting/runs/*.md")
    if not reports:
        return give_up()
    return report(scan(reports, check_file), f"violation(s) across {len(reports)} report(s)",
                  f"{len(reports)} report(s) scanned")


if __name__ == "__main__":
    sys.exit(main())
