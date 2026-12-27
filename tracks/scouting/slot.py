#!/usr/bin/env python3
"""Print a run date's 🌱 slot: letter, first day, last day, field.

The anchor date and the four fields are read from `context/MASTER.md` §5.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

MASTER = Path(__file__).resolve().parents[2] / "context" / "MASTER.md"


def slot(day: dt.date, text: str) -> tuple[str, dt.date, dt.date, str]:
    section = re.search(r"^## 5\..*?(?=^## |\Z)", text, re.M | re.S)
    body = section.group(0) if section else ""
    anchor = re.search(r"counted from Monday (\d{4}-\d{2}-\d{2})", body)
    fields = dict(re.findall(r"^- \*\*Slot ([A-D])\*\*: (.+)$", body, re.M))
    if not anchor or len(fields) != 4:
        raise ValueError(f"{MASTER.name} §5 states no anchor date or not four slots")
    start = dt.date.fromisoformat(anchor.group(1))
    n = (day - start).days // 14
    first = start + dt.timedelta(14 * n)
    letter = "ABCD"[n % 4]
    return letter, first, first + dt.timedelta(13), fields[letter]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("date", type=dt.date.fromisoformat, help="the run date, YYYY-MM-DD")
    try:
        print(*slot(ap.parse_args().date, MASTER.read_text(encoding="utf-8")))
    except ValueError as exc:
        print(f"slot: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
