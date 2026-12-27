<div align="center">

<a href="https://jonghochoi.github.io/probe/"><picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/hero-dark.svg"><img src=".github/assets/hero.svg" width="880" alt="PROBE — Stop drowning in arXiv. PROBE marks the target. Open the reading site."></picture></a>

</div>

<br>

<details>
<summary><b>Why PROBE</b> — from the arXiv flood to your next idea</summary>
<br>

| Without PROBE | With PROBE |
|---|---|
| Skim a hundred titles, remember none | **Scouting** — a few scored papers, tied to your open questions |
| "I'll read it later" → never | **Analysis** — a Korean page you finish in a sitting |
| Three papers, the same claimed win | **Comparison** — only where they part |
| "Surely someone has tried this" | **Ideation** — the untried idea, and how to refute it |
| "Wait, isn't that my method?" | **Distinction** — your method against theirs, claim by claim |
| Slides from scratch for every talk | **Adaptation** — one rewrite as slides or audio, checked against the original |

Every rewrite starts from the arXiv original, not the abstract. Every judgement
is made against your own pillars and the questions they keep open. The reports,
rewrites and comparisons publish together, in Korean, on the reading site; the
rest stays with you.

</details>

<details>
<summary><b>How it works</b> — you own the context, the agent writes the rest</summary>
<br>

<picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/own-dark.svg"><img src=".github/assets/own.svg" width="880" alt="Who writes what: you write context/, and PROBE reads it and writes scouting/, analysis/ and comparison/. Changes to context/ come to you as proposals."></picture>

- **`context/MASTER.md`** — what cuts across pillars
- **`context/P#.md`** — one pillar's scope, anti-topics and open questions; the rewrites filed under it are what it tracks
- **`context/EVENTS.md`** — the venues you follow; `/follow` keeps their dates and `/find-venue` records where each rewrite was accepted — [setup](tracks/scouting/SETUP.md)

**Published tracks** write into the repo, and the reading site publishes them.

| Track | You run in [Claude Code](https://claude.com/claude-code) | It writes |
|:---:|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-scouting-dark.svg"><img src=".github/assets/probe-scouting.svg" height="64" alt="scouting"></picture><br><sub><b>Scouting</b></sub> | scheduled, every pillar in one run — [setup](tracks/scouting/SETUP.md) · `/scout [pillars]` | `tracks/scouting/P#/<date>.md` and `tracks/scouting/runs/<date>.md` — [format](tracks/scouting/AUTHORING.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-analysis-dark.svg"><img src=".github/assets/probe-analysis.svg" height="64" alt="analysis — a detective reads until a fingerprint turns up, and its eyes go wide"></picture><br><sub><b>Analysis</b></sub> | `/analyze <arXiv id>`, then `/proofread <id>` for looped passes against the original and its code | `tracks/analysis/<id>.md` — [format](tracks/analysis/AUTHORING.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-comparison-dark.svg"><img src=".github/assets/probe-comparison.svg" height="64" alt="comparison — eyes dart between three papers until a red ring circles where they differ"></picture><br><sub><b>Comparison</b></sub> | `/compare <id> <id> [<id>]` | `tracks/comparison/<slug>.md` — [format](tracks/comparison/AUTHORING.md) |

**Private tracks** write nothing to the repo — what they make stays with you.

| Track | You run in [Claude Code](https://claude.com/claude-code) | It writes |
|:---:|---|---|
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-ideation-dark.svg"><img src=".github/assets/probe-ideation.svg" height="64" alt="ideation"></picture><br><sub><b>Ideation</b></sub> | `/ideate [<id \| alias \| topic>]` or `/ideate <id> <id> [<id>]` | a chat answer, and a private page you answer on |
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-distinction-dark.svg"><img src=".github/assets/probe-distinction.svg" height="64" alt="distinction — gloved up, it squares off with a paper that stares back until an uppercut sends it spinning"></picture><br><sub><b>Distinction</b></sub> | `/distinguish [<id \| alias> \| --all]`, beside your codebase — [setup](tracks/distinction/SETUP.md) | your papers set against your own method — [format](tracks/distinction/AUTHORING.md) |
| <picture><source media="(prefers-color-scheme: dark)" srcset=".github/assets/probe-adaptation-dark.svg"><img src=".github/assets/probe-adaptation.svg" height="64" alt="adaptation — in round glasses, it watches one rewrite turn into slides, audio and a mind map until a tick checks it"></picture><br><sub><b>Adaptation</b></sub> | `/adapt <id> [kinds]` with NotebookLM — [setup](tracks/adaptation/SETUP.md) | slides, audio or a mind map of one rewrite — [format](tracks/adaptation/AUTHORING.md) |

</details>

<details>
<summary><b>Ground rules</b> — what to know before you automate</summary>
<br>

- **Start by hand.** One report, reviewed ruthlessly, *then* the schedule.
- **You name the papers.** A report never feeds `tracks/analysis/` on its own.
- **No arXiv original, no rewrite.** The HTML edition, else the LaTeX source — never the abstract.
- **The rewrite comes first.** `/compare` reads what `/analyze` wrote.

</details>
