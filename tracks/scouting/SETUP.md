# Scheduled Routines Setup

Deploying the three routines that run in the cloud and commit straight to
`main` — scouting (§1–§4), follow (§5) and venue (§6). The on-demand commands
need none of this and run from any Claude Code session.

| | Scouting routine |
|---|---|
| **Where** | The form at [claude.ai/code/routines](https://claude.ai/code/routines) or the `/schedule` CLI, never a repo config file |
| **Durable asset** | The prompt `.claude/prompts/scout.txt`, read from the checkout, so a merged change reaches the next run with nothing re-pasted |
| **Retrieval** | `curl` to arXiv, Semantic Scholar and alphaXiv, never MCP — a cloud session cannot reach a local MCP server |
| **Output** | One commit per run — every pillar's report and the run file — pushed with `git push origin HEAD:main`. No PR. The push redeploys the reading site |

## 1. Prerequisites

| Item | Note |
|---|---|
| Claude Code Pro plan | Routines need cloud execution. The daily cap covers the scouting cadence |
| GitHub repo connected | The routine pushes to `main` in this repo |

## 2. Environment

The allowlist lives in the routine's cloud environment settings. A change
applies to new sessions only.

### 2-1. Network allowlist

**Trusted** allows only package registries and GitHub. Everything else is
refused — `HTTP 403` with `x-deny-reason: host_not_allowed`, or the proxy
refusing the tunnel outright (curl: `CONNECT tunnel failed, response 403`).
Set **Network access → Custom** and list one host per line:

```
export.arxiv.org
arxiv.org
api.semanticscholar.org
api.alphaxiv.org
```

Keep **"Also include default list of common package managers"** checked —
unchecking it breaks GitHub/registry access.

### 2-2. Semantic Scholar rate limits

Every S2 call of a run goes through `tracks/scouting/s2-get.sh`, which queues
the run's agents behind one lock, spaces calls ~3 s and backs off on HTTP 429.
The calls are unauthenticated and share one pool with every other such client,
so 429s come at any spacing and the backoff is what gets a call through.

Each scouting commit's body carries the run's `S2:` line — attempts, 429s,
final failures. A final failure costs one seed's citations, and the report's
`Papers scanned:` line names it. `tracks/scouting/ax-search.sh` then searches
alphaXiv for papers that name that seed, which recovers part of them.

### 2-3. Verify

From a fresh session, all three must print `200`:

```bash
curl -sS -o /dev/null -w "%{http_code}\n" \
  "https://api.semanticscholar.org/graph/v1/author/search?query=Kevin+Black&fields=name"
curl -sS -o /dev/null -w "%{http_code}\n" \
  "http://export.arxiv.org/api/query?search_query=cat:cs.RO&max_results=1"
curl -sS -o /dev/null -w "%{http_code}\n" \
  "https://api.alphaxiv.org/search/v2/paper/discover/keyword?q=robot"
```

The paper-brief fetch must print a section tree, not a TLS error — it goes
through Python's `urllib`, which has to trust the environment's proxy CA as
`curl` does:

```bash
python3 site/builder/arxiv.py 2410.24164 | head
```

## 3. Routine

| Form field | Value |
|---|---|
| Name | `probe-scout` |
| Prompt (Instructions) | `Read .claude/prompts/scout.txt and run PART I` — every `context/P#.md`. `… run PART I with pillars: 1 3` takes P1 and P3 alone |
| Model | **Sonnet** — every agent the run dispatches runs on it |
| Repositories | This repo |
| Environment | The one from §2, set to **at most one active session** — two runs of one date would write the same files |
| Trigger | A recurring cadence of your choosing (the form takes local time → UTC, min interval 1 h) |
| Connectors | None |
| Permissions | Nothing to set. A routine's auto mode allows a push to the default branch, so only a GitHub branch protection rule or ruleset on `main` can refuse it ([routines](https://code.claude.com/docs/en/routines)) |

- A run lasts about as long as its slowest pillar plus the judge, not every
  pillar end to end. Semantic Scholar is the exception: one call per seed, one
  at a time across the run, at most `SEEDS` per pillar
  (`site/builder/corpus.py`). A seed two pillars share is fetched once.
- `/scout` runs the same thing from an interactive session, `/scout 1 3` the
  two pillars.
- Of `context/MASTER.md` the run reads only §4 Venue Priority and §5
  Cross-pollination Budget.

## 4. First run

Use **Run now** on the routine detail page and open the transcript: a green
status only means "exited without an infra error". The prompt's SELF-CHECK and
`.github/linters/check-scouting-format.py` own the report's format and
evidence rules. Check that those gates fired and the environment is sound:

- [ ] `.github/linters/check-scouting-format.py` ran on the run file and every
      report, `.github/linters/check-decision-refs.py` on every report, and
      both exited 0 before the commit (PART I, CHECK). CI on `main` reports
      only after the fact.
- [ ] The `Papers scanned:` header discloses no `curl` 403 or network-block
      error. One there means a §2-1 host is missing.
- [ ] The commit body carries an `S2:` line, and its failed count matches
      the failures the `Papers scanned:` lines disclose.
- [ ] `site/builder/arxiv.py` fetched each 🥇 🥈 🥉 🌱 paper's section tree,
      and no (d) opens on `HTML 원문 없음` for a paper that has an HTML
      edition.
- [ ] 🔄 reports an Anti-topics filter count. A run that dropped nothing is
      suspicious.
- [ ] (c) names a specific cost, number or transfer caveat in plain terms, not
      "tune DR wider".

If anything fails, fix `.claude/prompts/scout.txt` or the pillar file, merge
it and re-run before leaving the schedule on.

## 5. Follow routine

A second routine keeps the dates in `context/EVENTS.md`, which the site's
first screen counts down to.

| | Follow routine |
|---|---|
| **Durable asset** | The prompt `.claude/prompts/follow.txt`. The venues it follows are the venues table in `context/EVENTS.md`, edited by hand |
| **Retrieval** | `curl` to each venue's official site, and nothing else — no aggregator, no search |
| **Output** | One commit, `events: update YYYY-MM-DD (+a -d ~c)`, pushed to `main` as §3's. A week with no change commits nothing |

### 5-1. Network allowlist

The host of every link in the venues table of `context/EVENTS.md`, one per
line. An edition's site often has a host of its own (`<year>.ieee-icra.org`),
so the list grows a line when a venue moves on. A pattern line
(`*.ieee-icra.org`), where the settings page takes one, covers every edition.

The routine probes next editions' hosts ahead of time. One it cannot reach is
listed under **Hosts to allow** in `context/EVENTS.md` and named in the report
as `허용 주소 추가 필요: <host>`. Add it here and the next run reads it.

A site can also refuse the routine past the allowlist, with a bot challenge
(`403` with `cf-mitigated: challenge`) or a certificate that does not yet
cover its name. The report then says `unreachable:`, and that venue's rows are
entered by hand.

### 5-2. Routine

As §3, except:

| Form field | Value |
|---|---|
| Name | `probe-follow` |
| Prompt (Instructions) | `Read .claude/prompts/follow.txt and run it` |
| Environment | The one from §2, with §5-1's hosts |
| Trigger | Weekly, on a fixed morning — a deadline a week away is caught in time |
| Notifications | Push on — the week's counts on the first line, then any host to add |

`/follow` runs the same thing from an interactive session.

### 5-3. First run

Use **Run now** and open the transcript:

- [ ] The format check in step 5 of the prompt ran and exited 0.
- [ ] **Hosts to allow** in `context/EVENTS.md` is empty.
- [ ] Every added or corrected row's `출처` is a page on the venue's own site.
- [ ] A run with nothing to change made no commit.

## 6. Venue routine

A third routine records where each rewritten paper was accepted — `venue:`
and `venue_source:` in its front matter, under the venue rule of
`tracks/analysis/AUTHORING.md` §1.

| | Venue routine |
|---|---|
| **Durable asset** | The prompt `.claude/prompts/find-venue.txt` and `site/builder/venues.py`, which holds one reader per venue. The venues are §5's |
| **Retrieval** | The venues' own accepted lists and programs, the publishers' records on Crossref and arXiv's API, through `venues.py` — no project page, no citation index, no search |
| **Output** | One commit, `venues: update YYYY-MM-DD (+a ~c)`, pushed to `main` as §3's. A week with no change commits nothing |

### 6-1. Network allowlist

The hosts of §5-1, plus `export.arxiv.org`, `openaccess.thecvf.com`,
`ras.papercept.net` and `api.crossref.org`. DBLP and OpenReview sit behind a
bot check a script cannot pass, so allowing their hosts does not help. The
report names a refused host as §5-1's does.

### 6-2. Routine

As §3, except:

| Form field | Value |
|---|---|
| Name | `probe-find-venue` |
| Prompt (Instructions) | `Read .claude/prompts/find-venue.txt and run it` |
| Environment | The one from §5, with §6-1's hosts |
| Trigger | Weekly, a different morning from §5 |
| Notifications | Push on — the week's counts on the first line, then the rewrites a person has to settle (`?`) |

`/find-venue` runs the same thing from an interactive session.

### 6-3. First run

Use **Run now** and open the transcript:

- [ ] Every followed venue with a reader printed `entries` for at least one
      edition under `== lists`, and no `blocked:` line.
- [ ] The check in step 5 of the prompt exited 0.
- [ ] Every `?` line in the report is a case for a person — a retitled
      camera-ready, two venues claiming one title, or arXiv words that name
      no single venue.
