from __future__ import annotations

import math
import re
from collections import Counter

from .. import components as c
from ..components import esc
from ..corpus import PILLAR_NAMES, PILLAR_ORDER, Paper

# 404.html is served at any depth, so it alone needs an absolute base.
SITE_BASE = f"/{c.REPO.split('/')[1]}/"
BLOB = f"{c.REPO_URL}/blob/main"
WEEKDAYS = "월화수목금토일"


def display_alias(paper: Paper) -> str:
    if paper.alias:
        return paper.alias
    head, colon, _ = paper.title.partition(":")
    return head.strip() if colon and len(head.split()) <= 5 else paper.title


def byline(paper: Paper) -> tuple[str, str]:
    m = re.match(r"^(.*?)\s*\((.+)\)\s*$", paper.authors)
    return m.groups() if m else (paper.authors, "")


def newest_first(items: list) -> list:
    return sorted(items, key=lambda x: x.order_key, reverse=True)


def md_plain(md: str) -> str:
    return re.sub(r"\]\([^)]*\)|[*`\[\]]", "", md)


def md_date(date: str) -> str:
    return f"{date[5:7]}.{date[8:10]}"


def arxiv_href(paper_id: str) -> str:
    return f"https://arxiv.org/abs/{esc(paper_id)}"


def markdown_link(path: str) -> str:
    return f'<link rel="alternate" type="text/markdown" href="{c.RAW_URL}/{path}">'


def per_paper(values: list[str], ids: list) -> list[str]:
    """Blanks when the front matter does not give one value per paper: the build warns but still publishes."""
    return values if len(values) == len(ids) else [""] * len(ids)


def even_columns(n: int, most: int) -> int:
    return math.ceil(n / math.ceil(n / most))


def axis_line(counts: Counter, tail: str) -> str:
    chips = []
    for key in PILLAR_ORDER:
        if not (n := counts[key]):
            continue
        label = PILLAR_NAMES.get(key, "축 미지정")
        chips.append(
            f'<button type="button" class="rail-item pillar" data-p="{key}" '
            f'data-facet-pillar="{key}" aria-pressed="false" '
            f'title="{esc(f"{key} · {label}")}" aria-label="{esc(f"{key} {label} {n}편")}">'
            f'<span class="sw"></span><b>{key}</b><span class="rn">{n}</span></button>')
    return ('<div class="pline" data-filters role="group" aria-label="연구 축으로 거르기">'
            f'<span class="pline-ic" aria-hidden="true">{c.icon("layers", 18)}</span>'
            f'<div class="pline-items" data-pline>{"".join(chips)}</div>{tail}</div>')
