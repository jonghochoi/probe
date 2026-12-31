#!/usr/bin/env python3
"""Print the `## Results` section of CODEMAP.md from an OpenResearch (`orx`) project.

One row per finished run of every unarchived experiment, newest first within one.
An experiment's description supplies the `Claims: C1` line and the `cfg:key = value` lines.
Exit codes: 0 printed, 1 `orx` failed or printed something unreadable (nothing is printed).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

_ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
_EXPERIMENT = re.compile(rf"^  ({_ID})  (.*?)(?: \[root\])?  \(\S+\)$")
_RUN = re.compile(rf"^({_ID})\s{{2,}}(\S.*)$")
_CLAIMS = re.compile(r"^[-*\s]*Claims:(.*)$", re.M)
_CONFIG = re.compile(r"^.*?(cfg:\S+)\s*=\s*(\S.*?)\s*$", re.M)


class Unreadable(Exception):
    pass


def orx(*args: str) -> str:
    try:
        done = subprocess.run(["orx", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise Unreadable("`orx` is not on PATH") from None
    if done.returncode:
        raise Unreadable(f"`orx {' '.join(args)}` failed: {done.stderr.strip()}")
    return done.stdout


def experiments(project: str):
    _, found, listing = orx("project", "view", project).partition("\nExperiments\n")
    if not found:
        raise Unreadable("`orx project view` printed no Experiments list")
    for line in listing.splitlines():
        if not line.strip() or line.strip() == "(none)":
            continue
        match = _EXPERIMENT.match(line)
        if not match:
            raise Unreadable(f"unknown experiment line: {line!r}")
        yield match[1], match[2]


def finished_runs(project: str, experiment: str):
    for line in orx("runs", project, "--experiment", experiment).splitlines():
        match = _RUN.match(line)
        if not match:
            continue
        cells = re.split(r"\s{2,}", match[2].strip())
        if len(cells) >= 5 and cells[0] == "done":
            yield match[1], cells[-3]


def cell(text: str) -> str:
    return text.replace("|", "\\|") or "—"


def rows(project: str):
    for experiment, title in experiments(project):
        runs = list(finished_runs(project, experiment))
        if not runs:
            continue
        about = orx("exp", "desc", experiment).replace("`", "")
        claims = ", ".join(re.findall(r"\bC\d+\b", " ".join(_CLAIMS.findall(about))))
        config = ", ".join(f"{key} = {value}" for key, value in _CONFIG.findall(about))
        for run, commit in runs:
            status = json.loads(orx("exp", "status", experiment, "--run", run, "--json"))
            numbers = ", ".join(f"{name} {value}" for name, value in sorted(status["latest"].items()))
            yield [title, claims, config, numbers, run, commit]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", help="project id, as `orx projects` lists it")
    project = parser.parse_args().project
    try:
        table = list(rows(project))
    except (Unreadable, ValueError, KeyError) as error:
        print(f"orx-results: {error}", file=sys.stderr)
        return 1
    print("## Results\n")
    if not table:
        print("No finished run.")
        return 0
    print("| Experiment | Claims | Config | Numbers | Run | Commit |\n|---|---|---|---|---|---|")
    for row in table:
        print("| " + " | ".join(map(cell, row)) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
