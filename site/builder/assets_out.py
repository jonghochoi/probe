"""Ship the static assets: minified CSS and JS, icons, KaTeX and the fonts."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

from . import fonts
from .corpus import PILLAR_NAMES

_HERE = Path(__file__).resolve().parent
_ASSETS = _HERE / "assets"
_KATEX_DIST = _HERE / "node_modules" / "katex" / "dist"
_ESBUILD = _HERE / "node_modules" / ".bin" / "esbuild"

# `src:` closes each minified @font-face with no semicolon, so the terminator
# must be `[;}]`: `[^;]+;` swallows the next block and the `.katex` base rule.
_SRC_BLOCK = re.compile(r"src:([^;}]+)([;}])")
_WOFF2 = re.compile(r"url\(([^)]*\.woff2)\)\s*format\(([\"'])woff2\2\)")

# `charts.css` serves `tracks/distinction/render-distinction.py` alone.
CODE_FILES = tuple(sorted(p.name for p in _ASSETS.iterdir()
                          if p.suffix in (".css", ".js") and p.name != "charts.css"))
ICON_FILES = ("favicon.svg", "favicon-32.png", "apple-touch-icon.png", "og.png",
              "manifest.webmanifest", "icon-192.png", "icon-512.png",
              "icon-maskable-512.png")
PILLAR_FILES = tuple(f"pillar-{key.lower()}.svg" for key in PILLAR_NAMES)

_GENERATED: dict[str, str] = {}


def register(name: str, text: str) -> None:
    """Ship a script the build writes; call it before the first page is rendered,
    since every asset URL carries a hash over all of them."""
    _GENERATED[name] = text
    version.cache_clear()


@lru_cache(maxsize=1)
def version() -> str:
    h = hashlib.sha256()
    for name in sorted(CODE_FILES + ICON_FILES + PILLAR_FILES):
        src = _ASSETS / name
        if src.is_file():
            h.update(src.read_bytes())
    for _, text in sorted(_GENERATED.items()):
        h.update(text.encode("utf-8"))
    return h.hexdigest()[:8]


def _ship_code(dest: Path) -> list[str]:
    sources = [_ASSETS / name for name in CODE_FILES]
    if _ESBUILD.exists():
        done = subprocess.run(
            [str(_ESBUILD), *map(str, sources), "--minify", "--charset=utf8",
             "--log-level=warning", f"--outdir={dest}"],
            capture_output=True, text=True)
        if done.returncode == 0:
            return []
        reason = done.stderr.strip()[:500]
    else:
        reason = "esbuild is not installed (site/README.md)"
    for src in sources:
        shutil.copy2(src, dest / src.name)
    return [f"assets: CSS and JS shipped unminified — {reason}"]


def _ship_katex(kdir: Path) -> list[str]:
    if not _KATEX_DIST.is_dir():
        return []
    css = (_KATEX_DIST / "katex.min.css").read_text(encoding="utf-8")

    def woff2_only(m: re.Match[str]) -> str:
        hit = _WOFF2.search(m.group(1))
        return f"src:{hit.group(0)}{m.group(2)}" if hit else m.group(0)

    slim = _SRC_BLOCK.sub(woff2_only, css)
    shutil.copytree(_KATEX_DIST / "fonts", kdir / "fonts",
                    ignore=shutil.ignore_patterns("*.ttf", "*.woff"))
    (kdir / "katex.min.css").write_text(slim, encoding="utf-8")
    if css.count("@font-face") != slim.count("@font-face") or ".katex{font:" not in slim:
        return ["katex.min.css: the woff2 rewrite dropped a @font-face block or the "
                "`.katex` base rule — every formula would publish in the body font"]
    return []


def copy_all(out: Path, charset: set[str], mono_charset: set[str],
             clusters: set[str]) -> dict:
    """Fill `out/assets`; the font subset also covers the text inside CSS and JS."""
    dest = out / "assets"
    dest.mkdir(parents=True, exist_ok=True)
    problems = _ship_code(dest) + _ship_katex(dest / "katex")
    for name in ICON_FILES + PILLAR_FILES:
        if (_ASSETS / name).is_file():
            shutil.copy2(_ASSETS / name, dest / name)
        else:
            problems.append(f"assets/{name}: missing")
    for name, text in _GENERATED.items():
        (dest / name).write_text(text, encoding="utf-8")
    for path in dest.iterdir():
        if path.suffix in (".css", ".js") and path.name != "haystack.js":
            charset = charset | set(path.read_text(encoding="utf-8"))
    stats = fonts.emit(dest, charset, mono_charset, clusters)
    stats["problems"] = problems + stats["problems"]
    return stats
