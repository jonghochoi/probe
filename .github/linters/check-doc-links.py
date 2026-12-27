#!/usr/bin/env python3
"""Check that local path references in contributor/agent docs resolve.
Checks: local Markdown link targets, and backticked paths with `/` and a known extension;
placeholders, globs, URLs and fenced blocks are skipped. Resolves from the repo root or the doc's dir.
Exit codes: 0 clean, 1 unresolved, 2 nothing to scan.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

from lintlib import GUIDE_DOCS, PILLARS_AND_RULES, REPO_ROOT, give_up, outside_fences, repo_glob, report, scan

_KNOWN_EXTENSIONS = (
    ".md", ".py", ".sh", ".json", ".html", ".yml", ".yaml",
    ".patch", ".txt", ".png", ".svg", ".toml", ".cfg",
)

_SKIP_CHARS = set("*<>{}#|=+$%@:` …–")

_PLACEHOLDER_SEGMENTS = re.compile(r"YYYY|XXXX")

_MD_LINK = re.compile(r"\[(?:[^\]]*)\]\(([^)]+)\)")
_BACKTICK = re.compile(r"`([^`]+)`")

_DEFAULT_DOCS = (
    *GUIDE_DOCS, "context/SETUP.md", "context/MASTER.md", "context/EVENTS.md", *PILLARS_AND_RULES,
    "*/README.md", "*/*/README.md", ".claude/vendor/*/README.md",
)


def _resolves(candidate: str, doc_dir: str) -> bool:
    cand = candidate.rstrip("/")
    return bool(cand) and any(os.path.exists(os.path.join(base, cand)) for base in (REPO_ROOT, doc_dir))


def _local_link_path(target: str) -> str:
    """The path a link names, or "" when it leaves the repo or stays on the page."""
    target = target.strip()
    if "://" in target or target.lower().startswith(("mailto:", "tel:")):
        return ""
    return re.split("[ #?]", target, maxsplit=1)[0]


def _is_path_token(tok: str) -> bool:
    return ("/" in tok and not _SKIP_CHARS.intersection(tok) and not _PLACEHOLDER_SEGMENTS.search(tok)
            and tok.lower().endswith(_KNOWN_EXTENSIONS))


def check_file(path: str, lines: list[str]):
    doc_dir = os.path.dirname(path)
    for lineno, line in outside_fences(enumerate(lines, start=1)):
        links = [_local_link_path(m) for m in _MD_LINK.findall(line)]
        tokens = [m.strip() for m in _BACKTICK.findall(line)]
        for cand in [c for c in links if c] + [t for t in tokens if _is_path_token(t)]:
            if not _resolves(cand, doc_dir):
                yield lineno, cand


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check that local path references in PROBE docs resolve."
    )
    parser.add_argument("paths", nargs="*", help="docs to scan (default: the standard doc set)")
    docs = parser.parse_args().paths or repo_glob(*_DEFAULT_DOCS)
    if not docs:
        return give_up()
    findings = (
        (doc if os.path.isabs(doc) else os.path.normpath(doc), lineno, f"unresolved path reference -> {ref}")
        for doc, lineno, ref in scan(docs, check_file)
    )
    return report(findings, f"unresolved reference(s) across {len(docs)} doc(s)",
                  f"{len(docs)} doc(s) scanned, all path references resolve")


if __name__ == "__main__":
    sys.exit(main())
