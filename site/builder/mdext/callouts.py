from __future__ import annotations

import re

ROLES = {
    "note": ("co-key", "작동 원리"),
    "tip": ("co-win", "확인된 이득"),
    "warning": ("co-warn", "한계·비용"),
    "caution": ("co-ten", "질문을 흔든다"),
    "important": ("co-ctx", "논문 밖 맥락"),
}
MARKER = re.compile(r"^\[!(\w+)\][ \t]*(.*)$")

BODY_MAX = 400

_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MATH = re.compile(r"\$`([^`]*)`\$")
_TEX_NOISE = re.compile(r"\\[A-Za-z]+|[{}\\]")
_MARKUP = re.compile(r"[*_`~]")
_WS = re.compile(r"\s+")


def body_length(text: str) -> int:
    text = _LINK.sub(r"\1", text)
    text = _MATH.sub(lambda m: _TEX_NOISE.sub("", m.group(1)), text)
    return len(_WS.sub("", _MARKUP.sub("", text)))


def install(md, inline_md, report) -> None:
    def opener(tokens, idx, options, env):
        meta = tokens[idx].meta
        if not meta:
            return "<blockquote>"
        return (
            f'<div class="callout {meta["role"]}">'
            f'<span class="c-label">{inline_md(meta["label"])}</span>'
            f'<div class="c-body">'
        )

    md.core.ruler.push("probe_alerts", lambda state: _rule(state.tokens, report))
    md.renderer.rules["blockquote_open"] = opener
    md.renderer.rules["blockquote_close"] = lambda tokens, idx, options, env: (
        "</div></div>" if tokens[idx].meta else "</blockquote>")


def _rule(tokens, report) -> None:
    for i, token in enumerate(tokens):
        if token.type != "blockquote_open" or tokens[i + 1].type != "paragraph_open":
            continue
        inline = tokens[i + 2]
        head, _, rest = inline.content.partition("\n")
        m = MARKER.match(head.strip())
        if not m or m.group(1).lower() not in ROLES:
            continue
        cls, default_label = ROLES[m.group(1).lower()]
        label = m.group(2).strip() or default_label
        inline.content = rest
        kids = inline.children
        del kids[:next((n for n, kid in enumerate(kids) if kid.type.endswith("break")), len(kids))]
        end = next(j for j in range(i, len(tokens))
                   if tokens[j].type == "blockquote_close" and tokens[j].level == token.level)
        token.meta = tokens[end].meta = {"role": cls, "label": label}
        length = body_length("\n".join(t.content for t in tokens[i:end] if t.type == "inline"))
        if length > BODY_MAX:
            report(
                f"callout `{label}` runs {length} chars — a callout holds one "
                f"point in at most {BODY_MAX} (R9); move the rest into body "
                f"prose or a `::: details` block"
            )
