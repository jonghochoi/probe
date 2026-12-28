# site/CLAUDE.md

Rules for the reading site's generator. `site/README.md` maps what is in the
folder and how to build it locally. This file is only the invariants a change
here must not break.
Repo-wide rules are in the root `CLAUDE.md`.

## The build implements contracts it does not own

`tracks/analysis/AUTHORING.md` and `tracks/comparison/AUTHORING.md` are the rules, and
this folder enforces them. A new rule is written into the contract
first and checked here second — a rule that exists only in `builder/` is a rule
no author can read. The same holds in reverse: what the build refuses, the
contract must say.

## Invariants

**Only `tracks/analysis/`, `tracks/comparison/` and `tracks/scouting/` publish.**
Nothing else in the repo reaches the site — `context/` is not a published
surface beyond the title and pillar a `D#` card prints, the dates of
`context/EVENTS.md`, which the first screen counts down to, and what an axis
chip's popup prints: each pillar's optional introduction and the titles of
its open questions. The popup's scouting seeds are not `context/` — they are
`builder/corpus.py`'s `tracked()` over the rewrites' `pillars:`, the one
reading `site/query.py tracked` and the scouting run share. A partial build
(`--only`) prints none, since a subset's newest rewrites are not the pillar's.

**A scouting report is read, never rewritten.** `builder/scouting.py` reads
each paper's scores off the score line under its header line, and a paper
section without one is reported. A report is the record of a run, so the
build never asks one to be rewritten. The page merges by arXiv id and orders
by the scores without printing one.

**Generated HTML is never committed.** `deploy-site.yml` builds it fresh, and a
local build goes to `--out` and stays there.

**`D#` and `context/` material never reach the 요약.** `builder/glance.py`
refuses them, because that surface is what a reader lands on and it argues from
the paper alone.

**A comparison naming a paper with no rewrite is not published.**
`builder/comparisons.py` holds that line: every paper's own detail stays on its
own page, and the comparison links out.

**A list page opens on its list.** 탐색, 분석, 비교 and 서재 carry no
masthead: the nav names the destination — the marked link, or on a phone the
word beside the wordmark — and `components.page_name()` prints it once more as
an `h1` for a screen reader. The poster card heads only a page that says
something of its own there, a paper's or a comparison's.

**One rail runs across the three lists.** 분석 and 비교 stand their axis tabs
on it and 탐색 hangs its run dates from it, and it stays at one height,
thickness and color between them: `--rail-y`, `--rail-h` and `--rail` in
`site.css` place it, and a bar's own height never does. A month is named once,
where its dates begin.

**계보 is read, never written.** `builder/lineage.py` draws only what the
rewrites already say — a `probe-lineage` rail entry and an arXiv link in the
prose — so no file exists to keep in step with the corpus. It is a tab of a
paper's page — what that paper stands on and what stands on it — and nothing
else: there is no page of the whole graph, no list of the papers the corpus
has not rewritten and no ranking of what to read. A partial build (`--only`)
prints none, since a corner of the corpus shows every paper's ancestors as
missing.

**Reader state never reaches the build.** 즐겨찾기, the 읽음 mark, 책갈피, memos,
형광펜 marks, view and theme settings and what the first screen's mascot has
announced live in the browser's `localStorage` (or `sessionStorage`). Each key
is owned by its `assets/*.js` file. Marks are set by the reader and never
inferred: neither opening a page nor scrolling to its end is evidence it was
read.

**The article frame is the stylesheet's.** What `tracks/analysis/AUTHORING.md` R12
forbids an author to write, `builder/assets/site.css` keeps:

- No card, row or line carries a colored left edge. A callout is keyed by its
  label's color and a tint of it in the wash and the even frame. A term panel
  and a quiz are plain framed cards. A card in a multi-card grid
  (`probe-split`) is keyed by its heading color. A row under the pointer takes
  a ground. An annotation bound to what it sits beside (`probe-eq`'s reading
  line) is muted text.
- Every component owns its internal spacing. Body paragraph and list margins
  apply only to the article flow, a callout body and a `::: details` body.
- A `###` section keeps its `id` (contents, scroll-spy and memo anchor resolve
  against it) but prints no `#` anchor glyph — `builder/render.py` never emits
  one, so the stylesheet has none to hide.
- Never `display:block` on an inline tag: `.X b{display:block}` catches body
  emphasis and breaks the line at every `<b>`. Titles get their own class, or
  a `>` child combinator.

**The interface says a thing once, plainly.** These hold on every page:

- A heading is its noun. No grey line beside it explains the word, and no
  helper sentence restates what a control already shows. Copy names the thing
  rather than selling it.
- A badge marks an exception — a near deadline, 새 갈래, 게시됨. What every row
  has (a rank, a count, the hardware evidence) is plain text, and an ordinary
  or zero state prints nothing. The `P#` chip is not a badge but a control: it
  opens its axis.
- A press on a row of the analysis list brings its card and never leaves the
  page. The arrow at the end of the row the reader is on opens the paper, and
  so does Enter. The card itself opens nothing but its figure, its links and
  its comparisons. With no script the title link, which covers the row
  (`::after`), opens the paper.
- No dialog opens over a dialog. A chip inside one is a plain label, and the
  ⌘K palette's `probe:palette-open` event closes whatever dialog is open — a
  new dialog listens for it.
- Nothing moves once painted: the body face is preloaded, a figure holds its
  box before it arrives, and a state that comes and goes keeps its slot.

**A browser with no script loses only the extras.** Every control removes
itself rather than sitting inert, the analysis list falls back to a table with
each paper's tagline and links, and 비교's card drawer falls back to a grid of
the same cards.

**The analysis list carries no search text.** Everything a query can match is
`assets/haystack.js`, several times the page's weight, so `filter.js` loads it
only when the address carries a query (`#q=`).

**A webfont carries only what it paints.** `--ko` falls from Gowun Dodum to
Pretendard one cluster at a time, so `builder/fonts.py` cuts Pretendard to the
characters Gowun lacks, so a rule naming Pretendard first would find it empty.

**One query is read by one rule.** `assets/match.js` is what both the analysis
list (a `#q=` address) and the ⌘K palette ask their question with. Two
surfaces answering the same query differently is a bug, not two behaviours.

**A resource-link kind is defined twice.** The header's resource links come
from a rewrite's `links:`. Adding or renaming a kind changes `LINK_KINDS` in
`builder/corpus.py` and `SRC_MARKS` in `builder/components.py` together, plus
the six-kind list in `tracks/analysis/AUTHORING.md` R10.

**`components.mark()` has copies.** The README's hero, track icons and
who-writes-what picture redraw it with their animation inlined
(`.github/assets/CLAUDE.md`), and `builder/assets/og.png` carries it. Change the mark
here and bring all of those into step. `favicon.svg` is not a copy but a
close-up portrait of the same character in the deerstalker.
`favicon-32.png`, `apple-touch-icon.png`, `icon-192.png` and `icon-512.png`
are drawn from it, and `icon-maskable.svg` redraws it with room to crop, for
`icon-maskable-512.png`: a change to the clay, the hat or the loupe reaches
all of them too. The first screen draws it with
`wardrobe=True`, whose props and intro beats are the README track icons'
drawings: a prop or beat changed in a track icon is changed in the wardrobe
too (`home.js`, `components.py`).

**Four modules serve the prompts as well as the build.** `builder/arxiv.py`
(its flags: `--help`) reads a paper's HTML edition, falling back to
`builder/arxivsrc.py` for the LaTeX source, and raises `Unavailable` only when
there is neither — `/analyze`'s stop condition — and
`builder/mdext/probefence.py` owns the ` ```probe-* ` fences. All three are
called by hand from a run, so keep them importable without the rest of the
build. The build's one use of `arxiv.py` is `builder/scoutfigs.py`.

The fourth, `builder/venues.py`, serves `/find-venue` and `/analyze` — it reads the
venues' accepted lists, the publisher records and arXiv records, and
`--set` writes the `venue:`/`venue_source:` pair. It runs from the repo root on the standard
library, and the build imports only its `VENUE_RE`, the shape it checks
`venue:` against. The build never fetches a list.

`arxiv.py` keeps every edition it reads under `.site-cache/arxiv/` — a
versioned id for good, a bare one for 12 hours — which is also where
`--scout-figures` leaves the pages it fetched. A stub page or a failed fetch
is never kept. `builder/numcheck.py` serves the prompts alone:
it reads the original through `arxiv.py` and the rewrite through
`frontmatter.py`, prints, and never edits a rewrite, so keep it on the standard
library too. `builder/draftcheck.py` is the same kind of tool for wording, and
it reads its calques from the R16 table of `tracks/analysis/AUTHORING.md`, so
a word joins the check by joining the table.

**The distinction track draws with four pieces of this folder.**
`tracks/distinction/render-distinction.py` draws the private versus notes, reports
and code notes with `builder/charts.py` and `assets/charts.css`, which exist
for it alone and no site page links, and with `builder/decisions.py` and the
`:root` blocks of `assets/site.css`, which it shares with the site. It runs on
the standard library and its pages never reach the site, so keep those two
modules free of a third-party import at module scope.

**The build reaches the network only when asked.** `--scout-figures` fetches
the arXiv HTML of each written-up scouted paper to pick its overview figure,
and every answer stays in `scout-figures.json` under `.site-cache/`. Without
the flag the build prints what its cache holds: a paper it lacks shows no
figure. A paper arXiv cannot reach is not remembered, so the next fetch asks
again.

**`corpus.json` carries front matter and relations, never bodies.** It exists
to fit one context window beside an agent's question, so a record points at the
raw Markdown rather than holding it, and the build refuses the file past
`catalog.CORPUS_JSON_BUDGET`. It is the first of the tiers `catalog.tiers` cuts
`catalog.records` into: the per-paper prose (`catalog.CARD_FIELDS` — summary,
keywords, neighbours, asks) goes to `p/<id>/card.json`, and every URL is a template
on the root, so the index grows by about a kilobyte a paper. Past the budget, a
field moves down a tier. The budget does not move. From `context/` it carries
only what the pages already print in a `D#` card — the code, its pillar and
its title. Relations stay one kind per field. Only `neighbours` is a score, and
it is `corpus.score`, the rule the page's own neighbour row ranks by.

**Section files are the page's own headings, never a second parser.** A full
build writes each rewrite's H3s as `p/<id>/s/<anchor>.md` with
`p/<id>/sections.json` beside the page, cut by `catalog.section_files` and
named by the anchors `DocRenderer` gives the page. No reader surface links
them. The page stays one page.

**`query.py` runs with the standard library.** An agent in a checkout has not
run `pip install`, so `query.py` and every `builder/` module it imports —
`catalog`, `corpus`, `comparisons`, `decisions` and theirs —
keep a third-party import out of module scope, and no subcommand touches the
network.

**The pillar set is hard-coded, not read.** `PILLAR_NAMES` and `PILLAR_GLOSS`
in `builder/corpus.py` (the build refuses to start when the two disagree) and
the `--p<n>` tokens in the CSS each carry it, and so does each pillar's icon,
`builder/assets/pillar-p<n>.svg`, with its `--pic` line in `home.css`. Adding a
pillar walks the checklist in `context/SETUP.md` §5.

**A pillar's icon is one object in the character's clay, in the two places
that introduce an axis**: the first screen's list and the popup an axis chip
opens. Everywhere else an axis is its tinted chip. An icon follows
`.github/assets/CLAUDE.md`'s drawing rules — light from the upper left, a
white sheen, an underside, no hairline outline, no eyes and no sprout — and
shows what the pillar is about. Its `viewBox` is 96×96 and centred on what is
drawn, since the row aligns the box: an off-centre drawing sits crooked. The
code always stands beside it.

**Each icon plays its own beat, one icon at a time.** The motion is the
pillar's subject at work — a scan turns the data glove into the robot's hand,
the platters land one by one, the cassette rewinds — so a new icon gets a beat
of its own, not a borrowed one. It lives in the file's own `<style>`, under
`prefers-reduced-motion: no-preference`, and plays once, in 3.2 s, under the
file's `#go` address (`svg:target`). `home.js` keeps the order: once the list
is in view and the intro gone it gives the icons their turns down the list,
and an icon under the mouse plays at once while the round waits. Each take
loads the file under a new address, since a browser never rewinds an image it
already holds. The popup (`pillar.js`) loops its icon's scene while the card
is open, so a scene ends on the frame it starts from, and the list's round
waits.
Outside its beat an icon rests as a finished still: a part that exists only in
motion is class `o`, hidden at rest. The `viewBox` clips, so a part crosses its
edge only to enter or leave the scene.

## What each build command sees

`python3 site/build-site.py --check --strict` stops after discovery and writes
nothing: front matter, the 요약 fences, a comparison's sources and fork and the
`corpus.json` budget. The rewrite body rules in
`render.py`, a comparison's fence and length rules, KaTeX and the asset
pipeline run only while pages render, so the full build —
`python3 site/build-site.py --strict --out /tmp/probe-check` — is the one that
sees them. The rest of the checks are in the root `CLAUDE.md`.

## Where each contract rule is checked

A row names the contract rule and the module that fails the strict build on
it. A rule moved between modules moves its row.

`tracks/analysis/AUTHORING.md`:

| Rule | Enforced by |
|---|---|
| Front matter required keys, `proofread:` a count or `none` (§1), `analysis_of` == file name, `tagline` not echoing the title, `alias:` and `metric:` within their widths (§1), `asks:` lines in shape, naming live questions, and earning each filed pillar (§1), `appendix:` present (R15), the `::: glance` container present (§4) | `site/builder/corpus.py` |
| `figures:` ↔ every `probe-figure` and `probe-hub` figure id across both surfaces, and every 요약 figure id declared by a body `probe-figure` (R6, G3) | `site/builder/corpus.py` |
| `###` keyword line (R2), planted-context component (R5), one quiz per section (R11), term anchor ↔ definition pairing (R4), code fence without a caption (R8), raw HTML published as text (R13), unclosed `**` (§3-2), math published as literal text and notation outside math (§3-1) | `site/builder/render.py` |
| `probe-*` fence schemas — term, eq, figure, flow (incl. its required `why`, the nine-row ceiling, `loop.to` resolving to one earlier step and the `lanes` · `loop` · `hot` limits, R6), lineage, scale, split (at most one `us`), parts (all-or-none `state`, four-state ceiling, R5) | `site/builder/mdext/probefence.py` |
| GFM alert → `co-*` role mapping and the 400-character body ceiling (R9) | `site/builder/mdext/callouts.py` |
| The three accepted math forms (§3-1) | `site/builder/mdext/ghmath.py` |
| Characters the code font cannot cover (R8) | `site/builder/fonts.py` |
| The vendored KaTeX stylesheet keeping its faces — without it every formula publishes in the body font | `site/builder/assets_out.py` |
| 요약's spine — hub, narrative, rail (G2). `probe-hub` / `probe-rail` payload shapes (G3, G5). Narrative length band, its list ban and its four move tags in order (G4) | `site/builder/glance.py` |
| A `D#` token or a `context/…md` path inside `::: glance` (G6) | `site/builder/glance.py` |

`tracks/comparison/AUTHORING.md`:

| Rule | Enforced by |
|---|---|
| A compared paper with no rewrite (§1) — **not published**. `compares` count and duplicates. `sources` present, parallel and in step. `stances` present, parallel and within its width. `common` present and within its. `title` / `tagline` / `summary`. `generated` format. The file name is a slug | `site/builder/comparisons.py` |
| `problem` and `plain` within their widths, `plain` parallel to `compares` and free of Latin script and math (§2-1) | `site/builder/comparisons.py` |
| `probe-matrix` payload — axis count, `k`, a cell per paper, `of` known and unique, `v` present, and a typed axis's own keys (§3-1) | `site/builder/mdext/probefence.py` |
| `probe-figs` payload — `q`, a figure from at least two papers, `fig` declared by that paper's rewrite, `look` within its width (§3-2) | `site/builder/mdext/probefence.py` |
| `primer` — each id a card that exists, none named twice (§2-1) | `site/builder/comparisons.py` |
| `probe-flow` `marks` and `blind` — compared papers only, each within its width, never both on one step (§3-3). `probe-timeline` payload — `span`, `unit`, `why`, values on the ruler, a row per paper at most once, a span's `style` and `level`, `cut_label` with `cuts` (§3-4) | `site/builder/mdext/probefence.py` |
| At least one `probe-matrix`, the length ceiling, an unavailable fence in a comparison, `probe-matrix` in a rewrite (§2-4, §2-5) | `site/builder/render.py` |
| Term anchor ↔ definition pairing, unclosed `**`, math published as literal text (R4, §2-7) | `site/builder/render.py`, shared with `tracks/analysis/` |
| Every `D#` cited exists in a pillar's Open Questions | `.github/linters/check-decision-refs.py` |
