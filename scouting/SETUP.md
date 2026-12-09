# Scheduled Routines Setup

Deploying the scheduled routines — cloud sessions that commit straight to
`main`: the scouting routine (§1–§4), the follow routine (§5) and the venue
routine (§6). The
on-demand commands need none of this and run from any Claude Code session.

| | Scheduled scouting routine |
|---|---|
| **Where** | The **RemoteTrigger form** at [claude.ai/code/routines](https://claude.ai/code/routines) or the `/schedule` CLI, never a repo config file |
| **Durable asset** | The prompt `.claude/prompts/scout.txt` in the checkout. One routine covers every pillar, given as its argument |
| **Retrieval** | `curl` to arXiv and Semantic Scholar, never MCP — a cloud session cannot reach a local MCP server |
| **Output** | One commit per run — every pillar's report and the run file — pushed with `git push origin HEAD:main`. No PR: commit history *is* the research log. The push redeploys the reading site with the run's page |

## 1. Prerequisites

| Item | Note |
|---|---|
| Claude Code Pro plan | Routines need cloud execution. The daily cap covers the scouting cadence |
| GitHub repo connected | The routine pushes to `main` in this repo |

## 2. Environment

Both settings live in one dialog: routine → **Edit routine** → cloud icon →
gear → **Update cloud environment**. Changes apply to **new sessions only** —
the next scheduled run picks them up.

### 2-1. Network allowlist

**Trusted** allows only package registries and GitHub. Everything else is
refused — `HTTP 403` with `x-deny-reason: host_not_allowed`, or the proxy
refusing the tunnel outright (curl: `CONNECT tunnel failed, response 403`).
Set **Network access → Custom** and list one host per line:

```
export.arxiv.org
arxiv.org
api.semanticscholar.org
```

Keep **"Also include default list of common package managers"** checked —
unchecking it breaks GitHub/registry access.

### 2-2. `SEMANTIC_SCHOLAR_API_KEY`

Same dialog, under **Environment variables**, `.env` format, no quotes.

- **Prefer keyless.** S2 does not issue keys to free-domain emails, and an
  unapproved key makes the API return 403 *while keyless works*. Every S2
  call of a run goes through `scouting/s2-get.sh`, which sends the header
  only when the variable is set, queues the run's agents behind one lock,
  spaces calls ~3 s and backs off on HTTP 429.
- **Keyless 429s come at any spacing.** Unauthenticated requests share one
  pool with every other keyless client, so the 429 rate follows outside
  traffic, not the run's own pace — the gate's backoff, not its spacing,
  is what gets a call through. Each scouting commit's body carries the
  run's `S2:` line (attempts, 429s, final failures), the record to judge
  a key or a longer spacing against.
- There is no secret store — environment variables are readable by anyone who
  can edit the environment.

> **Two different 403s.** `x-deny-reason: host_not_allowed` or a refused
> `CONNECT` → network layer, fix with the allowlist in §2-1. S2 403 *only when the key header is sent* →
> API auth, fix by dropping the key.

### 2-3. Verify

From a fresh session, both must print `200`:

```bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  "https://api.semanticscholar.org/graph/v1/author/search?query=Kevin+Black&fields=name"
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://export.arxiv.org/api/query?search_query=cat:cs.RO&max_results=1"
```

The paper-brief fetch must print a section tree, not a TLS error — it goes
through Python's `urllib`, which has to trust the environment's proxy CA as
`curl` does:

```bash
python3 site/builder/arxiv.py 2410.24164 | head
```

## 3. Routine

One routine runs every pillar. Its prompt is one line that points at the
files in the checkout, so a merged change to the prompt or the contract
reaches the next run with nothing re-pasted.

| Form field | Value |
|---|---|
| Name | `probe-scout` |
| Prompt (Instructions) | `Read .claude/prompts/scout.txt and run PART I` — with no pillar named, a run takes every `context/P#.md`, so a new pillar joins the next run with nothing re-pasted. Model → **Sonnet**; every agent the run dispatches runs on it |
| Repositories | This repo |
| Environment | The one from §2 |
| Trigger | A recurring cadence of your choosing (the form takes local time → UTC, min interval 1 h) |
| Connectors | None — retrieval is `curl`, not a connector |
| Permissions | Nothing to set. A run pushes where its prompt says — `main` here — and a routine's auto mode allows a push to the default branch; only a GitHub branch protection rule or ruleset on `main` can refuse it ([routines](https://code.claude.com/docs/en/routines)). Keep `main` open to the GitHub access you connected |

- The session is the master (`.claude/prompts/scout.txt`): it dispatches
  one pillar agent per pillar in parallel (`scout-pillar.txt`), one paper
  judge (`scout-judge.txt`), then the pillar agents again to write, and
  commits once. A run therefore lasts about
  as long as its slowest pillar plus the judge, not every pillar end to end
  — except Semantic Scholar, which takes one call per pinned paper,
  one call at a time across the run, so the pin count across all pillars
  sets its share of the run time.
- Set the environment to **at most one active session** — two runs of one
  date would write the same files. The prompt keeps a `git pull --rebase`
  retry as a backstop.
- Fewer pillars is an argument, not a different routine:
  `… run PART I with pillars: 1 3` runs P1 and P3, and the run file lists
  only those.
- `/scout` (`.claude/commands/scout.md`) runs the same thing from an
  interactive session, `/scout 1 3` the two pillars.
- Of `context/MASTER.md` the run reads §4 Venue Priority and §5
  Cross-pollination Budget alone, there, so an edit to either reaches the
  next run with nothing else to change.

## 4. First run

Use **Run now** on the routine detail page. A green status only means "exited
without an infra error" — open the transcript. Report format and evidence
rules belong to the prompt's SELF-CHECK and
`linters/check-scouting-format.py`. What a first run checks is that those
gates fired, and that the environment is sound:

- [ ] The transcript shows `linters/check-scouting-format.py` running on the
      run file and every report and exiting 0 (PART I, CHECK). A run that skipped it, or
      committed while it still reported violations, is the failure to catch
      here — CI on `main` only reports after the fact.
- [ ] The `Papers scanned:` header discloses **no** `curl` 403 / network-block
      error. One there means the Custom allowlist is missing.
- [ ] The commit body carries an `S2:` line, and its failed count matches
      the Semantic Scholar failures the `Papers scanned:` lines disclose.
- [ ] The per-paper briefs come from the paper's introduction — the
      transcript shows `site/builder/arxiv.py` fetching each 🥇 🥈 🥉 🌱
      paper's section tree, and no (d) opens on `HTML 원문 없음` for a paper
      that has an HTML edition.
- [ ] The Anti-topics filter fired — 🔄 reports a filter count. A run that
      dropped nothing is suspicious.
- [ ] Implications are concrete — (c) names a specific cost, number or
      transfer caveat in plain terms, not "tune DR wider".

If anything fails, fix `.claude/prompts/scout.txt` (or `context/P5.md`),
merge it and re-run — do not
leave automation on with a bad prompt.

## 5. Follow routine

A second routine keeps the dates in `context/EVENTS.md` — the conference and
submission dates the site's first screen counts down to — from each followed
venue's own site.

| | Follow routine |
|---|---|
| **Durable asset** | The prompt `.claude/prompts/follow.txt`. The venues it follows are the venues table in `context/EVENTS.md`, edited by hand |
| **Retrieval** | `curl` to each venue's official site, and nothing else — no aggregator, no search |
| **Output** | One commit, `events: update YYYY-MM-DD (+a -d ~c)`, pushed with `git push origin HEAD:main` — only in a week where a date was added, corrected or dropped. A quiet week commits nothing |

### 5-1. Network allowlist

Same environment as §2, with **Network access → Custom** listing the host of
every link in the venues table of `context/EVENTS.md`, one per line — the
table is the list, and this guide does not copy it. An edition's site often
has a host of its own (`<year>.ieee-icra.org`), so the list grows a line when
a venue moves on. A pattern line (`*.ieee-icra.org`), where the settings page
takes one, covers every edition at once.

The routine does not wait to be refused. Each week it also tries the next
edition's host for a venue whose edition has ended or ends within 60 days,
and keeps every host it cannot reach in `context/EVENTS.md` under **Hosts to
allow** — committed even in a week no date moved, and dropped the week the
host answers. Its report, which the routine's push notification carries
(§5-2), opens with the week's counts and then `허용 주소 추가 필요: <host>`
for each one. Add the host here, and the next run reads it.

A site can refuse the routine on its own side as well, once the allowlist
has let it through — a bot challenge (`403` with `cf-mitigated: challenge`),
or an edition site whose certificate does not yet cover its name. The
allowlist cannot fix that; the routine reports it as `unreachable:`, drops
the host from **Hosts to allow**, and leaves that venue's rows to be entered
by hand.

### 5-2. Routine

| Form field | Value |
|---|---|
| Name | `probe-follow` |
| Prompt (Instructions) | `Read .claude/prompts/follow.txt and run it`. Model → **Sonnet** |
| Repositories | This repo |
| Environment | The one from §2, with §5-1's hosts |
| Trigger | Weekly, on a fixed morning in your time zone — dates move slowly, and a deadline a week away is caught in time |
| Connectors | None |
| Notifications | Push on — the run's report reaches the phone: the week's counts on its first line, then any host to add |
| Permissions | Nothing to set, as §3 |

`/follow` (`.claude/commands/follow.md`) runs the same thing from an
interactive session.

### 5-3. First run

Use **Run now** and open the transcript:

- [ ] The format check in step 5 of the prompt ran and exited 0.
- [ ] **Hosts to allow** in `context/EVENTS.md` is empty — a row there is a
      §5-1 line missing, and the push notification named it.
- [ ] Every added or corrected row's `출처` is a page on the venue's own site.
- [ ] A run with nothing to change made no commit.

## 6. Venue routine

A third routine records where each rewritten paper was accepted — `venue:`
and `venue_source:` in its front matter, under the venue rule of
`analysis/AUTHORING.md` §1 — from each venue's own list of accepted papers
or program, the publisher's record of the published paper, and the paper's
arXiv record.

| | Venue routine |
|---|---|
| **Durable asset** | The prompt `.claude/prompts/find-venue.txt` and `site/builder/venues.py`, which reads the lists. The venues it reads are the venues table in `context/EVENTS.md` |
| **Retrieval** | The venues' own sites and programs, the publishers' records on Crossref and arXiv's API, through `venues.py` — no project page, no citation index, no search |
| **Output** | One commit, `venues: update YYYY-MM-DD (+a ~c)`, pushed with `git push origin HEAD:main` — only in a week a venue was recorded or corrected. A quiet week commits nothing |

### 6-1. Network allowlist

The hosts of §5-1, plus `export.arxiv.org`, `openaccess.thecvf.com`,
`ras.papercept.net` and `api.crossref.org`. `venues.py`
reads these:

| Venue | Where the list is |
|---|---|
| NeurIPS · ICLR · ICML · CVPR | The conference platform's data file for each edition, `/static/virtual/data/<venue>-<year>-orals-posters.json`, falling back to `/virtual/<year>/papers.html` |
| CVPR | The CVF's open-access proceedings, `openaccess.thecvf.com/CVPR<year>`, which link each paper's arXiv id — matched by id, not title |
| CoRL | `/program/accepted-papers` — the current edition only |
| RSS | `/<year>/program/papers/` |
| ICRA · IROS · Humanoids | The PaperCept program, `ras.papercept.net/conferences/conferences/<CODE><yy>/program/` — open for a while around the edition, then closed (`403`) |
| Any venue, ECCV, ICCV, RA-L and T-RO included | The publisher's record on Crossref, found by title once the proceedings or the journal issue are out |

A closed PaperCept program is the publisher record's to cover: IEEE
registers each paper's DOI once the proceedings are out. A host the
allowlist refuses is named in the report's `허용 주소 추가 필요:` line.

DBLP and OpenReview keep their records behind a bot check that a script
cannot pass, so allowing their hosts does not help the routine.

CoRL's site carries only its current edition, and CoRL's proceedings carry
no DOI, so a CoRL paper whose arXiv record says nothing is found only in the
year its edition is current — weeks the routine runs then catch it.

### 6-2. Routine

| Form field | Value |
|---|---|
| Name | `probe-find-venue` |
| Prompt (Instructions) | `Read .claude/prompts/find-venue.txt and run it`. Model → **Sonnet** |
| Repositories | This repo |
| Environment | The one from §5, with §6-1's hosts |
| Trigger | Weekly, a different morning from §5 — lists appear a few times a year, and a week's delay costs nothing |
| Connectors | None |
| Notifications | Push on — the first line carries the week's counts, then the rewrites a person has to settle (`?`) |
| Permissions | Nothing to set, as §3 |

`/find-venue` (`.claude/commands/find-venue.md`) runs the same thing from an
interactive session.

### 6-3. First run

Use **Run now** and open the transcript:

- [ ] Every followed venue with a reader printed `entries` for at least one
      edition under `== lists`, and no `blocked:` line.
- [ ] The check in step 5 of the prompt exited 0, and the diff touched only
      `venue:` and `venue_source:` lines.
- [ ] Every `?` line in the report is a case for a person — a retitled
      camera-ready, two venues claiming one title, or arXiv words that name
      no single venue.
