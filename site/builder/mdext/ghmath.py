from __future__ import annotations

import re

# Private Use Area stand-in for `|`, set by `mask_source` and undone only by `normalize_tex`.
PIPE_SENTINEL = "\ue000"

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)

_MATH_SPAN = re.compile(r"\$(`+)(?!`)(.+?)(?<!`)\1\$", re.DOTALL)


def mask_source(text: str) -> str:
    text = _HTML_COMMENT.sub("", text)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        # GFM splits table rows on `|` before inline parsing, which would tear `$`…$` apart.
        if line.lstrip().startswith("|") and "$" in line:
            lines[i] = _MATH_SPAN.sub(
                lambda m: m.group(0).replace("|", PIPE_SENTINEL), line)
    return "\n".join(lines)


MACRO_SUBS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\\bm\{"), r"\\mathbf{"),
    (re.compile(r"\\mathds\{"), r"\\mathbb{"),
    (re.compile(r"\\operatorname\*?"), r"\\mathrm"),
)


def normalize_tex(tex: str) -> str:
    tex = tex.replace(PIPE_SENTINEL, "|")
    for pattern, replacement in MACRO_SUBS:
        tex = pattern.sub(replacement, tex)
    return tex


def _inline_math(state, silent: bool) -> bool:
    m = _MATH_SPAN.match(state.src, state.pos, state.posMax)
    if not m or not m.group(2).strip():
        return False
    if not silent:
        token = state.push("math_inline", "math", 0)
        token.markup = "$`"
        token.content = m.group(2)
    state.pos = m.end()
    return True


def _block_math(state, start_line: int, end_line: int, silent: bool) -> bool:
    if state.sCount[start_line] != 0:
        return False
    begin = state.bMarks[start_line] + state.tShift[start_line]
    stop = state.eMarks[start_line]
    line = state.src[begin:stop].rstrip()
    if len(line) < 5 or not line.startswith("$$") or not line.endswith("$$"):
        return False
    content = line[2:-2]
    if not content.strip():
        return False
    if silent:
        return True

    token = state.push("math_block", "math", 0)
    token.block = True
    token.markup = "$$"
    token.content = content
    token.map = [start_line, start_line + 1]
    state.line = start_line + 1
    return True


def install(md, render_inline, render_block) -> None:
    # Order: before `backticks` so the code-span rule never sees math; after `escape` so `\$` stays literal.
    md.inline.ruler.before("backticks", "gh_math_inline", _inline_math)
    md.block.ruler.before(
        "fence", "gh_math_block", _block_math, {"alt": ["paragraph", "blockquote", "list"]}
    )

    def rule(draw):
        return lambda tokens, idx, options, env: draw(normalize_tex(tokens[idx].content))

    # Not `add_render_rule`: it binds the function as a method and passes an extra `self`.
    md.renderer.rules["math_inline"] = rule(render_inline)
    md.renderer.rules["math_block"] = rule(render_block)
