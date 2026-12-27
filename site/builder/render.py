"""linkify/typographer stay off: autolink breaks on Korean particles, smartening mutates verbatim quotations."""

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

_FIG_ALT = re.compile(r"^\s*(Figure\s*\d+|Fig\.?\s*\d+)\s*[—–-]\s*(.*)$", re.I)

_ARXIV_HREF = re.compile(
    r"^https?://arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?/?$"
)


class PseudoLexer(RegexLexer):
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


_ACT_NUM = re.compile(r"^\s*(\d{1,2})[.)]?\s+(.*)$")

COMPARE_CHARS_MAX = 7000


def _split_act(text: str) -> tuple[str, str]:
    m = _ACT_NUM.match(text.strip())
    return (m.group(1), m.group(2).strip()) if m else ("", text.strip())


def _split_keyword_line(text: str) -> tuple[str, str]:
    ko, sep, en = text.partition("|")
    return (ko.strip(), en.strip()) if sep else (text.strip(), "")


def _slugify(text: str, index: int) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    ascii_part = re.sub(r"-{2,}", "-", ascii_part)[:40].strip("-")
    return f"h{index}-{ascii_part}" if ascii_part else f"h{index}"


def _highlighted(lang: str, code: str) -> str:
    plain = f'<pre class="hl plain"><code>{html.escape(code)}</code></pre>'
    try:
        lexer = PseudoLexer() if lang == "pseudo" else get_lexer_by_name(lang)
    except ClassNotFound:
        if not lang:
            return plain
        try:
            lexer = guess_lexer(code)
        except ClassNotFound:
            return plain
    return highlight(code, lexer, HtmlFormatter(nowrap=False, cssclass="hl"))


class DocRenderer:
    def __init__(self, katex, *, decisions: dict | None = None,
                 lead_html: str = "", kind: str = "paper",
                 matrix_heads: list | None = None,
                 figures: dict | None = None,
                 siblings: dict[str, str] | None = None,
                 self_id: str | None = None):
        self.katex = katex
        self.decisions = decisions or {}
        self.siblings = siblings or {}
        self.self_id = self_id
        self.kind = kind
        self.matrix_heads = matrix_heads or []
        self.figures = figures or {}
        self.lead_html = lead_html
        self.toc: list[dict] = []
        self._heading_seq = 0
        self._acts_seen = 0
        self._pending_close = ""
        self._fences_seen: set[str] = set()
        self._sections_without_keywords: list[str] = []
        self.problems: list[str] = []
        self._terms_defined: set[str] = set()
        self._terms_used: set[str] = set()
        self._quiz_seq = 0
        self._quiz_in_section = 0
        self._sections_without_quiz: list[str] = []
        self._current_section = ""
        self._term_panels: dict[str, str] = {}
        self._term_stack: list[str] = []
        self._in_panel = False  # a term cited inside another's panel is plain text
        self._sib_stack: list[str] = []
        self._printed_chars = 0
        self.md = self._build()

    def _build(self) -> MarkdownIt:
        md = MarkdownIt(
            "commonmark",
            {"html": False, "linkify": False, "typographer": False},
        )
        md.enable(["table", "strikethrough"])
        container_plugin(md, "details", render=_render_details)
        ghmath.install(md, self.katex.inline, self.katex.block)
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

    def _heading_open(self, tokens, idx, options, env):
        token = tokens[idx]
        level = int(token.tag[1])
        inline = tokens[idx + 1] if idx + 1 < len(tokens) else None
        raw = inline.content if inline else ""
        label = raw.strip()

        self._heading_seq += 1
        if level <= 3:
            self._close_section()
            self._current_section = (
                _split_keyword_line(label)[0] if level == 3 else ""
            )

        if inline is not None:
            inline.children = []
            inline.content = ""
        self._pending_close = ""

        if level == 1:
            return ""

        if level == 2:
            number, act = _split_act(label)
            self._acts_seen += 1
            n = html.escape(number or str(self._acts_seen))
            name = (ACT_NAMES if self.kind == "paper" else CMP_ACT_NAMES).get(n)
            self.toc.append({"kind": "act", "n": n, "label": name or act})
            named = f' pdiv-named" id="act-{n}' if name else ""
            return (
                f'<div class="pdiv{named}">'
                f'<span class="pn">{n}</span>'
                f'<span class="pt">{html.escape(name) if name else self._inline(act)}</span>'
                "</div>\n"
            )

        ko, en = _split_keyword_line(label)
        anchor = _slugify(ko, self._heading_seq)
        if level == 3:
            if not en:
                self._sections_without_keywords.append(ko)
            self.toc.append({"kind": "sec", "id": anchor, "label": ko, "en": en})
            self._pending_close = (
                (f'<span class="en">{html.escape(en)}</span>' if en else "")
                + "</h2>\n"
            )
            return f'<h2 class="h-sec" id="{anchor}">{self._inline(ko)}'

        self._pending_close = f"</{token.tag}>\n"
        return f'<{token.tag} class="h-sub" id="{anchor}">{self._inline(ko)}'

    def _heading_close(self, tokens, idx, options, env):
        return self._pending_close

    def _image(self, tokens, idx, options, env):
        token = tokens[idx]
        src = token.attrGet("src") or ""
        alt = token.content or ""
        m = _FIG_ALT.match(alt)
        num, caption = (m.group(1), m.group(2)) if m else ("", alt)
        # arXiv may reject hotlinked images by referer, hence `no-referrer`.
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

    def _refuse(self, message: str) -> str:
        self.problems.append(message)
        return probefence.error_block(message)

    def _fence(self, tokens, idx, options, env):
        token = tokens[idx]
        info = (token.info or "").strip()
        code = token.content
        if info == "math":
            return self.katex.block(ghmath.normalize_tex(code))
        if info in probefence.COMPARE_FENCES and self.kind != "compare":
            return self._refuse(
                f"```{info} belongs to the comparison track — a rewrite "
                f"describes one paper, so it has no columns to fill"
            )
        if info in probefence.COMPARE_BANNED and self.kind == "compare":
            return self._refuse(
                f"```{info} is not for a comparison — it zooms into one "
                f"paper, and that paper's own page already has it. Link to "
                f"the rewrite, or drop the axis"
            )
        if info in probefence.SURFACE_FENCES:
            return self._refuse(
                f"```{info} belongs to the 요약 surface — it is inside "
                f"the article, so its `::: glance` container is "
                f"missing or closed early"
            )
        if info in probefence.FENCES or info in probefence.COMPARE_FENCES:
            try:
                return self._probe_fence(info, probefence.parse(info, code))
            except probefence.FenceError as exc:
                return self._refuse(str(exc))
        lang, _, caption = info.partition(" ")
        caption = caption.strip()
        if lang and not caption:
            self.problems.append(
                f"code fence ```{lang} has no caption (R8) — the info string is "
                f"`{lang} <한글 캡션>`, one line saying what the block shows"
            )
        return self._code_box(lang, caption, _highlighted(lang, code))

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

    def inline(self, text: str) -> str:
        return self.md.renderInline(ghmath.mask_source(text))

    def _inline(self, text: str) -> str:
        # `_inline` expects text already through `ghmath.mask_source`; `inline` masks it itself.
        return self.md.renderInline(text)

    def _probe_fence(self, info: str, data: dict) -> str:
        if info == "probe-term":
            tid, _ = probefence.term(data, self._inline)
            if tid in self._terms_defined:
                self.problems.append(f"term `{tid}` defined more than once")
            self._terms_defined.add(tid)
            return ""
        if info == "probe-quiz":
            self._quiz_seq += 1
            self._quiz_in_section += 1
            return probefence.quiz(data, self._quiz_seq, self._inline)
        self._fences_seen.add(info)
        draw = {
            "probe-figure": lambda: probefence.figure(data),
            "probe-eq": lambda: probefence.equation(data, self.katex.block, self._inline),
            "probe-flow": lambda: probefence.flow(data, self._inline, self.matrix_heads),
            "probe-lineage": lambda: probefence.lineage(data, self._inline, self._sibling_for_url),
            "probe-scale": lambda: probefence.scale(data, self._inline),
            "probe-split": lambda: probefence.split(data, self._inline),
            "probe-parts": lambda: probefence.parts(data, self._inline),
            "probe-matrix": lambda: probefence.matrix(data, self._inline, self.matrix_heads),
            "probe-timeline": lambda: probefence.timeline(data, self.matrix_heads),
            "probe-figs": lambda: probefence.figs(data, self._inline, self.matrix_heads, self.figures),
        }
        return draw[info]()

    def _close_section(self) -> None:
        if not self._current_section:
            return
        if self._quiz_in_section != 1:
            self._sections_without_quiz.append(
                f"{self._current_section} ({self._quiz_in_section} quiz)"
            )
        self._quiz_in_section = 0

    def _check(self) -> None:
        for tid in sorted(self._terms_used - self._terms_defined):
            self.problems.append(f"term anchor `term:{tid}` has no ```probe-term definition")
        for tid in sorted(self._terms_defined - self._terms_used):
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
        if not self._fences_seen & {"probe-lineage", "probe-scale", "probe-split", "probe-parts"}:
            self.problems.append(
                "no planted-context component (R5): expected at least one of "
                "```probe-lineage (계보) / ```probe-scale (숫자의 지형) / "
                "```probe-split · ```probe-parts (대조)"
            )

    def _check_compare(self) -> None:
        if "probe-matrix" not in self._fences_seen:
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

    def _link_open(self, tokens, idx, options, env):
        token = tokens[idx]
        href = token.attrGet("href") or ""
        if href.startswith("term:"):
            tid = href[len("term:"):].strip()
            self._terms_used.add(tid)
            self._term_stack.append(tid)
            if self._in_panel:
                return ""
            return (
                f'<button type="button" class="tref" data-term="{html.escape(tid, quote=True)}" '
                f'aria-expanded="false">'
            )
        if href.startswith(("http://", "https://")):
            token.attrSet("target", "_blank")
            token.attrSet("rel", "noopener")
            sid = self._sibling_id(href)
            if sid:
                self._sib_stack.append(sid)
        else:
            href = re.sub(r"^\.\./(\d{4}\.\d{4,5})\.md$", r"../\1/", href)
            token.attrSet("href", href)
        attrs = " ".join(
            f'{k}="{html.escape(str(v), quote=True)}"' for k, v in token.attrs.items()
        )
        return f"<a {attrs}>"

    def _link_close(self, tokens, idx, options, env):
        if self._sib_stack:
            return "</a>" + self._sibling_marker(self._sib_stack.pop())
        if self._term_stack:
            tid = self._term_stack.pop()
            if self._in_panel:
                return ""
            return (
                '<span class="ti" aria-hidden="true">ⓘ</span></button>'
                + self._term_panels.get(tid, "")
            )
        return "</a>"

    def _sibling_id(self, url: str) -> str:
        m = _ARXIV_HREF.match(url.strip())
        if not m:
            return ""
        aid = m.group(1)
        return aid if aid in self.siblings and aid != self.self_id else ""

    def _sibling_href(self, aid: str) -> str:
        """Must match the relative shapes `pages/` uses for `p/<id>/` and `c/<slug>/`."""
        return f"{'../../p' if self.kind == 'compare' else '..'}/{aid}/index.html"

    def _sibling_marker(self, aid: str) -> str:
        title = html.escape(f"재작성본 · {self.siblings.get(aid, aid)}", quote=True)
        return (f'<a class="sib" href="{html.escape(self._sibling_href(aid), quote=True)}" '
                f'title="{title}">재작성본</a>')

    def _sibling_for_url(self, url: str) -> str:
        aid = self._sibling_id(url)
        return self._sibling_marker(aid) if aid else ""

    def _text(self, tokens, idx, options, env):
        return _decorate_refs(glue_units(html.escape(tokens[idx].content)), self.decisions)

    def _check_stray_emphasis(self, out: str) -> None:
        """CommonMark won't close `**` between punctuation and a letter (`**…(x)**로`), leaving literal asterisks."""
        prose = re.sub(r"<code\b[^>]*>.*?</code>", "", out, flags=re.S)
        # Collapse tags to `<>`, don't delete: attributes aren't prose, and a match must not span elements.
        prose = re.sub(r"<[^>]*>", "<>", prose)
        for stray in set(re.findall(r"\*\*[^*<>\n]{1,60}\*\*", prose)):
            self.problems.append(
                f"unrendered emphasis published as literal asterisks: {stray!r} "
                f"— a `**` run cannot close between punctuation and a letter; "
                f"move the closing marker off the parenthesis"
            )

    def _check_raw_html(self, out: str) -> None:
        prose = re.sub(r"<(code|pre|annotation)\b[^>]*>.*?</\1>", "", out, flags=re.S)
        found = _RAW_TAG.search(prose)
        if found:
            tag = html.unescape(found.group(0))
            self.problems.append(
                f"raw HTML published as literal text: {tag[:40]!r} — the source takes "
                "no HTML; break a table cell with ` / `, emphasise with `**` (R13)"
            )

    def _check_leaked_math(self, source: str, out: str) -> None:
        """`\\(` and `\\[` are Markdown escapes that vanish from the HTML, so check them in the source."""
        src = _CODE_SPAN.sub("", _CODE_FENCE.sub("", source))
        found = re.search(r"\\[(\[][^가-힣\n]{1,60}?\\[)\]]", src)
        if found:
            self.problems.append(
                f"math published as literal text: {found.group(0)[:60]!r} — "
                r"`\(…\)` / `\[…\]` delimiters do not render; inline math is $`X`$"
            )

        prose = re.sub(r"<(script|style|pre)\b.*?</\1>", "", out, flags=re.S)
        outside = re.search(r"<code\b[^>]*>\s*\$[^<]+\$\s*</code>", prose)
        if outside:
            self.problems.append(
                f"math published as literal text: {outside.group(0)[:60]!r} — the "
                "outside-dollar form `` `$X$` ``; the backticks go INSIDE the dollars"
            )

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
        """Must run on the HTML before KaTeX output is spliced in."""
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

    _TERM_FENCE = re.compile(r"^```probe-term[ \t]*\n(.*?)\n```[ \t]*$", re.M | re.S)

    def _prescan_terms(self, masked: str) -> None:
        self._term_panels = {}
        self._in_panel = True
        for match in self._TERM_FENCE.finditer(masked):
            try:
                tid, panel = probefence.term(
                    probefence.parse("probe-term", match.group(1)), self._inline
                )
            except probefence.FenceError:
                continue
            self._term_panels.setdefault(tid, panel)
        self._in_panel = False

    def check_text(self, source: str, out: str) -> None:
        self._check_stray_emphasis(out)
        self._check_leaked_math(source, out)
        self._check_raw_html(out)

    def render(self, source: str) -> str:
        self._printed_chars = len(_printed(source))
        masked = ghmath.mask_source(source)
        self._prescan_terms(masked)
        out = self.md.render(masked).replace(ghmath.PIPE_SENTINEL, "|")
        self._close_section()
        self._check()
        self.check_text(source, self.lead_html + out)
        return out


_RAW_TAG = re.compile(
    r"&lt;/?(?:br|b|i|u|em|strong|span|div|p|sub|sup|font|small|mark|hr|img|a"
    r"|details|summary|center)(?:\s[^&]*)?/?&gt;"
)

_GREEK = "α-ωΑ-Ω"
_BARE_ANYWHERE = re.compile(
    rf"[^\s<>]{{0,10}}(?:[A-Za-z0-9{_GREEK})\]}}'′*]\^[{{A-Za-z0-9{_GREEK}\\(+\-−*]"
    r"|_\{|\\[A-Za-z]{2,})[^\s<>]{0,10}"
)
_BARE_SUBSCRIPT = re.compile(
    rf"(?<![A-Za-z0-9_])[A-Za-z{_GREEK}][̀-ͯ]?_[A-Za-z0-9{_GREEK}](?![A-Za-z0-9_])"
)
_SUBSCRIPT_FORMS = set("aehijklmnoprstuvx0123456789")
_PLAIN_SUBSCRIPT = re.compile(
    rf"(?<![A-Za-z0-9_])[A-Za-z{_GREEK}][\u0300-\u036f]?_(?P<sub>[A-Za-z0-9]+)"
)
_UNICODE_SUBSCRIPT = re.compile(r"\S{0,10}[ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ₀-₉]\S{0,10}")
_CAPITAL_SUPERSCRIPT = re.compile(r"\S{0,10}[ᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁⱽᵂ]\S{0,10}")
_PLAIN_FIELDS = re.compile(
    r'<figcaption\b.*?</figcaption>|<p class="eqread">.*?</p>'
    r'|<p class="flow-why">.*?</p>|<p class="(?:flow-title|figs-q)">[^<]*</p>'
    r'|<span class="(?:th|en|ln-when|sc-v|mx-id|gh-k|gh-v|gr-k)">[^<]*</span>'
    r'|<div class="box-head">[^<]*</div>|<summary>[^<]*</summary>',
    re.S,
)


def _tags_to_text(fragment: str) -> str:
    return html.unescape(re.sub(r"""<(?:[^>"']|"[^"]*"|'[^']*')*>""", " ", fragment))


_CODE_FENCE = re.compile(r"^```.*?^```", re.M | re.S)
_CODE_SPAN = re.compile(r"`[^`\n]*`")
_SPACE = re.compile(r"\s")


def _printed(source: str) -> str:
    return _SPACE.sub("", _CODE_FENCE.sub("", source))

_DREF_HTML = re.compile(r"(?<![A-Za-z0-9_&#])(D\d[A-Z]{2})(?![A-Za-z0-9;])")
_DESIGNATOR_TAIL = re.compile(
    r"(?:Fig\.?|Figure|Table|Tab\.?|Eq\.?|Equation|App\.?|Appendix|Sec\.?|Section|§)\s*$",
    re.IGNORECASE,
)


def _decorate_refs(text: str, decisions: dict) -> str:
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
