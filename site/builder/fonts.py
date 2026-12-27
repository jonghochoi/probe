"""Subset the webfonts to the characters the built pages use."""

from __future__ import annotations

import importlib.util
import io
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

_MODULES = Path(__file__).resolve().parent / "node_modules"
_GOWUN = _MODULES / "@expo-google-fonts/gowun-dodum/400Regular/GowunDodum_400Regular.ttf"
_PRETENDARD = _MODULES / "pretendard/dist/public/variable/PretendardVariable.ttf"
_JBM = {400: _MODULES / "jetbrains-mono/fonts/webfonts/JetBrainsMono-Regular.woff2",
        700: _MODULES / "jetbrains-mono/fonts/webfonts/JetBrainsMono-Bold.woff2"}
GOWUN_URL = "fonts/gowun-dodum-subset.woff2"

# Hangul a script assembles at runtime, which no scan of the sources finds.
RUNTIME_CHARS = "저장됨입력중삭제발행가져옴실패공간이가득찼습니다개편"


def _available(src: Path) -> bool:
    return src.is_file() and importlib.util.find_spec("fontTools") is not None


def has_gowun() -> bool:
    return _available(_GOWUN)


def _cmap(src: Path) -> set[str]:
    from fontTools.ttLib import TTFont

    with TTFont(src) as font:
        return {chr(cp) for table in font["cmap"].tables for cp in table.cmap}


def _subset(src: Path, chars: str) -> bytes:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    # Every feature stays: Hangul composition, kerning, mark placement and the
    # code ligatures live in GSUB/GPOS.
    options = subset.Options(layout_features=["*"], notdef_outline=True)
    options.drop_tables += ["FFTM"]
    font = TTFont(src)
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text=chars)
    subsetter.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def _behind_gowun(charset: set[str], clusters: set[str]) -> set[str]:
    """What Pretendard has to draw: characters Gowun lacks, and the base of any
    combining mark it lacks, since a browser falls back a whole cluster at a time."""
    lacks = charset - _cmap(_GOWUN)
    marks = {ch for ch in lacks if unicodedata.combining(ch)}
    return lacks | {ch for cluster in clusters if marks & set(cluster) for ch in cluster}


def _is_hangul(ch: str) -> bool:
    return unicodedata.name(ch, "").startswith("HANGUL")


def _face(family: str, url: str, weight: str, fmt: str = "woff2") -> str:
    return (f"@font-face{{font-family:'{family}';src:url({url}) format('{fmt}');"
            f"font-weight:{weight};font-style:normal;font-display:swap}}")


def emit(dest: Path, charset: set[str], mono_charset: set[str], clusters: set[str]) -> dict:
    """Write `fonts/*` and `fonts.css` under `dest`; return byte counts and problems."""
    (dest / "fonts").mkdir(parents=True, exist_ok=True)
    charset = charset | set(RUNTIME_CHARS)
    stats = {"text": 0, "mono": 0, "glyphs": len(charset), "problems": []}

    jobs = []
    if has_gowun():
        jobs.append(("text", _GOWUN, charset, ("Gowun Dodum", GOWUN_URL, "400")))
        if _available(_PRETENDARD):
            jobs.append(("text", _PRETENDARD, _behind_gowun(charset, clusters),
                         ("Pretendard Variable", "fonts/pretendard-subset.woff2",
                          "45 930", "woff2-variations")))
    for weight, src in _JBM.items():
        if _available(src):
            jobs.append(("mono", src, mono_charset,
                         ("JetBrains Mono", f"fonts/jetbrains-mono-{weight}.woff2", str(weight))))

    if jobs:
        with ProcessPoolExecutor() as pool:
            cuts = pool.map(_subset, [j[1] for j in jobs],
                            ["".join(sorted(j[2])) for j in jobs])
            for (kind, _, _, face), data in zip(jobs, cuts):
                (dest / face[1]).write_bytes(data)
                stats[kind] += len(data)
    (dest / "fonts.css").write_text("\n".join(_face(*j[3]) for j in jobs) + "\n",
                                    encoding="utf-8")

    if _available(_JBM[400]):
        covered = _cmap(_JBM[400])
        gap = sorted(ch for ch in mono_charset
                     if not ch.isspace() and not _is_hangul(ch) and ch not in covered)
        if gap:
            listed = ", ".join(f"{ch!r} (U+{ord(ch):04X})" for ch in gap)
            stats["problems"].append(
                f"mono font gap — JetBrains Mono has no glyph for {listed}; inside "
                f"a code fence this reaches the page as a fallback-font box or "
                f"nothing on a reader whose system has no matching font. Rewrite "
                f"it as inline math ($`…`$) or an ASCII-safe form (AUTHORING §2-8)")
    return stats
