from __future__ import annotations

import html
import re

from . import assets_out, fonts

REPO = "jonghochoi/probe"
REPO_URL = f"https://github.com/{REPO}"
RAW_URL = f"https://raw.githubusercontent.com/{REPO}/main"
SITE = f"https://{REPO.split('/')[0]}.github.io/{REPO.split('/')[1]}/"


def asset(url: str) -> str:
    return f"{url}?v={assets_out.version()}"


def stylesheet(up: str, name: str) -> str:
    return f'<link rel="stylesheet" href="{asset(f"{up}assets/{name}")}">'


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


# Units only, no Hangul counters (`3 분석` is not `3 분`); not applied in `esc()`, to keep filter haystacks typeable.
_UNIT_GAP = re.compile(
    r"(?<=\d) (?=(?:%p?|pp|×|k?Hz|ms|s|h|min|mm/s|mm|cm|m|Nm|N|rad|FPS|fps"
    r"|GB|μL|°|[MBK])(?![A-Za-z0-9]))"
)


def glue_units(text: str) -> str:
    return _UNIT_GAP.sub("\u00a0", text)


# `_STAR_D` is copied in `assets/shelf.js`; `_FLAG_D` in `assets/theme.js`.
_STAR_D = ("m8 1.9 1.85 3.75 4.15.6-3 2.93.71 4.13L8 11.4l-3.71 "
           "1.91.71-4.13-3-2.93 4.15-.6Z")
_FLAG_D = "M3.6 1.7h8.8v12.6L8 11.1l-4.4 3.2z"

_ICON_PATHS = {
    "search": '<circle cx="7" cy="7" r="4.6"/><path d="M10.4 10.4 14 14"/>',
    "moon": '<path d="M13.6 9.9A5.8 5.8 0 0 1 6.1 2.4 6 6 0 1 0 13.6 9.9Z"/>',
    "sun": ('<circle cx="8" cy="8" r="3"/>'
            '<path d="M8 1.2v1.5M8 13.3v1.5M2.6 2.6l1.1 1.1M12.3 12.3l1.1 1.1'
            'M1.2 8h1.5M13.3 8h1.5M2.6 13.4l1.1-1.1M12.3 3.7l1.1-1.1"/>'),
    "menu": '<path d="M2.3 4.6h11.4M2.3 8h11.4M2.3 11.4h11.4"/>',
    "layers": '<path d="M8 2.4 2.4 5.2 8 8l5.6-2.8z"/><path d="M2.4 8 8 10.8 13.6 8"/><path d="M2.4 10.8 8 13.6l5.6-2.8"/>',
    "star": f'<path d="{_STAR_D}"/>',
    "check": '<path d="M3 8.4 6.4 11.6 13 4.6"/>',
    "flag": f'<path d="{_FLAG_D}"/>',
    "sliders": ('<path d="M2.4 4.6h6.2M12 4.6h1.6M2.4 11.4h1.6M7.4 11.4h6.2"/>'
                '<circle cx="10.3" cy="4.6" r="1.7"/><circle cx="5.7" cy="11.4" r="1.7"/>'),
    "monitor": '<rect x="1.8" y="2.6" width="12.4" height="8.4" rx="1.4"/><path d="M8 11v2.6M5.4 13.6h5.2"/>',
    "phone": '<rect x="4.4" y="1.8" width="7.2" height="12.4" rx="1.6"/><path d="M7.3 11.9h1.4"/>',
    "close": '<path d="M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6"/>',
    "more": '<circle cx="3.6" cy="8" r=".7"/><circle cx="8" cy="8" r=".7"/><circle cx="12.4" cy="8" r=".7"/>',
    "calendar": '<rect x="2.4" y="3.4" width="11.2" height="10.4" rx="1.6"/><path d="M2.4 6.6h11.2M5.6 1.8v2.8M10.4 1.8v2.8"/>',
    "arrow": '<path d="M3 8h10M9 4l4 4-4 4"/>',
    "chevron": '<path d="m4 6 4 4 4-4"/>',
    "list": '<path d="M2.6 4h10.8M2.6 8h10.8M2.6 12h6.4"/>',
    "pencil": '<path d="M10.6 2.7 13.3 5.4 5.6 13.1 2.4 13.6 2.9 10.4Z"/><path d="M9.1 4.2l2.7 2.7"/>',
}


def icon(name: str, size: int = 16) -> str:
    return (
        f'<svg class="ico ico-{name}" viewBox="0 0 16 16" '
        f'width="{size}" height="{size}" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true" focusable="false">{_ICON_PATHS[name]}</svg>'
    )


_SPROUT = ('<g class="sprout"><path class="stem" d="M48 28 V18.5"/>'
           '<path class="leaf" d="M48 20.5 C43 20.6, 39.4 17.6, 38.5 13.5 C43.2 13, 47.2 15.6, 48 20.5 Z"/>'
           '<path class="leaf" d="M48 18.2 C53.2 17.6, 57.6 14, 58.5 9.5 C53.2 9.5, 48.8 13, 48 18.2 Z"/></g>')

# `data-w` names and `--w-<hue>` tokens pair with `home.js`/`home.css`; drawings mirror `.github/assets/probe-*.svg`.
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
    return f'<span class="wire" aria-hidden="true">{"<i></i>" * loops}</span>'


def page_name(name: str) -> str:
    return f'<h1 class="sr-only">{esc(name)}</h1>'


# One entry per `corpus.LINK_KINDS` kind.
SRC_MARKS = {
    "arxiv": '<path d="M5 2.8h6.2L15 6.6V17a.6.6 0 0 1-.6.6H5a.6.6 0 0 1-.6-.6V3.4A.6.6 0'
             ' 0 1 5 2.8Z"/><path d="M11 2.8v4h4M7.2 10.5h5.6M7.2 13.4h5.6"/>',
    # Octicons `mark-github`, MIT.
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
    "site": '<path d="M2.2 9.4 10 2.6l7.8 6.8"/><path d="M4.4 7.6v9.6h11.2V7.6"/>'
            '<path d="M8.2 17.2v-4.8h3.6v4.8"/>',
    "demo": '<rect x="2.9" y="4.2" width="14.2" height="11.6" rx="2.2"/>'
            '<path d="m8.6 7.9 4.4 2.4-4.4 2.4Z"/>',
}


def src_mark(kind: str) -> str:
    return f'<svg class="src-mark" viewBox="0 0 20 20" aria-hidden="true">{SRC_MARKS[kind]}</svg>'


ACT_NAMES = {"1": "문제", "2": "방법", "3": "검증", "4": "시사점"}

CMP_ACT_NAMES = {"0": "배경", "1": "질문", "2": "공통", "3": "갈림", "4": "시사점"}


def card_head(noun: str) -> str:
    return f'<div class="g-head"><b>{esc(noun)}</b></div>'


def pillar_chips(pillars: list[str]) -> str:
    return "".join(f'<span class="chip pillar" data-p="{p}">{p}</span>' for p in pillars)


_PAPER_MARKS = ('<circle cx="6" cy="6" r="5"/>',
                '<path d="M6 .9 11.4 10.7H.6Z"/>',
                '<rect x="1.3" y="1.3" width="9.4" height="9.4" rx="1.2"/>')


def paper_mark(i: int, size: int = 11) -> str:
    return (f'<svg class="pmark pm-{i + 1}" viewBox="0 0 12 12" width="{size}" '
            f'height="{size}" fill="currentColor" aria-hidden="true" '
            f'focusable="false">{_PAPER_MARKS[i]}</svg>')


def mark_button() -> str:
    return (
        '<button type="button" class="act-btn" data-mark-fab hidden aria-pressed="false" '
        'aria-label="여기에 책갈피" title="여기에 책갈피">'
        '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" '
        f'focusable="false"><path d="{_FLAG_D}"/></svg>'
        "</button>"
    )


def memo_button() -> str:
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
    return "\n".join([
        f'<link rel="icon" type="image/svg+xml" href="{asset(f"{up}assets/favicon.svg")}">',
        f'<link rel="icon" type="image/png" sizes="32x32" href="{asset(f"{up}assets/favicon-32.png")}">',
        f'<link rel="apple-touch-icon" sizes="180x180" href="{asset(f"{up}assets/apple-touch-icon.png")}">',
        f'<link rel="manifest" href="{asset(f"{up}assets/manifest.webmanifest")}">',
        '<meta name="theme-color" content="#faf7f5" media="(prefers-color-scheme: light)">',
        '<meta name="theme-color" content="#14110f" media="(prefers-color-scheme: dark)">',
    ])


def font_preload(up: str) -> str:
    """No `?v=`: the URL must equal the one in `fonts.css`, or the font is fetched twice."""
    if not fonts.has_gowun():
        return ""
    return (f'<link rel="preload" as="font" type="font/woff2" crossorigin '
            f'href="{up}assets/{fonts.GOWUN_URL}">')


def share_meta(title: str, description: str) -> str:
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
    up: str,
    description: str = "",
    scripts: list[str] | tuple = (),
    extra_head: str = "",
    body_attrs: str = "",
    here: str = "",
) -> str:
    """`up` leads to the site root: relative, but absolute for 404.html, which Pages serves at any depth."""
    body = body.replace("<main ", '<main id="main" ', 1)
    # Classic scripts: modules are CORS-blocked on `file://`. Defer order matters (`match.js` before `filter.js`).
    script_tags = "".join(
        f'<script src="{asset(f"{up}assets/{s}")}" defer></script>'
        for s in ["theme.js", "nav.js", "corpus-index.js",
                  "match.js", "palette.js", "pillar.js", *scripts]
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
{stylesheet(up, "fonts.css")}
{stylesheet(up, "katex/katex.min.css")}
{stylesheet(up, "site.css")}
{extra_head}
<script>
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
    return (
        f'<a class="icon-btn nav-repo" href="{REPO_URL}" '
        'target="_blank" rel="noopener noreferrer" '
        f'aria-label="GitHub (새 탭)" title="GitHub">{_github(16)}</a>'
    )


DESTINATIONS = (("scout", "s/index.html", "탐색"),
                ("papers", "p/index.html", "분석"),
                ("compare", "c/index.html", "비교"),
                ("shelf", "shelf/index.html", "서재"))


def _links(up: str, here: str, cls: str = "") -> list[str]:
    links = []
    for key, href, label in DESTINATIONS:
        current = ' aria-current="page"' if key == here else ""
        badge = '<span class="nav-badge" data-star-count hidden></span>' if key == "shelf" else ""
        links.append(f'<a{cls} href="{up}{href}"{current}>{label}{badge}</a>')
    return links


# Keys must match the `data-accent` selectors in `site.css`.
ACCENTS = (("상아", ""),
           ("빙하", "glacier"),
           ("숲빛", "forest"),
           ("노을", "terracotta"))


def nav_island(up: str, here: str) -> str:
    go = "".join(_links(up, here, ' class="isl-chip"'))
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


def nav(up: str, here: str) -> str:
    here_html = "".join(f'<span class="nav-here">{label}</span>'
                        for key, _, label in DESTINATIONS if key == here)
    links = "".join(f"<li>{link}</li>" for link in _links(up, here))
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

