from __future__ import annotations

import re

from .arxiv import rise

_TEX_CMD = {r"\pi": "π", r"\alpha": "α", r"\beta": "β", r"\gamma": "γ",
            r"\delta": "δ", r"\epsilon": "ε", r"\lambda": "λ", r"\mu": "μ",
            r"\sigma": "σ", r"\tau": "τ", r"\phi": "φ", r"\omega": "ω",
            r"\Delta": "Δ", r"\times": "×", r"\cdot": "·", r"\dagger": "†"}
_STYLE = re.compile(r"\\(?:math[a-z]+|text[a-z]*|operatorname|boldsymbol)\{([^{}]*)\}")


def plain_title(title: str) -> str:
    text = " ".join(title.split())
    text = _STYLE.sub(r"\1", text)
    for cmd, char in sorted(_TEX_CMD.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(re.escape(cmd) + r"(?![A-Za-z])", char, text)
    text = re.sub(r"\^\{([^{}]*)\}", lambda m: rise(m.group(1)), text)
    text = re.sub(r"\^([0-9n])", lambda m: rise(m.group(1)), text)
    text = re.sub(r"_\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"_(\w)", r"\1", text)
    return text.replace("$", "").replace("\\", "")
