# context/CLAUDE.md

Rules for the human-owned research context. How a pillar file is written and
how a pillar is added is the operator guide `context/SETUP.md`.

## The read-only boundary

`context/` is the research input, and an agent does not edit it. A run that
believes a pillar file is wrong or stale says so **in its report**, as a
proposal the human acts on. The one exception is `EVENTS.md`, which the
follow routine writes under `.claude/prompts/follow.txt`.

The context holds questions, never answers: the operator's answers and bets
live in the private method file (`tracks/distinction/templates/MY-METHOD.md`), so no
run reads a paper as evidence for or against a position.

The Scope, Anti-topics and Open Questions are **owned by the relevant
`P#.md`**. `MASTER.md` holds only what crosses pillars — Purpose, Long-term
Context, the pillar overview, Venue, Cross-pollination. A proposal names the
file that owns what it would change. What a pillar tracks is not context: it
is the rewrites filed under it, so a proposal to track a paper is a proposal
to rewrite it.
