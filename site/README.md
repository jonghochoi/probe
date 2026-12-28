# site/

The generator that turns the published tracks into the reading site. What it
publishes and the rules a change here must keep are in `site/CLAUDE.md`.

## Layout

A row marked CLI is run from the repo root, and `--help` lists its flags.

| Path | Role |
|---|---|
| `build-site.py` | Build entry point — flags in `--help`. A full build also writes `corpus.json`, `llms.txt` and each paper's `card.json`. `--only` writes none of them |
| `builder/corpus.py` | Rewrite discovery and order, front-matter validation, pillar names, the analysis list's haystacks, and `score` — the neighbour rule |
| `builder/frontmatter.py` | The flat `---` front-matter parser rewrites and comparisons are read with — no PyYAML |
| `builder/render.py` | Markdown → HTML, the body rule checks with no other home, and the 재작성본 sibling marker |
| `builder/mdext/` | `probefence.py` (the ` ```probe-* ` fences and their schemas), `callouts.py` (GFM alerts → `co-*`), `ghmath.py` (the `` $`x`$ `` dialect) |
| `builder/primers.py` | The background cards a comparison opens on (`primer:`) — a drawing and one line each |
| `builder/glance.py` | The 요약 tab and its checks |
| `builder/comparisons.py` | Comparison discovery and validation |
| `builder/events.py` | `context/EVENTS.md` read for the first screen's 학회 일정 |
| `builder/arxivtitles.py` | An arXiv title's inline TeX as plain text, for the titles 탐색 prints |
| `builder/scoutfigs.py` | Each written-up scouted paper's overview figure, fetched under `--scout-figures` |
| `builder/scouting.py` | Scouting run discovery — every pillar's report and the run file, merged by date into one row per arXiv id |
| `builder/lineage.py`, `builder/assets/lineage.css`, `lineage.js` | 계보 — the graph read from the rewrites, drawn one paper at a time |
| `builder/charts.py`, `builder/assets/charts.css` | The results chart (`probe-chart`) as inline SVG, for `tracks/distinction/render-distinction.py` |
| `builder/pages/` | Page assembly — `home.py` the first screen, `lists.py` the analysis list (`p/`), 서재 (`shelf/`), 404 and the scripts' two indexes, `paper.py` the paper page and its tabs, `comparison.py` 비교 (`c/`), `scouting.py` 탐색 (`s/`), `common.py` what they share |
| `builder/components.py` | What pages are drawn with — the head, the nav, the icons, the character (`mark()`), the chips and the memo panel |
| `builder/decisions.py` | The `context/P*.md` parser behind the `D<n>` tooltips and the axis-chip popup |
| `builder/catalog.py` | The corpus as data for an agent — `llms.txt`, `corpus.json`, and each paper's `card.json` and per-section Markdown |
| `builder/venues.py` | CLI — where each rewrite was accepted, for `/find-venue` and `/analyze` |
| `builder/arxiv.py` | CLI — an arXiv original's sections, figures, tables and bibliography, for the prompts |
| `builder/numcheck.py` | CLI — the numbers in a rewrite its original does not carry, for `/analyze` and `/proofread` |
| `builder/draftcheck.py` | CLI — a rewrite's calques, late term anchors and sentences to reread, for `/analyze` and `/proofread` |
| `builder/arxivsrc.py` | The LaTeX source `arxiv.py` falls back to when a paper has no HTML edition |
| `builder/katex.py`, `katex-render.mjs` | Server-side math, cached under `.site-cache/` |
| `builder/fonts.py` | Webfont subsetting — Gowun Dodum, Pretendard and JetBrains Mono |
| `builder/assets_out.py`, `builder/assets/` | The site's CSS, JS, icons and web app manifest, minified by esbuild into the output tree |
| `query.py` | The `corpus.json` and card records from a checkout, on the standard library alone |
| `requirements.txt` | Build-time Python dependencies |

## Building locally

```bash
pip install -r site/requirements.txt
npm install --no-save --prefix site/builder \
  katex@0.16.22 esbuild@0.25.12 pretendard jetbrains-mono @expo-google-fonts/gowun-dodum@0.4.1
python3 site/build-site.py --serve        # http://127.0.0.1:8000/probe/
```

`.github/workflows/deploy-site.yml` builds pull requests and deploys from
`main`. The published site is static and makes no third-party request.
