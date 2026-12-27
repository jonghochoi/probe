"""Stdlib only: the prompts run this without `pip install`."""

from __future__ import annotations

import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://arxiv.org/html"
UA = "probe-analyze/1.0 (+https://github.com/jonghochoi/probe)"
TIMEOUT = 30

# A level missing here drops that section's body and its <h2> overwrites the previous section's title.
_LEVEL = {
    "ltx_section": 1, "ltx_appendix": 1,
    "ltx_subsection": 2, "ltx_subsubsection": 3, "ltx_paragraph": 4,
}
# Adding ltx_title_abstract or ltx_title_bibliography would rename the section above them.
_TITLE_OF = {
    "ltx_title_section", "ltx_title_appendix", "ltx_title_subsection",
    "ltx_title_subsubsection", "ltx_title_paragraph",
}
_DROP = {"script", "style", "noscript"}
_HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
_VERSIONED = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")
_APPENDIX_ID = re.compile(r"^A\d+\b")
_SUPER = str.maketrans("0123456789+-=()n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿ")


def squeeze(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def rise(body: str) -> str:
    raised = body.translate(_SUPER)
    return raised if all(ch != o for ch, o in zip(raised, body)) else body


class Unavailable(RuntimeError):
    pass


@dataclass
class Section:
    id: str
    level: int
    number: str
    title: str
    text: str = ""

    @property
    def anchor(self) -> str:
        return f"§{self.number}" if self.number else f"#{self.id}"


@dataclass
class Figure:
    id: str
    url: str
    number: str
    caption: str
    section: str = ""

    @property
    def linkable(self) -> bool:
        return bool(self.url)


@dataclass
class Table:
    id: str
    number: str
    caption: str
    markdown: str
    section: str = ""


@dataclass
class Paper:
    id: str
    version: str
    title: str
    abstract: str
    sections: list[Section] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    source: str = "html"
    bib: list[str] = field(default_factory=list)

    @property
    def appendix(self) -> list[Section]:
        return [s for s in self.sections if _APPENDIX_ID.match(s.id)]

    @property
    def body(self) -> list[Section]:
        return [s for s in self.sections if not _APPENDIX_ID.match(s.id)]


CACHE_ENV = "PROBE_ARXIV_CACHE"
UNVERSIONED_TTL = 12 * 3600
fresh = False


def cache_dir() -> Path | None:
    env = os.environ.get(CACHE_ENV, "")
    if env == "off":
        return None
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / ".site-cache" / "arxiv"


def cache_read(key: str, *, versioned: bool) -> bytes | None:
    root = cache_dir()
    if fresh or root is None:
        return None
    path = root / key
    try:
        if not versioned and time.time() - path.stat().st_mtime > UNVERSIONED_TTL:
            return None
        return path.read_bytes()
    except OSError:
        return None


def cache_write(key: str, data: bytes) -> None:
    root = cache_dir()
    if root is None:
        return
    try:
        root.mkdir(parents=True, exist_ok=True)
        tmp = root / f".{key}.{os.getpid()}.tmp"
        tmp.write_bytes(data)
        os.replace(tmp, root / key)
    except OSError:
        pass


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        raise Unavailable(f"{url} → HTTP {exc.code}") from exc
    except OSError as exc:
        raise Unavailable(f"{url} → {exc}") from exc


def split_id(paper_id: str) -> tuple[str, str]:
    """`(bare id, "v3" or "")`."""
    m = _VERSIONED.match(paper_id.strip())
    if not m:
        raise Unavailable(f"not an arXiv id: {paper_id!r}")
    return m[1], m[2] or ""


def fetch(paper_id: str) -> str:
    bare, version = split_id(paper_id)
    url = f"{BASE}/{bare}{version}"
    key = f"html-{bare}{version}"
    kept = cache_read(key, versioned=bool(version))
    if kept is not None:
        return kept.decode("utf-8")
    body = download(url).decode("utf-8", errors="replace")
    # arXiv answers 200 with a stub page when a paper has no HTML build.
    if len(body) < 20_000 or "ltx_document" not in body:
        raise Unavailable(f"{url} → no HTML edition (stub page)")
    data = body.encode("utf-8")
    cache_write(key, data)
    resolved = resolve_version(body, bare)
    if not version and resolved != bare:
        cache_write(f"html-{resolved}", data)
    return body


def resolve_version(html: str, paper_id: str) -> str:
    m = re.search(rf"{re.escape(paper_id)}(v\d+)/", html)
    return f"{paper_id}{m.group(1)}" if m else paper_id


class _Extractor(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base_url.rstrip("/")
        self.sections: list[Section] = []
        self.figures: list[Figure] = []
        self.tables: list[Table] = []
        self.title = ""
        self.abstract = ""

        self._stack: list[str] = []
        self._by_id: dict[str, Section] = {}
        self._skip = 0
        self._mode = ""
        self._buf: list[str] = []
        # A stack: ltx_flex_figure nests panel figures inside the parent that carries the caption.
        self._figs: list[Figure] = []
        self._tbl_rows: list[list[str]] = []
        self._cell: list[str] | None = None
        self._in_table = 0
        self._sups: list[list[str]] = []

    @property
    def _current(self) -> Section | None:
        """The innermost open section, not the last appended: a parent can have prose after its last subsection."""
        return self._by_id.get(self._stack[-1]) if self._stack else None

    def _emit(self, text: str) -> None:
        if self._sups:
            self._sups[-1].append(text)
        elif self._cell is not None:
            self._cell.append(text)
        elif self._mode:
            self._buf.append(text)
        elif self._current is not None:
            self._current.text += text

    def _capture(self, mode: str) -> None:
        self._mode = mode
        self._buf = []

    def _flush(self, mode: str = "") -> str:
        out = squeeze("".join(self._buf))
        self._capture(mode)
        return out

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = set((a.get("class") or "").split())

        if tag in _DROP:
            self._skip += 1
            return
        if self._skip:
            if tag == "math":
                self._skip += 1
            return

        if tag == "math":
            alt = a.get("alttext", "").strip()
            if alt:
                self._emit(f"${alt}$")
            self._skip += 1
            return

        if tag == "sup" and "ltx_sup" in cls:
            self._sups.append([])
            return

        if tag == "section":
            level = next((lv for name, lv in _LEVEL.items() if name in cls), 0)
            if level:
                sid = a.get("id", "") or f"_anon{len(self.sections)}"
                section = Section(id=sid, level=level, number="", title="")
                self._stack.append(sid)
                self._by_id[sid] = section
                self.sections.append(section)
                return

        if tag in _HEADINGS and (cls & _TITLE_OF or "ltx_title_document" in cls):
            self._capture("doctitle" if "ltx_title_document" in cls else "title")
            return

        if tag == "span" and "ltx_tag" in cls and self._mode in ("title", "caption"):
            self._capture(self._mode + "-tag")
            return

        if tag == "div" and "ltx_abstract" in cls:
            self._capture("abstract")
            return

        if tag == "figure":
            if "ltx_table" in cls:
                self._in_table += 1
                self._tbl_rows = []
            self._figs.append(Figure(
                id=a.get("id", ""), url="", number="", caption="",
                section=self._stack[-1] if self._stack else "",
            ))
            return

        # LaTeXML embeds a standalone .svg figure via <object data> / <embed src>, not <img>.
        if tag in ("img", "object", "embed") and self._figs and not self._figs[-1].url:
            src = a.get("src") or a.get("data") or ""
            if src:
                self._figs[-1].url = src if src.startswith("http") else f"{self.base}/{src}"
            return

        if tag == "figcaption":
            self._capture("caption")
            return

        if tag in ("td", "th") and self._in_table:
            self._cell = []
            return
        if tag == "tr" and self._in_table:
            self._tbl_rows.append([])
            return

        if tag in ("p", "li", "div") and not self._mode:
            self._emit("\n")

    def handle_endtag(self, tag):
        if self._skip:
            if tag in _DROP or tag == "math":
                self._skip -= 1
            return

        if tag == "sup" and self._sups:
            self._emit(rise("".join(self._sups.pop())))
            return

        if tag in _HEADINGS and self._mode.startswith(("title", "doctitle")):
            mode = self._mode
            text = self._flush()
            if mode.startswith("doctitle"):
                self.title = self.title or text
            elif self._current is not None:
                self._current.title = text
            return

        if tag == "span" and self._mode.endswith("-tag"):
            base = self._mode.removesuffix("-tag")
            tagtext = self._flush(base)
            if base == "title" and self._current is not None:
                self._current.number = tagtext
            elif base == "caption" and self._figs:
                m = re.search(r"([\d.]+[a-z]?)", tagtext)
                self._figs[-1].number = m.group(1) if m else tagtext
            return

        if tag == "div" and self._mode == "abstract":
            self.abstract = self._flush()
            return

        if tag == "figcaption":
            caption = self._flush()
            if self._figs:
                self._figs[-1].caption = caption
            return

        if tag in ("td", "th") and self._cell is not None:
            if self._tbl_rows:
                self._tbl_rows[-1].append(squeeze("".join(self._cell)).replace("|", "\\|"))
            self._cell = None
            return

        if tag == "figure" and self._figs:
            fig = self._figs.pop()
            if self._in_table:
                self._in_table -= 1
                self.tables.append(Table(
                    id=fig.id, number=fig.number, caption=fig.caption,
                    markdown=markdown_table(self._tbl_rows), section=fig.section,
                ))
                self._tbl_rows = []
            else:
                self.figures.append(fig)
            return

        if tag == "section" and self._stack:
            self._stack.pop()

    def handle_data(self, data):
        if not self._skip:
            self._emit(data)


def markdown_table(rows: list[list[str]]) -> str:
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    width = max(map(len, rows))
    lines = ["| " + " | ".join(r + [""] * (width - len(r))) + " |" for r in rows]
    lines.insert(1, "|" + "---|" * width)
    return "\n".join(lines)


def parse(html: str, paper_id: str) -> Paper:
    version = resolve_version(html, paper_id.split("v")[0])
    # Asset srcs are already version-prefixed, so they resolve against /html/, not the paper page.
    ex = _Extractor(BASE)
    ex.feed(html)
    for s in ex.sections:
        s.text = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", s.text)).strip()
    return Paper(
        id=paper_id, version=version, title=ex.title, abstract=ex.abstract,
        sections=[s for s in ex.sections if s.title or s.text],
        figures=ex.figures, tables=ex.tables,
    )


def load(paper_id: str) -> Paper:
    try:
        html = fetch(paper_id)
    except Unavailable as html_exc:
        from builder.arxivsrc import load_source
        try:
            return load_source(paper_id)
        except Unavailable as src_exc:
            raise Unavailable(f"{html_exc}; {src_exc}") from src_exc
    return parse(html, paper_id)


def grep(paper: Paper, pattern: str) -> list[tuple[str, str]]:
    rx = re.compile(pattern, re.I)
    blocks = [("abstract", paper.abstract)]
    blocks += [(s.anchor, s.text) for s in paper.sections]
    blocks += [(f"Table {t.number}", f"{t.caption}\n{t.markdown}") for t in paper.tables]
    return [(where, line.strip()) for where, text in blocks
            for line in text.splitlines() if rx.search(line)]


_BIB_ITEM = re.compile(r'<li[^>]*\bid="bib\.bib\d+"[^>]*>(.*?)</li>', re.S)
_BIB_ID = re.compile(r"(?<![\d.])(\d{2})(0[1-9]|1[0-2])\.\d{4,5}(?:v\d+)?(?![\d])")


def bib_line(text: str) -> str:
    text = re.sub(r"\s+([,.;:)])", r"\1", squeeze(text))
    m = _BIB_ID.search(text)
    return text + (f"  → arXiv {m[0]} · 20{m[1]}.{m[2]}" if m else "  → no arXiv id · venue year")


def bibliography(html: str) -> list[str]:
    return [bib_line(unescape(re.sub(r"<[^>]+>", " ", body))) for body in _BIB_ITEM.findall(html)]


def find_sections(paper: Paper, anchor: str) -> list[Section]:
    key = anchor.strip().lstrip("§#")
    hit = next((s for s in paper.sections if s.id == key or s.number == key), None)
    if hit is None:
        return []
    prefix = hit.id + "."
    return [s for s in paper.sections if s.id == hit.id or s.id.startswith(prefix)]


def _main(argv: list[str]) -> int:
    """`python3 site/builder/arxiv.py <arxiv-id> [--grep REGEX] [--tables] [--section <anchor> ...] [--bib]`"""
    import argparse

    ap = argparse.ArgumentParser(prog="python3 site/builder/arxiv.py",
                                 description=_main.__doc__)
    ap.add_argument("paper_id")
    ap.add_argument("--grep", metavar="REGEX",
                    help="print every line of the original matching REGEX, with its §")
    ap.add_argument("--tables", action="store_true",
                    help="print every table, caption and body, as Markdown")
    ap.add_argument("--section", action="append", default=[], metavar="ANCHOR",
                    help="print one section's text (id, number or §anchor); repeatable")
    ap.add_argument("--bib", action="store_true",
                    help="print the bibliography, with each arXiv id's first-version month")
    ap.add_argument("--fresh", action="store_true",
                    help="ask arXiv again rather than read .site-cache/arxiv/")
    args = ap.parse_args(argv)
    global fresh
    fresh = fresh or args.fresh
    try:
        if args.bib:
            try:
                bib = bibliography(fetch(args.paper_id))
            except Unavailable:
                bib = load(args.paper_id).bib
            print("\n".join(bib))
            return 0
        paper = load(args.paper_id)
    except Unavailable as exc:
        print(f"unavailable: {exc}", file=sys.stderr)
        return 1

    if args.grep:
        print(paper.version)
        for where, line in grep(paper, args.grep):
            print(f"  {where:12} {line}")
        return 0
    if args.tables or args.section:
        for anchor in args.section:
            found = find_sections(paper, anchor)
            if not found:
                print(f"no section {anchor!r} — the index lists the anchors",
                      file=sys.stderr)
                return 1
            for sec in found:
                print(f"{'#' * min(sec.level + 1, 6)} {sec.anchor} {sec.title}\n")
                print(sec.text + "\n")
        if args.tables:
            for t in paper.tables:
                print(f"── Table {t.number} ({t.id}) ──")
                print(t.caption.lstrip(": ") + "\n")
                print((t.markdown or "(no cells — the table is an image)") + "\n")
        return 0

    print(f"{paper.version}  {paper.title}")
    if paper.source == "tex":
        print("  ── no HTML edition: read from the LaTeX source → `arxiv_src:` ──")
    print(f"  abstract {len(paper.abstract)} chars · "
          f"{len(paper.sections)} sections ({len(paper.appendix)} in the appendix) · "
          f"{len(paper.figures)} figures ({sum(f.linkable for f in paper.figures)} linkable) · "
          f"{len(paper.tables)} tables\n")
    for group, label in ((paper.body, "본문"), (paper.appendix, "부록")):
        if not group:
            continue
        print(f"  ── {label} ──")
        for s in group:
            print(f"  {'  ' * (s.level - 1)}{s.anchor:11} {s.title[:54]:56} "
                  f"{len(s.text):6} chars")
        print()
    print("  ── 그림 ──")
    origin = "LaTeX source" if paper.source == "tex" else "inline SVG"
    unlinkable = f"— {origin}, no file to hotlink (R6: redraw or skip)"
    for f in paper.figures:
        print(f"  {f.id:12} Fig {f.number:4} {f.url or unlinkable}")
        print(f"  {'':12} {' ' * 8} {f.caption.lstrip(': ')[:110]}")
    if paper.tables:
        print("\n  ── 표 ── (본문은 --tables)")
        for t in paper.tables:
            print(f"  {t.id:12} Tab {t.number:4} {t.caption.lstrip(': ')[:100]}")
    return 0


if __name__ == "__main__":
    # Re-imported as builder.arxiv: a second `__main__` copy would raise an Unavailable that
    # arxivsrc's handlers cannot catch.
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from builder.arxiv import _main as main
    sys.exit(main(sys.argv[1:]))
