"""Copy the static assets into the output tree.

KaTeX is vendored rather than pulled from a CDN: the published site must have
zero third-party requests. The
woff/ttf duplicates are dropped and the CSS rewritten to woff2-only, which
takes the font payload from 1.2 MB to ~296 KB with no visual difference on any
browser from the last decade.
"""

from __future__ import annotations

import hashlib
import re
import shutil
from functools import lru_cache
from pathlib import Path

from . import fonts
from .corpus import PILLAR_NAMES

_HERE = Path(__file__).resolve().parent
_ASSETS = _HERE / "assets"
_KATEX_DIST = _HERE / "node_modules" / "katex" / "dist"

# A @font-face src list; we keep only the woff2 entry.
#
# The terminator is `[;}]`, and that bracket is the whole rule. `src:` is the
# LAST declaration in each of KaTeX's minified @font-face blocks, so it ends at
# the closing brace with no semicolon. A `[^;]+;` pattern runs straight through
# `}@font-face{…` to the next block's first semicolon: every substitution eats
# one block, and `.katex{font:1.21em KaTeX_Main…}` — the first rule after them —
# goes with it, so every formula publishes in the body font. That looks close
# enough to right to survive review, which is why `_check_intact` checks it.
_SRC_BLOCK = re.compile(r"src:([^;}]+)([;}])")
_WOFF2 = re.compile(r"url\(([^)]*\.woff2)\)\s*format\(([\"'])woff2\2\)")


def _woff2_only(css: str) -> str:
    def fix(m: re.Match[str]) -> str:
        hit = _WOFF2.search(m.group(1))
        return f"src:{hit.group(0)}{m.group(2)}" if hit else m.group(0)
    return _SRC_BLOCK.sub(fix, css)


def _check_intact(before: str, after: str) -> list[str]:
    """The rewrite drops `src` entries and nothing else."""
    problems = []
    faces_in, faces_out = before.count("@font-face"), after.count("@font-face")
    if faces_in != faces_out:
        problems.append(
            f"katex.min.css: the woff2 rewrite lost @font-face blocks "
            f"({faces_in} in, {faces_out} out) — math would publish in the "
            f"body font with no KaTeX face loaded"
        )
    if "KaTeX_Main" not in after or ".katex{font:" not in after:
        problems.append(
            "katex.min.css: the woff2 rewrite dropped the `.katex` base rule — "
            "every formula would inherit the body font"
        )
    return problems


ASSET_FILES = ("site.css", "index.css", "scout.css", "lineage.css", "theme.js",
               "brand.js", "nav.js", "paper.js", "compare.js", "memo.js", "highlight.js", "shelf.js",
               "match.js", "palette.js", "stack.js", "filter.js", "hub.js", "scout.js", "leaf.js", "cards.js", "fan.js",
               "home.css", "home.js", "pillar.js", "lineage.js")
# The icons `components.icon_links()` links, and the manifest that names the
# installed app's own. Shipped and hashed like everything else
# but never scanned for characters: they carry no text the page renders, and
# the PNGs are bytes that cannot be decoded as any. `favicon.svg` is the
# tab icon; the PNGs are what a client that will not take an SVG icon falls
# back to — 32 px for a tab, and the 180 px opaque tile iOS composites onto
# the home screen. The `icon-*` PNGs are what `manifest.webmanifest` gives a
# launcher: the tile at two sizes, and the maskable one it may crop to its own
# shape. `og.png` is the 1200×630 card `components.share_meta()`
# points a link preview at.
ICON_FILES = ("favicon.svg", "favicon-32.png", "apple-touch-icon.png", "og.png",
              "manifest.webmanifest", "icon-192.png", "icon-512.png",
              "icon-maskable-512.png")
# One clay icon per pillar, drawn by `home.css` on the first screen's axis
# list. Named from the pillar set, so a pillar added without its drawing fails
# the strict build rather than printing a gap.
PILLAR_FILES = tuple(f"pillar-{key.lower()}.svg" for key in PILLAR_NAMES)


def asset_text() -> str:
    """Every character the assets themselves contribute to the page.

    The JS files carry Korean UI strings that never appear in the markup —
    status chips, confirm dialogs — and would otherwise be missing from the
    subset and render in the fallback font mid-interaction.
    """
    return "".join(
        (_ASSETS / name).read_text(encoding="utf-8")
        for name in ASSET_FILES if (_ASSETS / name).is_file()
    )


# Files this build writes rather than copies — they carry no bytes on disk to
# hash, so the build hands them over before it renders a page.
_GENERATED: dict[str, str] = {}


def register(name: str, text: str) -> None:
    """Fold a generated asset into the version token.

    `assets/corpus-index.js` is built from the corpus, so it changes on the
    day a rewrite lands and on no other day — exactly when a reader's cached
    copy stops matching the page that reads it.
    """
    _GENERATED[name] = text
    version.cache_clear()


@lru_cache(maxsize=1)
def version() -> str:
    """The `?v=` token every asset URL carries — a hash of what is shipped.

    Pages serves `assets/site.css` under the same URL forever, so a reader
    whose browser still holds yesterday's copy meets today's markup styled by
    yesterday's rules: a new component lands *unstyled* rather than absent,
    which looks broken in a way a missing feature never does. The token moves
    with the bytes, so markup and the rules that style it are always fetched
    as a pair.
    """
    h = hashlib.sha256()
    for name in sorted(ASSET_FILES + ICON_FILES + PILLAR_FILES):
        src = _ASSETS / name
        if src.is_file():
            h.update(src.read_bytes())
    for name, text in sorted(_GENERATED.items()):
        h.update(text.encode("utf-8"))
    return h.hexdigest()[:8]


def copy_all(out: Path, charset: set[str] | None = None,
             mono_charset: set[str] | None = None) -> dict:
    dest = out / "assets"
    dest.mkdir(parents=True, exist_ok=True)

    for name in ASSET_FILES + ICON_FILES + PILLAR_FILES:
        src = _ASSETS / name
        if src.is_file():
            shutil.copy2(src, dest / name)

    font_stats = fonts.emit(dest, charset or set(), mono_charset)

    stats = {"fonts": 0, "katex": False, "problems": [], **font_stats}
    stats["problems"] += [f"assets/{name}: no icon for this pillar"
                          for name in PILLAR_FILES if not (_ASSETS / name).is_file()]
    if _KATEX_DIST.is_dir():
        kdir = dest / "katex"
        (kdir / "fonts").mkdir(parents=True, exist_ok=True)
        css = (_KATEX_DIST / "katex.min.css").read_text(encoding="utf-8")
        slim = _woff2_only(css)
        # Appended, not assigned — `font_stats["problems"]` (the mono
        # coverage-gap warning) already sits in `stats["problems"]` via the
        # spread above, and a plain `=` here would silently drop it.
        stats["problems"] += _check_intact(css, slim)
        (kdir / "katex.min.css").write_text(slim, encoding="utf-8")
        for font in sorted((_KATEX_DIST / "fonts").glob("*.woff2")):
            shutil.copy2(font, kdir / "fonts" / font.name)
            stats["fonts"] += 1
        stats["katex"] = True
    return stats
