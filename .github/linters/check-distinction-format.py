#!/usr/bin/env python3
"""Check the private `/distinguish` folder (`PROBE_PRIVATE_DIR`) against tracks/distinction/AUTHORING.md.
§1 versus notes match `BASKET.md` rows and rewrites.  §3-1 / §4 headers, metadata, verdicts, anchors.
§3-2 scoreboard rows and columns.  §3-3 run report headers and `probe-state` fence.
§3-4 idea labels and `D#`.  §3-5 code note headers, anchors, table, chart fences.
§5 caps.  §6 no pointer words for our side.  §7 no `MY-METHOD.md` §6 string.
inputs: `BASKET.md` and `MY-METHOD.md` parse.
Exit codes: 0 clean, 1 violations, 2 no folder.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from typing import NamedTuple

from lintlib import (
    BULLET, ERRATA_COUNT, ERRATA_VERDICTS, FENCE, NONE_BULLET, REPO_ROOT, Note, alias_slug, folder_main,
    forbidden_strings, has_rewrite, named, opens_with, outside_fences, read_lines, repo_glob, split_sections,
    table_rows,
)

_ARXIV_ID = re.compile(r"^\d{4}\.\d{5}$")
_ALIAS_SLUG = r"[^\s/-]+(?:-[^\s/-]+)*"
_LEDGER_NAME = re.compile(rf"^(\d{{4}}\.\d{{5}})--({_ALIAS_SLUG})\.md$")
_DISSECT_NAME = re.compile(rf"^(\d{{4}}\.\d{{5}})--({_ALIAS_SLUG})--([a-z0-9_]+)\.md$")
_RUN_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
_ARXIV_IN = re.compile(r"\b\d{4}\.\d{5}\b")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_ROLES = ("baseline", "nearest", "threat", "donor")
_STATUSES = ("active", "parked", "graduated")
_VERDICTS = ("지지", "무관", "위협", "반박")
_FILL_VERDICTS = ("메운다", "부분", "못 메운다")

_ACTIVE_CAP = 12
_IDEAS_PER_LEDGER = 2
_IDEAS_PER_RUN = 3
_LEDGER_PROSE_MAX = 7000
_IDEAS_PER_DISSECTION = 3
_DISSECTION_PROSE_MAX = 20000
_CHARTS_PER_DISSECTION = 3

_LEDGER_SPINE = (
    "## 1 공통", "## 2 차이", "## 3 그들의 빈자리", "## 4 내 방법이 메우는가",
    "## 5 그들을 개선할 아이디어", "## 6 위협", "## 7 최저가 반증 실험",
)
_RUN_SPINE = (
    "## 1 코퍼스 변화", "## 2 바구니 변화", "## 3 방법론 변화", "## 4 점수판 변화",
    "## 5 새 아이디어", "## 6 제안", "## 7 다음 행동",
)
_RUN_AUDIT = "## 8 감사"
_DISSECT_SPINE = (
    "## 1 재작성본 정오표", "## 2 동기", "## 3 공통", "## 4 구성요소 대조",
    "## 5 실험 설정", "## 6 결과 대조", "## 7 빈자리와 메움", "## 8 빌려 올 것",
    "## 9 반증 실험",
)
_METHOD_SPINE = (
    "## 0. 문제의식", "## 1. 주장", "## 2. 방법", "## 3. 측정",
    "## 4. 알려진 약점", "## 5. 진행 중", "## 6. 외부 발화 금지",
)
_IDEA_LABELS = (
    "**조합**", "**왜 어느 쪽도 혼자 못 하나**", "**움직이는 결정**",
    "**가장 싼 반증 실험**", "**이미 있는 것**",
)
_STATE_KEYS = ("run", "corpus_head", "method", "codemap", "basket", "related")

_H3 = re.compile(r"^### ")

_LEDGER_META = re.compile(
    r"^Role: (baseline|nearest|threat|donor) · Claims: (C\d+(?:, C\d+)*) · "
    r"Rewrite: (?:tracks/)?analysis/(\d{4}\.\d{5})\.md · Method: [0-9a-f]{7} · Run: \d{4}-\d{2}-\d{2}$"
)
_DISSECT_H1 = re.compile(r"^# .+ × [a-z0-9_]+ — \S")
_DISSECT_META = re.compile(
    r"^Paper: (\d{4}\.\d{5}) · Scope: ([a-z0-9_]+) · Rewrite: (?:tracks/)?analysis/(\d{4}\.\d{5})\.md · "
    r"Code: [0-9a-f]{7,12} · Method: [0-9a-f]{7} · Run: \d{4}-\d{2}-\d{2}$"
)
_MATRIX_META = re.compile(r"^Method: [0-9a-f]{7} · Run: \d{4}-\d{2}-\d{2}$")
_RUN_H1 = re.compile(r"^# (\d{4}-\d{2}-\d{2}) 회차 보고$")
_MATRIX_H1 = "# 주장 × 바구니"

_PAPER_ANCHOR = re.compile(r"`[^`§]+ §[1-4] [^`]+`")
_CLAIM_ANCHOR = re.compile(r"`C\d+`")
_METHOD_ANCHOR = re.compile(r"`METHOD §[0-6]`")
_CODE_ANCHOR = re.compile(r"`[^`\s:]+:\d+`")
_CFG_ANCHOR = re.compile(r"`cfg:[^`\s]+`")
_CLAIM_OR_METHOD = re.compile(f"{_CLAIM_ANCHOR.pattern}|{_METHOD_ANCHOR.pattern}")
_CODE_OR_CFG = re.compile(f"{_CODE_ANCHOR.pattern}|{_CFG_ANCHOR.pattern}")
_SCOPE_ANCHOR = re.compile(f"{_CODE_OR_CFG.pattern}|{_METHOD_ANCHOR.pattern}")
_QUOTE_ANCHOR = re.compile(r'원문 §[^\s"]+ "[^"]*[A-Za-z][^"]{11,}"|원문 미확인')
_DECISION_TOKEN = re.compile(r"\bD\d[A-Z]{2}\b")
_CLAIM_HEADING = re.compile(r"^#### \[(C\d+)\] \S")
_DECISION_HEADING = re.compile(r"^#### \[(D\d[A-Z]{2})\]")
_MATRIX_HEAD_CELL = re.compile(r"^.+ \((\d{4}\.\d{5})\)$")
_POINTER = re.compile(r"이 방법|이 범위|내 방법|우리(?=[는의가도]|\s)")
_QUOTED = re.compile(r'"[^"]*"')


class Inputs(NamedTuple):
    basket: dict[str, dict]
    claims: set[str]
    forbidden: list[str]
    decisions: set[str]


def read_basket(path: str, findings: list[tuple[int, str]]) -> dict[str, dict]:
    lines = read_lines(path)
    if lines is None:
        findings.append((0, "inputs: BASKET.md is unreadable"))
        return {}
    rows: dict[str, dict] = {}
    header_seen = False
    for lineno, cells in table_rows(enumerate(lines, start=1)):
        if not header_seen:
            header_seen = cells[:5] == ["arXiv", "alias", "role", "claims", "status"]
            if not header_seen:
                findings.append((lineno, "inputs: table header is not `| arXiv | alias | role | claims | status | note |` (SETUP §2-1)"))
                return {}
            continue
        if len(cells) < 5:
            findings.append((lineno, "inputs: row has fewer than five cells (SETUP §2-1)"))
            continue
        pid, alias, role, claims, status = cells[:5]
        if not _ARXIV_ID.match(pid):
            findings.append((lineno, f"inputs: `{pid}` is not a bare arXiv id (SETUP §2-1)"))
            continue
        if pid in rows:
            findings.append((lineno, f"inputs: duplicate basket row for {pid} (SETUP §2-1)"))
            continue
        if role not in _ROLES:
            findings.append((lineno, f"inputs: role `{role}` not in {', '.join(_ROLES)} (SETUP §2-1)"))
        if status not in _STATUSES:
            findings.append((lineno, f"inputs: status `{status}` not in {', '.join(_STATUSES)} (SETUP §2-1)"))
        if "--" in alias:
            findings.append((lineno, f"inputs: alias `{alias}` holds `--`, the file-name separator (AUTHORING §2)"))
        claim_ids = [c.strip() for c in claims.split(",") if c.strip()]
        rows[pid] = {"alias": alias, "role": role, "claims": claim_ids, "status": status}
    active = sum(1 for r in rows.values() if r["status"] == "active")
    if active > _ACTIVE_CAP:
        findings.append((0, f"§5 {active} active rows, cap is {_ACTIVE_CAP}"))
    return rows


def read_method(path: str, findings: list[tuple[int, str]]) -> tuple[set[str], list[str]]:
    lines = read_lines(path)
    if lines is None:
        findings.append((0, "inputs: MY-METHOD.md is unreadable"))
        return set(), []
    method = Note(lines)
    for want in _METHOD_SPINE:
        if want not in method.headers:
            findings.append((0, f'inputs: MY-METHOD.md lacks "{want}" (SETUP §2-2)'))
    claims: set[str] = set()
    for header, _, body in method.parts:
        if header != _METHOD_SPINE[1]:
            continue
        for heading, lineno, claim_body in split_sections(outside_fences(body), _CLAIM_HEADING):
            code = _CLAIM_HEADING.match(heading).group(1)
            if code in claims:
                findings.append((lineno, f"inputs: {code} is declared twice (SETUP §2-2)"))
            claims.add(code)
            if not any(BULLET.match(raw) for _, raw in claim_body):
                findings.append((lineno, f"inputs: {code} has no bullet under its heading (SETUP §2-2)"))
    if not claims:
        findings.append((0, "inputs: MY-METHOD.md §1 declares no `#### [C<n>]` claim (SETUP §2-2)"))
    if not any(re.match(r"^name: \S", raw) for raw in lines):
        findings.append((0, "inputs: MY-METHOD.md has no `name:` line (SETUP §2-2)"))
    return claims, forbidden_strings(method)


def _decision_ids() -> set[str]:
    return {m.group(1) for path in repo_glob("context/P[0-9].md")
            for raw in read_lines(os.path.join(REPO_ROOT, path)) or []
            if (m := _DECISION_HEADING.match(raw))}


def _check_rewrite(pid: str):
    if not has_rewrite(pid):
        yield 0, f"§1 tracks/analysis/{pid}.md does not exist — the paper has no rewrite"


def _check_anchors(note: Note, key: str, under: str, want: str, *patterns: re.Pattern):
    for ln, raw in note.entries(key):
        if not all(p.search(raw) for p in patterns):
            yield ln, f"§4 bullet under {under} lacks {want}"


def _check_filled(note: Note, keys: tuple[str, ...], rule: str, when: str = "there is nothing"):
    for key in keys:
        if key in note.sections and not note.bullets(key):
            yield 0, f"{rule} {key[3:]} holds no bullet (write `- 없음` when {when})"


def _check_experiment(note: Note, key: str, rule: str):
    bullets = note.bullets(key)
    if not bullets:
        yield 0, f"{rule} {key[5:]} holds no bullet"
    elif not any(raw.strip() == NONE_BULLET or _CFG_ANCHOR.search(raw) for _, raw in bullets):
        yield bullets[0][0], f"§4 {key[5:]} names no `cfg:` key"


def _check_ideas(note: Note, key: str, cap: int, decisions: set[str]):
    ideas = split_sections(note.sections.get(key, []), _H3)
    if len(ideas) > cap:
        yield ideas[cap][1], f"§5 {len(ideas)} ideas under {key[5:]}, cap is {cap}"
    for _, at, body in ideas:
        bullets = [raw for _, raw in body if BULLET.match(raw)]
        found = [label for raw in bullets for label in _IDEA_LABELS if raw.startswith("- " + label)]
        if found != list(_IDEA_LABELS):
            yield at, "§3-4 idea does not carry the five labels in order: " + " · ".join(_IDEA_LABELS)
        for raw in bullets:
            if not raw.startswith("- **움직이는 결정**"):
                continue
            codes = _DECISION_TOKEN.findall(raw)
            if not codes:
                yield at, "§3-4 **움직이는 결정** names no `D#`"
            for code in codes:
                if decisions and code not in decisions:
                    yield at, f"§3-4 {code} is in no pillar's Open Questions"


def _chart_fences(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    start, buf = 0, None
    for lineno, raw in body:
        if buf is None:
            if raw.strip() == "```probe-chart":
                start, buf = lineno, []
        elif FENCE.match(raw):
            out.append((start, "\n".join(buf)))
            buf = None
        else:
            buf.append(raw)
    return out


def _check_charts(note: Note, home: str):
    for key, body in note.sections.items():
        fences = _chart_fences(body)
        if key != home:
            for ln, _ in fences:
                yield ln, "§3-5 a ```probe-chart stands outside 6 결과 대조"
            continue
        if len(fences) > _CHARTS_PER_DISSECTION:
            yield fences[0][0], f"§5 {len(fences)} charts, ceiling is {_CHARTS_PER_DISSECTION}"
        for ln, text in fences:
            try:
                spec = json.loads(text)
            except json.JSONDecodeError as err:
                yield ln, f"§3-5 ```probe-chart is not JSON — {err}"
                continue
            # `builder.charts` must stay standard-library only: this lint imports it.
            sys.path.insert(0, os.path.join(REPO_ROOT, "site"))
            from builder import charts
            for problem in charts.problems("", "chart", spec):
                yield ln, "§3-5 " + problem.lstrip(": ")
            if isinstance(spec, dict) and "omitted" not in spec:
                yield ln, "§3-5 ```probe-chart has no `omitted` — the source rows it leaves out"


def _check_prose(lines: list[str], ceiling: int):
    prose = sum(len(raw) for _, raw in outside_fences(enumerate(lines, start=1)))
    if prose > ceiling:
        yield 0, f"§5 {prose} characters of prose, ceiling is {ceiling}"


def _check_claim_tokens(lines: list[str], claims: set[str]):
    for lineno, raw in enumerate(lines, start=1):
        for anchor in _CLAIM_ANCHOR.findall(raw):
            if anchor.strip("`") not in claims:
                yield lineno, f"§4 {anchor} is not a claim in `MY-METHOD.md` §1"


def _check_wording(lines: list[str], forbidden: list[str]):
    for lineno, raw in enumerate(lines, start=1):
        if any(text in raw for text in forbidden):
            yield lineno, "§7 carries a `MY-METHOD.md` §6 string"
        if not raw.startswith("## ") and (m := _POINTER.search(_QUOTED.sub("", raw))):
            yield lineno, f"§6 `{m.group(0)}` points at our side — write its name"


def check_ledger(path: str, inputs: Inputs):
    m = _LEDGER_NAME.match(os.path.basename(path))
    if not m:
        yield 0, "§3-1 file name is not `<arxiv-id>--<alias>.md`"
        return
    pid, slug = m.groups()
    row = inputs.basket.get(pid)
    if row is None:
        yield 0, f"§1 {pid} is not a `BASKET.md` row"
    elif slug != alias_slug(row["alias"]):
        yield 0, f"§1 the file name says `{slug}`, the `BASKET.md` alias makes `{alias_slug(row['alias'])}` — rename the note and its page"
    yield from _check_rewrite(pid)
    lines = read_lines(path)
    if lines is None:
        yield 0, "unreadable"
        return
    note = Note(lines)

    if not re.match(r"# \S", note.title):
        yield 1, "§3-1 line 1 is not the H1"
    m = _LEDGER_META.match(note.meta)
    if not m:
        yield note.meta_line, "§3-1 metadata line is not `Role: … · Claims: … · Rewrite: tracks/analysis/<id>.md · Method: <7 hex> · Run: YYYY-MM-DD`"
    else:
        role, claims, rewrite = m.groups()
        if rewrite != pid:
            yield note.meta_line, f"§3-1 `Rewrite:` names {rewrite}, the file is {pid}"
        if row and role != row["role"]:
            yield note.meta_line, f"§3-1 `Role:` is {role}, `BASKET.md` says {row['role']}"
        if row and row["claims"] and claims.split(", ") != row["claims"]:
            yield note.meta_line, "§3-1 `Claims:` differs from the `BASKET.md` row"

    if note.headers != list(_LEDGER_SPINE):
        yield note.first_header, "§3-1 the `##` headers are not the seven of the spine, verbatim and in order"
    shared, differences, gaps, filled, ideas, threats, experiment = _LEDGER_SPINE

    yield from _check_anchors(note, shared, shared[3:], "a paper anchor and a `C#` / `METHOD §n` anchor",
                              _PAPER_ANCHOR, _CLAIM_OR_METHOD)
    yield from _check_anchors(note, differences, differences[3:],
                              "a paper anchor and a `path:line` / `cfg:key` / `METHOD §n` anchor",
                              _PAPER_ANCHOR, _SCOPE_ANCHOR)
    for key in (gaps, threats):
        yield from _check_anchors(note, key, key[3:], "a paper anchor and a quote anchor",
                                  _PAPER_ANCHOR, _QUOTE_ANCHOR)
    for ln, raw in note.entries(filled):
        if not raw.startswith(tuple(f"- {v} " for v in _FILL_VERDICTS)):
            yield ln, "§3-1 bullet under 내 방법이 메우는가 does not open with 메운다 / 부분 / 못 메운다"
        if not _METHOD_ANCHOR.search(raw):
            yield ln, "§4 bullet under 내 방법이 메우는가 lacks a `METHOD §n` anchor"
    yield from _check_experiment(note, experiment, "§3-1")
    yield from _check_filled(note, (shared, differences, gaps, filled, threats), "§3-1")
    yield from _check_ideas(note, ideas, _IDEAS_PER_LEDGER, inputs.decisions)
    yield from _check_prose(lines, _LEDGER_PROSE_MAX)
    yield from _check_claim_tokens(lines, inputs.claims)
    yield from _check_wording(lines, inputs.forbidden)


def check_dissection(path: str, inputs: Inputs):
    pid, slug, scope = _DISSECT_NAME.match(os.path.basename(path)).groups()
    yield from _check_rewrite(pid)
    lines = read_lines(path)
    if lines is None:
        yield 0, "unreadable"
        return
    note = Note(lines)

    made = alias_slug(note.title[2:].partition(" × ")[0])
    if not _DISSECT_H1.match(note.title):
        yield 1, "§3-5 line 1 is not the H1 `# <alias> × <scope> — <한 문장>`"
    elif f" × {scope} — " not in note.title:
        yield 1, f"§3-5 the H1 does not name the scope `{scope}`"
    elif made != slug:
        yield 1, f"§3-5 the file name says `{slug}`, the H1 alias makes `{made}`"
    m = _DISSECT_META.match(note.meta)
    if not m:
        yield note.meta_line, "§3-5 metadata line is not `Paper: <id> · Scope: <scope> · Rewrite: tracks/analysis/<id>.md · Code: <hash> · Method: <7 hex> · Run: YYYY-MM-DD`"
    elif m.groups() != (pid, scope, pid):
        yield note.meta_line, "§3-5 metadata `Paper:` / `Scope:` / `Rewrite:` disagree with the file name"

    if note.headers != list(_DISSECT_SPINE):
        yield note.first_header, "§3-5 the `##` headers are not the nine of the spine, verbatim and in order"
    errata, motive, shared, stages, setup, results, gaps, ideas, runs = _DISSECT_SPINE

    opening = next(((ln, raw) for ln, raw in outside_fences(note.sections.get(errata, [])) if raw.strip()), None)
    if opening and not ERRATA_COUNT.match(opening[1].strip()):
        yield opening[0], "§3-5 정오표 does not open with `점검 N · 맞음 n · 틀림 n · 과장 n · 원문 없음 n`"
    for ln, raw in note.entries(errata):
        verdict = opens_with(raw, ERRATA_VERDICTS)
        if not verdict:
            yield ln, "§3-5 정오표 bullet does not open with 맞음 / 틀림 / 과장 / 원문 없음"
        if not _PAPER_ANCHOR.search(raw):
            yield ln, "§4 정오표 bullet lacks a paper anchor — where the rewrite says it"
        if verdict != "원문 없음" and not _QUOTE_ANCHOR.search(raw):
            yield ln, "§4 정오표 bullet lacks a quote anchor"

    yield from _check_anchors(note, shared, shared[5:],
                              "a paper anchor and a `path:line` / `cfg:key` / `METHOD §n` anchor",
                              _PAPER_ANCHOR, _SCOPE_ANCHOR)
    yield from _check_anchors(note, stages, stages[5:], "a paper anchor and a `path:line` / `cfg:key` anchor",
                              _PAPER_ANCHOR, _CODE_OR_CFG)

    setup_body = list(outside_fences(note.sections.get(setup, [])))
    rows = list(table_rows(setup_body))
    if not rows and not any(raw.strip() == NONE_BULLET for _, raw in setup_body):
        yield 0, "§3-5 실험 설정 holds no table (write `- 없음` when there is nothing)"
    for ln, cells in rows[1:]:
        if cells[-1] != "없음" and not _SCOPE_ANCHOR.search(cells[-1]):
            yield ln, "§4 실험 설정 row's scope cell lacks a `path:line` / `cfg:key` / `METHOD §n` anchor or `없음`"

    yield from _check_anchors(note, results, results[5:], "a quote anchor or `원문 미확인`", _QUOTE_ANCHOR)
    for ln, raw in note.entries(gaps):
        if not opens_with(raw, _FILL_VERDICTS):
            yield ln, "§3-5 bullet under 빈자리와 메움 does not open with 메운다 / 부분 / 못 메운다"
        if not _QUOTE_ANCHOR.search(raw):
            yield ln, "§4 bullet under 빈자리와 메움 lacks a quote anchor or `원문 미확인`"

    yield from _check_experiment(note, runs, "§3-5")
    yield from _check_filled(note, (motive, shared, stages, results, gaps), "§3-5")
    yield from _check_ideas(note, ideas, _IDEAS_PER_DISSECTION, inputs.decisions)
    yield from _check_charts(note, results)
    yield from _check_prose(lines, _DISSECTION_PROSE_MAX)
    yield from _check_claim_tokens(lines, inputs.claims)
    yield from _check_wording(lines, inputs.forbidden)


def check_matrix(path: str, inputs: Inputs):
    lines = read_lines(path)
    if lines is None:
        yield 0, "unreadable"
        return
    note = Note(lines)
    if note.title.rstrip() != _MATRIX_H1:
        yield 1, f"§3-2 line 1 is not `{_MATRIX_H1}`"
    if not _MATRIX_META.match(note.meta):
        yield note.meta_line, "§3-2 metadata line is not `Method: <7 hex> · Run: YYYY-MM-DD`"

    header: list[str] | None = None
    seen_rows: set[str] = set()
    for lineno, cells in table_rows(enumerate(lines, start=1)):
        if header is None:
            header = cells
            ids = []
            for cell in cells[1:]:
                m = _MATRIX_HEAD_CELL.match(cell)
                if m:
                    ids.append(m.group(1))
                else:
                    yield lineno, f"§3-2 column head `{cell}` is not `<alias> (<arxiv-id>)`"
            if ids != [pid for pid, r in inputs.basket.items() if r["status"] == "active" and has_rewrite(pid)]:
                yield lineno, "§3-2 columns are not the active rewritten basket rows in `BASKET.md` order"
            continue
        label = cells[0]
        if label not in inputs.claims:
            yield lineno, f"§3-2 row `{label}` is not a claim in `MY-METHOD.md` §1"
        seen_rows.add(label)
        if len(cells) != len(header):
            yield lineno, "§3-2 row does not have one cell per column"
        for cell in cells[1:]:
            if not any(cell == v or cell.startswith(v + " ") for v in _VERDICTS):
                yield lineno, f"§3-2 cell `{cell[:20]}` does not open with 지지 / 무관 / 위협 / 반박"
    if header is None:
        yield 0, "§3-2 no table"
    for code in sorted(inputs.claims - seen_rows):
        yield 0, f"§3-2 claim {code} has no row"
    yield from _check_wording(lines, inputs.forbidden)


def _check_state(lines: list[str], date: str):
    """The ```probe-state block that closes a run report."""
    # `start` is the opening fence's line number, and so the index of the line after it.
    start = max((ln for ln, raw in enumerate(lines, start=1) if raw.strip() == "```probe-state"), default=None)
    if start is None:
        yield len(lines), "§3-3 no closing ```probe-state block"
        return
    end = next((i for i in range(start, len(lines)) if lines[i].strip() == "```"), None)
    if end is None:
        yield start, "§3-3 probe-state fence is not closed"
    elif any(raw.strip() for raw in lines[end + 1:]):
        yield start, "§3-3 probe-state is not the last thing in the file"
    try:
        state = json.loads("\n".join(lines[start:end]))
    except ValueError:
        yield start + 1, "§3-3 probe-state is not valid JSON"
        return
    if not isinstance(state, dict):
        yield start + 1, "§3-3 probe-state is not a JSON object"
        return
    for key in _STATE_KEYS:
        if key not in state:
            yield start + 1, f"§3-3 probe-state lacks `{key}`"
    if state.get("run") != date:
        yield start + 1, "§3-3 probe-state `run` differs from the file date"
    if not isinstance(state.get("related"), dict):
        yield start + 1, "§3-3 probe-state `related` is not an object of id -> [ids]"
    results = state.get("results")
    if results is not None and not (isinstance(results, list) and all(isinstance(r, str) for r in results)):
        yield start + 1, "§3-3 probe-state `results` is not a list of run ids"
    verified = state.get("verified")
    if verified is not None and not (
        isinstance(verified, dict)
        and all(_ARXIV_ID.match(k) and isinstance(v, str) and _DATE.match(v) for k, v in verified.items())
    ):
        yield start + 1, "§3-3 probe-state `verified` is not an object of id -> YYYY-MM-DD"


def check_run(path: str, inputs: Inputs):
    m = _RUN_NAME.match(os.path.basename(path))
    if not m:
        yield 0, "§3-3 file name is not `YYYY-MM-DD.md`"
        return
    date = m.group(1)
    lines = read_lines(path)
    if lines is None:
        yield 0, "unreadable"
        return
    note = Note(lines)
    h1 = _RUN_H1.match(note.title)
    if not h1:
        yield 1, "§3-3 line 1 is not `# YYYY-MM-DD 회차 보고`"
    elif h1.group(1) != date:
        yield 1, f"§3-3 H1 date {h1.group(1)} differs from the file name"

    if note.headers not in ([*_RUN_SPINE], [*_RUN_SPINE, _RUN_AUDIT]):
        yield note.first_header, "§3-3 the `##` headers are not the seven of the spine and an optional `8 감사`, verbatim and in order"
    ideas = _RUN_SPINE[4]
    yield from _check_filled(note, tuple(k for k in _RUN_SPINE if k != ideas), "§3-3", "nothing moved")
    yield from _check_ideas(note, ideas, _IDEAS_PER_RUN, inputs.decisions)
    audited = note.bullets(_RUN_AUDIT)
    if _RUN_AUDIT in note.sections and not audited:
        yield 0, "§3-3 감사 holds no bullet — one per audited versus note"
    for ln, raw in audited:
        if not _ARXIV_IN.search(raw):
            yield ln, "§3-3 a 감사 bullet names no versus note id"
    yield from _check_state(lines, date)
    yield from _check_claim_tokens(lines, inputs.claims)
    yield from _check_wording(lines, inputs.forbidden)


def check_folder(folder: str):
    basket_findings: list[tuple[int, str]] = []
    method_findings: list[tuple[int, str]] = []
    basket = read_basket(os.path.join(folder, "BASKET.md"), basket_findings)
    claims, forbidden = read_method(os.path.join(folder, "MY-METHOD.md"), method_findings)
    yield from named("BASKET.md", basket_findings)
    yield from named("MY-METHOD.md", method_findings)
    inputs = Inputs(basket, claims, forbidden, _decision_ids())
    seen: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(folder, "versus", "*.md"))):
        name = "versus/" + os.path.basename(path)
        if _DISSECT_NAME.match(os.path.basename(path)):
            yield from named(name, check_dissection(path, inputs))
            continue
        yield from named(name, check_ledger(path, inputs))
        m = _LEDGER_NAME.match(os.path.basename(path))
        if m and seen.setdefault(m.group(1), name) != name:
            yield name, 0, f"§1 a second versus note for {m.group(1)}, beside {seen[m.group(1)]}"
    matrix = os.path.join(folder, "scoreboard.md")
    if os.path.exists(matrix):
        yield from named("scoreboard.md", check_matrix(matrix, inputs))
    for path in sorted(glob.glob(os.path.join(folder, "runs", "*.md"))):
        yield from named("runs/" + os.path.basename(path), check_run(path, inputs))


if __name__ == "__main__":
    sys.exit(folder_main(
        "Check the distinction track's private folder against tracks/distinction/AUTHORING.md.",
        "private folder", "PROBE_PRIVATE_DIR", "no private folder", check_folder,
    ))
