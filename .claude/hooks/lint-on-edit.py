#!/usr/bin/env python3
"""Run the lints that bind a file right after an agent edits it.

The tracks write a file and then verify it: a rewrite is checked for its `D#`
citations and its front matter, a scouting report for its format, a
contributor doc for its links. Run as a separate step, every check costs the
agent a turn, and a check run only at the end finds every mistake at once.
This hook runs, after each `Edit` or `Write`, the lints the root `CLAUDE.md`
"Local checks" table names for that path, on that file alone where the lint
takes one, so the result arrives with the edit itself.

| Edited path | Lints |
|---|---|
| `tracks/analysis/<id>.md` | `check-decision-refs.py`, then `build-site.py --check --strict --only <id>` when the site's dependencies are installed |
| `tracks/comparison/<slug>.md` | `check-decision-refs.py` |
| `tracks/scouting/P<n>/*.md`, `tracks/scouting/runs/*.md` | `check-scouting-format.py`, `check-decision-refs.py` |
| `context/*.md` | `check-doc-links.py`, `check-context-consistency.py`, `check-decision-refs.py` over the default set, since a moved question breaks the outputs that cite it |
| any `CLAUDE.md`, `README.md`, `SETUP.md` | `check-doc-links.py`, `check-context-consistency.py` |
| `AUTHORING.md`, `.claude/prompts/*.txt` | `check-doc-links.py` on the file |
| `.claude/commands/*.md` | `check-command-frontmatter.py` |

A clean run prints nothing. A failure exits 2 with the lint's output on
stderr, which Claude Code hands back to the agent beside the edit. A file
still being written in steps can fail a lint it will pass once finished; the
output says which file and which lint, and the commit is where every lint must
be clean. The full site build, the commit-subject lint and the network checks
stay where the "Local checks" table puts them.

Standard library only. Reads the hook's JSON on stdin; any other input, or a
file outside the repo, exits 0.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2]).resolve()
TIMEOUT = 50
TAIL = 40   # lines of a failing lint's output handed back


def _lint(name: str, *args: str) -> list[str]:
    return [sys.executable, str(ROOT / ".github" / "linters" / name), *args]


def _site_deps() -> bool:
    return importlib.util.find_spec("markdown_it") is not None


def commands(rel: str) -> list[list[str]]:
    """The lints that bind `rel`, a path relative to the repo root."""
    parts = rel.split("/")
    name = parts[-1]
    if not name.endswith((".md", ".txt")):
        return []
    if re.fullmatch(r"tracks/analysis/\d{4}\.\d{4,5}\.md", rel):
        cmds = [_lint("check-decision-refs.py", rel)]
        if _site_deps():
            cmds.append([sys.executable, str(ROOT / "site" / "build-site.py"),
                         "--check", "--strict", "--only", Path(name).stem])
        return cmds
    if re.fullmatch(r"tracks/comparison/[^/]+\.md", rel) and name != "AUTHORING.md":
        return [_lint("check-decision-refs.py", rel)]
    if re.fullmatch(r"tracks/scouting/(P\d+|runs)/[^/]+\.md", rel):
        return [_lint("check-scouting-format.py", rel), _lint("check-decision-refs.py", rel)]
    if parts[0] == "context" and len(parts) == 2:
        return [_lint("check-doc-links.py"), _lint("check-context-consistency.py"),
                _lint("check-decision-refs.py")]
    if name in ("CLAUDE.md", "README.md", "SETUP.md"):
        return [_lint("check-doc-links.py", rel), _lint("check-context-consistency.py")]
    if name == "AUTHORING.md" or re.fullmatch(r"\.claude/prompts/[^/]+\.txt", rel):
        return [_lint("check-doc-links.py", rel)]
    if re.fullmatch(r"\.claude/commands/[^/]+\.md", rel):
        return [_lint("check-command-frontmatter.py", rel)]
    return []


def main() -> int:
    try:
        event = json.load(sys.stdin)
        target = Path(event["tool_input"]["file_path"])
    except (ValueError, KeyError, TypeError):
        return 0
    if not target.is_absolute():
        target = Path(event.get("cwd") or ROOT) / target
    try:
        rel = target.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return 0
    if not (ROOT / rel).exists():
        return 0

    failed = []
    for cmd in commands(rel):
        label = " ".join([Path(cmd[1]).relative_to(ROOT).as_posix(), *cmd[2:]])
        try:
            run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                 timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            failed.append(f"── {label} — timed out after {TIMEOUT}s ──")
            continue
        if run.returncode != 0:
            out = (run.stdout + run.stderr).rstrip().split("\n")
            failed.append(f"── {label} — exit {run.returncode} ──\n" + "\n".join(out[-TAIL:]))
    if not failed:
        return 0
    print(f"lint-on-edit: {rel} fails a lint. Fix it now, or before the "
          "commit if the file is still being written in steps.\n", file=sys.stderr)
    print("\n\n".join(failed), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
