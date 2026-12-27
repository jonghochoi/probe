"""HTML components as plain functions returning strings.

No template engine: a handful of page types and ~20 components do not justify
a fifth dependency. Every interpolation goes through `esc()`.
"""

from __future__ import annotations

import html
import re

from . import assets_out, fonts

# Where the repository lives. The nav links it on every page, and `pages.py`
# builds the blob and Discussions URLs off the same string — one name for the
# one place the site's source, its context files and its threads all are.
REPO = "jonghochoi/probe"
REPO_URL = f"https://github.com/{REPO}"
RAW_URL = f"https://raw.githubusercontent.com/{REPO}/main"
# The deployed root. Pages are linked relatively (see `page()`), but a link
# preview is fetched by a crawler that never sees the page's own URL, so the
# one image it is pointed at needs the absolute address.
SITE = f"https://{REPO.split('/')[0]}.github.io/{REPO.split('/')[1]}/"


def asset(url: str) -> str:
    """An asset URL carrying the build's version token.

    Every stylesheet and script goes through here, so nothing this build
    prints can be served against a cached copy of a different build's rules
    — see `assets_out.version()` for why that matters more than a missing
    file would.
    """
    return f"{url}?v={assets_out.version()}"


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


# The corpus writes a space between a number and its unit (`41.4 %`, `240 Hz`),
# and that space is a break opportunity: a phone ends a line on `41.4` and
# starts the next on `%`. A no-break space keeps the reading whole. Units only,
# never a Hangul counter — `3 분석` is not `3 분`. Applied to printed text and
# never to `esc()` as a whole, so a filter haystack keeps the plain space a
# reader types.
_UNIT_GAP = re.compile(
    r"(?<=\d) (?=(?:%p?|pp|×|k?Hz|ms|s|h|min|mm/s|mm|cm|m|Nm|N|rad|FPS|fps"
    r"|GB|μL|°|[MBK])(?![A-Za-z0-9]))"
)


def glue_units(text: str) -> str:
    """`text` with each number–unit space made a no-break space."""
    return _UNIT_GAP.sub("\u00a0", text)


# ── The icon set ────────────────────────────────────────────────────────────
# One pen for every glyph a control is drawn with: a 16px viewBox, no fill,
# 1.6px strokes in `currentColor`, round caps and joins. Size and colour come
# from the control's own CSS rule, so one path serves the nav's 32px button and
# a list row's 14px star without a second copy of the shape.
#
# A text glyph cannot hold this line — `☾` and `☰` are drawn by whichever font
# the reader happens to have, at a weight and an optical size the page has no
# say in, and `🔍` arrives in colour. So every control here is a vector, and
# the characters that stay are the ones that are punctuation rather than
# controls: `↗` after a link's label, the `✓` and `●` that mark a row's state
# inside a line of text.
# The star is the one glyph whose points leave this file — `assets/shelf.js`
# draws the same star on the rows it builds at runtime — so the outline is a
# named constant rather than a line in the set, and a move here is a move there.
_STAR_D = ("m8 1.9 1.85 3.75 4.15.6-3 2.93.71 4.13L8 11.4l-3.71 "
           "1.91.71-4.13-3-2.93 4.15-.6Z")
# 책갈피, the same way: `mark_button()` presses it, and `assets/shelf.js` and
# `assets/hub.js` carry the same points for the rows they build at runtime.
_FLAG_D = "M3.6 1.7h8.8v12.6L8 11.1l-4.4 3.2z"

_ICON_PATHS = {
    "search": '<circle cx="7" cy="7" r="4.6"/><path d="M10.4 10.4 14 14"/>',
    "moon": '<path d="M13.6 9.9A5.8 5.8 0 0 1 6.1 2.4 6 6 0 1 0 13.6 9.9Z"/>',
    "sun": ('<circle cx="8" cy="8" r="3"/>'
            '<path d="M8 1.2v1.5M8 13.3v1.5M2.6 2.6l1.1 1.1M12.3 12.3l1.1 1.1'
            'M1.2 8h1.5M13.3 8h1.5M2.6 13.4l1.1-1.1M12.3 3.7l1.1-1.1"/>'),
    "menu": '<path d="M2.3 4.6h11.4M2.3 8h11.4M2.3 11.4h11.4"/>',
    # 연구 축 — three stacked layers, the axes a list is filtered by.
    "layers": '<path d="M8 2.4 2.4 5.2 8 8l5.6-2.8z"/><path d="M2.4 8 8 10.8 13.6 8"/><path d="M2.4 10.8 8 13.6l5.6-2.8"/>',
    # The one shape that carries a state rather than a name: `index.css` fills
    # it from `currentColor` on the pressed button, so on and off are the same
    # path and nothing has to swap markup to answer a click.
    "star": f'<path d="{_STAR_D}"/>',
    # 읽음 — the claim the reader makes, drawn as the mark people make for it.
    "check": '<path d="M3 8.4 6.4 11.6 13 4.6"/>',
    # 색 테마 — a painter's palette, the reader's colour.
    "palette": ('<path d="M8 1.8a6.2 6.2 0 1 0 0 12.4c.9 0 1.3-.6 1.3-1.2 0-.8-.6-1-.6-1.7 0-.6.5-1 '
                '1.1-1h1.6a2.8 2.8 0 0 0 2.8-2.8C14.2 4.4 11.4 1.8 8 1.8Z"/>'
                '<circle cx="5" cy="7" r=".5"/><circle cx="7.6" cy="4.6" r=".5"/><circle cx="10.6" cy="5.6" r=".5"/>'),
    # 책갈피 — the flag a paper's contents mark a section with.
    "flag": f'<path d="{_FLAG_D}"/>',
    # 설정 — two sliders, the button the nav's card opens from.
    "sliders": ('<path d="M2.4 4.6h6.2M12 4.6h1.6M2.4 11.4h1.6M7.4 11.4h6.2"/>'
                '<circle cx="10.3" cy="4.6" r="1.7"/><circle cx="5.7" cy="11.4" r="1.7"/>'),
    # 데스크톱 버전 · 모바일 버전 — the screen the button turns the page into.
    "monitor": '<rect x="1.8" y="2.6" width="12.4" height="8.4" rx="1.4"/><path d="M8 11v2.6M5.4 13.6h5.2"/>',
    "phone": '<rect x="4.4" y="1.8" width="7.2" height="12.4" rx="1.6"/><path d="M7.3 11.9h1.4"/>',
    # 닫기 — the cross a card closes with.
    "close": '<path d="M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6"/>',
    # More — the three dots a menu of the rarer actions opens from.
    "more": '<circle cx="3.6" cy="8" r=".7"/><circle cx="8" cy="8" r=".7"/><circle cx="12.4" cy="8" r=".7"/>',
    # 탐색 회차 — a month page, the icon cell that names the date line.
    "calendar": '<rect x="2.4" y="3.4" width="11.2" height="10.4" rx="1.6"/><path d="M2.4 6.6h11.2M5.6 1.8v2.8M10.4 1.8v2.8"/>',
    # 논문 열기 — the way on from a row of the analysis list to its paper.
    "arrow": '<path d="M3 8h10M9 4l4 4-4 4"/>',
    # A fold that opens below — the date line's calendar button; its CSS
    # turns it over while the calendar is open.
    "chevron": '<path d="m4 6 4 4 4-4"/>',
    # 목차 — three lines, the last one short: a list of headings.
    "list": '<path d="M2.6 4h10.8M2.6 8h10.8M2.6 12h6.4"/>',
    # 메모 — a pencil, because the button opens a place to write.
    "pencil": '<path d="M10.6 2.7 13.3 5.4 5.6 13.1 2.4 13.6 2.9 10.4Z"/><path d="M9.1 4.2l2.7 2.7"/>',
    "image": ('<rect x="1.8" y="2.8" width="12.4" height="10.4" rx="1.6"/>'
              '<circle cx="5.7" cy="6.3" r="1.2"/><path d="M2.4 12.1 6.4 8.6l2.4 2 2-1.5 2.8 2.6"/>'),
}


def icon(name: str, size: int = 16) -> str:
    """One glyph from the set above, sized by the caller."""
    return (
        f'<svg class="ico ico-{name}" viewBox="0 0 16 16" '
        f'width="{size}" height="{size}" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true" focusable="false">{_ICON_PATHS[name]}</svg>'
    )


_SPROUT = ('<g class="sprout"><path class="stem" d="M48 28 V18.5"/>'
           '<path class="leaf" d="M48 20.5 C43 20.6, 39.4 17.6, 38.5 13.5 C43.2 13, 47.2 15.6, 48 20.5 Z"/>'
           '<path class="leaf" d="M48 18.2 C53.2 17.6, 57.6 14, 58.5 9.5 C53.2 9.5, 48.8 13, 48 18.2 Z"/></g>')

# The wardrobe — what the first screen's mark wears (`home.js` picks it,
# `home.css` shows it). The track props are the README icons' own drawings
# (`.github/assets/probe-*.svg`), on the same 96-unit grid, so a prop moves in both
# places or neither. Two layers, by where a prop sits in the stack: in front
# of the eyes (the deerstalker, whose visor comes down over them and which
# covers the sprout: `home.css` hides it while the hat is on; what rides
# under the eyes or on the hull; the party hat, at a tilt on the hull's
# shoulder, clear of the sprout), and off the bobbing body (what floats over
# the head or stands on the ground — the confetti drifts down the two sides,
# never across the face). Every prop is the mark's own clay:
# one `w-c-<hue>` gradient per `--w-<hue>` token, which `home.css` runs light
# to deep, so a prop is recoloured by its token alone. The gradient and
# pattern ids are the page's only ones, since the first screen is the one
# page that draws the wardrobe.
_WARDROBE_DEFS = (
    "<defs>" + "".join(
        f'<linearGradient id="w-c-{n}" class="w-c" style="--c:var(--w-{n})" x1=".2" y1="0" x2=".7" y2="1">'
        '<stop offset="0"/><stop offset=".5"/><stop offset="1"/></linearGradient>'
        for n in ("tweed", "tweed-d", "scouter", "lens", "signal", "bulb", "alert", "stone", "screw",
                  "glove", "frame", "slide", "ink", "clay", "paper"))
    + '<radialGradient id="w-c-glass" class="w-c-glass" cx=".4" cy=".32" r=".75">'
    '<stop offset="0"/><stop offset=".55"/><stop offset="1"/></radialGradient>'
    '<radialGradient id="w-c-lit" class="w-c" style="--c:var(--w-bulb)" cx=".4" cy=".32" r=".75">'
    '<stop offset="0"/><stop offset=".5"/><stop offset="1"/></radialGradient>'
    '<pattern id="w-tw" width="4.2" height="4.2" patternUnits="userSpaceOnUse">'
    '<path class="w-weave" d="M0 0 H4.2 M0 0 V4.2"/></pattern></defs>'
)
_WARDROBE_OVER = (
    '<g class="w w-sleep"><path class="w-closed" d="M30 52 q6 5 12 0"/>'
    '<path class="w-closed" d="M54 52 q6 5 12 0"/></g>'
    '<g class="w w-scout">'
    '<rect class="w-rimf" x="75.3" y="29" width="3.9" height="17" rx="1.95"/>'
    '<g class="w-sig"><circle class="w-ball" cx="77.25" cy="23.7" r="2.9"/>'
    '<circle class="w-spec" cx="76.4" cy="22.7" r=".9"/></g>'
    '<path class="w-wave" d="M74.01 18.69 A5.8 5.8 0 0 1 80.49 18.69"/>'
    '<path class="w-wave w-w2" d="M71.66 15.21 A10 10 0 0 1 82.84 15.21"/>'
    '<rect class="w-rimf" x="72.4" y="40" width="9.4" height="21" rx="4.7"/><path class="w-sheen" d="M75.1 44.6 V50.4"/>'
    '<circle class="w-castl" cx="60" cy="53.4" r="13.6" stroke-width="4"/>'
    '<circle class="w-glass" cx="60" cy="52" r="12.4"/><circle class="w-mring" cx="60" cy="52" r="13.6"/>'
    '<path class="w-sheen" d="M46.35 48.09 A14.2 14.2 0 0 1 55.61 38.49"/>'
    '<path class="w-shine" d="M51.39 50.17 A8.8 8.8 0 0 1 55.34 44.54"/>'
    '</g>'
    '<g class="w w-hat"><g class="w-lift">'
    '<path class="cast" d="M20 40 C31 50.2, 65 50.2, 76 40 V36 H20 Z"/>'
    '<path class="w-cap" d="M19 32 C12.6 37, 12.4 46.6, 16.8 50.2 C21.8 48.6, 24.6 42, 24 33 Z"/>'
    '<path class="w-cap" d="M77 32 C83.4 37, 83.6 46.6, 79.2 50.2 C74.2 48.6, 71.4 42, 72 33 Z"/>'
    '<path class="w-sheen" d="M16.6 40 C16 42.4, 16 44.4, 16.6 46.2"/>'
    '<path class="w-cap" d="M18 38.4 C17.4 25, 30.6 16.8, 48 16.8 C65.4 16.8, 78.6 25, 78 38.4 C66 42.6, 30 42.6, 18 38.4 Z"/>'
    '<path class="w-tweed" d="M18 38.4 C17.4 25, 30.6 16.8, 48 16.8 C65.4 16.8, 78.6 25, 78 38.4 C66 42.6, 30 42.6, 18 38.4 Z"/>'
    '<path class="w-seam" d="M48 17.5 C36 22, 32 30, 31.5 38 M48 17.5 C60 22, 64 30, 64.5 38"/>'
    '<path class="w-sheen w-wide" d="M24.4 29.6 C27.4 24.6, 32.6 21.4, 38.6 20"/>'
    '<ellipse class="w-visor" cx="48" cy="17.2" rx="4" ry="2.3"/>'
    '<path class="w-visor" d="M24.6 35.4 C34 40.2, 62 40.2, 71.4 35.4 C73.8 36.8, 73.4 39.6, 71 41 C60 47, 36 47, 25 41 C22.6 39.6, 22.2 36.8, 24.6 35.4 Z"/>'
    '<path class="w-sheen" d="M27.6 38.6 C33 40.6, 39 41.6, 45 41.7"/>'
    '</g></g>'
    '<g class="w w-read"><g transform="rotate(-4 48 74.5)">'
    '<rect class="w-slab" x="26" y="66.2" width="44" height="19" rx="4.2"/>'
    '<rect class="w-rimf" x="26" y="65" width="44" height="19" rx="4.2"/>'
    '<rect class="w-page" x="28" y="67" width="40" height="15" rx="3"/><path class="w-sheen w-thin" d="M30 65.9 H50.1"/>'
    '<rect class="w-line" x="33" y="69.6" width="30" height="2.2" rx="1.1"/>'
    '<rect class="w-line" x="33" y="73.4" width="30" height="2.2" rx="1.1"/>'
    '<rect class="w-line" x="33" y="77.2" width="19" height="2.2" rx="1.1"/>'
    '</g><g class="w-loupe">'
    '<path class="w-grip" d="M5.4 5.4 L10 10"/><circle class="w-stone" r="7"/>'
    '<path class="w-shine" d="M-4.44 -1.19 A4.6 4.6 0 0 1 -1.57 -4.32"/>'
    '<g class="w-print"><circle class="w-disc" r="6.2"/>'
    '<path class="w-ridge" d="M0 0 V4.9 M-1.6 4.7 V0 a1.6 1.6 0 0 1 3.2 0 V4.7 M-3.2 3.9 V0 a3.2 3.2 0 0 1 6.4 0 V3.9 M-4.8 2.1 V0 a4.8 4.8 0 0 1 9.6 0 V2.1"/></g>'
    '<circle class="w-hoop" r="7"/><path class="w-sheen w-thin" d="M-7.05 -2.57 A7.5 7.5 0 0 1 -1.94 -7.24"/>'
    '</g></g>'
    '<g class="w w-pages">'
    '<g transform="rotate(-7 26.4 86)">'
    '<rect class="w-slab" x="16.2" y="62.2" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-rimf" x="16.2" y="61" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-page" x="18.2" y="63" width="16.5" height="22" rx="2.4"/>'
    '<path class="w-sheen w-thin" d="M19.6 61.9 H27.375"/>'
    '<rect class="w-line" x="20.6" y="65.6" width="11.5" height="2" rx="1"/>'
    '<rect class="w-bar" x="20.8" y="76" width="3.6" height="6" rx="1.3"/>'
    '<rect class="w-bar" x="25.1" y="72" width="3.6" height="10" rx="1.3"/>'
    '<rect class="w-bar" x="29.4" y="67" width="3.6" height="15" rx="1.3"/>'
    '<ellipse class="w-ring" cx="31" cy="74.5" rx="3.8" ry="8.6" transform="rotate(-10 31 74.5)" pathLength="100"/></g>'
    '<g>'
    '<rect class="w-slab" x="37.8" y="61.2" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-rimf" x="37.8" y="60" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-page" x="39.8" y="62" width="16.5" height="22" rx="2.4"/>'
    '<path class="w-sheen w-thin" d="M41.2 60.9 H48.975"/>'
    '<rect class="w-line" x="42.1" y="64.6" width="11.5" height="2" rx="1"/>'
    '<rect class="w-bar" x="42.4" y="75" width="3.6" height="6" rx="1.3"/>'
    '<rect class="w-bar" x="46.6" y="71" width="3.6" height="10" rx="1.3"/>'
    '<rect class="w-bar" x="51" y="77" width="3.6" height="4" rx="1.3"/>'
    '<ellipse class="w-ring" cx="52.6" cy="73.5" rx="3.8" ry="8.6" transform="rotate(-10 52.6 73.5)" pathLength="100"/></g>'
    '<g transform="rotate(7 69.5 86)">'
    '<rect class="w-slab" x="59.3" y="62.2" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-rimf" x="59.3" y="61" width="20.5" height="26" rx="3.6"/>'
    '<rect class="w-page" x="61.3" y="63" width="16.5" height="22" rx="2.4"/>'
    '<path class="w-sheen w-thin" d="M62.7 61.9 H70.475"/>'
    '<rect class="w-line" x="63.7" y="65.6" width="11.5" height="2" rx="1"/>'
    '<rect class="w-bar" x="63.9" y="76" width="3.6" height="6" rx="1.3"/>'
    '<rect class="w-bar" x="68.2" y="72" width="3.6" height="10" rx="1.3"/>'
    '<rect class="w-bar" x="72.5" y="71" width="3.6" height="11" rx="1.3"/>'
    '<ellipse class="w-ring" cx="74.2" cy="74.5" rx="3.8" ry="8.6" transform="rotate(-10 74.2 74.5)" pathLength="100"/></g></g>'
    '<g class="w w-party"><g transform="rotate(-18 31 28)">'
    '<path class="w-cone" d="M21.6 27 L29.4 7 Q31 4.4 32.6 7 L40.4 27 Q31 30.6 21.6 27 Z"/>'
    '<path class="w-band" d="M23.5 22 Q31 25 38.5 22 L37.3 18.8 Q31 21.4 24.7 18.8 Z"/>'
    '<path class="w-band" d="M26.3 15 Q31 17 35.7 15 L34.5 12 Q31 13.6 27.5 12 Z"/>'
    '<path class="w-sheen" d="M26.4 20.4 L30 10.4"/>'
    '<rect class="w-brim" x="19.8" y="26" width="22.4" height="4.6" rx="2.3"/>'
    '<circle class="w-pom" cx="31" cy="5.2" r="3.8"/></g></g>'
    '<g class="w w-fight">'
    '<path class="cast" transform="translate(0 1.4)" d="M21.8 32.3 C36 29.6, 60 29.6, 74.2 32.3 C76.2 33.8, 77.6 35.8, 78.1 37.6 C78.4 39, 77.8 39.4, 76.6 39.1 C61 36.4, 35 36.4, 17.4 39.3 C18 36.7, 19.6 34.2, 21.8 32.3 Z"/>'
    '<path class="w-hb" d="M21.8 32.3 C36 29.6, 60 29.6, 74.2 32.3 C76.2 33.8, 77.6 35.8, 78.1 37.6 C78.4 39, 77.8 39.4, 76.6 39.1 C61 36.4, 35 36.4, 17.4 39.3 C18 36.7, 19.6 34.2, 21.8 32.3 Z"/>'
    '<path class="w-sheen" d="M29 32.7 C38 31.4, 50 31.2, 59 31.9"/>'
    '<g class="w-tails">'
    '<path class="w-hb" d="M19.6 35.4 C16.4 36, 13.8 38, 12.6 41 C13.2 43, 15 43.8, 16.6 42.8 C17.2 40.2, 18.4 37.8, 19.6 35.4 Z"/>'
    '<path class="w-hb" d="M19.6 35.4 C17.4 32.8, 15 31.2, 12.9 31 C12.1 32.6, 12.3 34.6, 13.5 35.6 C15.4 36, 17.6 36, 19.6 35.4 Z"/>'
    '</g>'
    '<circle class="w-hb" cx="19.6" cy="35.7" r="3"/><circle class="w-spec" cx="18.7" cy="34.7" r=".8"/>'
    '<g class="w-gL">'
    '<rect class="cast" x="28.4" y="64.4" width="13.2" height="15.6" rx="6"/>'
    '<rect class="w-cuff" x="29.6" y="74.4" width="10.8" height="5.4" rx="2.4"/>'
    '<rect class="w-gl" x="28.4" y="62.6" width="13.2" height="13.4" rx="6.2"/>'
    '<ellipse class="cast" cx="30.1" cy="71.4" rx="3.3" ry="4"/><ellipse class="w-gl" cx="29.6" cy="70.8" rx="3.2" ry="4"/>'
    '<path class="w-gls" d="M32.2 65.8 q2.6 -1.5 5.4 -.2"/>'
    '</g><g class="w-gR">'
    '<rect class="cast" x="54.6" y="64.4" width="13.2" height="15.6" rx="6"/>'
    '<rect class="w-cuff" x="55.8" y="74.4" width="10.8" height="5.4" rx="2.4"/>'
    '<rect class="w-gl" x="54.6" y="62.6" width="13.2" height="13.4" rx="6.2"/>'
    '<ellipse class="cast" cx="65.7" cy="71.4" rx="3.3" ry="4"/><ellipse class="w-gl" cx="66.2" cy="70.8" rx="3.2" ry="4"/>'
    '<path class="w-gls" d="M59.4 65.8 q2.6 -1.5 5.4 -.2"/>'
    '</g></g>'
    '<g class="w w-specs">'
    '<path class="w-castl" stroke-width="3.4" d="M36 64.6 a11.4 11.4 0 0 1 -11 -8.4 M60 64.6 a11.4 11.4 0 0 0 11 -8.4"/>'
    '<path class="w-arm" d="M24.4 48.8 L17.4 45.6 M71.6 48.8 L78.6 45.6 M46.8 49.6 Q48 48 49.2 49.6"/>'
    '<circle class="w-acet" cx="36" cy="52" r="11.1"/><circle class="w-acet" cx="60" cy="52" r="11.1"/>'
    '<path class="w-sheen" d="M24.97 48.42 A11.6 11.6 0 0 1 34.39 40.51 M48.97 48.42 A11.6 11.6 0 0 1 58.39 40.51"/>'
    '<path class="w-sglint" d="M29.4 49 l5 -5 M53.4 49 l5 -5"/></g>'
    '<g class="w w-sweat"><path class="w-drop" d="M82 31.6 C85 36, 86 38.4, 85 40.2 C83.8 42, 80.2 42, 79 40.2 C78 38.4, 79 36, 82 31.6 Z"/>'
    '<path class="w-sheen w-thin" d="M80.7 38 V39.4"/></g>'
)
_WARDROBE_OUT = (
    '<g class="w w-bulb">'
    + "".join(f'<path class="w-ray" d="{d}"/>' for d in (
        "M61.1 9.8 L57.8 8.6", "M64.6 5.2 L62.5 2.4", "M70 3.5 L70 0", "M75.4 5.2 L77.5 2.4",
        "M78.9 9.8 L82.2 8.6", "M79.2 15.5 L82.6 16.4", "M60.8 15.5 L57.4 16.4"))
    + '<path class="w-bulbglass" d="M70 3.6 C75.4 3.6, 79 7.4, 79 12.4 C79 16, 76.6 17.8, 75 20.4 L65 20.4 C63.4 17.8, 61 16, 61 12.4 C61 7.4, 64.6 3.6, 70 3.6 Z"/>'
      '<path class="w-lit" d="M70 3.6 C75.4 3.6, 79 7.4, 79 12.4 C79 16, 76.6 17.8, 75 20.4 L65 20.4 C63.4 17.8, 61 16, 61 12.4 C61 7.4, 64.6 3.6, 70 3.6 Z"/>'
      '<path class="w-fil" d="M67.4 19 L67.4 14.6 L69 12.4 L71 14.6 L72.6 12.4 L72.6 19"/>'
      '<path class="w-shine" d="M63.70 10.89 A6.4 6.4 0 0 1 67.30 6.20"/>'
      '<rect class="w-screw" x="65" y="19.8" width="10" height="3.6" rx="1.8"/>'
      '<rect class="w-screw" x="66.2" y="23.2" width="7.6" height="3.4" rx="1.7"/>'
      '</g>'
      '<g class="w w-zz"><text class="w-z" x="70" y="22">z</text>'
      '<text class="w-z" x="76" y="16">z</text><text class="w-z" x="83" y="9">Z</text></g>'
      '<g class="w w-cal">'
      '<rect class="w-slab" x="78" y="64.2" width="21" height="24" rx="3.8"/>'
      '<rect class="w-rimf" x="78" y="63" width="21" height="24" rx="3.8"/>'
      '<rect class="w-page" x="80" y="65" width="17" height="20" rx="2.6"/>'
      '<path class="w-sheen w-thin" d="M81.6 63.9 H89.45"/>'
      '<path class="w-caltop" d="M78 66.2 a3.8 3.8 0 0 1 3.8 -3.8 h13.4 a3.8 3.8 0 0 1 3.8 3.8 v3.8 h-21 Z"/>'
      '<path class="w-calx" d="M84.4 74 l8.2 7.4 M92.6 74 l-8.2 7.4"/></g>'
      '<g class="w w-fight"><g class="w-card"><g class="w-reel"><g class="w-spin"><g transform="translate(-3 .4) rotate(8 73 13)">'
      '<rect class="w-slab" x="62" y="2.8" width="22" height="24" rx="3.8"/>'
      '<rect class="w-rimf" x="62" y="1.6" width="22" height="24" rx="3.8"/>'
      '<rect class="w-page" x="64" y="3.6" width="18" height="20" rx="2.6"/><path class="w-sheen w-thin" d="M65.6 2.5 H74"/>'
      '<circle class="w-peye" cx="68.6" cy="11" r="3.2"/><circle class="w-peye" cx="77.4" cy="11" r="3.2"/>'
      '<circle class="w-ppup" cx="68.6" cy="11" r="1.5"/><circle class="w-ppup" cx="77.4" cy="11" r="1.5"/>'
      '<path class="w-pbrow" d="M65.6 6.8 L70.6 8.2 M80.4 6.8 L75.4 8.2"/>'
      '<rect class="w-line" x="66.5" y="17" width="13" height="1.8" rx=".9"/><rect class="w-line" x="66.5" y="20.2" width="9" height="1.8" rx=".9"/>'
      '<path class="w-pdrop" d="M61.4 6 C63 8.6, 63.4 10.2, 61.4 11 C59.4 10.2, 59.8 8.6, 61.4 6 Z"/></g></g></g></g>'
      '<path class="w-pow" d="M70.00 16.00 L71.89 20.24 L77.10 17.87 L74.78 22.00 L80.87 22.61 L75.44 24.69 L79.56 28.00 L73.55 27.06 L73.78 31.52 L70.00 28.00 L66.22 31.52 L66.45 27.06 L60.44 28.00 L64.56 24.69 L59.13 22.61 L65.22 22.00 L62.90 17.87 L68.11 20.24 Z"/>'
      '<g class="w-star"><path d="M62.00 1.40 L62.65 3.11 L64.47 3.20 L63.05 4.34 L63.53 6.10 L62.00 5.10 L60.47 6.10 L60.95 4.34 L59.53 3.20 L61.35 3.11 Z"/><path d="M80.00 0.40 L80.53 1.87 L82.09 1.92 L80.86 2.88 L81.29 4.38 L80.00 3.50 L78.71 4.38 L79.14 2.88 L77.91 1.92 L79.47 1.87 Z"/><path d="M83.00 16.00 L83.47 17.35 L84.90 17.38 L83.76 18.25 L84.18 19.62 L83.00 18.80 L81.82 19.62 L82.24 18.25 L81.10 17.38 L82.53 17.35 Z"/></g></g>'
      '<g class="w w-specs"><defs><clipPath id="w-scr"><rect x="25" y="64" width="46" height="19" rx="2"/></clipPath></defs>'
      '<path class="w-leg" d="M48 83 L40.5 90 M48 83 L55.5 90 M48 83 V90.5"/>'
      '<rect class="w-slab" x="23.4" y="63.6" width="49.2" height="22.2" rx="4.4"/><g clip-path="url(#w-scr)">'
      '<g><rect class="w-sg" x="25" y="64" width="46" height="19"/><rect class="w-sb" x="25" y="64" width="46" height="6.4"/><rect class="w-sd" x="30" y="73.6" width="25" height="2.6" rx="1.3"/><rect class="w-sd" x="30" y="78" width="16" height="2.2" rx="1.1"/><circle class="w-sy" cx="63" cy="77" r="3.6"/></g>'
      '<g class="w-s2"><rect class="w-sg" x="25" y="64" width="46" height="19"/><rect class="w-sb" x="31" y="74" width="6" height="6" rx="1"/><rect class="w-sy" x="40" y="70" width="6" height="10" rx="1"/><rect class="w-sn" x="49" y="72" width="6" height="8" rx="1"/><rect class="w-sp" x="58" y="66" width="6" height="14" rx="1"/></g>'
      '<g class="w-s3"><rect class="w-sp" x="25" y="64" width="46" height="19"/><rect class="w-sw" x="31" y="72" width="2.2" height="3" rx="1.1"/><rect class="w-sw" x="34.8" y="70" width="2.2" height="7" rx="1.1"/><rect class="w-sw" x="38.6" y="67.5" width="2.2" height="12" rx="1.1"/><rect class="w-sw" x="42.4" y="70.5" width="2.2" height="6" rx="1.1"/><rect class="w-sw" x="46.2" y="66.5" width="2.2" height="14" rx="1.1"/><rect class="w-sw" x="50" y="69" width="2.2" height="9" rx="1.1"/><rect class="w-sw" x="53.8" y="71.5" width="2.2" height="4" rx="1.1"/><rect class="w-sw" x="57.6" y="68" width="2.2" height="11" rx="1.1"/><rect class="w-sw" x="61.4" y="70.5" width="2.2" height="6" rx="1.1"/><rect class="w-sw" x="65.2" y="72" width="2.2" height="3" rx="1.1"/></g>'
      '<g class="w-s4"><rect class="w-sg" x="25" y="64" width="46" height="19"/><path class="w-sy" d="M38 73.5 L38 66.9 A6.6 6.6 0 0 1 41.3 79.22 Z"/><path class="w-sb" d="M38 73.5 L41.3 79.22 A6.6 6.6 0 0 1 31.5 74.65 Z"/><path class="w-sn" d="M38 73.5 L31.5 74.65 A6.6 6.6 0 0 1 38 66.9 Z"/><rect class="w-sy" x="50" y="68.6" width="3" height="3" rx=".6"/><rect class="w-sd" x="55" y="69" width="9" height="2.2" rx="1.1"/><rect class="w-sb" x="50" y="72.8" width="3" height="3" rx=".6"/><rect class="w-sd" x="55" y="73.2" width="9" height="2.2" rx="1.1"/><rect class="w-sn" x="50" y="77" width="3" height="3" rx=".6"/><rect class="w-sd" x="55" y="77.4" width="9" height="2.2" rx="1.1"/></g>'
      '<g class="w-s5"><rect class="w-sg" x="25" y="64" width="46" height="19"/><path class="w-se" d="M44 73.5 L33 68.9 M44 73.5 L55 68.9 M44 73.5 L34 78.5 M44 73.5 L54.5 78.3"/><circle class="w-sr" cx="44" cy="73.5" r="3.4"/><circle class="w-sb" cx="33" cy="68.9" r="2.3"/><circle class="w-sy" cx="55" cy="68.9" r="2.3"/><circle class="w-sn" cx="34" cy="78.5" r="2.3"/><circle class="w-sp" cx="54.5" cy="78.3" r="2.3"/></g>'
      '</g><rect class="w-scrf" x="25" y="64" width="46" height="19" rx="3"/>'
      '<path class="w-sheen w-thin" d="M27.4 63.2 H50"/>'
      '<path class="w-tickbg" pathLength="100" d="M57 74 L62 79 L69.5 67"/>'
      '<path class="w-tick" pathLength="100" d="M57 74 L62 79 L69.5 67"/></g>'
      '<g class="w w-party">'
    + "".join(f'<rect class="w-cf w-cf{i % 4}" x="{x}" y="{y}" width="5" height="3.6" rx="1.5" '
              f'transform="rotate({r} {x + 2.5} {y + 1.7})"/>'
              for i, (x, y, r) in enumerate(((5, 14, 20), (86, 20, -25), (9, 40, -35), (84, 46, 30),
                                             (4, 64, 15), (88, 70, -15), (62, 6, 40), (74, 12, -10))))
    + "</g>"
)


def mark(size: int, wardrobe: bool = False) -> str:
    """The animated PROBE mark — a probe that looks back at the reader.

    One `viewBox` serves every size; the caller picks the pixel box. Geometry
    only: the idle bob, the blink, the mood swap and the sprout's sway are
    keyframes in `site.css`, and `brand.js` steers the pupils after the
    pointer. Two eyes rather than one, because a single eye reads as
    "something moved" while a pair reads as "it is looking at you" — which is
    the whole point of putting a face on a scouting agent. Each eye ships both
    of its faces at once — the round pupil and the `joy` arc it smiles with —
    because a stroke cannot be tweened into a disc, so the mood keyframes
    cross-fade between them and each face holds half the cycle. Decorative — the
    logo names the site in text right next to it — so it stays out of the
    accessibility tree.

    It is modelled in clay lit from the upper left: the hull's sweep under a
    soft glow and a lit lip, a shade under each eye, and a ground shadow that
    fades out. The pupil's catchlight is a hard stop inside its own gradient,
    so it travels and scales with the pupil rather than needing a keyframe of
    its own.

    `wardrobe` adds the props the first screen dresses it in, every one hidden
    until `data-w` names it, so the mark drawn with them looks exactly like
    the mark drawn without.
    """
    eyes = "".join(
        f'<g class="eye {side}"><g class="lid">'
        f'<circle class="cast" cx="{x}" cy="53.3" r="11.7"/>'
        f'<circle class="iris" cx="{x}" cy="52" r="11.7"/>'
        f'<circle class="pupil" cx="{x}" cy="52" r="6.4"/>'
        f'<path class="joy" d="M{x - 6} 54 a6.5 6.5 0 0 1 12 0"/>'
        "</g></g>"
        for side, x in (("eL", 36), ("eR", 60))
    )
    defs, over, out = (_WARDROBE_DEFS, _WARDROBE_OVER, _WARDROBE_OUT) if wardrobe else ("", "", "")
    return (
        f'<svg class="probe-mark" width="{size}" height="{size}" '
        'viewBox="0 0 96 96" aria-hidden="true" focusable="false">'
        '<defs><linearGradient id="probe-sweep" gradientUnits="userSpaceOnUse" '
        'x1="17" y1="12" x2="79" y2="92"><stop class="sw1" offset="0"/>'
        '<stop class="sw2" offset=".55"/><stop class="sw3" offset="1"/></linearGradient>'
        '<radialGradient id="probe-glow" gradientUnits="userSpaceOnUse" cx="36" cy="30" r="34">'
        '<stop offset="0" stop-color="#fff" stop-opacity=".6"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="probe-lip" gradientUnits="userSpaceOnUse" x1="22" y1="46" x2="54" y2="30">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".45" stop-color="#fff" stop-opacity=".85"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="probe-iris" x1="0" y1="0" x2="0" y2="1">'
        '<stop class="ir1" offset=".6"/><stop class="ir2" offset="1"/></linearGradient>'
        '<radialGradient id="probe-pupil" cx=".7" cy=".29" r="1">'
        '<stop class="ir1" offset=".165"/><stop class="pu" offset=".19"/></radialGradient>'
        '<radialGradient id="probe-ground"><stop class="sw2" offset="0" stop-opacity=".8"/>'
        '<stop class="sw2" offset=".55" stop-opacity=".5"/><stop class="sw2" offset="1" stop-opacity="0"/></radialGradient></defs>'
        '<ellipse class="shadow" cx="48" cy="89.6" rx="25" ry="5"/>'
        '<g class="rig">'
        f"{_SPROUT}"
        '<rect class="hull" x="17" y="27" width="62" height="54" rx="19"/>'
        '<rect class="glow" x="17" y="27" width="62" height="54" rx="19"/>'
        '<path class="lip" d="M20.4 47 V46 C20.4 36, 27 30, 36 30 H52"/>'
        f"{defs}{eyes}{over}"
        f"</g>{out}</svg>"
    )


def wire(loops: int = 12) -> str:
    """The wire binding along the top edge of a calendar sheet (`.wire`, `site.css`)."""
    return f'<span class="wire" aria-hidden="true">{"<i></i>" * loops}</span>'


def page_name(name: str) -> str:
    """A list page's `h1`, for a screen reader only.

    The nav already names the destination on screen — the marked link in the
    row, or the word beside the wordmark on a phone — so the page opens on its
    list, and the heading stays for whoever moves through it by headings.
    """
    return f'<h1 class="sr-only">{esc(name)}</h1>'


# One mark per `corpus.LINK_KINDS` kind, drawn on a 20-unit grid at a single
# stroke weight so the six read as one set — GitHub's mark aside, which is a
# brand silhouette and keeps its own fill. Drawn here rather than picked from
# the emoji block: an emoji set is six drawings by six hands — the weights,
# the saturation and even the perspective disagree — and the reader's device,
# not this build, decides what each one looks like. These take `currentColor`,
# so a link's mark and its label change together on hover and the pair follows
# the theme with everything else.
SRC_MARKS = {
    "arxiv": '<path d="M5 2.8h6.2L15 6.6V17a.6.6 0 0 1-.6.6H5a.6.6 0 0 1-.6-.6V3.4A.6.6 0'
             ' 0 1 5 2.8Z"/><path d="M11 2.8v4h4M7.2 10.5h5.6M7.2 13.4h5.6"/>',
    # GitHub's own mark (Octicons `mark-github`, MIT), drawn on its 16-unit
    # grid and scaled onto this one. The one filled shape in the set: the
    # silhouette is what a reader recognises, and outlined it stops being the
    # mark. It stands for `code` because every code link the corpus declares
    # is a GitHub repository.
    "code": ('<path fill="currentColor" stroke="none" transform="translate(1.2 1.2) scale(1.1)" '
             'd="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 '
             '0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 '
             '0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27'
             '-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 '
             '1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66'
             '-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 '
             '0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"/>'),
    "weights": '<path d="M10 2.9 17 6.4v7.2L10 17.1 3 13.6V6.4Z"/>'
               '<path d="M3 6.4 10 10m0 0 7-3.6M10 10v7.1"/>',
    "data": '<ellipse cx="10" cy="5.3" rx="6" ry="2.4"/><path d="M4 5.3v9.4c0 1.3 2.7 2.4 6'
            ' 2.4s6-1.1 6-2.4V5.3M4 10c0 1.3 2.7 2.4 6 2.4s6-1.1 6-2.4"/>',
    # The project's own page — its home, drawn to fill the grid the way the
    # document and the mark beside it do.
    "site": '<path d="M2.2 9.4 10 2.6l7.8 6.8"/><path d="M4.4 7.6v9.6h11.2V7.6"/>'
            '<path d="M8.2 17.2v-4.8h3.6v4.8"/>',
    "demo": '<rect x="2.9" y="4.2" width="14.2" height="11.6" rx="2.2"/>'
            '<path d="m8.6 7.9 4.4 2.4-4.4 2.4Z"/>',
}


def src_mark(kind: str) -> str:
    """The mark for one resource kind, or nothing for a kind without one."""
    body = SRC_MARKS.get(kind)
    if not body:
        return ""
    return (f'<svg class="src-mark" viewBox="0 0 20 20" aria-hidden="true">'
            f"{body}</svg>")


# A rewrite's four acts, as the page names them: a short noun the act strip,
# the contents and the act's own divider can hold at a phone's width. The noun
# stands alone — a line beside it saying what it means would say the noun
# twice. The acts are fixed by `tracks/analysis/AUTHORING.md` R1, so their names are
# the page's, keyed by act number.
ACT_NAMES = {"1": "문제", "2": "방법", "3": "검증", "4": "시사점"}

# A comparison's acts, by the same rule, so the two kinds of page read with
# one set of landmarks. The question an act's heading asks is the contract's
# scaffold for its author, the same in every comparison, so the page prints
# the noun for it. Act 0 is the background cards, which the page prints before
# act 1 when the comparison names any.
CMP_ACT_NAMES = {"0": "배경", "1": "질문", "2": "공통", "3": "갈림", "4": "시사점"}


def card_head(noun: str) -> str:
    """A 요약 card's head: its short noun, underlined."""
    return f'<div class="g-head"><b>{esc(noun)}</b></div>'


def chip(label: str, cls: str = "", *, data: dict | None = None) -> str:
    attrs = "".join(f' data-{k}="{esc(v)}"' for k, v in (data or {}).items())
    classes = f"chip {cls}".strip()
    return f'<span class="{classes}"{attrs}>{esc(label)}</span>'


def pillar_chips(pillars: list[str]) -> str:
    return "".join(chip(p, "pillar", data={"p": p}) for p in pillars)


# A compared paper's mark: its place in `compares:` drawn as a shape first and
# a hue second, so ● ▲ ■ still tell two or three papers apart for a reader who
# cannot tell the hues apart. One comparison page uses one set everywhere a
# paper appears — its card, its branch of the fork, its matrix column — so the
# eye follows a paper by its mark rather than by counting positions.
_PAPER_MARKS = ('<circle cx="6" cy="6" r="5"/>',
                '<path d="M6 .9 11.4 10.7H.6Z"/>',
                '<rect x="1.3" y="1.3" width="9.4" height="9.4" rx="1.2"/>')


def paper_mark(i: int, size: int = 11) -> str:
    """The mark of the `i`-th compared paper (0-based)."""
    return (f'<svg class="pmark pm-{i + 1}" viewBox="0 0 12 12" width="{size}" '
            f'height="{size}" fill="currentColor" aria-hidden="true" '
            f'focusable="false">{_PAPER_MARKS[i]}</svg>')


def mark_button() -> str:
    """책갈피 for the section on screen, without going back to the contents.

    The contents are the exact surface — a flag per section — but they sit at
    the top of the article and a reader who stops reading is at the bottom of
    it. This marks where they are, which is what a 책갈피 means, and it is the
    same one-per-paper toggle: pressing it on a section already marked takes
    the mark off.

    One of the reader's controls at the tab strip's right end. Ships
    `hidden`; it belongs to 상세 — 요약 is one screen and has no sections to
    stand in — so `shelf.js` shows it only while that surface is open, and the
    stylesheet keeps its slot meanwhile.
    """
    return (
        '<button type="button" class="act-btn" data-mark-fab hidden aria-pressed="false" '
        'aria-label="여기에 책갈피" title="여기에 책갈피">'
        '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" '
        f'focusable="false"><path d="{_FLAG_D}"/></svg>'
        "</button>"
    )


def memo_button() -> str:
    """The control that opens the memo panel, beside 책갈피 in the reader's
    group; `memo.js` lights it and counts the draft."""
    return (
        '<button type="button" class="act-btn" data-memo-fab data-has-memo="0" '
        f'aria-label="메모 열기" title="메모">{icon("pencil", 16)}<span class="count"></span></button>'
    )


def memo_panel(paper_id: str, title: str, paper_url: str, discussions_new: str) -> str:
    return f"""
<div class="scrim" data-scrim data-open="0"></div>
<aside class="memo" data-memo-root data-open="0" inert
       data-paper-id="{esc(paper_id)}"
       data-paper-title="{esc(title)}"
       data-paper-url="{esc(paper_url)}"
       data-discussions-new="{esc(discussions_new)}"
       aria-label="이 논문의 메모">
  <div class="memo-head">
    <h3>메모</h3>
    <span class="memo-status" data-memo-status aria-live="polite"></span>
    <button type="button" class="memo-x" data-memo-close aria-label="메모 닫기" title="닫기">{icon("close", 16)}</button>
  </div>
  <p class="memo-anchor" data-memo-anchor hidden></p>
  <textarea data-memo-input placeholder="읽다가 생긴 의문·확인할 것을 적어두세요."></textarea>
  <p class="memo-note">
    초안은 <strong>이 브라우저에만</strong> 저장됩니다 — 다른 기기에서는 보이지 않고,
    사이트 데이터를 지우면 사라집니다. 남길 메모는 Discussions 로 발행하세요.
  </p>
  <div class="memo-actions">
    <button type="button" class="primary" data-memo-action="publish">Discussions 로 발행</button>
    <button type="button" data-memo-action="export">내보내기</button>
    <span class="spacer"></span>
    <button type="button" class="danger" data-memo-action="clear">삭제</button>
  </div>
</aside>
""".strip()


def icon_links(up: str) -> str:
    """Every icon the document declares, as real files rather than a data URI.

    A data URI reaches exactly one consumer — a browser that parses the
    markup — and the tab is not the only thing that asks for an icon. A feed
    reader, a bookmark manager, a chat unfurl and iOS's home screen each go
    looking for a file, and the deployed site sits under `/probe/`, so the
    `/favicon.ico` those clients fall back to is not even this site's to
    answer. Naming the files is what puts an icon in all of them.

    The SVG is the one a browser prefers, sharp at any strip's size; the
    32 px PNG is what a client that will not take
    an SVG icon gets instead, listed after it so the SVG wins wherever both
    are understood. `theme-color` tints the browser chrome around the page on
    the platforms that paint it, and is a pair because the page itself is.

    The manifest is what lets Chrome install the site as an app; without one
    it offers a shortcut and nothing more. It names its own icons, and its
    addresses are relative to itself, so it holds under `/probe/` and under a
    local `--serve` alike. There is no service worker: installing does not
    need one, and a cache of its own would answer with yesterday's pages.
    """
    return "\n".join([
        f'<link rel="icon" type="image/svg+xml" href="{asset(f"{up}assets/favicon.svg")}">',
        f'<link rel="icon" type="image/png" sizes="32x32" href="{asset(f"{up}assets/favicon-32.png")}">',
        f'<link rel="apple-touch-icon" sizes="180x180" href="{asset(f"{up}assets/apple-touch-icon.png")}">',
        f'<link rel="manifest" href="{asset(f"{up}assets/manifest.webmanifest")}">',
        '<meta name="theme-color" content="#faf7f5" media="(prefers-color-scheme: light)">',
        '<meta name="theme-color" content="#14110f" media="(prefers-color-scheme: dark)">',
    ])


def font_preload(up: str) -> str:
    """The body face, asked for with the page rather than after its CSS.

    A face the browser only learns of from `fonts.css` arrives after the first
    paint, and the text it re-measures pushes everything under it down. The
    address carries no `?v=`, to be the one `fonts.css` names — with another,
    the file would be fetched twice."""
    if not fonts.has_gowun():
        return ""
    return (f'<link rel="preload" as="font" type="font/woff2" crossorigin '
            f'href="{up}assets/{fonts.GOWUN_URL}">')


def share_meta(title: str, description: str) -> str:
    """What a chat or a feed shows when a page's link is pasted into it.

    Slack, KakaoTalk, Discord and a mail client read Open Graph, not the
    `<title>`, and without it a paper's link unfurls as a bare URL. The image
    is one card for the whole site — the mark and the name — because a
    preview's job is to say which site the link is from; the title and the
    description beside it say which page.
    """
    tags = [
        '<meta property="og:site_name" content="PROBE">',
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="ko_KR">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:image" content="{SITE}assets/og.png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    if description:
        tags.insert(4, f'<meta property="og:description" content="{esc(description)}">')
    return "\n".join(tags)


def page(
    *,
    title: str,
    body: str,
    depth: int,
    description: str = "",
    scripts: list[str] | None = None,
    extra_head: str = "",
    base: str = "",
    body_attrs: str = "",
    here: str = "",
) -> str:
    """Full document shell.

    Hrefs are relative and computed from page depth, so `--serve` on
    localhost, a `file://` open, and the deployed `/probe/` subpath all behave
    identically — and a future custom domain needs no rebuild.

    `here` is the `DESTINATIONS` key this page sits under, which the nav marks
    as the reader's place. Every page passes one but the first screen and
    `404.html`, which stand under no destination.

    `base` overrides that with an absolute prefix. Exactly one page needs it:
    Pages serves `404.html` at whatever depth the bad URL had, so a relative
    `assets/site.css` resolves against `/probe/p/typo/` and the error page
    arrives unstyled with dead links.
    """
    up = base or "../" * depth
    # The skip link's target. Every page body opens one `<main>`, so the shell
    # names it here rather than each page builder remembering to.
    body = body.replace("<main ", '<main id="main" ', 1)
    # Classic scripts, not ES modules: `type="module"` is blocked by CORS on
    # `file://`, and opening a built page directly is the fastest way to check
    # a render. Shared state goes on `window.ProbeMemo` instead of exports.
    #
    # The unconditional ones are the ones every page carries: theme.js drives
    # the nav card's 화면 button and colours, nav.js
    # the pill and the card it opens, and the ⌘K palette is
    # reachable from anywhere — so its index, its matching rule and the script
    # itself ride along too, and so does `pillar.js`, since an axis chip on any
    # page opens its axis's popup. `defer` runs them in this order, which is
    # what lets `filter.js` further down the list read `match.js`.
    script_tags = "".join(
        f'<script src="{asset(f"{up}assets/{s}")}" defer></script>'
        for s in ["theme.js", "nav.js", "corpus-index.js",
                  "match.js", "palette.js", "pillar.js", *(scripts or [])]
    )
    return f"""<!DOCTYPE html>
<html lang="ko" data-theme="light">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
{f'<meta name="description" content="{esc(description)}">' if description else ""}
{share_meta(title, description)}
{icon_links(up)}
{font_preload(up)}
<link rel="stylesheet" href="{asset(f"{up}assets/fonts.css")}">
<link rel="stylesheet" href="{asset(f"{up}assets/katex/katex.min.css")}">
<link rel="stylesheet" href="{asset(f"{up}assets/site.css")}">
{extra_head}
<script>
/* Runs before first paint. Four jobs: set the theme and the reader's colour
   (otherwise a dark-mode reader gets a white flash on every navigation), lay
   the page out at desktop width when the reader asked for that on this phone
   (`probeDesktop`, which `nav.js` calls again to switch in place), mark
   the document as scripted, so JS-only controls can hide themselves in CSS instead of
   appearing and then vanishing once a deferred script loads, and mark a
   session that has already seen the first screen open, so it opens still. */
(function(){{document.documentElement.classList.add('js');
window.probeDesktop=function(on){{document.documentElement.toggleAttribute('data-desktop',on);
document.querySelector('meta[name="viewport"]').content=on?'width=980':'width=device-width, initial-scale=1.0';}};
try{{if(localStorage.getItem('probe.desktop'))probeDesktop(true);}}catch(e){{}}
try{{if(sessionStorage.getItem('probe.home.entered'))document.documentElement.classList.add('hm-entered');}}catch(e){{}}
try{{var t=localStorage.getItem('probe.theme');
if(!t)t=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';
document.documentElement.setAttribute('data-theme',t);
var a=localStorage.getItem('probe.accent');if(a)document.documentElement.setAttribute('data-accent',a);}}catch(e){{}}}})();
</script>
</head>
<body{" " + body_attrs if body_attrs else ""}>
<a class="skip" href="#main">본문으로 건너뛰기</a>
{nav(up, here)}
{body}
{script_tags}
</body>
</html>
"""


# GitHub's own mark, the one shape a reader recognises as "the source is over
# there". One path at a 16 px viewBox, inlined like every other glyph here —
# the site fetches nothing from a third party, least of all a logo.
GITHUB_MARK = (
    "M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0"
    "-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13"
    "-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66"
    ".07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15"
    "-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0"
    " 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82"
    " 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01"
    " 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"
)


def _github(size: int) -> str:
    return (f'<svg viewBox="0 0 16 16" width="{size}" height="{size}" aria-hidden="true" '
            f'focusable="false"><path fill="currentColor" d="{GITHUB_MARK}"/></svg>')


def repo_link() -> str:
    """The way out to the repository, for a browser that runs no script.

    The site publishes one half of this project — the rewrites and the
    comparisons — and the other half is the part that produced them: the
    prompts, the human's `context/`, the format contracts, this generator. A
    scripted page carries the link as a glyph in the top line of the nav's
    settings card (`nav_island()`); an unscripted page has no card, so the link stands
    in the row on its own, drawn as an outlined glyph and named in `title`
    and `aria-label`. `site.css` keeps it off a scripted page.
    """
    return (
        f'<a class="icon-btn nav-repo" href="{REPO_URL}" '
        'target="_blank" rel="noopener noreferrer" '
        f'aria-label="GitHub (새 탭)" title="GitHub">{_github(16)}</a>'
    )


# Every place the site goes, in the order the nav offers them. The row and the
# phone's card print the same list rather than each keeping their own, so a
# destination cannot arrive in one and be missing from the other.
#
# A track's destination is named for its track, in two syllables of Korean —
# 탐색 Scouting, 분석 Analysis, 비교 Comparison — the pipeline's own order:
# what arrived, then what was rewritten, then what was set side by side.
# Four labels of one width read as one row on a desktop and
# fit beside the controls without crowding them. 서재 is the reader's own shelf
# rather than a track, and stands after them.
#
# The key in front is what a page names itself with. A paper and a comparison
# each sit *under* a destination rather than being one, so `p/<id>/` marks
# 분석 and `c/<slug>/` marks 비교 — the mark answers "which part of the site
# is this", which is what a reader glancing at a nav is asking.
DESTINATIONS = (("scout", "s/index.html", "탐색"),
                ("papers", "p/index.html", "분석"),
                ("compare", "c/index.html", "비교"),
                ("shelf", "shelf/index.html", "서재"))


def _badge(key: str) -> str:
    """The count of starred papers on 서재 — printed empty and hidden, filled
    by `nav.js` from this browser's shelf and shown only when it is not
    zero."""
    return ('<span class="nav-badge" data-star-count hidden></span>'
            if key == "shelf" else "")


def _current(key: str, here: str) -> str:
    """`aria-current` on the destination the reader is standing in.

    One attribute carries the whole mark: `site.css` draws the rule under it
    from `[aria-current="page"]`, and a screen reader is told which of the
    three it is without a second, visual-only class to keep in step. `here`
    may be empty — 404 stands under no destination and marks none.
    """
    return ' aria-current="page"' if key and key == here else ""


# The palettes a reader can pick, in the card's order: the name, and the key
# `site.css` reads off `data-accent` (상아 is the default and has none).
# A palette is a light and a dark, and its swatch is drawn by `site.css` from
# the same key, so a palette's colours are written once, there.
ACCENTS = (("상아", ""),
           ("빙하", "glacier"),
           ("숲빛", "forest"),
           ("노을", "terracotta"))


def nav_island(up: str, here: str = "") -> str:
    """The nav's right end on a scripted page: one pill, and the card it opens.

    The pill holds two things. The magnifier opens the ⌘K palette
    (`palette.js` answers any `[data-cmdk-open]`); its tooltip and its name
    carry the shortcut, which `palette.js` rewrites to `⌘K` on a Mac. The second
    button opens the card — the sliders glyph on a desktop, ☰ on a phone,
    because on a phone the card also carries the destinations the row hands
    over.

    The card drops from under the pill, out of its right corner, so the row's
    links stay in view while it is open. Its top line is its name and its
    glyphs: the repository, 화면 (one button that shows the theme it is in)
    and ✕ — and, on a touch screen narrower than the desktop layout, the
    button that switches to that layout and back, drawn as the screen it
    switches to, since an installed app has no browser menu to ask it of.
    Below it, on a phone, the destinations as a row of pills; then the colours,
    each a card of its own gradient. Nothing in it carries a row heading: each
    row is named by what it holds and by its `aria-label`. `nav.js` opens and
    closes the card and owns the desktop view; `theme.js` owns what 화면 and the
    colours set. Every control in it is printed here, so the scripts only
    toggle what already exists.

    None of it works without a script, so `site.css` keeps the whole pill off
    an unscripted page, which falls back to the row of links and
    `repo_link()`.
    """
    go = "".join(
        f'<a class="isl-chip" href="{up}{href}"{_current(key, here)}>'
        f'{label}{_badge(key)}</a>'
        for key, href, label in DESTINATIONS)
    accents = "".join(
        f'<button type="button" class="isl-pal isl-sw" role="radio" data-sw="{key}" '
        f'data-accent-pick="{key}" aria-checked="false"><span class="isl-pal-name">{name}</span>'
        f'<span class="isl-pal-chk" aria-hidden="true">{icon("check", 12)}</span></button>'
        for name, key in ACCENTS)
    return f"""<div class="isl" data-isl>
    <div class="isl-pill">
      <button type="button" class="isl-q" data-cmdk-open aria-label="논문 찾기 (Ctrl K)"
              title="논문 찾기 (Ctrl K)">{icon("search", 14)}</button>
      <span class="isl-sep" aria-hidden="true"></span>
      <button type="button" class="isl-b" data-isl-open aria-expanded="false" aria-controls="isl-card"
              aria-label="설정" title="설정">{icon("sliders", 15)}{icon("menu", 15)}</button>
    </div>
    <div class="isl-card" id="isl-card" role="dialog" aria-label="설정" tabindex="-1" inert>
      <div class="isl-top"><span>설정</span>
        <a class="isl-ic" href="{REPO_URL}" target="_blank" rel="noopener noreferrer"
           aria-label="GitHub (새 탭)" title="GitHub">{_github(15)}</a>
        <button type="button" class="isl-ic isl-view" data-desktop-toggle aria-pressed="false"
                aria-label="데스크톱 버전 보기" title="데스크톱 버전 보기">{icon("monitor", 15)}{icon("phone", 15)}</button>
        <button type="button" class="isl-ic isl-tt" data-theme-toggle aria-pressed="false"
                aria-label="다크 모드" title="다크 모드 전환 (Ctrl+Shift+L)">{icon("sun", 15)}{icon("moon", 15)}</button>
        <button type="button" class="isl-ic" data-isl-close aria-label="닫기">{icon("close", 14)}</button></div>
      <nav class="isl-go" aria-label="이동">{go}</nav>
      <div class="isl-pals" role="radiogroup" aria-label="색 테마">{accents}</div>
    </div>
  </div>"""


def nav(up: str, here: str = "") -> str:
    """The row every page opens on — where the site goes, and what it can do.

    Two clusters, and they are different kinds: four places to go, then the
    pill that acts on the page in front of the reader (`nav_island()`). A
    hairline stands between them (`site.css`), because a row of unboxed
    labels running straight into a filled pill reads as one control that
    lost its edge unless something says the boundary is meant.

    `here` is the destination this page sits under, and marking it is the
    other half of the same job: a row of four names that never says which one
    the reader is standing in is a row with a hole in it, and the hole is what
    makes the labels beside the controls look unfinished. A phone folds the
    row into the pill's card, so there the name stands beside the wordmark.
    """
    name = next((label for key, _, label in DESTINATIONS if key == here), "")
    here_html = f'<span class="nav-here">{name}</span>' if name else ""
    links = "".join(
        f'<li><a href="{up}{href}"{_current(key, here)}>{label}{_badge(key)}</a></li>'
        for key, href, label in DESTINATIONS)
    return f"""<nav class="site-nav">
  <div class="nav-inner">
    <a class="nav-logo" href="{up}index.html"><span class="nav-word">PROBE</span></a>{here_html}
    <span class="nav-spacer"></span>
    <ul class="nav-links">{links}</ul>
    <span class="nav-rule"></span>
    {repo_link()}
    {nav_island(up, here)}
  </div>
</nav>"""

