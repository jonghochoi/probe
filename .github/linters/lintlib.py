"""What the gates in this folder share: finding and reading files, splitting Markdown, reporting.

A check yields `(lineno, message)`; `report` prints them and returns the exit code.
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GUIDE_DOCS = (
    "CLAUDE.md",
    "README.md",
    "tracks/scouting/SETUP.md",
    "tracks/distinction/SETUP.md",
    "tracks/adaptation/SETUP.md",
)
PILLARS_AND_RULES = ("context/P[0-9].md", "*/CLAUDE.md", ".github/*/CLAUDE.md")

H2 = re.compile(r"^## ")
BULLET = re.compile(r"^- ")
FENCE = re.compile(r"^\s*(```|~~~)")
TABLE_RULE = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
_TABLE_ROW = re.compile(r"^\s*\|(.+)\|\s*$")

NONE_BULLET = "- 없음"
ERRATA_VERDICTS = ("맞음", "틀림", "과장", "원문 없음")
ERRATA_COUNT = re.compile(r"^점검 \d+ · 맞음 \d+ · 틀림 \d+ · 과장 \d+ · 원문 없음 \d+$")


def repo_glob(*patterns: str) -> list[str]:
    return [
        os.path.relpath(path, REPO_ROOT)
        for pattern in patterns
        for path in sorted(glob.glob(os.path.join(REPO_ROOT, pattern)))
    ]


def read_lines(path: str) -> list[str] | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().splitlines()
    except OSError:
        return None


def has_rewrite(pid: str) -> bool:
    return os.path.exists(os.path.join(REPO_ROOT, "tracks", "analysis", pid + ".md"))


def alias_slug(alias: str) -> str:
    return re.sub(r"\s+", "-", alias.strip())


def split_row(raw: str) -> list[str]:
    m = _TABLE_ROW.match(raw)
    return [c.strip() for c in m.group(1).split("|")] if m else []


def table_rows(numbered):
    for lineno, raw in numbered:
        cells = split_row(raw)
        if cells and not TABLE_RULE.match(raw):
            yield lineno, cells


def outside_fences(numbered):
    in_fence = False
    for lineno, raw in numbered:
        if FENCE.match(raw):
            in_fence = not in_fence
        elif not in_fence:
            yield lineno, raw


def split_sections(numbered, heading: re.Pattern) -> list[tuple[str, int, list[tuple[int, str]]]]:
    out: list[tuple[str, int, list[tuple[int, str]]]] = []
    for lineno, raw in numbered:
        if heading.match(raw):
            out.append((raw.rstrip(), lineno, []))
        elif out:
            out[-1][2].append((lineno, raw))
    return out


def top_bullets(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Each top-level bullet joined with its indented continuation lines."""
    out: list[tuple[int, str]] = []
    for lineno, raw in outside_fences(body):
        if BULLET.match(raw):
            out.append((lineno, raw))
        elif out and raw.startswith("  ") and raw.strip():
            out[-1] = (out[-1][0], out[-1][1] + " " + raw.strip())
    return out


def opens_with(bullet: str, verdicts: tuple[str, ...]) -> str | None:
    text = bullet[2:].lstrip()
    for verdict in verdicts:
        for form in (verdict, f"**{verdict}**"):
            if text == form or text.startswith((form + " ", form + ",")):
                return verdict
    return None


class Note:
    """A private-track document: H1, one metadata line, `## ` sections."""

    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.title = lines[0] if lines else ""
        self.meta_line, self.meta = next(
            ((ln, raw) for ln, raw in enumerate(lines[1:], start=2) if raw.strip()), (2, ""))
        self.parts = split_sections(enumerate(lines, start=1), H2)
        self.headers = [header for header, _, _ in self.parts]
        self.first_header = self.parts[0][1] if self.parts else 0
        self.sections = {header: body for header, _, body in self.parts}

    def bullets(self, header: str) -> list[tuple[int, str]]:
        return top_bullets(self.sections.get(header, []))

    def entries(self, header: str) -> list[tuple[int, str]]:
        return [(ln, raw) for ln, raw in self.bullets(header) if raw.strip() != NONE_BULLET]


def forbidden_strings(method: Note) -> list[str]:
    """The `MY-METHOD.md` §6 bullets, unfilled `<…>` placeholders left out."""
    texts = [raw[2:].strip() for header, _, body in method.parts if header == "## 6. 외부 발화 금지"
             for _, raw in top_bullets(body)]
    return [t for t in texts if t and not (t.startswith("<") and t.endswith(">"))]


def _tag() -> str:
    return f"[{os.path.splitext(os.path.basename(sys.argv[0]))[0]}]"


def named(name: str, findings):
    for lineno, message in findings:
        yield name, lineno, message


def scan(docs: list[str], check):
    """Findings of `check(abs_path, lines)` over repo-relative or absolute paths."""
    for doc in docs:
        path = os.path.join(REPO_ROOT, doc)
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.read().split("\n")
        except OSError as e:
            yield doc, 0, f"<could not read: {e}>"
            continue
        yield from named(doc, check(path, lines))


def give_up(why: str = "nothing to scan") -> int:
    sys.stderr.write(f"{_tag()} {why}\n")
    return 2


def report(findings, failed: str, clean: str) -> int:
    count = 0
    for name, lineno, message in findings:
        count += 1
        print(f"{name}:{lineno}: {message}")
    if count:
        print(f"\n{_tag()} {count} {failed}")
        return 1
    print(f"{_tag()} clean — {clean}")
    return 0


def folder_main(description: str, noun: str, env: str, missing: str, check_folder) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("folder", nargs="?", default=os.environ.get(env), help=f"the {noun} (default: ${env})")
    folder = parser.parse_args().folder
    if not folder or not os.path.isdir(folder):
        return give_up(f"{missing} — pass a path or set {env}")
    return report(check_folder(folder), f"violation(s) in {folder}", folder)
