# site/

Everything the reading site is made of — the static-site generator and its
build-time dependencies. The site publishes `tracks/analysis/<arxiv-id>.md`,
`tracks/comparison/<slug>.md` and the scouting reports `tracks/scouting/P#/<date>.md`, and
nothing else.

A paper's page carries the 요약 and 상세 tabs from its rewrite, plus 비교 when
a comparison holds it and 계보 when another paper stands on it or it on one. 탐색 (`s/<date>/`) is one
page per run, every pillar's report merged by arXiv id, and `s/` prints the
newest run with every date in a row above it. The corpus and its
contracts stay at the repo root; the rules a change here must keep are in
`site/CLAUDE.md`.

## Layout

| Path | Role |
|---|---|
| `build-site.py` | Build entry point — `--out`, `--only <id>`, `--check`, `--strict`, `--serve [--port]`, `--scout-figures` (see `--help`). A full build also writes `corpus.json` and `llms.txt` at the root and a `card.json` beside each paper page; `--only` writes none of them |
| `builder/corpus.py` | Rewrite discovery and order (by the commit that landed each rewrite), front-matter validation, pillar names, the analysis list's haystacks, and `score` — the one neighbour rule every surface ranks by |
| `builder/frontmatter.py` | The flat `---` front-matter parser rewrites and comparisons are read with — no PyYAML |
| `builder/render.py` | Markdown → HTML, the rule checks with no other home (its row in `tracks/analysis/AUTHORING.md` §5, and a comparison's fence and length rules), and the 재작성본 sibling marker |
| `builder/mdext/` | `probefence.py` (the ` ```probe-* ` fences and their schemas, the comparison fences `probe-matrix`, `probe-figs` and `probe-timeline` included), `callouts.py` (R9 GFM alerts → `co-*`), `ghmath.py` (the `` $`x`$ `` dialect) |
| `builder/primers.py` | The background cards a comparison opens on (`primer:`) — a drawing and one line each |
| `builder/glance.py` | The 요약 tab and its checks (G1–G6) |
| `builder/comparisons.py` | Comparison discovery and validation (`tracks/comparison/AUTHORING.md`) |
| `builder/events.py` | `context/EVENTS.md` read row by row for the first screen's 학회 일정, a malformed row reported as a problem |
| `builder/arxivtitles.py` | An arXiv title's inline TeX as plain text, for the titles 탐색 prints |
| `builder/scoutfigs.py` | Each written-up scouted paper's overview figure, picked from its arXiv HTML edition under `--scout-figures` and kept as `scout-figures.json` under `.site-cache/` |
| `builder/scouting.py` | Scouting run discovery — each `tracks/scouting/P#/<date>.md` and its run file `tracks/scouting/runs/<date>.md` read against `tracks/scouting/AUTHORING.md` and merged by date into one row per arXiv id |
| `builder/lineage.py`, `builder/assets/lineage.css`, `lineage.js` | 계보 — the graph read from each rewrite's `probe-lineage` rail and arXiv links, read one paper at a time for that paper's 계보 tab |
| `builder/charts.py`, `builder/assets/charts.css` | The drawn results chart (`probe-chart`) as inline SVG, and the rules it is drawn with — borrowed by `tracks/distinction/render-distinction.py`, never linked by a site page |
| `builder/pages/` | Page assembly — `home.py` the first screen at the root, `lists.py` the analysis list (`p/`), 서재 (`shelf/`), 404 and the two indexes the scripts read, `paper.py` the paper page and its tabs, `comparison.py` 비교 (`c/`), `scouting.py` 탐색 (`s/`), `common.py` what they share |
| `builder/components.py` | What every page is wrapped in and drawn with — the head, the nav, the icons, the character (`mark()`), the chips and the memo panel |
| `builder/decisions.py` | The `context/P*.md` open-questions parser behind the `D<n>` tooltips, and each pillar's introduction and question titles for the axis-chip popup |
| `builder/catalog.py` | The corpus as data for an agent, in tiers read top down — `llms.txt`, the `corpus.json` index, each paper's `p/<id>/card.json`, and its per-section Markdown under `p/<id>/s/` |
| `builder/venues.py` | Where a rewrite was accepted, for `/find-venue` and `/analyze`: `python3 site/builder/venues.py` from the repo root matches every rewrite against each venue's accepted list or program (by arXiv id or title) and the publisher's record on Crossref, and prints its arXiv record beside; `--id <id>` one rewrite, `--set <id> "<venue>" <url>` writes the pair into its front matter |
| `builder/arxiv.py` | LaTeXML extraction of an arXiv original, for the prompts: `python3 site/builder/arxiv.py <id>` from the repo root prints the section tree, figures and table captions; `--grep <regex>` the matching lines with their §, `--tables` every table as Markdown, `--section <anchor>` one section's text, `--bib` the bibliography with each arXiv id's first-version month. What arXiv served is kept under `.site-cache/arxiv/` — a versioned id for good, a bare one for 12 hours; `--fresh` downloads again |
| `builder/numcheck.py` | Every number a rewrite states, looked up in the arXiv version it records, for `/analyze` and `/proofread`: `python3 site/builder/numcheck.py <id>` prints the headline numbers (`metric:`, `probe-hub` facts) and the body numbers the original does not carry, under the version and the SHA-256 of the text it read |
| `builder/arxivsrc.py` | The LaTeX source arXiv serves, read in memory into the same `Paper` when a paper has no HTML edition — `builder.arxiv` falls back to it, so every flag above works on either |
| `builder/katex.py`, `katex-render.mjs` | Server-side math, cached by `sha256(tex\|display)` under `.site-cache/` |
| `builder/fonts.py` | Webfont subsetting — Gowun Dodum for the text, Pretendard cut to the characters Gowun lacks, JetBrains Mono for code |
| `builder/assets_out.py`, `builder/assets/` | The site's CSS and JS, minified by esbuild into the output tree, with the icons and web app manifest. Every `.css` and `.js` there ships except `charts.css` |
| `query.py` | The same records as `corpus.json` and the cards together, from a checkout and on the standard library alone — `python3 site/query.py --help` |
| `requirements.txt` | Build-time Python dependencies |

## Building locally

```bash
pip install -r site/requirements.txt
npm install --no-save --prefix site/builder \
  katex@0.16.22 esbuild@0.25.12 pretendard jetbrains-mono @expo-google-fonts/gowun-dodum@0.4.1
python3 site/build-site.py --serve        # http://127.0.0.1:8000/probe/
```

`.github/workflows/deploy-site.yml` builds pull requests with `--strict` and
deploys from `main`; the published site makes zero third-party requests and
needs no runtime Python.
