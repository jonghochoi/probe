from __future__ import annotations

import math
import re
from collections import Counter

from .. import components as c
from ..components import esc
from ..corpus import PILLAR_GLOSS, PILLAR_NAMES, PILLAR_ORDER, Paper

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


def axis_tabs(counts: Counter, total: int, newest: str) -> str:
    tabs = ('<button type="button" class="axtab is-all" data-facet-pillar="" aria-pressed="true" '
            f'aria-label="전체 {total}편"><b>전체</b><span class="axtab-n">{total}<i>편</i></span></button>')
    for key in PILLAR_ORDER:
        if not (n := counts[key]):
            continue
        label = PILLAR_NAMES.get(key, "축 미지정")
        tabs += (
            f'<button type="button" class="axtab" data-p="{key}" data-facet-pillar="{key}" aria-pressed="false" '
            f'title="{esc(f"{key} · {label}")}" aria-label="{esc(f"{key} {label} {n}편")}">'
            f'<b>{key}</b><span class="axtab-t">{esc(PILLAR_GLOSS.get(key, label))}</span>'
            f'<span class="axtab-n">{n}<i>편</i></span></button>')
    when = f'<span data-corpus-when>최근 {esc(md_date(newest))}</span>' if newest else ""
    return ('<div class="axtabs" data-filters role="group" aria-label="연구 축으로 거르기">'
            f'<div class="axtabs-items" data-pline>{tabs}</div>'
            f'<span class="axtabs-stat"><span data-result-count hidden></span>{when}</span></div>')
