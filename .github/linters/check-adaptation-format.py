#!/usr/bin/env python3
"""Check the `/adapt` folder (`PROBE_ADAPT_DIR`) against tracks/adaptation/AUTHORING.md (§ = its sections).
§2 each `<id>--<alias>/` has a rewrite; a folder with a drawn file has `check.md`.
§3-1 brief: H1 and metadata match the folder, kind headers once and non-empty, no private anchor
     or `MY-METHOD.md` §6 string.
§3-2 check note: H1 and metadata, four headers in order, sources, 생성물 / 대조 / 남은 오류 bullets.
§5 brief length per kind.
Exit codes: 0 clean, 1 violations, 2 no folder.
"""
from __future__ import annotations

import glob
import os
import re
import sys

from lintlib import (
    ERRATA_COUNT, ERRATA_VERDICTS, Note, alias_slug, folder_main, forbidden_strings, has_rewrite, named,
    opens_with, read_lines,
)

_KIT_NAME = re.compile(r"^(\d{4}\.\d{5})--([^\s/-]+(?:-[^\s/-]+)*)$")
_KINDS = {
    "slide-deck": ("slides.pdf", "slides.pptx"),
    "infographic": ("infographic.png",),
    "audio": ("audio.mp3",),
    "mind-map": ("mindmap.json",),
}
_SPINE = ("## 1 소스", "## 2 생성물", "## 3 대조", "## 4 남은 오류")
_BRIEF_MAX = 2000

_BRIEF_H1 = " 각색 지시문"
_NOTE_H1 = " 각색 점검 — "
_BRIEF_META = re.compile(r"^Paper: (\d{4}\.\d{5}) · Rewrite: (?:tracks/)?analysis/(\d{4}\.\d{5})\.md · Run: \d{4}-\d{2}-\d{2}$")
_NOTE_META = re.compile(
    r"^Paper: (\d{4}\.\d{5}) · Rewrite: (?:tracks/)?analysis/(\d{4}\.\d{5})\.md · Notebook: \S+ · Run: \d{4}-\d{2}-\d{2}$"
)
_PLACE = re.compile(r"slide-deck p\.\d+|infographic|mind-map")
_DRAWN = re.compile(r"^- `(slide-deck|infographic|audio|mind-map)` — .+ · (점검함|미점검)$")
_QUOTE = re.compile(r'원문 §[^\s"]+ "[^"]*[A-Za-z][^"]{11,}"')
_PRIVATE = (
    re.compile(r"`C\d+`"),
    re.compile(r"`METHOD §[0-6]`"),
    re.compile(r"`cfg:[^`\s]+`"),
    re.compile(r"`[^`\s:]+:\d+`"),
)


def _check_head(note: Note, h1: str, meta: re.Pattern, pid: str, slug: str):
    made = alias_slug(note.title[2:].partition(h1)[0])
    if not note.title.startswith("# ") or h1 not in note.title:
        yield 1, f"§3 line 1 is not the H1 `# <alias>{h1.rstrip(' —')}…`"
    elif made != slug:
        yield 1, f"§2 the folder name says `{slug}`, the H1 alias makes `{made}`"
    m = meta.match(note.meta)
    if not m:
        yield note.meta_line, "§3 metadata line does not match the contract"
    elif m.groups() != (pid, pid):
        yield note.meta_line, "§3 metadata `Paper:` / `Rewrite:` disagree with the folder name"


def check_brief(brief: Note, pid: str, slug: str, forbidden: list[str]):
    yield from _check_head(brief, _BRIEF_H1, _BRIEF_META, pid, slug)
    seen: set[str] = set()
    for header, lineno, body in brief.parts:
        kind = header[3:].strip()
        if kind not in _KINDS:
            yield lineno, f"§3-1 `{header}` is not a kind — {', '.join(_KINDS)}"
        elif kind in seen:
            yield lineno, f"§3-1 `{kind}` stands twice"
        seen.add(kind)
        text = "\n".join(raw for _, raw in body).strip()
        if not text:
            yield lineno, f"§3-1 `{kind}` holds no instruction"
        elif len(text) > _BRIEF_MAX:
            yield lineno, f"§5 `{kind}` is {len(text)} characters, ceiling is {_BRIEF_MAX}"
    if not seen:
        yield 0, "§3-1 the brief holds no kind"
    for lineno, raw in enumerate(brief.lines, start=1):
        hit = next((m for p in _PRIVATE if (m := p.search(raw))), None)
        if hit:
            yield lineno, f"§3-1 `{hit.group(0).strip('`')}` is a private anchor — the brief leaves the machine"
        if any(text in raw for text in forbidden):
            yield lineno, "§3-1 carries a `MY-METHOD.md` §6 string"


def check_note(note: Note, folder: str, pid: str, slug: str, forbidden: list[str]):
    yield from _check_head(note, _NOTE_H1, _NOTE_META, pid, slug)
    if note.headers != list(_SPINE):
        yield note.first_header, "§3-2 the `##` headers are not the four of the spine, verbatim and in order"
    sources, made, checked, standing = _SPINE

    public = re.compile(
        rf"^- (`(?:tracks/)?analysis/{re.escape(pid)}\.md`|<?https://arxiv\.org/(?:html|pdf|abs)/{re.escape(pid)}(?:v\d+)?>?)$"
    )
    listed = note.bullets(sources)
    if not listed:
        yield 0, "§3-2 소스 holds no bullet"
    for ln, raw in listed:
        if not public.match(raw.strip()):
            yield ln, f"§1 source is neither `tracks/analysis/{pid}.md` nor an arXiv URL of {pid} — only public material goes to NotebookLM"

    kinds = note.bullets(made)
    if not kinds:
        yield 0, "§3-2 생성물 holds no bullet"
    for ln, raw in kinds:
        m = _DRAWN.match(raw.strip())
        if not m:
            yield ln, "§3-2 생성물 bullet is not `` `<kind>` — <files> · 점검함 | 미점검 ``"
            continue
        kind, state = m.groups()
        if kind == "audio" and state != "미점검":
            yield ln, "§3-2 audio is `미점검` — no reader here hears it"
        for f in _KINDS[kind]:
            if not os.path.exists(os.path.join(folder, f)):
                yield ln, f"§3-2 `{kind}` is listed but `{f}` is not in the kit"

    opening = next(((ln, raw) for ln, raw in note.sections.get(checked, []) if raw.strip()), (0, ""))
    if not ERRATA_COUNT.match(opening[1].strip()):
        yield opening[0], "§3-2 대조 does not open with `점검 N · 맞음 n · 틀림 n · 과장 n · 원문 없음 n`"
    for ln, raw in note.entries(checked):
        verdict = opens_with(raw, ERRATA_VERDICTS)
        if not verdict:
            yield ln, "§3-2 대조 bullet does not open with 맞음 / 틀림 / 과장 / 원문 없음"
        if not _PLACE.search(raw):
            yield ln, "§3-2 대조 bullet names no place — `slide-deck p.<n>`, `infographic` or `mind-map`"
        if verdict != "원문 없음" and not _QUOTE.search(raw):
            yield ln, "§4 대조 bullet lacks a quote anchor"

    if standing in note.sections and not note.bullets(standing):
        yield 0, "§3-2 남은 오류 holds no bullet (write `- 없음` when nothing stands)"
    for ln, raw in note.entries(standing):
        if not _PLACE.search(raw):
            yield ln, "§3-2 남은 오류 bullet names no place"

    for lineno, raw in enumerate(note.lines, start=1):
        if any(text in raw for text in forbidden):
            yield lineno, "§3-2 carries a `MY-METHOD.md` §6 string"


def check_kit(folder: str, forbidden: list[str]):
    kit = os.path.basename(folder)
    m = _KIT_NAME.match(kit)
    if not m:
        yield kit, 0, "§2 folder name is not `<arxiv-id>--<alias>`"
        return
    pid, slug = m.groups()
    if not has_rewrite(pid):
        yield kit, 0, f"§1 tracks/analysis/{pid}.md does not exist — the paper has no rewrite"
    brief = read_lines(os.path.join(folder, "brief.md"))
    note = read_lines(os.path.join(folder, "check.md"))
    drawn = [f for files in _KINDS.values() for f in files if os.path.exists(os.path.join(folder, f))]
    if brief is None:
        yield kit, 0, "§2 no `brief.md` — the brief is the record of what was sent"
    else:
        yield from named(kit + "/brief.md", check_brief(Note(brief), pid, slug, forbidden))
    if note is not None:
        yield from named(kit + "/check.md", check_note(Note(note), folder, pid, slug, forbidden))
    elif drawn:
        yield kit, 0, f"§2 {', '.join(drawn)} drawn but no `check.md` — the kit is unchecked"


def check_folder(folder: str):
    private = os.environ.get("PROBE_PRIVATE_DIR", "")
    method = read_lines(os.path.join(private, "MY-METHOD.md")) if private else None
    forbidden = forbidden_strings(Note(method or []))
    for path in sorted(glob.glob(os.path.join(folder, "*", ""))):
        yield from check_kit(os.path.dirname(path), forbidden)


if __name__ == "__main__":
    sys.exit(folder_main(
        "Check the adaptation track's folder against tracks/adaptation/AUTHORING.md.",
        "adaptation folder", "PROBE_ADAPT_DIR", "no folder", check_folder,
    ))
