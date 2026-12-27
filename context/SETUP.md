# Writing the Research Context

Operator guide for the human-owned files in `context/` — how a pillar file is
written and how a pillar is added. A run never reads this guide; the rules a
run keeps in this folder are `context/CLAUDE.md`.

## 1. Open-question entries

A pillar is a set of open questions — what the axis keeps asking and why it
stays open — not a record of answers. The
operator's own answers and bets belong in the private method file the
distinction track reads (`tracks/distinction/templates/MY-METHOD.md`), never in
`context/`: an answer written into the context turns every paper a run reads
into evidence for or against it.

Every entry in a `P#.md` Open Questions section has exactly this shape —
`.github/linters/check-decision-refs.py`,
`.github/linters/check-context-consistency.py` and `site/builder/decisions.py`
parse it:

```
#### [D<id>] <the question, in Korean> (P<m>)
- <what the question turns on>.
```

1. **The title is the question, in Korean** — the axis popup prints it to a
   Korean reader. It asks; it never states an answer.
2. **The bullet opens with what the question turns on** — one or two
   sentences on why the axis keeps it open. No evidence or results: those
   live in the rewrites and comparisons that cite the question.
3. **The threads are read, not kept.** A thread is one way of answering the
   question that the corpus has followed. Each rewrite records what its paper
   does to a question in `asks:` (`tracks/analysis/AUTHORING.md` §1), and
   `python3 site/query.py threads P<n>` lists those lines question by
   question. A pillar whose rewrites do not all carry `asks:` ends each of its
   bullets on `Threads: <thread>; <thread>; ….` instead, none marked as
   preferred and a paper named only as a pointer (`(XL-VLA)`). It is one or
   the other for the whole file: once the lists are gone, the build asks for
   `asks:` on every rewrite filed under the pillar.
4. **A question stands whatever its siblings' threads turn out to be.** One
   that only makes sense under one thread of another is folded into it.
5. **Plain text**, one line, at most 420 characters.

## 2. Question ids

`<id>` is `D` + one digit + two letters (`I` and `O` excluded), drawn at random,
unique across the repo and **opaque** — it carries no pillar and no order;
ownership comes from the file the question is defined in. An id is never
re-issued. A question folded into another or dropped goes on
`context/MASTER.md`'s `Retired:` line, and every citation of it in
`tracks/analysis/`, `tracks/comparison/` and `tracks/scouting/` is rewritten to
the id it folded into in the same change — or dropped, where the question became
a premise.

Rephrasing a question rewrites the bullet in place; `git log` keeps the old
wording.

## 3. The other pillar sections

`context/_TEMPLATE.md` is the skeleton. The shapes inside it every pillar
keeps the same:

- **Questions** — one line, `**Questions**: <short form> (D<id>), …`, in the
  order §2 of the pillar lists them.
- **Thesis tie** — opens `**Thesis tie** — why this axis is asked:`, a
  tension the questions keep open, never a bet. Where the axis has a common
  default, it stays a thread. **Anti-topics** drop papers that assert a
  thread without measuring it, or that fall outside the axis — never the
  thread itself.
- **Premises** — one paragraph, only where the pillar has any: the setting
  the questions are asked in, stated as fact, naming no hardware or weights
  the operator uses.
- **Scouting lens** — three numbered tiers, each a bold name and a sentence,
  closing on `Recall runs wide across all three; the ranking anchor stays
  tier 1.`
- **Open Questions** opens with the paragraph the template carries.
- **No literature list.** A pillar file names papers only in a `Threads:`
  list. What the pillar tracks — the papers novelty is scored against and
  the seeds a scouting run expands — is the rewrites whose `pillars:` file
  them under it, read by `python3 site/query.py tracked P<n>`
  (`tracks/scouting/AUTHORING.md` §5-6). To track a paper, rewrite it.

## 4. Pillar introduction

Optional: one Korean blockquote, anywhere in the file, whose first line opens
`> **소개** —`, for a reader of the site. The axis-chip popup prints it above
the pillar's open questions (`site/builder/decisions.py`); a run does not
read it.

## 5. Adding a pillar

Several surfaces key off the pillar set without updating on their own. Walk
the list end to end; a half-added pillar silently drops out of the index and
the lints.

- [ ] **Copy `context/_TEMPLATE.md` to `context/P<N>.md`** and fill every
      `<placeholder>`, keeping the section spine and the `[STABLE]` /
      `[LIVING]` / `[AGENT-INPUT]` markers (`context/MASTER.md` §0).
- [ ] **Draw ids for its questions** (§2), checked against every id in the
      repo and the `Retired:` line.
- [ ] **Add a row to `context/MASTER.md` §3's pillar table** — what it owns
      in one line, its question count, its file.
- [ ] **Create `tracks/scouting/P<N>/`** — the scouting routine takes every pillar
      file (`tracks/scouting/SETUP.md` §3).
- [ ] **Extend the pillar-keyed tooling**: `PILLAR_NAMES` and
      `PILLAR_GLOSS` in `site/builder/corpus.py`, and the `--p<n>` token
      pair plus its `[data-p]` rules in `site/builder/assets/site.css` and
      `index.css` — the one source of a pillar's colour. The lints glob the
      pillar files and need no edit.
- [ ] **Run `python3 .github/linters/check-doc-links.py`.**
