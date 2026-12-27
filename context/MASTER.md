# Probe
> Research scout for hand-centric dexterous manipulation.

---

# Research Context — Hand-centric Dexterous Manipulation

> **Agent usage**: This file is the *static, cross-cutting* **global anchor** — Purpose, Long-term Context, the Pillars overview, and cross-pillar references. Per-pillar working context (Scope, Anti-topics, Open Questions) is **owned by `context/P0–P8.md`**, which the retrieval agent reads (never writes). Findings go to `tracks/scouting/P#/YYYY-MM-DD.md` (one file per run, per pillar).

---

## 0. How to use this file [STABLE]

**What lives where**
- This document (`MASTER.md`) is the **global anchor**: cross-cutting content that is not specific to one pillar. It is *not* a superset of the pillar files.
- `context/P0–P8.md` are the **owners** of their pillar's Scope, Anti-topics and Open Questions. A pillar's tracked literature is not kept here: it is every rewrite whose `pillars:` files it under the pillar (`tracks/scouting/AUTHORING.md` §5-6). Edit the pillar file for pillar content; edit this anchor only for cross-cutting content.

**Section markers**
- `[STABLE]`: changes rarely (purpose, scope)
- `[LIVING]`: updated as research progresses
- `[AGENT-INPUT]`: retrieval agent conditions on this — keep signal-dense

**Update protocol**
- Purpose / Scope of work: change only with deliberate review (semantic shift, not phrasing)
- Pillars: structure stable; the open questions and their threads evolve as evidence accumulates

**Output formatting & authoring rules**
Output format is one contract per track — `tracks/scouting/AUTHORING.md`, `tracks/analysis/AUTHORING.md`, `tracks/comparison/AUTHORING.md`. The agent reads its track's contract before producing any output. Do not duplicate formatting rules here; edit the contract instead.

**Audience**: maintainer (self, future-self) + AI retrieval agent + future collaborators. Keep terminology accessible without sacrificing precision.

---

## 1. Purpose [STABLE]

This document serves *two coupled functions*:

1. **Filter (outward)** — enables the retrieval agent and collaborators to surface external content (papers, methods, ideas) that bears on the pillars' open questions, and to set the rest aside. Requires signal-density and structured fields.
2. **Anchor (inward)** — keeps the open questions each pillar asks and the threads followed on each. Counters drift when external noise (trends, hype) pulls: a paper is read for what it adds to a question, not for whether it agrees with an answer.

**Audience scope**: future-self + AI retrieval agent + future collaborators
**Question depth**: skeleton (the questions that shape a pillar; not every sub-question)

---

## 2. Long-term Context [STABLE → semi-LIVING] [AGENT-INPUT]

### 2.1 Field
Human-level dexterous manipulation spans a full stack — hardware that
expresses rich contact, data collection that preserves human interaction,
control, models that absorb multimodal supervision at scale, and evaluation
that makes iteration reproducible. The research this repo scouts can sit
anywhere on it.

### 2.2 Scope of work
The current scope is **raising task success on hand-centric, bimanual
dexterous manipulation**, by whichever method gets there — a learned policy:
how each part of it is built, what each choice buys and costs on a
dexterous, contact-rich task, what it carries across a long task, and the
human-to-robot data collection it learns from — and, beside it, the system
an agent composes in its place: code, tool calls, a skill library, a learned
policy called as one tool among others, measured against the learned policy
on the same dexterous task. Together these are the nine pillars of §3.
The rest of the stack is read where it bears on a pillar question and is not
scouted for its own sake. Reinforcement learning from scratch, and policies
trained in simulation and transferred to hardware, with no pretrained or
imitation-learned policy or composing agent in the loop, are outside it.

The context holds questions about this scope, never an answer or a bet on
one: the common default of a method's part is a **thread to be measured
against**, never a position to argue against, and where the operator's
stance lives instead is `context/CLAUDE.md`'s rule.

---

## 3. Pillars [STABLE structure, LIVING content] [AGENT-INPUT]

**Nine pillars (P0–P8)**. Eight are numbered along one flow — a human's motion
collected as robot data (P0), the corpora and benchmarks it joins (P1),
pretraining on them (P2), then the policy itself: what it observes (P3),
what it predicts of the world (P4), how its decoder acts (P5), the
timing of the action (P6) and, across a whole task, what it carries from
step to step and how the task is staged (P7). The ninth, P8, stands beside
that flow rather than on it: an agent composing the system in place of one
learned policy, which asks of every other pillar whether its part has to be
learned at all. A number places a pillar on or beside that flow; none is
ranked above another. An agent that only supplies a learned policy — the data
it collects or curates, the region it marks, the plan it checks, the stages it
hands down — is read by the pillar that owns the thing supplied; P8 takes the
paper when the agent's own part of the system is what it varies or measures.

Each pillar file owns its own scope, scouting lens, anti-topics and open
questions. This table is the index — what a pillar owns in one
line, how many questions it holds, and where the rest of it lives. The ids
themselves are the `#### [D…]` headings of each pillar file. A pillar's scope restated here
is a second copy to keep in step, so it is not restated.

| Pillar | Owns | Questions | File |
|---|---|---|---|
| P0 — Retargeting & Data Collection | how human motion becomes robot training data — the retargeting map, its yield, the human-in-the-loop handover, where operator time goes, how few human inputs reach a running robot | 5 | `context/P0.md` |
| P1 — Datasets & Benchmarks | the corpora, which demonstrations they keep, and the instruments that measure on them | 4 | `context/P1.md` |
| P2 — Pretraining & Adaptation | the questions upstream of deploy — corpus × recipe × adaptation — and what they cost to protect afterwards | 5 | `context/P2.md` |
| P3 — Observation Design | what happens to sensing before it reaches the policy — spatial registration, per-finger contact attribution, the encoder, where in the view the policy reads | 5 | `context/P3.md` |
| P4 — Forward Prediction | how a predictive model of dynamics folds into the stack — role, integration, prediction space (latents and pixels to touch and wrench), conditioning | 4 | `context/P4.md` |
| P5 — Action Decoder Architecture | how the action decoder is built — its input from the backbone, its structure, its generation process, its output space | 4 | `context/P5.md` |
| P6 — Action Timing & Motion Quality | the action's time axis — the rate signals arrive and actions leave at, where execution speed is set, how chunks join | 3 | `context/P6.md` |
| P7 — Memory & Long-Horizon Structure | what a policy carries across steps and how a long task is staged — memory, decomposition, progress, recovery | 4 | `context/P7.md` |
| P8 — Robot-Use & Robot-Dev Agents | a system a robot-use or robot-dev agent composes in place of one learned policy — where the learned layers end, when the agent acts, what it reads to revise, what carries to the next task, what the two are compared on, how fast the build loop turns | 6 | `context/P8.md` |

Retired: **D17**, **D18**, **D6ZD**, **D4NT**, **D5QT**, **D4QX**, **D5SH**, **D5DQ**, **D8SD**, **D9WZ**, **D7VC**, **D5ZL**, **D9ZP**.
A retired id is never re-issued. When a question folds into another, every
citation of the retired id in `tracks/analysis/`, `tracks/comparison/` and
`tracks/scouting/` is rewritten to the id it folded into — or dropped, where
it became a premise rather than part of another question — so no published
page points at it.

---

## 4. Venue Priority [AGENT-INPUT]

| Tier | Venues |
|------|--------|
| 1 | CoRL, RSS |
| 2 | ICRA, IROS |
| 3 | T-RO, RA-L (journal — archival weight) |
| 4 | arXiv raw (cs.RO, cs.LG) — noisiest, lowest default weight |
| — | NeurIPS/ICML robotics workshops — read only if pinned author |

---

## 5. Cross-pollination Budget [AGENT-INPUT]

1 paper per pillar per slot from an adjacent field that plausibly transfers. A
slot is a 14-day block counted from Monday 2026-01-05, numbered
`n = ⌊days since 2026-01-05 ÷ 14⌋`; its field is A–D by `n mod 4` (A at 0), so
the four fields cycle in eight weeks. Rotating:
- **Slot A**: continual learning / catastrophic forgetting / PEFT (P2 adjacency)
- **Slot B**: generalist robot-policy architecture advances broadly (π, OpenVLA, self-improving policies)
- **Slot C**: spatial-geometric / multimodal fusion representation (P3 adjacency)
- **Slot D**: tactile sensing in prosthetics / neuroscience

---

*End.*
