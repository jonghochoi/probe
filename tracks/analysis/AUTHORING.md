# Analysis Rewrite Authoring Guide

> **Scope:** every `tracks/analysis/<arxiv-id>.md` — the corpus the reading site
> publishes. This file is the single source of truth for that format.
> `.claude/prompts/analyze.txt` owns the *procedure* (which paper, how to read
> it, how to verify and commit) and defers to this file for the output
> contract, and `site/build-site.py` implements it. Change a rule here first,
> then the build.

**One file, two surfaces.** A rewrite publishes as two tabs on one page:

| Tab | What it is | Rules |
|---|---|---|
| 요약 (`::: glance`) | one screen: our thesis, a narrative in four moves, the conditions beside it | §4 |
| 상세 | the full re-telling — four acts, term anchors, quizzes | §1–§3 |

Both are written **in the same `/analyze` run, from the same reading of the
arXiv original** — 요약 is never made by summarising 상세 (G1). **Both are
required**: a file with only the body publishes an empty tab.

**The output is an HTML page.** Markdown is only the source language, and every
rule below is judged against what `site/build-site.py` renders, not against
github.com.

---

## 1. File and Front Matter Contract

One rewrite per paper, `tracks/analysis/<arxiv-id>.md` — flat, no per-paper folder.

The site takes **all** of its metadata from this front matter — there is no
other source, so a missing field is a hole on the analysis list or the paper page.

```yaml
---
analysis_of: <arxiv-id>          # MUST equal the file name
title: "<the paper's own title, verbatim>"
alias: <the paper's own name for its method>   # optional — omit rather than invent
tagline: <one line: what this paper does>
authors: <first authors et al. (affiliation)>
pillars: P<a>, P<b>              # ours — most relevant first. The site files it under two
asks: |                          # what this paper does to each open question
  D<a> | compares | <what it varies> | <the result of each side>
  D<b> | changes | <what it proposes> | <the result, if any>
  D<c> | uses | <what it takes as found>
links: [arxiv|<url>, code|<url>]
published: YYYY-MM-DD            # the paper's date, from arXiv
venue: <VENUE> <YEAR>            # optional — where it was accepted. Omit until a source says (the venue rule)
venue_source: <url>              # with `venue`, the page that says it
generated: YYYY-MM-DD HH:MM      # yours — the clock as you write it
generator: analyze/v3
proofread: none                  # `/proofread` rounds this version has been through
arxiv_html: <arxiv-id>v<n>       # the exact version read — `arxiv_src:` when it was the LaTeX source
arxiv_fetched: YYYY-MM-DD
figures: [<fig-id>, <fig-id>]    # verbatim ids of the figures cited
appendix: [<A>, <B.2>, <G>]      # appendix sections drawn on, or `none`
terms: <n>                       # count of inline term anchors
metric: <the headline number>    # optional — omit rather than invent one
summary: >                       # 한 문단 요약 — <meta>, search, card.json
  …
---
```

| Key | Rule |
|---|---|
| `analysis_of` | must equal the file name — it catches the copy-paste that lands a rewrite under the wrong id |
| `title` | required. The paper's title, as the card and the page header print it |
| `alias` | **optional.** The paper's own codename, for surfaces with no room for a title — a reader sees `T-Rex` where an id says nothing. `tracks/comparison/` names every compared paper by it (`tracks/comparison/AUTHORING.md` §2-1), and a rewrite's commit subject carries it as `(<alias>)`. Resolved by the ladder below, under 24 characters |
| `tagline` | required. **One line naming what the paper does**, printed under the paper's title. The H1 is our thesis, often a metaphor, and does not say which paper this is. The tagline does. **It never restates the paper's name** — `<코드명> — <무엇을 하는가>` under a title reading `<코드명>: <…>` spends its one line on the word directly above it. Open with what the paper does |
| `summary` | required. 2–3 sentences, read cold. Not printed on the page (the 요약 tab says it at length) but flattened for the `<meta>` description and `card.json`. Authored as markdown — bold marks the three or four phrases that carry the argument for a reader of the source (§3-2 applies) |
| `authors` | one line, as printed |
| `pillars` | **ours**, not the paper's — read `context/P#.md` and pick honestly, **most relevant first**. The site files the paper under the **first two** only, and those two pillars track it — scouting reads novelty against it and seeds from it while it is among the newest (`tracks/scouting/AUTHORING.md` §5-6). A third is harmless and does not publish. Empty → 미분류, which beats a wrong pillar. Each of the first two needs an `asks` line of its own that `compares` or `changes` something. `asks` may be absent only where every pillar it is filed under still lists `Threads:` in its file |
| `asks` | **the record of what the paper does to our open questions**, one `D# \| verb \| what \| evidence` line each, most relevant first — the asks rule below |
| `links` | `kind\|url` pairs — kinds and sourcing rules in R10 |
| `published` / `generated` | the paper's date / this rewrite's, as the clock reads when you write it. The list orders the corpus by the commit that lands the file, and `generated` dates a rewrite that has not landed yet and separates two landing in one commit, which is why it carries the clock time |
| `venue` / `venue_source` | **optional, as a pair.** Where the paper was accepted — `CoRL 2026`, `NeurIPS 2026 (Spotlight)` — and the one page that says so. Written only under the venue rule (below). A paper no source places **omits both keys**, which is the honest state of a preprint and never a defect. `/analyze` writes it with the rewrite, and the venue routine (`.claude/prompts/find-venue.txt`) adds and corrects it later, touching those two keys and nothing else |
| `arxiv_html` / `arxiv_src` / `arxiv_fetched` | the exact version read, and when. `arxiv_html` when the original was the HTML edition, `arxiv_src` when it was the LaTeX source (the source contract below) — exactly one of the two, because every later reader of the rewrite goes back to it |
| `figures` | cited figure ids, verbatim from the original as `arxiv.py` reports them. **One list for both surfaces** — it must match every figure id cited anywhere in the file (body and 요약), both ways. `[]` on a rewrite read from the LaTeX source, which has no figure to cite (R6) |
| `appendix` | the appendix sections this rewrite drew on (`[A, B, D.2, G]`), or `none` for a paper without one. Required (R15), never empty: only `none` says "I looked and there was nothing" as opposed to "I never looked" |
| `terms` | count of inline term anchors |
| `metric` | **optional.** The one result the paper is remembered by, as a printable fragment — `<지표> <전> → <후> <단위>` for a number the paper moved, `<수치> <단위> · <함께 성립한 조건>` for one it holds under a constraint. A card cannot pull a number out of `summary`'s prose, so it is stated once here. Under 40 characters, no verb, no claim the paper does not make. A paper whose contribution is not a single number **omits the key** — an invented headline number is worse than none |
| `generator` | `analyze/v3` |
| `proofread` | required. How many `/proofread` rounds this version has been through, or `none`. `/analyze` writes `none` — on a redo too, since a redone rewrite is a new version nobody has checked — and `/proofread` writes the count when its loop ends, adding its rounds to any count already there. `none` is an honest answer and never a defect |

**The asks rule.** A question's wording lives in the pillar file, which is
rewritten as the axis moves, but what this paper did does not move. So the
rewrite records only the second, once, here.
`python3 site/query.py threads P<n>` reads the lines of every rewrite back as
the threads the corpus has followed on each of a pillar's questions
(`decision <D#>` for one question), and the build draws the table act 4 opens
on from them.

- **The verb is the paper's, not ours.** `compares` — it varies the thing with
  the rest held, or sets it against an alternative, and reports each side.
  `changes` — it proposes one, its own share of the gain not separated. `uses`
  — it takes one as it found it. It is written only where that choice is what a
  reader of the question would look the paper up for.
- **`what`** names the choice in the paper's terms, readable beside other
  papers' lines and without the question: `자기회귀 대 한 번에 내기`, not
  `생성 과정을 바꿈`. At most 60 characters.
- **`evidence`** is the number that settles it, with what each side scored, at
  most 90 characters. Required on `compares`, against the strongest
  alternative the paper reports, not the widest gap. A confound the paper or
  its code shows goes in the cell too. Every number is one the body carries,
  or the mean of a table the body carries. `시뮬 —` or `이미지 생성 —`
  opens it when the result is not from a real robot manipulating.
- One line per choice, so one question may take two. A question the paper only
  brushes, or that only our own checks raise, gets a citation in act 4 and no
  line. Plain text: no bold, no math, no `D#` or `P#` past the first cell.

**The `alias` ladder.** The paper's own name for its method, never invented.
Take the first rung that yields one:

1. The prefix before the first colon in the paper's title (`T-Rex`, `Being-H0.7`).
2. An acronym the paper defines as `ACRONYM (Full Expansion)` whose expansion
   initials spell it (`Human Universal Grasping` → `HUG`).
3. The proper name the authors give their method in prose ("we propose X",
   "we call it X"), even when never expanded (`DQ-RISE`) — capitals, digits or
   a hyphenated compound, so "our quantized hand state policy" yields nothing.
4. Otherwise **omit the key.**

**The venue rule.** `venue:` records an acceptance, and only three sources
state one, each outranking the next:

1. **The venue's own list** — its accepted papers or its program: the
   page on the host its row in `context/EVENTS.md` links, that site's own
   data for it, the program system it publishes through (PaperCept for the
   IEEE RAS conferences), or its official proceedings (the CVF's open
   access). An entry is this paper when it links the rewrite's arXiv id, or
   when its title equals — once case, spacing and punctuation are set
   aside — the rewrite's `title:` or the title arXiv carries for that id
   now, which is where a camera-ready retitling usually shows. A near title
   is not a match, however close: a retitling arXiv has not caught up with
   and a different paper look the same from here, and a person settles
   which. A program's late-breaking, workshop and keynote sessions present
   no paper of the venue's own. `venue_source` is the entry's own page where
   the list links one, else the list's page.
2. **The publisher's record** of the published paper — the DOI the venue's
   publisher registered with Crossref, whose title equals one of the same
   two titles and whose container is the venue's proceedings or journal.
   It reaches every venue, followed or not, but only once the proceedings
   or the issue are out, and it is how a journal (`RA-L`, `T-RO`) is
   placed. `venue_source` is `https://doi.org/<DOI>`.
3. **The paper's own arXiv record**, when it states the acceptance in words —
   the comment field's `Accepted to/at/by`, `To appear in/at`, `Published
   in/at`, or a `journal_ref` naming the venue. `venue_source` is the abstract
   page of the version that says it, `https://arxiv.org/abs/<id>v<n>`. A bare
   venue tag (`CoRL 2026`, `[ICRA 2026]`) and `Submitted to`/`Under review`
   state no acceptance.

Nothing else is a source — not a project page, a citation index (Semantic
Scholar, DBLP), a search result, a tweet or what you remember. An index that
names a venue is a lead a person follows to one of the three sources. Where
two sources name the same venue, `venue_source` is the stronger one's page.
Where they name different venues — an RA-L paper presented at ICRA is the
common case — a person decides. A **workshop** paper has no `venue:`. The
key names a main conference track or a journal.

**The venue value.** The value is `<VENUE> <YEAR>`, with ` (Oral)`, ` (Spotlight)` or
` (Highlight)` appended when the source states that tier — a poster is the
default and says nothing. `<VENUE>` is the name the venues table of
`context/EVENTS.md` uses (`CoRL`, `RA-L`), and a venue that table does not
follow takes its own short name (`ECCV`, `T-RO`). `<YEAR>` is the edition's
year, which is not always the arXiv date's.

**Source contract.** Facts come from the paper's arXiv original, and *the axis
view* — `D#` impact, tensions, what the research axes would check — comes from
`context/`. The original is the paper's **HTML edition**. When arXiv built
none, it is the **LaTeX source** arXiv serves for the same version — the full
text the authors submitted, which the HTML edition is generated from, so it
carries every section, table and equation the HTML would have. A paper with
neither — a PDF-only submission — gets **no rewrite**, and nothing stands in:
an abstract-based fallback would be indistinguishable on the page from a real
one.

**Stance.** Facts are the paper's, and every claim keeps its owner (R18). What
the paper means for us is said against a `D#` — one of the pillars' open
questions — by setting the paper beside other papers: what it did that a named
sibling did differently, or what it measured that none had.
**Never restate the question's threads** — list them, count them, or say the
paper argues, widens or opens one (`갈래를 편다`, `다섯 갈래가 있습니다`). That
list grows with every paper read, but `InDex 는 한 점에서
변조하고, 이 논문은 매 층에서 섞습니다` stays true.
`context/` holds questions, not positions, so a rewrite never argues for or
against an answer. Where the paper bears on no question, relay without one.
Our judgements take a hedge (`~인 것 같아요`). A flat opinion reads as AI.

**Code is a second source, marked as code.** Where the paper's public code
settles what the original leaves open, the fact enters as the code's (R18):
`공개 코드(\`<file>\`)에서 보면 …` inline, or a `논문 대 공개 코드` table in a
`::: details` when the differences are several. Name the file, and the
identifier when it helps. A code fact never enters 요약 (G6).

**A `D#` is an anchor, never the subject.** The token is a join key — the lint,
the pillar files and the site all resolve on it — not a name the reader knows.
So the sentence says the question in Korean and the `D#` rides along in
parentheses:

    GALA 는 로봇마다 머리를 두는데, 이 논문은 머리 하나를 같이 씁니다(D3GS).   ← 이렇게
    D3GS 에서 이 논문은 머리 하나를 같이 씁니다.                              ← 이렇게 말고

Say what is being decided, in the sentence's own words. Do not quote the
question's title, which the pillar file may reword.

This binds everywhere the reader reads a sentence: prose, callout bodies, a
section heading's Korean half, and the Korean inside a fence — a `probe-quiz`
question and its options, a `probe-term` body. It does
**not** reach the four places the token *is* the key — a table's question
cell, a heading's keyword slot, a `co-ten` label, and the `P# / D#` form naming
an allocation — because there the reader is looking at a label.

Anchor the question once per paragraph or bullet, on its first mention. A
second `(D3GS)` three lines down is noise. Saying what is decided is also what
stops `D3AG 과 충돌한다` — a sentence that satisfies the anchor rule while
telling the reader nothing.

---

## 2. Body Rules (R1–R18)

Free-form Korean markdown under a fixed four-act spine. There is no section
schema beyond the acts — a rigid spine would turn a re-telling back into a form
to fill in.

### 2-1. R1 — Four acts, always

```
1 무엇이 문제인가   — the problem, and where existing approaches stop
2 무엇을 바꿨나     — the core insight + the design. The paper's method
3 정말 되는가       — experiments, numbers, ablations
4 연구축에 무엇이 걸리나 — the axis layer: the paper beside its siblings on each `D#`, and what to check
```

Section count varies per paper, but the acts are always four. **Act 2
legitimately thins out** on a dataset, benchmark or survey paper — it then
covers what was built and the choices behind it (collection protocol,
annotation, splits, filtering) and stays short. Say so plainly rather than
inflating it. Act 4 for such a paper leans on what it adds to our corpus.

**Act 4 opens on a table the build draws** from `asks:`, so the body writes no
question table of its own and its prose does not read the rows back: it says
what a row cannot — which sibling chose otherwise, under what conditions the
number holds, what nobody has measured.

### 2-2. R2 — The heading spine

| Level | Carries |
|---|---|
| `#` | one sentence — **not** the paper's title |
| `##` | an act name, no content |
| `###` | a section title **and** its English keyword line |
| `####` | a sub-point inside a section |

```markdown
# <thesis — the one sentence worth remembering>
## 1 무엇이 문제인가
### <이 논문에만 맞는 제목> | <English Keyword> · <English Keyword>
#### <세부 논점>
```

- **`#` carries the thesis.** The header already prints the title from
  `title:`, so repeating it wastes the line. If the paper has a metaphor in it,
  this is where it goes. Exactly one H1, before act 1, and the 요약 tab's claim
  card carries the same sentence (G3). Do not write a one-paragraph summary
  into the body either — `summary:` is that paragraph.
- **`##` keeps its act number.**
- **`###` carries its English keyword line in the heading**, after a `|`.
  Written as the paragraph below, it reads as a stray sentence.
- **Section titles describe *this* paper.** Template titles are banned:
  "왜 이 문제가 생기는가" or "무엇을 시사하는가" fit any paper and therefore say
  nothing. Skimming the titles alone must convey the argument. Aim for a claim,
  not a topic — across different papers: "픽셀은 3D를 모른다" · "990 ms 의 벽" ·
  "FFN 하나를 공유했더니 전부 무너졌다".
- **No 원문 절번호 in the title.** Origin stays traceable through figure
  captions and equation labels.

### 2-3. R3 — Density: high

Roughly 20 lines per section expanded, and rewrites in this corpus run 650–1,300
lines per paper, both surfaces included. Quotes, numbers and our callouts stay
in the body. Only **equation derivations, training configs, task definitions
and appendix detail** are collapsed, with a container:

    ::: details <요약 라벨>
    | 항목 | 값 |
    |---|---|
    | … | … |
    :::

NOT a hand-written `<details>` (R13). The container body is ordinary markdown,
so tables and math work inside it.

The bar is the **restoration floor**: a reader who never opens the paper must
be able to explain the mechanism, the evidence and the numbers. Naming a
concept and moving on is a failure — say what it does *there*, and what
changes because of it.

### 2-4. R4 — Background: inline anchors only

Explain a term where it FIRST appears. No document-level primer, no
per-section primer, no global glossary — if the reader has to leave the
sentence, the explanation is in the wrong place.

Authoring syntax is `[<표시할 말>](term:<id>)`, a reserved link scheme resolved
by the renderer, with the definition body in a fence:

    ```probe-term
    {"id": "<id>", "title": "<Term>",
     "body": "<한 줄 정의 + 왜 여기 쓰이는지>"}
    ```

| Key | Meaning |
|---|---|
| `id` | matches the anchor's `term:<id>`, unique per document |
| `title` | the term as the paper writes it |
| `body` | one or two sentences — definition, then why it matters *here* |

**The definition opens at the anchor, inside the paragraph**, wherever the
fence sits after it — so do not place a fence for visual reasons, and do not
repeat an anchor to "bring the definition closer".

**First use means the first in the body**, a callout, a caption or a table
included. A name the field takes for granted — a model (π0.5), a benchmark
(LIBERO), a training term (SFT), a metric (IoU) — is still a term to a reader
who never opens the paper: anchor it, or gloss it in the sentence.

Aim for 12–20 anchors and count them into `terms:`. Every anchor needs a
definition and every definition an anchor. Each `id` is unique.

### 2-5. R5 — Context: five kinds, planted deliberately

These are what the original paper cannot give you. They come from reading
across our corpus.

**Three of them have a component and MUST use it.** Written as prose they
satisfy the rule and show the reader nothing. **A rewrite uses at least one of
the three.**

**1. 계보** — the line of work this sits in, in time order. If our corpus
already covered a paper in that line, link it.

    ```probe-lineage
    {"title": "<계보의 이름>",
     "items": [
       {"when": "YYYY-MM", "what": "<선행 연구 — 한 줄 정체>",
        "note": "<무엇이 장점이고 무엇이 남았나>",
        "link": "<url>", "link_label": "<표시할 라벨>"},
       {"when": "YYYY-MM", "what": "<지금 읽는 논문>", "current": true,
        "note": "<앞의 것들과 무엇이 다른가>"}]}
    ```

At most one entry carries `current: true` — the paper being read. That is what
turns a bibliography into a position. **Do not invent a lineage**: draw it from
the paper's own related work and from the rest of `tracks/analysis/`, and verify
each link resolves before citing it. `link` is always the paper's own arXiv
abstract, and the build adds the 재작성본 marker itself (§3-3). `when` is the
month of the paper's first arXiv version, whichever version was read. A paper's
계보 tab on the site is drawn from these entries: each one with an arXiv
`link` becomes an ancestor of this paper there, named by its `what` up to the
dash.

**2. 숫자의 지형** — the paper's key number placed against the others of its
kind (a human baseline, a hardware limit, another paper we read).

    ```probe-scale
    {"title": "<이 숫자는 어디쯤인가>",
     "rows": [{"label": "<비교 대상>", "n": <number>, "value": "<표시 형태>"},
              {"label": "<이 논문>", "n": <number>, "value": "<표시 형태>",
               "us": true}]}
    ```

`n` is the NUMBER, drawn linearly against the largest row, and `value` is how
it prints, and `us: true` marks this paper's row. Bars are linear on purpose:
when our row is a stub next to the top of the range, the reader should see it.

**3. 대조** — two or three things held apart, or one object decomposed.

    ```probe-split
    {"cards": [{"title": "<A>", "tag": "<짧은 꼬리표>",
                "body": "<본문>", "note": "<한 줄 논평>"},
               {"title": "<B>", "tag": "<짧은 꼬리표>", "us": true,
                "body": "<본문>", "note": "<한 줄 논평>"}]}
    ```

    ```probe-parts
    {"rows": [{"label": "<구간 이름>", "range": "<표기>", "state": "<이 구간의 상태>",
               "body": "<이 구간이 무엇인가>"},
              {"label": "<구간 이름>", "range": "<표기>", "state": "<이 구간의 상태>",
               "body": "<이 구간이 무엇인가>"}]}
    ```

`probe-split` for a contrast (2–3 cards), including a corpus paper that
prescribed something different for the same problem. Use `probe-parts` for one
thing cut into named regions. Every `probe-parts` field is inline markdown, so
a region the paper names with a symbol is written as math — `` $`S^{L}`$ ``,
`` 신원 $`e^{L}`$ `` — never as bare `S^L`, which prints its caret.

**`us` marks 이 논문의 자리** — the one card holding the position this paper
takes (like `us` on a `probe-scale` row and `current` on a lineage entry).
**At most one card, and often none**: two peers held apart, two rejected
alternatives, or two halves of the paper's own architecture are not the
paper's position. Reach for it when a card can be labelled `이 논문 — …`, and where
*we* stand goes in `note`. Cards are told apart by `title` and `tag`, never by
color.

**`state` is the rewrite's own word**, not a fixed vocabulary — how pinned
down a region is, which channel or stage owns it — as short parallel phrases.
**Every row carries a state, or none does**, and **at most four** distinct
states — past four, merge them or make it a table.

**4. 출처·배경** — where the technique came from, and why it arrives now. A
`co-ctx` callout and term anchors.

**5. 코퍼스 지도** — where this sits among what we have read, plus the question
nobody has answered yet. Act 4.

### 2-6. R6 — Figures: the paper's own, first

Architecture, pipeline, benchmark and hardware figures are hotlinked from
arXiv:

    ```probe-figure
    {"id": "<figure id from arxiv.py>", "url": "<absolute arXiv url>",
     "caption": "<한글 캡션>", "source": "Figure <n>, 원문 §<x.y>"}
    ```

**"First" is a ranking, and the rule most easily lost.** The figure that
carries the paper's central mechanism — the schedule, the pipeline, the
architecture the rewrite is named after — is cited in the section that
explains it. An Act 2 with no figure while the paper has one is wrong.

- **A figure left out is a decision to defend** — above all one that shows a
  mechanism, a timeline, a rig or a task set. Appendix figures count (R15).
- **"Unlinkable" means one thing**: LaTeXML drew the figure as inline `<svg>`
  (a TikZ/PGF picture), so there is no file behind it and `arxiv.py` reports
  an empty `url`. A figure exported to a standalone `.svg` and embedded with
  `<object data>` is an ordinary file and hotlinks like a PNG — do not redraw
  it. An unlinkable figure is redrawn or left unillustrated, never linked by a
  broken URL. **An algorithm listing** is transcribed as a captioned code block
  (R8) rather than redrawn as boxes: it is the paper's own artifact, line
  numbers and all.
- **A rewrite read from the LaTeX source has no figure to link.** The
  source's image files exist only inside its archive, and the next rule
  forbids mirroring them, so every figure is unlinkable and `figures:` is `[]`.
  The figure carrying the central mechanism is still owed to its section:
  redrawn as `probe-flow`, whose `why` names it
  (`원문 Figure 3 — HTML 판이 없어 링크할 그림 파일이 없음`), with a results
  plot carried as the table or `probe-scale` its numbers support. Figure,
  table and section numbers in a citation are the ones `arxiv.py` prints,
  counted in the source's own order as the PDF prints them.
- **Never mirror an image into the repo** — hotlink only, on copyright
  grounds, and `url` is absolute.
- Caption: translate the original caption to Korean. The origin goes in
  `source`, never in `caption`.
- **A caption is plain text** — escaped, not parsed, so `**강조**` and
  `` $`math`$ `` publish as their own characters. Write Greek letters and
  symbols as themselves (`α`, `s_min`, `H−d`) and carry emphasis in the
  paragraph next to the figure.
- **`source` is `Figure <n>, 원문 §<x.y>`** — split on its first comma, the
  head is the badge, the tail the origin, and with no comma there is no badge.
- Where the paper has NO corresponding figure and a sequence still needs
  showing, use `probe-flow` — never ASCII art, never raw HTML:

      ```probe-flow
      {"title": "<이 흐름의 이름>",
       "why": "<원문의 어느 그림도 이 지점을 덮지 못하는 이유>",
       "steps": [{"label": "<단계>", "note": "<조건이나 빈도>"},
                 {"label": "<단계>"}]}
      ```

  **`why` is required**: name which figure would have covered the point and
  why it cannot serve (none exists / inline SVG with no file). If the paper
  illustrates it, use `probe-figure`.

  **A list says "then", and two shapes say more.** Work that runs side by side
  over the same input is one row of `lanes`, and a step that repeats from an
  earlier one carries a `loop` back to it:

      {"lanes": [{"label": "<갈래>", "note": "…"}, {"label": "<갈래>", "note": "…"}]}
      {"label": "<단계>", "note": "…", "loop": {"to": "<되돌아갈 앞 단계의 label>", "label": "<반복 조건>"}}

  `hot: true` marks what to look at first. Two parallel paths written as
  consecutive steps, or a last step that says `… 에서 반복`, is the list hiding
  the shape. `loop.to` is the earlier step's `label`, exactly. Limits: ≤9
  rows. 2–3 lanes, each one step. 1 loop, both ends single steps, label ≤16
  characters. ≤2 `hot`. Past those it is two flows.

### 2-7. R7 — Math

- Inline math is `` $`X`$ ``. Display math goes in a `probe-eq` fence, which
  carries its reading line and symbol table with it. `tex` and each `sym` are
  raw LaTeX with no delimiters — a `sym` written `` $`X`$ `` nests one span in
  another. Two symbols in one cell are one
  LaTeX string (`K_{p},\ K_{d}`). Full dialect and its failure modes: §3-1.

      ```probe-eq
      {"read": "<이 식을 한국어 문장으로 읽으면>",
       "tex": "<LaTeX, 구분자 없이>",
       "symbols": [{"sym": "<LaTeX, 구분자 없이>", "name": "<이름>", "note": "<설명>"},
                   {"sym": "<기호>", "name": "<이름>", "note": "<설명>"}]}
      ```

  The reading line is the point of the fence — every equation carries one.
  `symbols` is a grid with no header row, so do not add one.
- **Explain DISPLAY equations only.** Inline symbols are handled by term
  anchors (R4).
- **First occurrence only.** A symbol that returns later gets a back reference
  or nothing.

### 2-8. R8 — Code: language **and** caption

Pygments language highlighting — the paper's pseudocode, our mapping code,
configs, diffs. The info string carries two things:

    ```<lang> <한글 캡션>
    <code>
    ```

    ```python 학습 스텝 — 계단 스케줄 + 앞부분 마스킹

- **The language is mandatory** (it prints as the block's chip).
- **The caption is mandatory too** — everything after the first space. One line naming what the block
  *demonstrates* is what turns transcribed pseudocode into an exhibit. Write it
  in Korean, as a noun phrase, and never name the language, which the chip
  already says.
- **A paper's algorithm listing is `pseudo`** — the build's own lexer for
  it, which colors keywords, line numbers and notes. The body is three
  layers, each in one form: the paper's line numbers as `N:`, the paper's
  statements in its own English, and every note — the paper's `▷` comments
  and ours alike — after `#`, in Korean. A translated statement reads as a
  note and a note in English reads as a statement, so neither is written.
  A note says what the line does for the method — a value, a reason, what
  is skipped — rather than restating the line, and the prose under the
  block cites lines by their number.
- **The code font covers only the characters this corpus uses**, and the build
  reports a gap (`mono font gap`). Use an ASCII stand-in or base letter plus
  combining accent (x̂ / z̄, not the precomposed ẑ, and `||` for norm bars, not
  `‖`, and `(1)`, `(2)`, not `①②`). Genuine paper notation belongs in inline
  math (§3-1), which has no such gap.

### 2-9. R9 — Callouts: five roles, mechanically applied

Authored as GFM alert syntax, which this renderer maps to the five roles:

```markdown
> [!CAUTION] <선택 라벨>
> <본문>
```

The text after the marker is an optional label. Without one the role's own name
is used. Never write the `co-*` class by hand.

| marker | class | role | test question |
|---|---|---|---|
| `[!NOTE]` | `co-key` | 작동 원리 | explains why/how it works |
| `[!TIP]` | `co-win` | 확인된 이득 | a measured result (numbers) |
| `[!WARNING]` | `co-warn` | 한계·비용 | a cost, failure mode, limit |
| `[!CAUTION]` | `co-ten` | 질문을 흔든다 | what the corpus took for granted on a `D#` is shaken |
| `[!IMPORTANT]` | `co-ctx` | 논문 밖 맥락 | lineage, background, corpus |

- **`co-ten` is ACT-4 ONLY.** A problem the paper points out about itself is
  `co-warn`. Without this discipline the things that matter *to us* are
  visually buried among the things that merely matter.
- **Author-stated limitations close ACT 3**, as `co-warn`. They must not land
  after Act 4's verification plan — the authors' admission is an INPUT to our
  plan, not a footnote to it.
- **One point per callout, and at most 400 printed characters** — counted on
  what the reader sees. Past that it is a section wearing a border. A run of author-stated limitations is one clause
  each, with the elaboration in a `::: details` under it.

### 2-10. R10 — Resource links

What you author is the `kind|url` pair. Labels, order and marks are the
site's.

- **Six kinds, and only these**: `arxiv` `code` `weights` `data` `site` `demo`.
  An unknown kind is dropped rather than guessed at.
- **A URL the operator gives, or the paper gives as its own, is written as it
  stands.** It needs no opening and no confirming.
- **A project page is a link, never a source.** Write it as `site|<url>` and do
  not open it, whoever gave it. Nothing in the rewrite is drawn from it.
- **A URL found any other way** — a search, the authors' repository or model
  card — is opened first and must name this paper (its arXiv id or title).
  Never guess a repository owner, never construct a model-hub path.
- **Never ask the operator to allow a host for a link.** A page the network
  refuses is an unconfirmed one, and the run goes on.
- **Unconfirmed → leave the slot empty.** Do not write "없음". A short link row
  is itself reproducibility information.
- Write them in any order, and write no `P#` chip and no eyebrow into the body.

### 2-11. R11 — Quizzes

Exactly one per section, three options, one correct.

    ```probe-quiz
    {"q": "<질문>", "options": ["<A>", "<B>", "<C>"], "answer": <0-2>,
     "why": "<왜 정답인지 + 나머지 둘이 왜 틀렸는지>"}
    ```

The explanation must say why the *other* two are wrong. One that only restates
the answer teaches nothing. The quiz locks on the first click, so write three
options a reader could plausibly hold, not two obvious throwaways beside the
answer. Each quiz prints folded to its question, so the question alone is what a
reader decides to open it by.

### 2-12. R12–R14 — Implementation and authoring traps

- **R12. Visual rules are the site's, not the author's** (`site/CLAUDE.md`).
  No inline styles, no `<style>`, and no blank paragraph, `&nbsp;` or `<br>`
  to open space — every component sets its own. Never re-add chrome the page
  already prints: the hairline over every `###`, the act divider's rule, a
  component's title band. A `###` prints no `#` link, so refer to another
  section in words.
- **R13. No raw HTML.** The parser runs with `html=False`, so a tag in the
  source — `<br>` in a table cell, `<b>` in prose, a hand-written `<details>` —
  prints as its own characters. Emphasis is `**…**`. A table cell that needs two parts takes
  ` / ` or a parenthesis (`Pull Tissue (Grasp / Place)`), and anything larger is
  a component. A token or placeholder the paper itself spells in angle brackets
  (`<SEG>`, `<object>`) is text and stays.
- **R14. A `**` run cannot close between a closing paren and a Korean
  particle** — see §3-2.

### 2-13. R15 — The appendix is a source, not an annex

In this corpus the appendix is the second half of the source, and R3's
restoration floor is not reachable without it. Typically it holds:

| Usually in the appendix | Why the rewrite needs it |
|---|---|
| **Limitations / Future Work** | R9 requires the author-stated limitations to close Act 3. On many papers that section exists ONLY in the appendix |
| Related Work | the honest input to the 계보 component (R5) — the authors' own placement of their work |
| The rig | robot, DoF count, cameras, sensors, control rate, **what the observation vector actually contains**. The main text says "proprioception", and the appendix says which 45 numbers |
| Training recipe | steps, batch, what was frozen, how a new parameter was initialised, which rows share a checkpoint |
| Baseline settings | the one hyperparameter that is not symmetric between the method and its strongest baseline |
| Evaluation protocol | trial count, time limit, how a partial-credit score decomposes |
| Algorithm listings | the method as executable steps — see R6 on transcribing them |
| Per-task tables, ablation curves, error analysis | the numbers Act 3 argues from, and the figures that show their shape |

- **A section with real content that the rewrite ignores is a decision to
  defend** (as with a figure, R6).
- **Cite the section you took it from** — `(부록 D.2)`, `원문 부록 F.4` — in
  prose and in a figure's `source`. It is the only way a reader can go back,
  and it is how a mis-attribution gets caught.
- **`appendix:` in the front matter lists what you drew on** (§1) — the key
  makes the sweep a step performed rather than one meant.
- Appendix detail is exactly what `::: details` (R3) is for. Collapsing it is
  fine, but leaving it out is not.

### 2-14. R16 — Terms: the field's word, not the dictionary's

A term of art is written the way Korean researchers in this field say it. The
failure is the **dictionary calque**: an English term of art replaced by the
everyday Korean word for its literal sense. The reader has to translate it
back before they recognise the concept, and every sentence that carries it
reads as a translation — the flow breaks on the noun.

| The paper writes | Calque — never | Write |
|---|---|---|
| attention head, action head | 어텐션 머리, 행동 머리, 출력 머리 | 헤드, 행동 헤드 |
| frozen backbone, freeze the encoder | 얼린, 얼려, 얼리는, 얼립니다 | 고정한 백본, 인코더를 고정한다 (동결) |
| backbone | 뼈대, 등뼈 | 백본 |
| attention, cross-attention | 교차 주의, 자기 주의 | 어텐션, 교차 어텐션 |
| prompt | 지시문 | 프롬프트. A task instruction is 언어 지시 |
| time step, optimizer step | 걸음 | 스텝 |
| loop, closed loop | 고리, 닫힌 루프 | 루프, 폐루프 |
| perturbation | 흔들기 | 섭동 |
| noise, denoising | 잡음 | 노이즈, 디노이징 |
| feedback | 되먹임 | 피드백 |
| actor, critic | 행위자, 비평자, 비평가 | 액터, 크리틱 |
| flow matching | 흐름 정합, 흐름 매칭, 플로 매칭 | 플로우 매칭 |
| ablation | 어블레이션, 제거 실험 | 절제 실험 |
| fine-tuning | 파인튜닝 | 미세조정 |
| held-out | 보류 | 홀드아웃 |
| sampling | 표집 | 샘플링 |
| action chunk | 행동 묶음, 행동 덩어리 | 행동 청크 |
| feature map, attention map, heat map | 특징 지도, 어텐션 지도, 열지도 | 특징 맵, 어텐션 맵, 히트맵 |
| point cloud | 점구름, 점 구름 | 포인트 클라우드 |
| gripper | 집게 | 그리퍼 |
| dexterous hand | 덱스터러스 핸드, 덱스터러스 손, 다손가락 손 | 다지 손 |
| embodiment | 로봇 몸, 임바디먼트 | 임베디먼트 |
| proprioception | 고유감각, 고유 감각 | 고유수용감각 |
| parameterization | 매개화 | 매개변수화 |
| harness | 하니스 | 하네스 |

`site/builder/draftcheck.py` searches a rewrite for every entry of the middle
column, so an entry there is the word itself, comma-separated. A hit that
carries the literal sense (case 3) or the paper's own name stays.

**The test is the lab meeting**: the word a Korean researcher in this field
would say aloud, or print in a Korean paper. It sorts every term into one of
three cases:

1. **An established Korean term** — the one a Korean textbook prints: 정책,
   보상, 잔차, 사전학습, 증류, 교사·학생 모델, 파지. Write the Korean.
2. **A term the field speaks in English** — 헤드, 백본, 어텐션, 토큰, 임베딩,
   그리퍼, 롤아웃. Write the loanword in Hangul. An acronym stays in Latin
   (VLA, MLP, KL). Torn between this case and the first, take the loanword: a
   reader recognises 헤드 at once and has to decode 머리.
3. **The literal, everyday sense** — the robot's head camera, a mug's handle.
   Ordinary Korean: 머리 카메라, 손잡이. A word translates when it means the
   thing itself.

- **A name stays a name.** A method or module the paper names is written as
  the paper spells it where it is used as a name (`Next-Interaction Head`).
  Described in a sentence, its head noun follows the three cases (다음
  상호작용 헤드).
- **One form per term, across the whole file** — 상세, 요약, captions, term
  bodies, quizzes. 전이 and 옮기기, or 결과 판정 and 채점, in one rewrite
  read as two different things. Where the table settles the form, every rewrite
  uses it, and no round of proofreading picks another.
- **The English rides once.** The term anchor's `title` (R4) and the `###`
  keyword line (R2) carry the paper's English, and prose does not repeat it in a
  parenthesis at every use (`헤드(head)`).

### 2-15. R17 — Korean that reads as written

A rewrite is read as Korean, never checked against the English. The patterns
below are what makes Korean read as machine-translated or machine-written,
cut to what a technical rewrite in 합쇼체 runs into (adapted from
[epoko77-ai/im-not-ai](https://github.com/epoko77-ai/im-not-ai), MIT). They
bind both surfaces, 요약's narrative as much as the body.

- **Meaning is fixed.** Avoiding a pattern never changes a number, a name, a
  quoted word, a causal claim or the **strength of a claim** — the paper's
  "~일 수 있습니다" does not become "~합니다", nor the reverse. Fidelity
  (R18, §1) outranks this rule.
- **A pattern counts when it repeats.** One "~에 대해" is Korean, but three in a
  paragraph are a translation. The rows marked *once* count on the first
  occurrence.

| Pattern | Reads like | Write |
|---|---|---|
| A preposition rendered as a postposition phrase | X에 대해 학습한다, X를 통해 얻는다, X에 있어서, X와 관련하여, X에 기반하여 | the particle itself: X를 학습한다, X로 얻는다, X에서 |
| A double particle | 시뮬레이션에서의 성능, 실물로의 전이 | the plain particle or a clause: 시뮬레이션 성능, 실물로 옮길 때 |
| An English passive (*once*) | 정책에 의해 생성된 궤적, 판단되어진다 | the agent as subject: 정책이 만든 궤적, and a single passive: 판단된다 |
| have / make / give + noun (*once*) | 높은 일반화 능력을 가지고 있습니다 | the verb or adjective: 일반화가 잘 됩니다 |
| An inanimate subject with an all-purpose verb | 이 결과는 ~를 보여 줍니다, 이 설계는 ~를 가능하게 합니다 | name the cause: 이 결과로 ~를 알 수 있습니다, 이 설계 덕분에 ~합니다 |
| A modifier of three phrases or more before the noun | 손끝 촉각을 매 단계 읽어 들이는 별도의 인코더 | split it: 별도 인코더가 매 단계 손끝 촉각을 읽습니다 |
| A pronoun opening sentence after sentence | 이는 ~입니다. 이는 ~때문입니다. | repeat the noun, or drop the subject |
| A significance stamp (*once*) | 시사하는 바가 큽니다, 주목할 만합니다, 결론적으로 | delete it, or state the result it stands for |
| A cleft or an inverted close | 핵심은 X입니다, ~하는 이유입니다 | subject and predicate joined: X가 핵심입니다, 그래서 ~합니다 |
| A formal-noun close | ~라는 것입니다, ~라는 점입니다 | close on the predicate: ~입니다 |
| "A가 아니라 B" in a chain | three contrasts in a section | keep the strongest one and state the others directly |
| A metaphor where the plain word would do | 세 축으로 나뉩니다, 하나 짚어 둘 것은, 설계 전체를 받칩니다, 이 렌즈로 보면, ~의 결 | 세 가지로 나뉩니다, 덧붙일 것은, 설계 전체의 전제입니다 — the literal axis of a joint or a plot stays |
| One ending four sentences running | ~합니다. ~합니다. ~합니다. ~합니다. | vary the ending (~였습니다, ~니까요, ~지요) or join two sentences |
| Every sentence the same length | a paragraph of even, mid-length sentences | one short sentence, one long one joined from two neighbours — no new content |
| Bold on every sentence | `**` in most lines of a paragraph | bold the one point the paragraph exists for |
| A dash aside in sentence after sentence | ~입니다 — ~. ~합니다 — ~. | a comma, a parenthesis or its own sentence |

What these patterns never touch: a term R16 settled, a number, a name, the
paper's quoted words, a code identifier.

### 2-16. R18 — Every claim has an owner and its conditions

A right number in the wrong mouth misleads as much as a wrong one. Every
sentence that states a fact has one of four owners, and the reader can tell
which:

| Owner | Written as | Rests on |
|---|---|---|
| The paper | a plain statement, cited | the original, at the strength it states it |
| The code | marked as the code's (§1) | the file named |
| The corpus | the rewrite named or linked | that rewrite, read for this sentence |
| Us | marked as ours (`우리 해석으로는 …`), hedged (§1 "Stance") | nothing the reader can check |

- **A reason is a claim.** Why a design was chosen or a number moved: when
  the paper does not say it, the sentence is ours and marked, or it says the
  paper gives none.
- **A number keeps the conditions it was measured under** — whatever the
  paper attaches to it, such as the model or the task set. Numbers from
  different conditions are not merged, nor compared without naming the
  difference. This binds hardest where room is least: 요약, callouts, quizzes.
- **A hedge survives the translation.** A Korean plain statement is the
  strongest form there is, so the paper's softer verb needs its own ending:

  | The paper writes | Write | Not |
  |---|---|---|
  | may, might, could | ~할 수 있습니다, ~할 수도 있습니다 | ~합니다 |
  | suggests, indicates | 저자들은 ~로 봅니다 | ~임을 보였습니다, ~입니다 |
  | struggles, is difficult | 어려워합니다, ~하기 어렵습니다 | 못 합니다, 불가능합니다 |
  | similar, comparable, on par | 비슷합니다 | 같습니다, 충분합니다 |
  | often, typically, largely | 흔히, 대체로 | (dropped) |
  | up to N | 최대 N | N |

- **A scope word is a claim.** A word that speaks for every case (모든, 최초)
  stands only where the paper uses it. Otherwise the sentence narrows to what
  was measured.
- **A value read off a figure is approximate**, and read from the image, not
  inferred from the text around it.
- **A claim about the corpus is checked against it** — another paper from its
  rewrite, the corpus as a whole with `site/query.py` — and scoped to 우리
  코퍼스.
- **One claim, one scope** — in every place the file restates it.

R17's "meaning is fixed" keeps the strength the paper gave a claim, and this
rule keeps everything else the paper attached to it.

---

## 3. What Publishes as Literal Text

The failures below are not parse errors. The source is valid Markdown and the
sentence still reads correctly in the file — the page just prints the notation
instead of rendering it. Raw HTML fails the same way (R13).

### 3-1. Math: three accepted forms, and nothing else

| Form | Use |
|---|---|
| `` $`X`$ `` | inline math — backticks INSIDE the dollars |
| `$$X$$` alone on a line at **column 0** | a single-row display equation |
| a ` ```math ` fence at column 0 | a multi-row display (`\\` row breaks) |

Everything else is text to this parser and reaches the page as itself:

| Written | Published as |
|---|---|
| `$X$` | `$X$` — there is deliberately no plain-`$` rule, because Korean prose quotes prices and a lone `$` would silently open a formula |
| `` `$X$` `` | a code span, and the math never runs |
| `\(X\)` / `\[X\]` | `(X)` / `[X]` — the backslashes are Markdown escapes and vanish |
| `$$X$$` indented under a list item | the raw `$$X$$` |

A display equation belonging to a list item is pulled out to column 0 — or,
preferably, written as a `probe-eq` fence (§2-7), the only form that carries a
reading line and symbol table.

**Code span vs. math.** Backticks for literal source tokens (identifiers,
config keys, dtypes, CLI flags), tensor shapes and numeric specs, and inline
math for genuine paper notation (Greek letters, variables, sub/superscripts,
operators, set and interval notation). The discriminating signal is a Greek
letter, a LaTeX macro, a math operator or an equation `=` — never `×` / `·` /
`_` alone, which occur in shapes and specs too.

**Notation outside math prints as typed.** A superscript, a braced subscript or
a LaTeX command written bare — `S^L`, `x_{t+1}`, `\lambda` — publishes its
caret, braces and backslash, and a one-letter subscript `x_t` publishes its
underscore. Every field that renders Markdown takes inline math, so there the
symbol goes in `` $`…`$ ``, and a formula goes in one span rather than a span
per symbol (`` $`z = P_{h} u_{h}`$ ``): prose, table cells, callouts, a term or
quiz body, a symbol `note`, a `probe-parts` row, a `probe-flow` step, a split
card's `title`, `tag`, `body` and `note`, a scale `label`. A plain-text field
takes no math — a caption (§2-6), a `probe-eq` `read` line, a term `title`, the
heading's English keyword, a `::: details` summary:

- A lowercase superscript is its Unicode character (`pᵈ`, `Tʳᵉᶠ`). A capital
  superscript (`ᴸ`, `ᵀ`) has no glyph in the site's fonts and falls to the
  reader's system font, so it is written in words — `왼팔 토큰`, `Gᵢ 의 전치`
  — here, and as math everywhere else.
- A one-character subscript is its Unicode subscript where one exists (`Pᵢ`,
  `x₀`, `Aₜ₊₁`). A capital (`H_R`) or a word (`s_min`) keeps the underscore.
- One field writes its subscripts one way: when any of them keeps its
  underscore, all of them do (`τ_a`, `τ_f`, never `τₐ`, `τ_f`).

KaTeX renders server-side at build time, so a macro that works in KaTeX works
here. There is no macro whitelist to memorize.

### 3-2. Emphasis that never closes

CommonMark closes an emphasis run only where the delimiter is
*right-flanking*, and a `**` between punctuation and a letter is not. In Korean
that is an ordinary sentence shape: a parenthetical gloss, then a particle.

| Write | Not |
|---|---|
| `**<구A>**(<보충>)과 **<구B>**(<보충>)로` | `**<구A>(<보충>)과 <구B>(<보충>)**로` |

Both markers publish as literal asterisks, and the sentence still makes sense
on the page, which is why it survives review. Bold the phrase, not the phrase
plus its parenthesis.

### 3-3. A bare URL is not a link

`linkify` is off, so a bare `https://…` in prose renders as plain text. Every
URL is explicit `[텍스트](…)` link syntax, which also keeps the prose readable.
Inside a code span a bare URL is fine and stays literal.

An `arxiv.org/abs|html|pdf` link whose id has a rewrite in `tracks/analysis/` gains a
재작성본 marker to that paper's page automatically, in prose and in a
`probe-lineage` rail alike — so link the arXiv page and never write a
`../<id>/` site path by hand.

---

## 4. The 요약 Surface (G1–G6)

One screen that answers "what is this paper, and why should I care" before the
reader commits to the body. It is authored as a `::: glance` container at the
end of the file, after act 4's last section. The build carves it out before
the body renders, so nothing inside it reaches 상세:

````markdown
…act 4's last quiz…

::: glance

```probe-hub
{…}
```

<내러티브 — 8–10 연, [문제] · [방법] · [결과] · [한계]>

```probe-rail
{…}
```

:::
````


### 4-1. G1 — Written from the original, like the body

요약 is written from the original and cites it the same way, never by
shortening the body: a digest of a digest inherits every choice the body made.
The two surfaces share the thesis line and the act order, but **no sentence is
copied from the body**.

### 4-2. G2 — The spine, in this order

```
probe-hub      중심 주장 카드 — the thesis, one line, a few numbers, one figure
<내러티브>       flowing Korean prose in four tagged moves, no bullets
probe-rail     팩트 레일 — 어떤 판본 · 무엇에 · 얼마나 · 어떤 조건에서
```

Three parts, always, in that order — the reader's path is
**claim → story → conditions**. The evidence itself (figures, equations,
per-row numbers) is the body's.

### 4-3. G3 — `probe-hub`, the claim in one card

    ```probe-hub
    {"thesis": "<한 문장 — 논문 제목이 아니라 연구축이 읽어낸 테제>",
     "line": "<무엇을 어떻게 바꾸는가 — 한 줄>",
     "figure": "<figure id>", "caption": "<한 줄 캡션>",
     "facts": [{"k": "<지표 이름>", "v": "<값 · 단위>"},
               {"k": "<지표 이름>", "v": "<값 · 단위>"}]}
    ```

- `thesis` is the body's `#` — the same sentence, because a page cannot argue
  two theses. It is **not** the paper's title, which the header already prints.
- `facts` — **2 to 4**, and each must be a number the paper itself states. Past
  four they stop being headlines and become a table.
- `figure` is optional and, when present, is the figure a reader would keep if
  they could keep only one. It is cited by id, never by URL, and the id must
  be one the body's own `probe-figure` (R6) declares. It also goes in
  `figures:` (§1).

### 4-4. G4 — The narrative

Flowing Korean prose — a colleague telling you what the paper does, not a
report. The body argues, and this talks.

| | |
|---|---|
| Length | **8–10 연**, 900–1,100 printed characters (hard bounds 750–1,350) |
| Shape | stanzas of 2–4 sentences, one beat per stanza: 무슨 일 → 그 결과 → 이유. The stanza's **first sentence carries it** — the page highlights it, so the marked sentences alone read as the story |
| Moves | four, in order — **문제** (what was blocked, and why) → **방법** (what the paper changes) → **결과** (what the experiments show) → **한계** (the authors' own limits). The stanza a move starts on opens with its tag: `[문제] …`, `[방법] …`, `[결과] …`, `[한계] …` |
| Register | 폴라이트-캐주얼 종결 (`~요` / `~ㅂ니다`), 괄호 방백 허용, 감탄은 진짜일 때만 |
| Closing | the last stanza is a **한 줄 토** built from the paper's own stated limits, inside `[한계]` |

Hard constraints:

- **Each tag exactly once, in order.** `[문제]` opens the first stanza and
  `[한계]` one of the last two. Where 방법 and 결과 start is the author's
  call — the stanza's role decides it, not its first word (a stanza that
  diagnoses the cause is still 문제 even when it opens on 그래서).
- **No bullets, no headings, no numbered lists, no quote blocks.** A list here
  is a summary wearing prose clothes. The four tags are the only structure the
  prose carries.
- **Every number in it appears elsewhere with a citation** — the rail or the
  body. The narrative itself carries no source marks, since they would
  break the read.
- **No opinion the paper does not hold** (G6). Relaying is the whole job here.
- **Not `summary:` again.** That is 2–3 sentences read cold, and this is a
  different artifact at ten times the length and does not restate it phrase for
  phrase.

### 4-5. G5 — `probe-rail`, the conditions beside the prose

    ```probe-rail
    {"items": [{"k": "<항목>", "v": "<값>", "note": "<선택 — 한 줄>"}]}
    ```

**5–7 items.** The rail answers the questions a reader forms while reading the
narrative, so it is keyed by question, not by a fixed schema:

| The question | Typical item |
|---|---|
| 무엇을 읽었나 | the exact version and date |
| 무엇에 적용했나 | the models, backbones or datasets the method was put on |
| 얼마나 | the two or three headline numbers |
| 어떤 조건에서 | rig, hardware, control rate, trial count — whatever the claim depends on |
| 무엇과 비교했나 | baselines and benchmarks |
| 저자는 무엇을 못 한다고 했나 | the author-stated limits, in three or four words |

The last row is not optional padding: without it the tab reads as advocacy.
The rail is **information, not decoration** — a rail of restated adjectives is
worse than no rail.

### 4-6. G6 — What 요약 may not contain

- **No `D#`, no `context/` material, no our-view opinion.** Our layer is act 4
  of the body. Here it would put a claim the paper never made one stanza away
  from the paper's own numbers.
- **No number that is not in the original.** Nothing is computed for effect, and
  a ratio the paper does not state is not ours to print.
- **No code fact.** What the public code settles stays in the body, marked as
  the code's (§1 "Code is a second source").

---

## 5. Enforcement

The build checks the published artifact: `site/build-site.py --strict` fails
on any rule a module enforces (which module checks which rule:
`site/CLAUDE.md`), and CI builds with `--strict` on every PR and on `main`.
`.github/linters/check-decision-refs.py` checks that every `D#` cited exists — an
unresolved one prints as plain text, so the build cannot see it as wrong.

Everything else in §1–§4 is review — the prompt's self-check. The rules code
cannot see decide whether 요약 is worth having: whether the narrative sounds
like a person, whether it relays an opinion of ours without naming a `D#`,
whether each move starts where its role does, and whether the marked first
sentences alone tell the story.
