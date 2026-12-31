# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

PROBE is a research-scouting agent for dexterous manipulation. A human owns
the research context in `context/`. Agent tracks read it and write Korean
output into `tracks/scouting/`, `tracks/analysis/` and `tracks/comparison/`,
which the reading site publishes. Those three are the **published tracks**.
The **private tracks** — `/ideate`, `/distinguish` (`tracks/distinction/`) and
`/adapt` (`tracks/adaptation/`) — write nothing to the repo, and their folders
here hold only the contract, the operator guide and the tools. `README.md`
carries the motivation and which track does what. This file is the contributor
reference for **commits, document style and the local checks**.

## Where the rules live

A rule that binds one folder lives in that folder's `CLAUDE.md`. Output
format is one contract per track, its `AUTHORING.md`, never restated in a
prompt. A prompt owns its procedure. An operator guide is its track's
`SETUP.md`. A folder's `README.md` maps what is in it and states no rules.
One fact lives in one place — a second copy is the one that goes stale.

## Repository map

The canonical path index, one line per path.

| Path | Owner | Role |
|---|---|---|
| `README.md` | human | Front door — motivation, the pipeline, which track to run for what |
| `context/MASTER.md` | human | Global anchor — cross-cutting content only |
| `context/P<n>.md` | human | One per pillar — Scope, Anti-topics, Open Questions |
| `context/EVENTS.md` | human · `/follow` | Venues followed and their dates, which the site counts down to |
| `context/_TEMPLATE.md` | human | The skeleton a new pillar is copied from |
| `context/CLAUDE.md` | human | Rules for `context/` — the read-only boundary and who owns what |
| `context/SETUP.md` | human | Operator guide for writing a pillar file and adding a pillar |
| `tracks/scouting/` | agent | One run per date — `P#/YYYY-MM-DD.md` per pillar and `runs/YYYY-MM-DD.md`, filling `tracks/scouting/templates/` |
| `tracks/scouting/AUTHORING.md` | human | Format contract for scouting reports |
| `tracks/scouting/SETUP.md` | human | Operator guide for the scheduled routines — scouting, follow (§5), venue (§6) |
| `tracks/scouting/s2-get.sh` | human | The gate every Semantic Scholar call goes through, and the tally of a run's calls |
| `tracks/scouting/ax-search.sh` | human | The one alphaXiv search a scouting run makes — recent papers that name a seed, or that sit closest to a sentence |
| `tracks/scouting/slot.py` | human | The 🌱 slot of a run date, read from `context/MASTER.md` §5 |
| `tracks/analysis/` | agent | One `<arxiv-id>.md` Korean rewrite per paper, from `/analyze` |
| `tracks/analysis/AUTHORING.md` | human | Format contract for `tracks/analysis/<id>.md` |
| `tracks/comparison/` | agent | One `<slug>.md` per comparison, from `/compare` |
| `tracks/comparison/AUTHORING.md` | human | Format contract for `tracks/comparison/<slug>.md` |
| `tracks/distinction/AUTHORING.md` | human | Format contract for what `/distinguish` writes into the operator's **private folder** |
| `tracks/distinction/SETUP.md` | human | Operator guide for the private folder and the local routine |
| `tracks/distinction/templates/` | human | `BASKET.md` and `MY-METHOD.md` skeletons |
| `tracks/distinction/render-distinction.py` | human | Draws each private document as a standalone HTML page beside it |
| `tracks/distinction/run-distinguish.sh` | human | What the local scheduler calls — pulls `main`, runs `/distinguish` headless |
| `tracks/adaptation/AUTHORING.md` | human | Format contract for the kits `/adapt` writes **outside this repo** |
| `tracks/adaptation/SETUP.md` | human | Operator guide for `/adapt` — the account, the CLI, the folder |
| `.claude/prompts/**` | human | The agent prompts — one per command, named for it (`scout.txt`). A file serving one command opens on that command's name (`scout-pillar.txt`, `distinguish-code.txt`, `ideate-page.html`), and one that several share opens on the verb of what it does (`push-main.txt`) |
| `.claude/commands/**` | human | Slash-command wrappers pointing each command at its prompt |
| `.claude/settings.json` | human | The edit allowlist the agent tracks write under, and the hook run after each edit |
| `.claude/hooks/lint-on-edit.py` | human | That hook — runs the lints the Local checks table names for the edited file and hands a failure back with the edit |
| `.claude/prompts/ideate-page.html` | human | The page skeleton `/ideate` fills — its slots' comments are the page format |
| `.claude/vendor/html-plan/` | human | The runtime that packs `/ideate`'s page. Folder map: `.claude/vendor/html-plan/README.md` |
| `.github/assets/` | human | The README images and `build-art.py`. Rules: `.github/assets/CLAUDE.md` |
| `site/` | human | The reading site's generator and `site/query.py`. Folder map: `site/README.md`. Rules: `site/CLAUDE.md` |
| `.github/linters/` | human | One gate per rule set — each script's docstring says what it checks — over the shared `lintlib.py` |
| `.github/workflows/` | human | `lint.yml` — every lint on PRs, `check-scouting-format` and `check-decision-refs` also on `push` to `main` — and the site's build and deploy |

## Commit message style

```
<type>(<scope>): <imperative verb> <description>
<type>: <imperative verb> <description>      # repo-wide change
```

- `<type>` — `feat`, `fix`, `refactor`, `docs`, `chore`, `style`, `deps`.
- `<scope>` — the folder or track touched: `site`, `scouting`, `analysis`,
  `comparison`, `distinction`, `adaptation`, `context`, `prompts`, `assets`,
  `linters`, `ci`, `config`. A track's scope covers its contract and its
  documents, and the build code that publishes them is `site`.
- The description opens on an imperative verb (`add`, `drop`, `move`,
  `tighten`, `restore` …), lowercase, no trailing period, ≲ 72 characters
  with the prefix, and no `(#NN)` — PROBE rebase-merges, so every subject
  lands on `main` as written.
- English, subject and body, even about Korean content.
- `python3 .github/linters/check-commit-style.py` checks the subject.

```
feat(site): add callout, tagline and parts-state rules
docs: codify the body H1 as the rewrite's thesis line
```

The bare `scout:`, `analysis:`, `compare:`, `events:` and `venues:` prefixes
belong to the routines and commands that generate them — each prompt states
its own format — and are never used for a hand-written commit.

**Body** — required when a commit touches more than one area. A blank line
after the subject, wrapped at ~72 columns, the *why* first in one short
paragraph, then the *what* as `-` bullets (or a path line ending in `:` with
its bullets under it). Em dash `—` between a label and its explanation,
backticks around paths, identifiers, flags and commands.

## Local checks

CI runs each of these on the PR except `build-art.py --check`, the
`render-distinction.py` draw, `numcheck.py`, `draftcheck.py` and the
distinction and adaptation lints. Run the ones your change touches before pushing. In a
Claude Code session the hook `.claude/hooks/lint-on-edit.py` already runs the
per-file ones after each edit — `commands()` there maps path to lint — so a
failure shows beside the edit. It runs the site check on a rewrite only, and
skips it silently when `site/requirements.txt` is not installed, as in a fresh
cloud container. For a comparison or `site/` it never runs. That check, the
full build and the commit-subject lint stay yours to run.

| Change touches | Command |
|---|---|
| any `CLAUDE.md`, `README.md`, `SETUP.md` or `context/` file | `python3 .github/linters/check-doc-links.py` |
| `tracks/analysis/`, `tracks/scouting/`, `tracks/comparison/`, `context/` | `python3 .github/linters/check-decision-refs.py` |
| a rewrite's numbers, `site/builder/numcheck.py` | `python3 -I -S site/builder/numcheck.py <id>` — every number the recorded arXiv version does not carry. It reads the original, from `.site-cache/arxiv/` or the network |
| a rewrite's wording, the R16 table of `tracks/analysis/AUTHORING.md`, `site/builder/draftcheck.py` | `python3 -I -S site/builder/draftcheck.py <id>` — calques, late term anchors and the sentences R17 asks to reread |
| `context/`, any `CLAUDE.md`, `README.md` or `SETUP.md` | `python3 .github/linters/check-context-consistency.py` |
| `tracks/scouting/` | `python3 .github/linters/check-scouting-format.py` |
| `.claude/commands/` | `python3 .github/linters/check-command-frontmatter.py` |
| anything (every commit subject lands as written) | `git log --format=%s main..HEAD \| python3 .github/linters/check-commit-style.py -` |
| `tracks/analysis/`, `tracks/comparison/`, `tracks/scouting/` or `site/` | `python3 site/build-site.py --check --strict`, then `python3 site/build-site.py --strict --out /tmp/probe-check` — what each sees: `site/CLAUDE.md` |
| the private folder `/distinguish` writes | `python3 .github/linters/check-distinction-format.py` with `PROBE_PRIVATE_DIR` set |
| the folder `/adapt` writes | `python3 .github/linters/check-adaptation-format.py` with `PROBE_ADAPT_DIR` set |
| `tracks/distinction/render-distinction.py`, `site/builder/charts.py`, `site/builder/decisions.py`, `site.css` tokens or `charts.css` | `python3 -I -S tracks/distinction/render-distinction.py <a versus note, report or code note> -o <scratch>.html` |
| `site/query.py`, `site/builder/catalog.py` | `python3 -I -S site/query.py catalog >/dev/null` |
| `.github/assets/build-art.py` | `python3 .github/assets/build-art.py --check` |

`-I -S` proves the standard library suffices. The site build's dependencies
are in `site/README.md` — `--check` needs only the pip ones, the full build
the npm ones too. It orders the corpus by git history, so on a shallow clone
`--strict` fails until `git fetch --unshallow`.

## Delegating mechanical edits

The judgement stays in the session — the cause, the rule, the transformation,
the review. An edit that follows mechanically from a stated rule across many
files goes to subagents on a smaller model, each with its share of the files,
the rule with examples, and the command that shows its share done. A
subagent never commits: the session reads the combined diff and runs the
local checks first.

## Document style

**Contributor docs** — every `CLAUDE.md`, `SETUP.md`, `AUTHORING.md` and
folder README — are reference docs: no emoji, one H1 (a folder README's is the
folder name, `# site/`), numbered headers (`## N.`, `### N-M.`) allowed,
backticks around paths and identifiers, and an em dash `—` (U+2014) — never
` - ` — joining a label to its explanation.

**No semicolon joins two sentences**, in English or Korean. End the first with
a period, or cut one of them.

**`README.md`** is the one narrative doc: the `.github/assets/hero.svg` `<picture>`
pair stands where an H1 would, and every section below it is a `<details>`
whose `<summary>` is a bold name, an em dash and one line.

**Language.** Agent outputs — `tracks/analysis/`, `tracks/comparison/`,
`tracks/scouting/` and the templates those folders ship — are Korean.
Contributor docs and `README.md` are English. No `_KO` / `_EN` suffix.

## Comments and history

**Code carries no comment by default.** The code is what a reader, model or
human, reads, and a comment beside it drifts unnoticed. The one that earns its line states what
the code cannot show and an edit would silently break: an external constraint
(a browser bug, a library or file-format quirk) or a coupling nothing
enforces. One line, two at most, stating the fact. A docstring is held to the
same bar, but a linter's module docstring naming its checks, and one `--help`
prints, stay. The reason for a design goes in the commit body.

**Guides, contracts and prompts describe what the repo is now.** When a
requirement changes, the text that stated it is rewritten, not annotated — no
"X used to be Y", "renamed from", "kept for now" or incident logs. The change
lives in `git log`. Dead code and dead rules are deleted, not commented out.

## When adding a new doc

- [ ] **Place it** in one of the kinds "Where the rules live" names. A doc
      that fits none belongs in one of them, not in a new file.
- [ ] **Add a row to the Repository map.**
- [ ] **Run `python3 .github/linters/check-doc-links.py`** — it resolves the paths in
      every `CLAUDE.md`, `README.md`, `SETUP.md` and `context/` file. Pass a
      prompt or an `AUTHORING.md` as an argument to scan it too.
