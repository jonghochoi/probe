# Distinction Routine Setup

Running `/distinguish` on the machine that holds the codebase — by hand first,
then on a schedule. It runs **locally** and pushes nothing, because what it
reads and writes must not be in a repository
(`tracks/distinction/AUTHORING.md` §1).

| | Distinction routine |
|---|---|
| **Where** | A Linux machine with the codebase on disk |
| **Durable asset** | `.claude/prompts/distinguish.txt` and `tracks/distinction/run-distinguish.sh` in the checkout. The schedule pulls first, so a merged change to either reaches the next run |
| **Reads** | The checkout (`context/`, `tracks/analysis/` through `site/query.py`) and the private folder (§2) |
| **Writes** | The private folder only. No commit, no PR, no site |

## 1. Prerequisites

| Item | Note |
|---|---|
| Claude Code CLI on the machine, logged in | `claude -p "say ok"` answers without a prompt |
| `python3` | `site/query.py` and the lint are standard library only |
| A checkout of this repository | `/distinguish` runs from its root |
| The codebase | On the same disk, at a path the private folder points at (§2-4) |

## 2. The private folder

One folder **outside the checkout** — `~/probe-private` in every example here
— named by the environment variable `PROBE_PRIVATE_DIR`. Inside the checkout
it would be one `git add -A` away from the public remote.

```
$PROBE_PRIVATE_DIR/
  BASKET.md        the basket                        human-written     §2-1
  MY-METHOD.md     the method card                   human-written     §2-2
  CODEMAP.md       the code digest                   codemap.sh writes §2-3
  codemap.sh       the operator's digest script      human-written     §2-3
  code -> …        symlink to the codebase           or `code:` in MY-METHOD.md §2-4
  versus/          <arxiv-id>--<alias>.md and .html  the routine writes
                   <id>--<alias>--<scope>.md, .html  `--code` writes
  scoreboard.md    claims × papers                   the routine writes
  runs/            YYYY-MM-DD.md and .html per run   the routine writes
  .scratch/        the run's working files           the routine writes
```

`BASKET.md` and `MY-METHOD.md` start from the skeletons in
`tracks/distinction/templates/`. Both are read-only to the routine: a change
it wants arrives under 제안 in the run's report.

### 2-1. `BASKET.md`

One table, one paper per row.

| Column | Values |
|---|---|
| `arXiv` | the bare id, `YYMM.NNNNN`. The versus note is written only once `tracks/analysis/<id>.md` exists in the checkout — `/analyze` it first |
| `alias` | the rewrite's `alias:` where it has one, else a codename of your own |
| `role` | `baseline` it goes in the experiment table · `nearest` the closest prior work · `threat` it could take a claim · `donor` a mechanism to borrow |
| `claims` | the `C#` codes from `MY-METHOD.md` §1 this paper bears on, comma-separated. Empty is allowed and is what the routine asks about first |
| `status` | `active` read every run · `parked` kept, not read · `graduated` carried into the paper, kept for the record |
| `note` | why it is here, one line |

At most 12 `active` rows (`tracks/distinction/AUTHORING.md` §5). A new paper
the routine finds citing a basket paper is a candidate under 제안, and whether
it enters is yours.

### 2-2. `MY-METHOD.md`

The private counterpart of `context/MASTER.md`, and the only place the stance
is written. The spine, which the lint reads:

```
# METHOD — <working title>
name: <short name>                    what every output calls this method
code: <absolute path>                 optional — else the `code` symlink

## 0. 문제의식                        the stance and the bet — none of it public
## 1. 주장                            #### [C<n>] <title> + one bullet each
## 2. 방법                            architecture, recipe, data — with CODEMAP anchors
## 3. 측정                            benchmarks, metrics, current numbers
## 4. 알려진 약점                     where it can be refuted — the section the versus note's §4 argues with
## 5. 진행 중                         running ablations and what they should show
## 6. 외부 발화 금지                  literal strings no output may carry
```

A claim is one heading, `#### [C1] <title>`, and one bullet: the claim, its
반증 조건 and the `D#` — the open question — it answers. Three to five claims
is the working range. The scoreboard has one row per claim, so more leaves
cells empty and fewer blurs the differences the versus note needs.

### 2-3. `CODEMAP.md` and `codemap.sh`

The routine reads the codebase through a digest, because a repository does not
fit a context window and the versus note's code anchors have to be lines that
exist. `codemap.sh` is yours. The routine runs it at the start of every run,
and it must write `CODEMAP.md` next to itself, in these sections:

| Section of `CODEMAP.md` | Holds | Every entry carries |
|---|---|---|
| `## Modules` | the module tree, one line per file with its one-line purpose | `path` |
| `## Config` | every config key with its default and the file that defines it | `cfg:<key>` and `path:line` |
| `## Entry points` | the classes and functions a versus note would name — signature and docstring first line | `path:line` |
| `## Results` | the current numbers, from the experiment logs, as a table | the run or log the row comes from |

With no arguments, `codemap.sh` digests the code `MY-METHOD.md` describes.
`--code` calls it as `codemap.sh <scope> <out>`: `<scope>` is a bare name
(`[a-z0-9_]+`) the script maps to a part of the codebase, and `<out>` is where
that part's digest goes, in the same four sections. Which part a scope means
is the script's alone, and no file in the checkout names it. A scope the
script does not know exits non-zero and writes nothing, which stops the run.

**Results from OpenResearch.** When the experiments run through
OpenResearch (`orx`), `codemap.sh` can write the `## Results` section with
one line, `<checkout>` being this repository and `<project id>` the one
`orx projects` lists:

```bash
python3 <checkout>/tracks/distinction/orx-results.py <project id>
```

It prints one row per finished run, read from the machine's `orx` record, and
the dashboard need not be open. `orx` has to be on the `PATH` the scheduler
entry sets (§4). Exit 1 prints no table, so under `set -e` a failed read stops
the run instead of passing for an empty one. The numbers are the last value
of each signal the run printed as a `::orx::` line.

Which claim a run bears on, and what it changed, come from the experiment's
description. To run a versus note's §7, create the experiment with both:

```bash
orx create-experiment <project id> --parent <baseline experiment id> \
  --title "<what it would refute>" \
  --description $'Claims: C1\ncfg:<key> = <value>'
```

The next `/distinguish` run then finds the new row and rewrites the versus
notes that asked for it. Every run of an experiment gets the row its
description gives, so a different value is a new experiment. An archived
experiment leaves the table. The descriptions carry the method, and
`orx project share` packs them with the chats and logs, so such a project is
never published.

With no `codemap.sh` the routine reads the `CODEMAP.md` it finds and notes its
age in the report. With neither, it stops.

### 2-4. `code`

Either a symlink `code` in the private folder pointing at the codebase, or a
line `code: <absolute path>` under the H1 of `MY-METHOD.md`. The routine opens it
only to `grep` for an anchor the digest lacks, never to read a directory.

### 2-5. `PROBE_PRIVATE_DIR`

Set by the scheduler entry (§4), or exported by hand before a session. The
prompt's first step stops when it is unset or names no `BASKET.md`, so the
routine cannot run in a cloud session by mistake.

### 2-6. Keeping its history

The folder may be a git repository of its own. Its `.gitignore` lists
`runs/distinguish.log`, `.scratch/`, `CODEMAP.md` and `code`, and its commits
take one of two subjects, which `.github/linters/check-commit-style.py`
accepts:

```
run: record YYYY-MM-DD                          # what one run date wrote
versus: add <arxiv-id> × <scope> (<alias>)      # one code note, `update` when redone
```

## 3. By hand

From the checkout root, in a Claude Code session on the machine:

```bash
export PROBE_PRIVATE_DIR="$HOME/probe-private"
claude --add-dir "$PROBE_PRIVATE_DIR"
# then, in the session:
/distinguish            # delta mode
/distinguish <alias>    # one versus note
/distinguish --all      # every active row
/distinguish --audit    # audit every active versus note, rewrite none
/distinguish <alias> --code <scope>   # one paper against one code scope
```

`--add-dir` is what lets the session write outside the checkout. After editing
a document by hand, draw the HTML pages again:

```bash
python3 tracks/distinction/render-distinction.py # every page in $PROBE_PRIVATE_DIR
```

The first run is `--all`, with two or three active rows and `MY-METHOD.md` §1
and §4 written with care, since those two sections are what the versus note
argues with.

## 4. The schedule

The scheduler calls `tracks/distinction/run-distinguish.sh`, which stops
unless the checkout is on `main`, pulls, and runs `/distinguish` in delta mode
with `claude -p`. It appends everything it prints to
`$PROBE_PRIVATE_DIR/runs/distinguish.log`, the place to read a run no one
watched.

`-p` has no one to approve a tool, so the script grants every tool the
procedure uses up front, and no `git add`, `commit` or `push`. Check its flag
names against `claude --help` on the machine before the first scheduled run.

The scheduler entry names the checkout, sets `PROBE_PRIVATE_DIR` and puts
`claude` on `PATH`, which a scheduled job does not inherit from the login
shell. `<days>` and `<hour>` are the scheduler's own fields. Every versus note
is re-read within two runs (`tracks/distinction/AUTHORING.md` §5), so the
spacing between runs sets how long a moved anchor can stand. Never let two
runs overlap: both would report against the same previous state.

| Scheduler | Entry |
|---|---|
| **systemd timer** (Linux) | A user service and timer, below. `Persistent=true` fires a timer missed while off at the next boot |
| **cron** (Linux) | `0 <hour> * * <days> PROBE_PRIVATE_DIR=$HOME/probe-private PATH=$HOME/.local/bin:/usr/bin:/bin <checkout>/tracks/distinction/run-distinguish.sh`. cron does not make up a missed run — on a machine that is not always on, use the timer or `anacron` |

The systemd pair, in `~/.config/systemd/user/`:

```ini
# distinguish.service
[Service]
Type=oneshot
Environment=PROBE_PRIVATE_DIR=%h/probe-private
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=<checkout>/tracks/distinction/run-distinguish.sh

# distinguish.timer
[Timer]
OnCalendar=<days> *-*-* <hour>:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

`systemctl --user enable --now distinguish.timer` starts it, and
`systemctl --user start distinguish.service` runs it once now. A user timer
runs only while the user is logged in unless `loginctl enable-linger` is on.

## 5. First run

Run `/distinguish --all` by hand (§3) before the schedule, then check:

- [ ] The session stopped at step 0 when `PROBE_PRIVATE_DIR` was unset, and
      ran when it was set.
- [ ] `codemap.sh` ran and `CODEMAP.md` carries `path:line` and `cfg:` anchors
      in every section (§2-3). Without them the versus note has nothing to
      cite.
- [ ] `python3 .github/linters/check-distinction-format.py` exits 0 over the folder,
      and the transcript shows it ran before anything was saved.
- [ ] The transcript shows one verify agent per versus note (prompt step 6), and
      its rows were applied — no §3 gap or §6 threat stands on a 재작성본 or
      추론 grade (`tracks/distinction/AUTHORING.md` §4-1).
- [ ] Every versus note §2 row names an axis on which the two really chose
      differently, and every §3 row came from the paper's own ablation or
      stated limit — the two things the lint cannot see
      (`tracks/distinction/AUTHORING.md` §8).
- [ ] `runs/<date>.md` ends in a `probe-state` block, and a second `/distinguish`
      run on a later day writes a no-change report, rewrites no versus note, and
      lists the versus notes it audited under `8 감사` with their dates in
      `verified`.
- [ ] `git status` in the checkout is clean.

If a check fails, fix `.claude/prompts/distinguish.txt`, `tracks/distinction/AUTHORING.md`
or the private files, re-run by hand, and only then let the schedule run.
