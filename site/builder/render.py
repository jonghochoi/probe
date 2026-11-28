"""Markdown → HTML for the PROBE corpus.

Owns the configured `MarkdownIt` and every renderer override. The math dialect
lives in `mdext.ghmath`; everything else — headings/anchors, figures, links,
tables, code — is here.

Parser configuration, and why:

    html=False        Raw HTML in the source is escaped, never published.
                      `<!-- provenance -->` comments are stripped before that
                      by `ghmath.mask_source`, so they do not surface as
                      escaped text either.
    linkify=False     A bare URL is not a link here (AUTHORING §3-3): the
                      corpus writes explicit `[text](url)` links, and leaving
                      autolink off keeps a stray URL visibly unlinked rather
                      than half-linked with a Korean particle in the href.
    typographer=False The corpus contains typographic quotes verbatim inside
                      byte-locked English quotations; smartening would mutate
                      quoted source text.
"""

from __future__ import annotations

import html
import re

from markdown_it import MarkdownIt
from mdit_py_plugins.container import container_plugin
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexer import RegexLexer, bygroups, words
from pygments.lexers import get_lexer_by_name, guess_lexer
from pygments.token import Comment, Generic, Keyword, Number, Operator, Text
from pygments.util import ClassNotFound

from .components import ACT_NAMES, CMP_ACT_NAMES, glue_units
from .mdext import callouts, ghmath, probefence

# `Figure 3 — <한글 캡션>` → ("Figure 3", "<한글 캡션>")
_FIG_ALT = re.compile(r"^\s*(Figure\s*\d+|Fig\.?\s*\d+)\s*[—–-]\s*(.*)$", re.I)

# An arXiv link in any of the three shapes the corpus writes — abstract, HTML
# edition, PDF — reduced to the bare id, so a link to a paper that has its own
# rewrite can be recognised however the author reached for it.
_ARXIV_HREF = re.compile(
    r"^https?://arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?$"
)


class PseudoLexer(RegexLexer):
    """The `pseudo` language of R8 — a paper's algorithm listing.

    No stock lexer reads one: a programming-language lexer marks the paper's
    `←` and `−` as errors, and a shell lexer's chip would name a language the
    listing is not. This one knows the listing's three layers — the line
    number, the paper's statements, and the `#` note — so the note reads as a
    note in both themes.
    """

    name = "pseudo"
    aliases = ["pseudo"]

    tokens = {
        "root": [
            (r"^(\s*)(\d+:)", bygroups(Text, Generic.Prompt)),
            (r"#.*$", Comment.Single),
            (
                words(
                    (
                        "Require", "Ensure", "Input", "Output",
                        "procedure", "function", "end", "for", "each", "to",
                        "do", "while", "if", "then", "else", "return",
                        "acquire", "release", "in",
                    ),
                    prefix=r"(?<![\w^])",
                    suffix=r"(?![\w(])",
                ),
                Keyword,
            ),
            (r"(?<![\w^])\d+(\.\d+)?(?![\w])", Number),
            # A hyphen is an operator only between spaces; `pre-trained` is a word.
            (r"[←∼~=+−·∈|]|(?<=\s)-(?=\s)", Operator),
            (r"[^\S\n]+", Text),
            (r"\n", Text),
            (r".", Text),
        ],
    }


def _render_details(self, tokens, idx, options, env) -> str:
    token = tokens[idx]
    if token.nesting != 1:
        return "</div></details>\n"
    summary = token.info.strip()[len("details"):].strip() or "자세히"
    return (
        f'<details class="fold"><summary>{html.escape(summary)}</summary>'
        f'<div class="fold-body">'
    )


# `## 1 무엇이 문제인가` → ("1", "무엇이 문제인가"). The number is the act's rail
# marker; without one the renderer falls back to counting acts as they appear.
_ACT_NUM = re.compile(r"^\s*(\d{1,2})[.)]?\s+(.*)$")

# A comparison that runs as long as a rewrite has stopped comparing. The
# ceiling warns rather than fails; what it counts and why is
# `comparison/AUTHORING.md` §2-5.
COMPARE_CHARS_MAX = 7000


def _split_act(text: str) -> tuple[str, str]:
    m = _ACT_NUM.match(text.strip())
    return (m.group(1), m.group(2).strip()) if m else ("", text.strip())


def _split_keyword_line(text: str) -> tuple[str, str]:
    """`제목 | Keyword · Keyword` → (제목, keywords).

    AUTHORING §2-2 (R2) asks for a line of English keywords on each section
    title. Written as the paragraph after the heading it renders as body text
    and never reaches the table of contents, so it reads as a stray sentence
    the section opens with. Carried *in* the heading it is part of the section's
    identity and the TOC can show it.
    """
    ko, sep, en = text.partition("|")
    return (ko.strip(), en.strip()) if sep else (text.strip(), "")


def _slugify(text: str, index: int) -> str:
    """Deterministic ASCII id.

    Korean ids work in browsers but survive copy-paste and tooling badly, so
    headings get a numbered ASCII slug instead of a transliteration.
    """
    ascii_part = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    ascii_part = re.sub(r"-{2,}", "-", ascii_part)[:40].strip("-")
    return f"h{index}-{ascii_part}" if ascii_part else f"h{index}"


class DocRenderer:
    """Renders one document kind, collecting its TOC as it goes."""

    def __init__(self, katex, *, decisions: dict | None = None,
                 lead_html: str = "", kind: str = "paper",
                 matrix_heads: list | None = None,
                 figures: dict | None = None,
                 siblings: dict[str, str] | None = None,
                 self_id: str | None = None):
        self.katex = katex
        self.decisions = decisions or {}
        # `{arXiv id: paper title}` for every paper the corpus has a rewrite
        # of. A document cites its siblings by arXiv URL, so the build is the
        # only place that knows one of those citations lands on a page of our
        # own — and `self_id` is the document's own paper, which is a citation
        # of itself rather than a sibling.
        self.siblings = siblings or {}
        self.self_id = self_id
        # Which contract this document answers to. `paper` is a rewrite under
        # `analysis/AUTHORING.md`; `compare` is a comparison under
        # `comparison/AUTHORING.md`, which teaches nothing and so owes none of the
        # rules that exist to make one paper learnable.
        self.kind = kind
        # `(id, label, href, mark)` per column for ```probe-matrix, in column order.
        # The fence cannot know which papers are being compared; the document's
        # front matter does.
        self.matrix_heads = matrix_heads or []
        # `{paper id: {figure id: (url, source)}}` for ```probe-figs — the
        # figures each compared paper's own rewrite declares.
        self.figures = figures or {}
        # Emitted immediately after the body H1 closes. The one-paragraph
        # summary is the first thing a reader wants and the front matter
        # already carries it, so the page prints it instead of reserving it
        # for a list card and opening the article on paragraph one.
        self.lead_html = lead_html
        self.toc: list[dict] = []
        self._heading_seq = 0
        self._acts_seen = 0
        self._pending_close = ""
        self._context_kinds: set[str] = set()
        self._sections_without_keywords: list[str] = []
        # Readable-layer bookkeeping. Collected while rendering and checked at
        # the end of `render()`, because the checks are cross-token: a term
        # anchor with no definition, a section with no quiz.
        self.problems: list[str] = []
        self._terms_defined: dict[str, int] = {}
        self._terms_used: set[str] = set()
        self._quiz_seq = 0
        self._quiz_in_section = 0
        self._sections_without_quiz: list[str] = []
        self._current_section = ""
        self._term_panels: dict[str, str] = {}
        self._matrices = 0
        self._printed_chars = 0
        self.md = self._build()

    # ── parser construction ─────────────────────────────────────────────
    def _build(self) -> MarkdownIt:
        md = MarkdownIt(
            "commonmark",
            {"html": False, "linkify": False, "typographer": False},
        )
        md.enable(["table", "strikethrough"])
        # `::: details <summary>` → a real <details>. R3 wants configs and
        # derivations collapsed, and the parser runs with `html=False`, so a
        # hand-written `<details>` would be escaped into visible angle
        # brackets. A container keeps the body as markdown (tables included),
        # which a JSON fence could not.
        container_plugin(md, "details", render=_render_details)
        ghmath.install(md, self.katex.inline, self.katex.block)
        # The label goes through the inline renderer, not `escape()`: a callout
        # title carries markdown and math like any other line, and escaping it
        # publishes the source as visible backticks and dollars.
        callouts.install(md, self._inline, self.problems.append)

        rules = md.renderer.rules
        rules["heading_open"] = self._heading_open
        rules["heading_close"] = self._heading_close
        rules["image"] = self._image
        rules["fence"] = self._fence
        rules["link_open"] = self._link_open
        rules["link_close"] = self._link_close
        rules["table_open"] = lambda *a: '<div class="table-wrap"><table>'
        rules["table_close"] = lambda *a: "</table></div>"
        rules["text"] = self._text
        return md

    # ── headings ────────────────────────────────────────────────────────
    def _heading_open(self, tokens, idx, options, env):
        """Three heading levels, three different components.

        The markdown spine is `#` thesis, `##` act, `###` section, and the
        levels do not map onto `<h1>/<h2>/<h3>`. An act is a rail marker, not a
        heading: it names which of the four questions we are answering and
        carries no content of its own, so it renders as a divider band and the
        section under it gets the real `<h2>`. Rendering the act as a heading
        instead pushes every section down to a subordinate `<h3>` — a section
        title one notch above body text, which makes the page scan flat no
        matter how good the prose is.
        """
        token = tokens[idx]
        level = int(token.tag[1])
        inline = tokens[idx + 1] if idx + 1 < len(tokens) else None
        raw = inline.content if inline else ""
        label = raw.strip()

        self._heading_seq += 1
        # A rewrite's section is an H3 (H2 is one of the four acts). Each one
        # closes the quiz tally for the section before it — R11.
        if level <= 3:
            self._close_section()
            # The keyword line is part of the heading, so strip it before
            # the name is used in a warning — "제목 | Keywords (0 quiz)" reads
            # like the pipe is part of the problem.
            self._current_section = (
                _split_keyword_line(label)[0] if level == 3 else ""
            )

        # Every branch below emits its own markup, so the inline token must not
        # also render: markdown-it would print the heading text a second time
        # between our open and close.
        def take_inline() -> None:
            if inline is not None:
                inline.children = []
                inline.content = ""

        if level == 1:
            # The thesis prints outside the body: a rewrite's heads its 요약
            # tab, a comparison's its card on the 비교 list. The page header
            # already names the document, and the body starts at act 1.
            take_inline()
            self._pending_close = ""
            return ""

        if level == 2:
            number, act = _split_act(label)
            self._acts_seen += 1
            n = html.escape(number or str(self._acts_seen))
            if self.kind == "paper":
                name = ACT_NAMES.get(n)
            else:
                # A comparison's question is its own heading; the noun is fixed.
                noun = CMP_ACT_NAMES.get(n)
                name = (noun, act) if noun else None
            self.toc.append({"kind": "act", "n": n, "label": name[0] if name else act,
                             "sub": name[1] if name else ""})
            take_inline()
            self._pending_close = ""
            if name:
                return (
                    f'<div class="pdiv pdiv-named" id="act-{n}">'
                    f'<span class="pn">{n}</span>'
                    f'<span class="pt">{html.escape(name[0])}</span>'
                    f'<span class="ps">{self._inline(name[1])}</span>'
                    "</div>\n"
                )
            return (
                '<div class="pdiv">'
                f'<span class="pn">{n}</span>'
                f'<span class="pt">{self._inline(act)}</span>'
                "</div>\n"
            )

        ko, en = _split_keyword_line(label)
        anchor = _slugify(ko, self._heading_seq)
        existing = {e.get("id") for e in self.toc}
        if anchor in existing:
            anchor = f"{anchor}-{self._heading_seq}"

        if level == 3:
            if not en:
                self._sections_without_keywords.append(ko)
            self.toc.append({"kind": "sec", "id": anchor, "label": ko, "en": en})
            take_inline()
            # The heading keeps its `id` — the contents, the scroll-spy and the
            # memo anchor all resolve against it — but prints no `#` link. A
            # glyph that appears under the cursor on every heading is a fourth
            # thing moving on the page and buys a copyable URL the address bar
            # already holds.
            self._pending_close = (
                (f'<span class="en">{html.escape(en)}</span>' if en else "")
                + "</h2>\n"
            )
            return f'<h2 class="h-sec" id="{anchor}">{self._inline(ko)}'

        # H4+ stays an ordinary heading — a sub-point inside a section.
        take_inline()
        self._pending_close = f"</{token.tag}>\n"
        return f'<{token.tag} class="h-sub" id="{anchor}">{self._inline(ko)}'

    def _heading_close(self, tokens, idx, options, env):
        return getattr(self, "_pending_close", f"</{tokens[idx].tag}>\n")

    # ── figures ─────────────────────────────────────────────────────────
    def _image(self, tokens, idx, options, env):
        token = tokens[idx]
        src = token.attrGet("src") or ""
        alt = token.content or ""
        m = _FIG_ALT.match(alt)
        num, caption = (m.group(1), m.group(2)) if m else ("", alt)
        # arXiv may reject hotlinks by referer; the site never mirrors the
        # images (AUTHORING §2-6 forbids it on copyright grounds).
        img = (
            f'<img src="{html.escape(src, quote=True)}" '
            f'alt="{html.escape(alt, quote=True)}" '
            f'loading="lazy" decoding="async" referrerpolicy="no-referrer">'
        )
        cap = ""
        if num or caption:
            cap = (
                '<figcaption>'
                + (f'<span class="fig-num">{html.escape(num)}</span> ' if num else "")
                + html.escape(caption)
                + "</figcaption>"
            )
        return f'<figure class="fig">{img}{cap}</figure>'

    # ── code ────────────────────────────────────────────────────────────
    def _fence(self, tokens, idx, options, env):
        token = tokens[idx]
        info = (token.info or "").strip()
        # ```math is display math, not code — reuse markdown-it's own fence
        # tokenizer rather than adding a second block rule for it.
        if info == "math":
            return self.katex.block(ghmath.normalize_tex(token.content))
        if info in probefence.COMPARE_FENCES:
            if self.kind != "compare":
                message = (
                    f"```{info} belongs to the comparison track — a rewrite "
                    f"describes one paper, so it has no columns to fill"
                )
                self.problems.append(message)
                return probefence.error_block(message)
            return self._probe_fence(info, token.content)
        if info in probefence.FENCES:
            if self.kind == "compare" and info in probefence.COMPARE_BANNED:
                # Not a render failure — it would draw fine. It is a scope
                # failure: this belongs to one paper, and that paper's own page
                # already carries it (comparison/AUTHORING.md).
                message = (
                    f"```{info} is not for a comparison — it zooms into one "
                    f"paper, and that paper's own page already has it. Link to "
                    f"the rewrite, or drop the axis"
                )
                self.problems.append(message)
                return probefence.error_block(message)
            return self._probe_fence(info, token.content)
        if info in probefence.SURFACE_FENCES:
            message = (
                f"```{info} belongs to the 요약 surface — it is inside "
                f"the article, so its `::: glance` container is "
                f"missing or closed early"
            )
            self.problems.append(message)
            return probefence.error_block(message)
        # R8 — the info string is `<lang> <한글 캡션>`. A block of transcribed
        # pseudocode with nothing above it makes the reader decode the code to
        # find out why it is on the page; the caption states that in one line
        # and the language chip says what they are looking at.
        lang, _, caption = info.partition(" ")
        lang, caption = lang.strip(), caption.strip()
        code = token.content
        if lang and not caption:
            self.problems.append(
                f"code fence ```{lang} has no caption (R8) — the info string is "
                f"`{lang} <한글 캡션>`, one line saying what the block shows"
            )
        lexer = None
        if lang == "pseudo":
            lexer = PseudoLexer()
        elif lang:
            try:
                lexer = get_lexer_by_name(lang)
            except ClassNotFound:
                lexer = None
        if lexer is None and lang in ("", "text"):
            return self._code_box(
                lang, caption, f'<pre class="hl plain"><code>{html.escape(code)}</code></pre>'
            )
        if lexer is None:
            try:
                lexer = guess_lexer(code)
            except ClassNotFound:
                return self._code_box(
                    lang, caption,
                    f'<pre class="hl plain"><code>{html.escape(code)}</code></pre>',
                )
        # No `style=` here: the token *classes* are style-independent, so one
        # highlight pass serves both themes and only the CSS differs.
        formatter = HtmlFormatter(nowrap=False, cssclass="hl")
        return self._code_box(lang, caption, highlight(code, lexer, formatter))

    @staticmethod
    def _code_box(lang: str, caption: str, body: str) -> str:
        head = ""
        if lang or caption:
            head = (
                '<div class="code-head">'
                + (f'<span class="code-lang">{html.escape(lang)}</span>' if lang else "")
                + (f'<span class="code-cap">{html.escape(caption)}</span>' if caption else "")
                + "</div>"
            )
        return f'<div class="code">{head}{body}</div>'

    # ── rewrite-layer fences ────────────────────────────────────────────
    def inline(self, text: str) -> str:
        """Markdown inline-only — no paragraph wrapper.

        Used for fence payloads (a term body carrying `**bold**` and math) and
        for the front-matter lines the page prints above the article.
        """
        return self.md.renderInline(ghmath.mask_source(text))

    def _inline(self, text: str) -> str:
        # Fence payloads arrive from a source that `render()` already masked.
        return self.md.renderInline(text)

    def _probe_fence(self, info: str, content: str) -> str:
        try:
            data = probefence.parse(info, content)
            if info == "probe-term":
                tid, _ = probefence.term(data, self._inline)
                if tid in self._terms_defined:
                    self.problems.append(f"term `{tid}` defined more than once")
                self._terms_defined[tid] = self._terms_defined.get(tid, 0) + 1
                # The panel itself was emitted at the anchor; the fence is only
                # its source, so in document flow it renders to nothing.
                return ""
            if info == "probe-figure":
                return probefence.figure(data)
            if info == "probe-quiz":
                self._quiz_seq += 1
                self._quiz_in_section += 1
                return probefence.quiz(data, self._quiz_seq, self._inline)
            if info == "probe-eq":
                return probefence.equation(data, self.katex.block, self._inline)
            if info == "probe-flow":
                return probefence.flow(data, self._inline, self.matrix_heads)
            if info == "probe-lineage":
                self._context_kinds.add("계보")
                return probefence.lineage(data, self._inline,
                                          self._sibling_for_url)
            if info == "probe-scale":
                self._context_kinds.add("숫자의 지형")
                return probefence.scale(data, self._inline)
            if info == "probe-split":
                self._context_kinds.add("대조")
                return probefence.split(data, self._inline)
            if info == "probe-parts":
                self._context_kinds.add("대조")
                return probefence.parts(data, self._inline)
            if info == "probe-matrix":
                self._matrices += 1
                return probefence.matrix(data, self._inline, self.matrix_heads)
            if info == "probe-timeline":
                return probefence.timeline(data, self._inline, self.matrix_heads)
            if info == "probe-figs":
                return probefence.figs(data, self._inline, self.matrix_heads, self.figures)
        except probefence.FenceError as exc:
            # Reported AND rendered: a build warning the reader never sees is
            # how a broken quiz stays broken.
            self.problems.append(str(exc))
            return probefence.error_block(str(exc))
        return ""

    def _close_section(self) -> None:
        """R11 — one quiz per section, checked as each section ends."""
        if not self._current_section:
            return
        if self._quiz_in_section != 1:
            self._sections_without_quiz.append(
                f"{self._current_section} ({self._quiz_in_section} quiz)"
            )
        self._quiz_in_section = 0

    def _check(self) -> None:
        for tid in sorted(self._terms_used - set(self._terms_defined)):
            self.problems.append(f"term anchor `term:{tid}` has no ```probe-term definition")
        for tid in sorted(set(self._terms_defined) - self._terms_used):
            self.problems.append(f"term `{tid}` is defined but never anchored")
        if self.kind == "compare":
            self._check_compare()
            return
        if self._sections_without_quiz:
            self.problems.append(
                "sections without exactly one quiz: "
                + ", ".join(self._sections_without_quiz)
            )
        if self._sections_without_keywords:
            self.problems.append(
                "sections with no `| English keyword` line in the heading (R2): "
                + ", ".join(self._sections_without_keywords)
            )
        # R5 names five kinds of planted context and three of them have a
        # component each. Warn when a rewrite uses none of the three: written
        # as prose they satisfy the rule and show the reader nothing, which is
        # how a page ends up reading flat however good the sentences are.
        if not self._context_kinds:
            self.problems.append(
                "no planted-context component (R5): expected at least one of "
                "```probe-lineage (계보) / ```probe-scale (숫자의 지형) / "
                "```probe-split · ```probe-parts (대조)"
            )

    def _check_compare(self) -> None:
        """What a comparison owes, in place of what a rewrite owes.

        The quiz, the English keyword line and the planted-context component
        all exist to make one paper learnable. A comparison teaches no paper —
        each of its papers has a page that does — so it owes none of them. What
        it owes instead is the grid: without one it is three summaries sharing
        a file.
        """
        if not self._matrices:
            self.problems.append(
                "no ```probe-matrix — a comparison with no grid is three "
                "summaries in one file. At least one belongs in act 3"
            )
        if self._printed_chars > COMPARE_CHARS_MAX:
            self.problems.append(
                f"{self._printed_chars} printed characters — a comparison over "
                f"{COMPARE_CHARS_MAX} has started explaining the papers instead "
                f"of comparing them. Link to a rewrite, or drop the axis"
            )

    # ── links ───────────────────────────────────────────────────────────
    def _link_open(self, tokens, idx, options, env):
        token = tokens[idx]
        href = token.attrGet("href") or ""
        if href.startswith("term:"):
            tid = href[len("term:"):].strip()
            self._terms_used.add(tid)
            # markdown-it emits link_open / …inline… / link_close, so the
            # matching close is rewritten by `_link_close` via this flag, which
            # also carries the id the panel is looked up by.
            self._term_stack = getattr(self, "_term_stack", [])
            self._term_stack.append(tid)
            return (
                f'<button type="button" class="tref" data-term="{html.escape(tid, quote=True)}" '
                f'aria-expanded="false">'
            )
        if href.startswith(("http://", "https://")):
            token.attrSet("target", "_blank")
            token.attrSet("rel", "noopener")
            sid = self._sibling_id(href)
            if sid:
                # The link itself still goes to arXiv — the marker is a second
                # anchor appended by `_link_close`, so the reader chooses
                # between the paper and our re-telling of it.
                self._sib_stack = getattr(self, "_sib_stack", [])
                self._sib_stack.append(sid)
        else:
            # Intra-corpus links must land on site pages, not raw markdown: a
            # sibling rewrite is `../<id>.md` in the corpus and `../<id>/` on
            # the site.
            href = re.sub(r"^\.\./(\d{4}\.\d{4,5})\.md$", r"../\1/", href)
            token.attrSet("href", href)
        attrs = " ".join(
            f'{k}="{html.escape(str(v), quote=True)}"' for k, v in token.attrs.items()
        )
        return f"<a {attrs}>"

    def _link_close(self, tokens, idx, options, env):
        sibs = getattr(self, "_sib_stack", None)
        if sibs:
            return "</a>" + self._sibling_marker(sibs.pop())
        stack = getattr(self, "_term_stack", None)
        if stack:
            tid = stack.pop()
            # The definition follows the word immediately (R4). Its panel was
            # built before the render pass — see `_prescan_terms` — because the
            # ```probe-term fence that carries it always sits *after* the
            # paragraph doing the anchoring.
            return (
                '<span class="ti" aria-hidden="true">ⓘ</span></button>'
                + self._term_panels.get(tid, "")
            )
        return "</a>"

    # ── sibling rewrites ────────────────────────────────────────────────
    def _sibling_id(self, url: str) -> str:
        """The corpus id an arXiv URL points at, or `""`.

        A paper's own arXiv link is not a sibling: on its own page the marker
        would send the reader to the page they are already reading.
        """
        m = _ARXIV_HREF.match(url.strip())
        if not m:
            return ""
        aid = m.group(1)
        return aid if aid in self.siblings and aid != self.self_id else ""

    def _sibling_href(self, aid: str) -> str:
        """The site path to a sibling's page, relative to this document.

        A rewrite is published at `p/<id>/index.html` and a comparison at
        `c/<slug>/index.html`, so the two kinds sit at the same depth and climb
        differently — the same two shapes `pages.py` writes its own paper links
        with.
        """
        if self.kind == "compare":
            return f"../../p/{aid}/index.html"
        return f"../{aid}/index.html"

    def _sibling_marker(self, aid: str) -> str:
        """The chip that follows a sibling citation.

        A plain anchor, so a browser with no script still lands on the page.
        The title carries the paper's own title: the chip has room for one word
        and the reader needs to know which paper is on the other side of it.
        """
        title = html.escape(f"재작성본 · {self.siblings.get(aid, aid)}", quote=True)
        return (f'<a class="sib" href="{html.escape(self._sibling_href(aid), quote=True)}" '
                f'title="{title}">재작성본</a>')

    def _sibling_for_url(self, url: str) -> str:
        """`_sibling_marker` for a URL a fence emitted its own anchor for."""
        aid = self._sibling_id(url)
        return self._sibling_marker(aid) if aid else ""

    # ── D# / P# tooltips ────────────────────────────────────────────────
    def _text(self, tokens, idx, options, env):
        text = glue_units(html.escape(tokens[idx].content))
        if not self.decisions:
            return text
        return _decorate_refs(text, self.decisions)

    def _check_stray_emphasis(self, out: str) -> None:
        """`**bold**` that never became bold.

        CommonMark will not close a `**` run that sits between a punctuation
        mark and a letter, which in Korean prose is the extremely ordinary
        shape `**…(괄호)**로` — a closing paren, then a particle. The emphasis
        silently publishes as literal asterisks, and because the sentence still
        reads fine in the source nobody catches it. Cheap to detect after the
        fact, so detect it after the fact.
        """
        # Code spans are exempt — a document *about* this trap quotes the
        # broken form on purpose — and a match may not cross a tag boundary,
        # or two unrelated `**` inside adjacent code spans pair up.
        prose = re.sub(r"<code\b[^>]*>.*?</code>", "", out, flags=re.S)
        # Only text nodes are prose. A tag is collapsed to an empty pair rather
        # than deleted: that drops attribute values — which are not on the page
        # as text and carry markup of their own, so a `D#` tooltip quoting a
        # title with emphasis in it is not a broken emphasis run — while
        # leaving the `<`/`>` the pattern relies on to stop a match from
        # spanning two elements.
        prose = re.sub(r"<[^>]*>", "<>", prose)
        for stray in set(re.findall(r"\*\*[^*<>\n]{1,60}\*\*", prose)):
            self.problems.append(
                f"unrendered emphasis published as literal asterisks: {stray!r} "
                f"— a `**` run cannot close between punctuation and a letter; "
                f"move the closing marker off the parenthesis"
            )

    def _check_raw_html(self, out: str) -> None:
        """A tag written into the source, published as its own text (R13).

        The parser runs with `html=False`, so `<br>` in a table cell or a
        `<b>` in prose is escaped and prints as the literal characters. Code and
        KaTeX's TeX annotation are exempt — both quote markup on purpose — and
        only the layout tags an author reaches for count, since `<SEG>` or
        `<object>` in prose is a token or a placeholder the text names.
        """
        prose = re.sub(r"<(code|pre|annotation)\b[^>]*>.*?</\1>", "", out, flags=re.S)
        found = _RAW_TAG.search(prose)
        if found:
            tag = html.unescape(found.group(0))
            self.problems.append(
                f"raw HTML published as literal text: {tag[:40]!r} — the source takes "
                "no HTML; break a table cell with ` / `, emphasise with `**` (R13)"
            )

    def _check_leaked_math(self, source: str, out: str) -> None:
        """Math notation that reached the page as literal text.

        `ghmath` accepts exactly three forms (AUTHORING §3-1). Anything else —
        a bare `$x_t$`, the outside-dollar `` `$x$` ``, `\\(x\\)`, or a `$$`
        block indented under a list item — is not an error to the parser: it is
        ordinary text, so it renders as itself and the page publishes raw TeX.
        Nothing upstream can catch this, because the source is valid Markdown.

        Two passes, because the two failures are visible at different stages.
        `\\(` and `\\[` are Markdown *escapes*: by the time the HTML exists the
        backslash is gone and only `(x)` remains, indistinguishable from prose,
        so those are caught in the source. The rest survive into the output and
        are caught there, after code spans have become real tags.

        A lone `$` is deliberately NOT math here (Korean prose quotes prices),
        so only a *pair* enclosing something that looks like notation counts.
        """
        src = _CODE_SPAN.sub("", _CODE_FENCE.sub("", source))
        # Hangul between the delimiters means it is an escaped parenthesis in
        # ordinary prose, not a formula someone reached for the wrong syntax for.
        found = re.search(r"\\[(\[][^가-힣\n]{1,60}?\\[)\]]", src)
        if found:
            self.problems.append(
                f"math published as literal text: {found.group(0)[:60]!r} — "
                r"`\(…\)` / `\[…\]` delimiters do not render; inline math is $`X`$"
            )

        # Fenced code is exempt everywhere; an inline code span is exempt for
        # every check EXCEPT the outside-dollar one, which is precisely a math
        # span that became a code span.
        prose = re.sub(r"<(script|style|pre)\b.*?</\1>", "", out, flags=re.S)
        outside = re.search(r"<code\b[^>]*>\s*\$[^<]+\$\s*</code>", prose)
        if outside:
            self.problems.append(
                f"math published as literal text: {outside.group(0)[:60]!r} — the "
                "outside-dollar form `` `$X$` ``; the backticks go INSIDE the dollars"
            )

        # A `probe-parts` label is set in a code tag for its mono face, but it
        # is inline markdown (paper notation), so it is scanned like prose.
        prose = re.sub(r'(<div class="pt-label">)<code>(.*?)</code>', r"\1\2",
                       prose, flags=re.S)
        prose = re.sub(r"<code\b[^>]*>.*?</code>", "", prose, flags=re.S)
        checks = (
            (r"\$\$", "a `$$` block that did not render — it must sit at column 0, "
                      "never indented under a list item"),
            (r"\$[^$\n<]*(?:\\[A-Za-z]+|[_^]|[α-ωΑ-Ω])[^$\n<]*\$",
             "a bare `$X$` — inline math is $`X`$ here, backticks inside the dollars"),
        )
        for pattern, why in checks:
            found = re.search(pattern, prose)
            if found:
                self.problems.append(
                    f"math published as literal text: {found.group(0)[:60]!r} — {why}"
                )
        self._check_bare_notation(prose)

    def _check_bare_notation(self, prose: str) -> None:
        """Paper notation typed outside math (§3-1) — `S^L`, `x_{t+1}`, `x_t`.

        Runs on the HTML before KaTeX splices in, so a rendered formula is
        still its `<!--K:…-->` placeholder and code is already gone. A caret,
        a braced subscript and a LaTeX command are wrong in every field. A bare
        one-letter subscript is wrong where math was available, and in a
        plain-text field when its subscript has a Unicode form — unless the
        field keeps another subscript's underscore, when a Unicode one beside
        it is the error. A capital superscript letter is wrong anywhere.
        """
        text = re.sub(r"<!--.*?-->", "", prose, flags=re.S)
        hits = [m.group(0) for m in _BARE_ANYWHERE.finditer(_tags_to_text(text))]
        hits += [m.group(0) for m in _BARE_SUBSCRIPT.finditer(
            _tags_to_text(_PLAIN_FIELDS.sub(" ", text)))]
        hits += [m.group(0) for m in _CAPITAL_SUPERSCRIPT.finditer(_tags_to_text(text))]
        for field in _PLAIN_FIELDS.finditer(text):
            words = _tags_to_text(field.group(0))
            bare = list(_PLAIN_SUBSCRIPT.finditer(words))
            if any(m.group("sub") not in _SUBSCRIPT_FORMS for m in bare):
                hits += [m.group(0) for m in _UNICODE_SUBSCRIPT.finditer(words)]
            else:
                hits += [m.group(0) for m in bare]
        hits = list(dict.fromkeys(h.strip() for h in hits))
        if hits:
            shown = ", ".join(repr(h) for h in hits[:5])
            more = f" and {len(hits) - 5} more" if len(hits) > 5 else ""
            self.problems.append(
                f"notation outside math: {shown}{more} — write it as $`…`$, or in "
                "a plain-text field as its Unicode character (`pᵈ`, `Pᵢ`) or in words (§3-1)"
            )

    # ── entry point ─────────────────────────────────────────────────────
    _TERM_FENCE = re.compile(r"^```probe-term[ \t]*\n(.*?)\n```[ \t]*$", re.M | re.S)

    def _prescan_terms(self, masked: str) -> None:
        """Build every term panel before the document renders.

        R4 puts the definition at the anchor, but the fence that carries it
        comes *after* the paragraph doing the anchoring — markdown-it is a
        single forward pass, so by the time the anchor is rendered the fence has
        not been seen. One cheap pre-pass over the source resolves that; the
        fence pass still runs afterwards and owns every validation message, so a
        malformed payload is reported exactly once.
        """
        self._term_panels = {}
        for match in self._TERM_FENCE.finditer(masked):
            try:
                tid, panel = probefence.term(
                    probefence.parse("probe-term", match.group(1)), self._inline
                )
            except probefence.FenceError:
                continue
            self._term_panels.setdefault(tid, panel)

    def check_text(self, source: str, out: str) -> None:
        """Run the literal-text checks over a surface rendered outside `render`.

        The glance goes through `inline()` component by component,
        so nothing would otherwise scan them for the two traps that are valid
        markdown and publish as themselves (§3-1, §3-2). They are the same
        traps on every surface, so they get the same pass.
        """
        self._check_stray_emphasis(out)
        self._check_leaked_math(source, out)
        self._check_raw_html(out)

    def render(self, source: str) -> str:
        self.toc = []
        self._heading_seq = 0
        self._acts_seen = 0
        self._context_kinds = set()
        self._sections_without_keywords = []
        self._matrices = 0
        self._printed_chars = len(_printed(source))
        masked = ghmath.mask_source(source)
        self._prescan_terms(masked)
        out = self.md.render(masked)
        self._close_section()
        self._check()
        self._check_stray_emphasis(self.lead_html + out)
        self._check_leaked_math(source, self.lead_html + out)
        self._check_raw_html(self.lead_html + out)
        return out


# The layout tags an author reaches for, as the escaped text `html=False` leaves
# of them (R13).
_RAW_TAG = re.compile(
    r"&lt;/?(?:br|b|i|u|em|strong|span|div|p|sub|sup|font|small|mark|hr|img|a"
    r"|details|summary|center)(?:\s[^&]*)?/?&gt;"
)

# Notation outside math (§3-1). A caret, a braced subscript or a LaTeX command
# prints wrong in any field; a one-letter subscript only where math was
# available. Each match carries the run of characters around it, so the report
# names the symbol rather than its operator.
_GREEK = "α-ωΑ-Ω"
_BARE_ANYWHERE = re.compile(
    rf"[^\s<>]{{0,10}}(?:[A-Za-z0-9{_GREEK})\]}}'′*]\^[{{A-Za-z0-9{_GREEK}\\(+\-−*]"
    r"|_\{|\\[A-Za-z]{2,})[^\s<>]{0,10}"
)
_BARE_SUBSCRIPT = re.compile(
    rf"(?<![A-Za-z0-9_])[A-Za-z{_GREEK}][̀-ͯ]?_[A-Za-z0-9{_GREEK}](?![A-Za-z0-9_])"
)
# In a field printed escaped, a one-character subscript that has a Unicode
# subscript form is written with it (`Pᵢ`); a capital or a word keeps its
# underscore, and then so does every other subscript in that field (§3-1).
_SUBSCRIPT_FORMS = set("aehijklmnoprstuvx0123456789")
_PLAIN_SUBSCRIPT = re.compile(
    rf"(?<![A-Za-z0-9_])[A-Za-z{_GREEK}][\u0300-\u036f]?_(?P<sub>[A-Za-z0-9]+)"
)
_UNICODE_SUBSCRIPT = re.compile(r"\S{0,10}[ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ₀-₉]\S{0,10}")
# A capital superscript letter has no glyph in the site's fonts, so outside
# math it is never right: math where math renders, words where it does not.
_CAPITAL_SUPERSCRIPT = re.compile(r"\S{0,10}[ᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂ]\S{0,10}")
# The fields `probefence`, `glance` and the heading print escaped — math is not
# available there.
_PLAIN_FIELDS = re.compile(
    r'<figcaption\b.*?</figcaption>|<p class="eqread">.*?</p>'
    r'|<p class="flow-why">.*?</p>|<p class="(?:flow-title|figs-q)">[^<]*</p>'
    r'|<span class="(?:th|en|ln-when|sc-v|mx-id|gh-k|gh-v|gr-k)">[^<]*</span>'
    r'|<div class="box-head">[^<]*</div>|<summary>[^<]*</summary>',
    re.S,
)


def _tags_to_text(fragment: str) -> str:
    return html.unescape(re.sub(r"""<(?:[^>"']|"[^"]*"|'[^']*')*>""", " ", fragment))


# Code is exempt from the leaked-math scan: a document *about* the trap quotes
# the broken forms on purpose, and `$` is ordinary shell syntax.
_CODE_FENCE = re.compile(r"^```.*?^```", re.M | re.S)
_CODE_SPAN = re.compile(r"`[^`\n]*`")
_SPACE = re.compile(r"\s")


def _printed(source: str) -> str:
    """Body text with fenced blocks and whitespace stripped.

    The measure `Paper.read_minutes` uses: a fence is looked at, opened or
    answered rather than read top to bottom, so counting one would overstate
    how long a document asks the reader to sit.
    """
    return _SPACE.sub("", _CODE_FENCE.sub("", source))

_DREF_HTML = re.compile(r"(?<![A-Za-z0-9_&#])(D\d[A-Z]{2})(?![A-Za-z0-9;])")
_DESIGNATOR_TAIL = re.compile(
    r"(?:Fig\.?|Figure|Table|Tab\.?|Eq\.?|Equation|App\.?|Appendix|Sec\.?|Section|§)\s*$",
    re.IGNORECASE,
)


def _decorate_refs(text: str, decisions: dict) -> str:
    """Wrap `D<n>` citations in an <abbr> carrying the decision's title."""
    def sub(m: re.Match[str]) -> str:
        if _DESIGNATOR_TAIL.search(text[: m.start()]):
            return m.group(0)
        n = m.group(1)
        entry = decisions.get(n)
        if not entry:
            return m.group(0)
        pillar, title = entry
        tip = html.escape(f"P{pillar} · {title}", quote=True)
        return f'<abbr class="dref" title="{tip}">{n}</abbr>'
    return _DREF_HTML.sub(sub, text)
