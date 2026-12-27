# .github/assets/CLAUDE.md

Rules for the images the root `README.md` embeds. The site's own images live
under `site/builder/assets/` and are unrelated to this folder. Repo-wide rules
are in the root `CLAUDE.md`.

## What is in here

Every image is a light/dark pair (`<name>.svg` + `<name>-dark.svg`) selected by
`<picture>` + `prefers-color-scheme`, and the two files of a pair differ only in
their colours.

| File | Role |
|---|---|
| `hero.svg` (880×330) | The front door, and the link to the reading site. The headline, the claim and the button on the left. On the right, one 25 s cycle in two scenes — the flood, then the reader |
| `own.svg` (880×204) | The picture under How it works — who writes what: you and `context/`, the probe that reads it, and the three folders it writes |
| `probe-scouting.svg`, `probe-analysis.svg`, `probe-comparison.svg` | The published tracks' icons, each above its track's name in the How-it-works tables |
| `probe-ideation.svg`, `probe-distinction.svg`, `probe-adaptation.svg` | The private tracks' icons, the same way |
| `build-art.py` | Generates `hero` and `own`. The track icons are hand-authored |

## Drawing rules

**Text is live `<text>`.** Every file is SVG whose text is real text, so the
fonts are stacks (`ui-monospace`, `system-ui`) and every run is anchored with
room to spare, so a wider substituted face grows into space rather than into
its neighbour. An image that carries text repeats it in `aria-label` and in the
`alt` the README embeds it with.

**Rectangles are files.** A card in the feed is a paper, a row in `own.svg` is a
folder, a frame holds files. The one rounded shape that is not a file is the
hero's button, and it is a pill so it cannot be read as one.

**The accent draws the edge a reader meets first.** A frame standing on the
README's own page — the hero's card, the two frames in `own.svg` — takes the
accent (`#D97757`, `#E8916F`) over the shared card ground (`#FFFCFA`,
`#211C19`). A shape inside a frame keeps the neutral border (`#E8CDBD`,
`#3D3129`). `context/`'s frame also carries a hairline just inside its edge:
the one set of files the agent may not write, held in a matte.

**Everything the character is, wears or reads is one clay.** It is lit from
the upper left: each part's fill is a gradient running light to deep along
that diagonal (`k-<hue>` in each file's `<defs>`), a lit edge carries a white
sheen, a part resting on the hull lays a soft shade under itself, and the
ground shadow fades out. A frame, a rim or a ring is thick enough to have
volume, so nothing on the character is a hairline outline, and a page is a
slab whose underside shows. The pupil's catchlight is a hard stop inside its
gradient, so it moves and scales with the pupil. The feed's cards, the
falling sheets and `own.svg`'s frames are interface, not clay, and stay flat.

**The character's parts carry meaning, so they are not mixed.** Eyes belong to
the probe alone — save distinction's opponent, a paper given eyes so the
face-off reads as two sides — and so does the sprout on its head — a stem and two leaves
that sway about the stem's root on a 3.2 s cycle, off the bob's beat. A hat
covers the sprout whole, so analysis's deerstalker shows none, lifted or on:
a sprout through the crown reads as a hole in the hat. It is drawn in front
of the eyes, its visor coming down over their tops: an eye over the brim
reads as an eye on the hat. The
person in `own.svg` is the probe's clay and shadow with no face and no sprout,
and breathes on its own 4.6 s cycle rather than the probe's bob. The out-of-it
probe is the same character dimmed, its sprout wilted and its eyes crossed. The
only thing its eyes do is pulse, the two a half beat apart. A prop is placed or
worn, never gripped: a handless probe holds nothing, and distinction's boxing
gloves are worn on no hands.

**Each track icon shows its track working, and its outline is what does the
work.** At the 64 px a table cell gives them, the only thing that survives is
the shape around the face, so they are told apart by outline — scouter,
deerstalker, a row of three pages, bulb, headband and gloves, round glasses over a
screen — and a new track needs a new outline, not a
variation on one of these. Each icon's `<style>` is the source of its
motion.

**Every track icon builds to one beat.** Something mounts over the cycle and a
single beat releases it — the flash, the fingerprint and the wide eyes it
gets, the pen ring, the glare, the
uppercut's pow, the tick — so
each icon lands a punchline rather than idling in a loop. Hues outside the
clay come only with a prop and stay on it (the scouter's green and purple,
the deerstalker's tweed, the bulb's yellow, the red of the fingerprint and
the pen ring, the headband's and gloves' red, the glasses' black, the slides'
colours and the tick's green), each light and deep of one hue. With motion off, an icon rests before its beat.

**An icon shares its track's cell, never a column of its own.** A table
column that holds only an image has no minimum width — GitHub caps every image
at `max-width: 100%` — so when the page is narrower than the table, the
browser squeezes that column first and the icons shrink to nothing. Stacked
above the track's name, the name holds the cell open.

**Animation is inlined and stays in step with the site.** A README image
carries no external stylesheet, so every motion lives in the file's own
`<style>`, and `prefers-reduced-motion` stops all of it. The character is
`site/builder/components.py`'s `mark()` redrawn: change `mark()` and these
change with it. The site's first screen dresses `mark()` in every track
icon's props — the same drawings on the same grid — so a prop changed here
is changed in its wardrobe too, and its intro replays each icon's beat, so a
beat changed here is changed there as well.

## The hero

The right half runs one 25 s cycle in two scenes, so the contrast the Why
table draws is on the first screen: the flood (0–34 %, the out-of-it probe
under falling papers, `arXiv · 50–100 A DAY`), then the reader (40–96 %, the
probe reading with its feed, `PROBE · 3–5 A WEEK`). The count lives in each
scene's label, never in a line under both: that would show the result while
the probe is still drowning. Which cards are marked follows from the
geometry, which is why the hero is generated (`build-art.py` comments carry
the constraints).

## Who writes what

`own.svg` is one row: you, the `context/` frame, the probe, and the frame of
three folders, symmetric about the two frames. The one wire is `context/` into
the probe, labelled *reads*. Nothing is drawn from the probe to its folders —
the PROBE WRITES label says it — and nothing back into `context/`, which the
agent never writes. The caption says a change comes to you as a proposal. The
frame names `P#.md`, never a count of pillars, so adding one does not date the
picture.

## Generating

`hero` and `own` are written by `build-art.py` from one source per image,
light and dark from the same markup. Edit the script, never the SVG. Before
pushing a change here: `python3 .github/assets/build-art.py --check`.
