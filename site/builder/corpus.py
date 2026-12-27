"""Discover the analysis rewrites the site publishes.

A rewrite is written from the paper's own arXiv original, so everything the site
needs — title, authors, pillars, links, the card preview — is declared in
the rewrite's own front matter. There is no second source to reconcile
against.

One rewrite per file, `tracks/analysis/<arxiv-id>.md` — flat, no per-paper folder.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import frontmatter
from . import glance as glance_mod

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ANALYSIS_DIR = REPO_ROOT / "tracks" / "analysis"

ID_RE = re.compile(r"^\d{4}\.\d{4,5}$")
# `generated:` — the day a rewrite was written, and optionally the clock time
# that separates two written on the same day.
_GENERATED = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?")
_PROOFREAD = re.compile(r"^(?:none|[1-9]\d*)$")
UNCLASSIFIED = "미분류"

_FENCE = re.compile(r"^```.*?^```", re.S | re.M)
_SPACE = re.compile(r"\s")

# `::: glance` — the short surface, carved out of the source before the
# article renders. It is a container rather than a file so that one paper stays
# one file (AUTHORING, "One file, two surfaces"), and carved out rather than
# rendered inline because it has its own component vocabulary and its own
# validation.
_SURFACE = re.compile(r"^:::[ \t]*(glance)[ \t]*\n(.*?)^:::[ \t]*$", re.M | re.S)


def split_surfaces(source: str) -> tuple[str, dict[str, str]]:
    """`(article, {"glance": …})` — a missing key stays absent."""
    found = {m.group(1): m.group(2) for m in _SURFACE.finditer(source)}
    return _SURFACE.sub("", source), found

# A `metric:` longer than this stops being a value and becomes a sentence — it
# is printed inside a chip on a card, so it has to survive at one line.
METRIC_MAX = 40
ALIAS_MAX = 24

# Pillar names mirror the pillar files' H1s and context/MASTER.md §3. This dict
# is the pillar set for the whole build: the display order is its declaration
# order and the id pattern is built from its keys, so adding a pillar is one
# entry here. An id outside it lands the paper in 미분류. A name is what every
# reader-facing surface prints for its axis — the axis-line chip, the home
# axis list, the `연구 축별` separator — and what the search box and ⌘K match a
# query against.
PILLAR_NAMES = {
    "P0": "Retargeting & Data Collection",
    "P1": "Datasets & Benchmarks",
    "P2": "Pretraining & Adaptation",
    "P3": "Observation Design",
    "P4": "Forward Prediction",
    "P5": "Action Decoder Architecture",
    "P6": "Action Timing & Motion Quality",
    "P7": "Memory & Long-Horizon Structure",
    "P8": "Robot-Use & Robot-Dev Agents",
}
# What an axis is in Korean — the subtitle under the name in an axis chip's
# popup, and a search term beside the name, so a query in Korean still finds
# its axis. Its keys are PILLAR_NAMES's; the build refuses to start on a
# mismatch, so a pillar cannot be added to one and forgotten in the other.
PILLAR_GLOSS = {
    "P0": "리타게팅 · 데이터 수집",
    "P1": "데이터셋 · 벤치마크",
    "P2": "사전학습 · 적응",
    "P3": "관측 설계",
    "P4": "미래 예측",
    "P5": "행동 디코더 구조",
    "P6": "실행 타이밍 · 모션 품질",
    "P7": "기억 · 장기 과제",
    "P8": "로봇 사용·개발 에이전트",
}
if PILLAR_GLOSS.keys() != PILLAR_NAMES.keys():
    raise RuntimeError("PILLAR_GLOSS and PILLAR_NAMES name different pillars")

PILLAR_ORDER = [*PILLAR_NAMES, UNCLASSIFIED]
PILLAR_RE = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, PILLAR_NAMES)))

# How many of a rewrite's declared pillars the site files it under. Front
# matter lists them most relevant first, and a paper that names four axes has
# named the two it is about and two more it touches. Every surface that counts,
# prints or filters on an axis reads exactly this many, so the number the axis
# line prints beside an axis is the number of papers clicking it returns.
FILED_PILLARS = 2

# What a rewrite's `asks:` line says its paper does to an open question
# (`tracks/analysis/AUTHORING.md` §1), and the word the page prints for it. The first
# two are what files a paper under a pillar; a part used as found does not.
ASK_VERBS = {"compares": "비교했다", "changes": "바꿨다", "uses": "그대로 썼다"}
FILING_VERBS = ("compares", "changes")
ASK_WHAT_MAX = 60
ASK_EVIDENCE_MAX = 90

# Link kind → (label, sort rank). THE single source for the resource links'
# labels and display order — AUTHORING §2-10 deliberately does not restate
# them, and states only the kind names, which is what an author types. The
# mark drawn beside each label is `components.SRC_MARKS`, keyed by the same
# kind. A rewrite declares `links:` as `kind|url` pairs in any order; this
# sorts them.
LINK_KINDS = {
    "arxiv": ("arXiv", 0),
    "site": ("Page", 1),
    "code": ("Code", 2),
    "weights": ("Model", 3),
    "data": ("Dataset", 4),
    "demo": ("Demo", 5),
}


# ── Landing order ───────────────────────────────────────────────────────────

# 최근 means the order the rewrites appeared on the site, and that is the order
# their files landed on `main` — not the clock `generated:` recorded. A rewrite
# written on Monday and merged on Friday shows up after everything merged
# before it, and the analysis list has to agree with what the reader watched
# happen. History here is rebase-merged, so it is linear: the commit that
# lands `tracks/analysis/<id>.md` sits where the merge put it, and git's own walk
# order is the merge order.
#
# A rewrite redone lands again: `analysis: update <id> rewrite (<alias>)` is a
# new paper to a returning reader, so it takes the newest slot. Which is why a
# landing is not "any commit that touched the file" — a repo-wide docs or
# refactor pass touches half the corpus in one commit and would shuffle the
# whole list into that commit. Only two things land a rewrite: the commit that
# adds the file, and a generated `analysis:` commit naming that paper's own id.
_LANDED = re.compile(r"^(?:tracks/)?analysis/(\d{4}\.\d{4,5})\.md$")
_RELANDS = re.compile(r"^analysis:\s+(?:add|update)\s+(\d{4}\.\d{4,5})\b")


@dataclass(frozen=True)
class Landing:
    """Where a rewrite sits in the merge order, and the day it got there."""

    rank: int    # 1 is the first rewrite ever landed; higher is more recent
    date: str    # `YYYY-MM-DD` of the commit that landed this version


def landings() -> tuple[dict[str, Landing], str]:
    """`{arxiv id: Landing}` read from git, plus the reason it came back empty.

    One `git log` over `tracks/analysis/`, newest commit first, keeping the first
    landing each file meets — its most recent one. A rewrite that lands twice
    (re-added after a delete, or redone under `analysis: update`) is as recent
    as the second time it landed, which is what a reader sees on the site.

    A file moved byte for byte is not a landing: `-M100%` reports it as a
    rename, which matches neither status below, and the walk goes on to the
    commit that added it. Hence the second path, `analysis/` at the root —
    most of the corpus landed there, and its dates are read from it.

    A build with no history to read (no repo, or a shallow clone that carries
    only the tip) gets an empty map and a sentence saying so, rather than an
    order quietly computed from one commit's worth of history.
    """
    git = ("git", "-C", str(REPO_ROOT))
    try:
        shallow = subprocess.run(
            [*git, "rev-parse", "--is-shallow-repository"],
            capture_output=True, text=True, timeout=30,
        )
        if shallow.returncode != 0:
            return {}, f"git is unreadable here ({_git_error(shallow)})"
        if shallow.stdout.strip() == "true":
            return {}, "the clone is shallow, so the merge order is not in it"
        walk = subprocess.run(
            [*git, "log", "-M100%", "--name-status",
             "--format=%x00%cI %s", "--", "tracks/analysis", "analysis"],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {}, f"git could not be run ({exc})"
    if walk.returncode != 0:
        return {}, f"git log failed ({_git_error(walk)})"

    newest_first: list[tuple[str, str]] = []
    seen: set[str] = set()
    day, redone = "", ""
    for line in walk.stdout.splitlines():
        if line.startswith("\0"):
            day = line[1:11]
            subject = _RELANDS.match(line[1:].partition(" ")[2])
            redone = subject.group(1) if subject else ""
            continue
        status, _, path = line.partition("\t")
        m = _LANDED.match(path.strip())
        if not m or m.group(1) in seen:
            continue
        stem = m.group(1)
        if status.startswith("A") or (status.startswith("M") and redone == stem):
            seen.add(stem)
            newest_first.append((stem, day))
    total = len(newest_first)
    return (
        {stem: Landing(rank=total - i, date=day)
         for i, (stem, day) in enumerate(newest_first)},
        "" if total else "no rewrite in `tracks/analysis/` has been committed yet",
    )


def _git_error(proc: subprocess.CompletedProcess) -> str:
    lines = proc.stderr.strip().splitlines()
    return lines[-1] if lines else f"exit {proc.returncode}"


@dataclass(frozen=True)
class Ask:
    """One `asks:` line — what the paper does to one open question."""
    code: str
    verb: str
    what: str
    evidence: str


def parse_asks(value: str) -> tuple[list[Ask], list[str]]:
    """`(asks, malformed lines)` from the `asks: |` block."""
    asks, bad = [], []
    for line in filter(None, (l.strip() for l in value.split("\n"))):
        cells = [c.strip() for c in line.split("|")]
        if len(cells) in (3, 4) and all(cells[:3]):
            asks.append(Ask(*cells[:3], cells[3] if len(cells) == 4 else ""))
        else:
            bad.append(line)
    return asks, bad


@dataclass
class Paper:
    stem: str                    # arXiv id — the file name
    path: Path
    front: dict
    body: str                    # the whole source below the front matter
    article: str = ""            # the body with `::: glance` carved out
    glance: object | None = None  # glance.Glance, or None when absent
    landing: Landing | None = None   # where it sits in the merge order

    @property
    def title(self) -> str:
        return self.front.get("title", "") or self.stem

    @property
    def authors(self) -> str:
        return self.front.get("authors", "")

    @property
    def pillars(self) -> list[str]:
        return PILLAR_RE.findall(self.front.get("pillars", ""))

    @property
    def filed(self) -> list[str]:
        """The axes the site files this paper under — `FILED_PILLARS` of them.

        `pillars` is everything the rewrite declared; this is the subset every
        reader-facing surface agrees on. A facet built on the full list would
        return papers under an axis their own card never prints, and its count
        would promise more rows than the click delivers.
        """
        return self.pillars[:FILED_PILLARS] or [UNCLASSIFIED]

    @property
    def primary(self) -> str:
        return self.filed[0]

    @property
    def decisions(self) -> list[str]:
        """The open-question codes the rewrite cites in its body or its `asks:`."""
        return sorted(set(DREF.findall(self.body)) | {a.code for a in self.asks})

    @property
    def asks(self) -> list[Ask]:
        """What the paper does to each open question, as the rewrite records it."""
        return parse_asks(self.front.get("asks", ""))[0]

    @property
    def generated_at(self) -> str:
        """`generated:` normalised to `YYYY-MM-DD HH:MM` — when it was written.

        The authoring stamp, and the order of last resort: it decides between
        two rewrites the git walk cannot separate — landed by one commit, both
        still uncommitted, or read by a build with no history at all. The clock
        time is what lets it, since a day routinely carries several rewrites,
        so a value that states only the date is read as `00:00`.
        """
        m = _GENERATED.match(self.front.get("generated", "").strip())
        return f"{m.group(1)} {m.group(2) or '00:00'}" if m else ""

    @property
    def date(self) -> str:
        """The day this version landed, which is all any chip or row prints.

        A rewrite redone under `analysis: update` prints the day the redo
        landed — that is the day the reader met what is on the page now. One
        that has not landed at all, the file there and no commit carrying it,
        prints the day it was written, because that is the only day it has.
        """
        return (self.landing.date if self.landing else "") or self.generated_at[:10]

    @property
    def order_key(self) -> tuple[int, str, str]:
        """Newest first under `reverse=True`, on landing rank before all else.

        Rank is the merge order (`landings()`); `generated_at` separates
        rewrites of equal rank, and the arXiv id descending settles the rest.
        Both tie-breaks are load-bearing: without them equal rows fall back to
        discovery order — `sorted(glob(...))`, i.e. arXiv id *ascending* — so
        the oldest id heads the list and nothing displaces it.
        """
        return (self.landing.rank if self.landing else 0, self.generated_at, self.stem)

    @property
    def order_token(self) -> str:
        """`order_key` as one string, for the list's own 최신순 to sort on.

        Zero-padded so a plain string compare reproduces the integer rank. The
        arXiv id is left off: the script already breaks the last tie with it.
        """
        rank, generated, _ = self.order_key
        return f"{rank:06d} {generated}"

    @property
    def published(self) -> str:
        return self.front.get("published", "")

    @property
    def links(self) -> list[tuple[str, str, str]]:
        """`[(kind, label, url)]` in R10's order.

        The kind rides along because it is what picks the mark drawn beside
        the label. An unrecognised kind is dropped rather than guessed at — a
        resource link with the wrong label is worse than a missing one.
        """
        ranked = []
        for item in frontmatter.as_list(self.front.get("links", "")):
            kind, _, url = item.partition("|")
            key = kind.strip().lower()
            spec = LINK_KINDS.get(key)
            if spec and url.strip():
                ranked.append((spec[1], key, spec[0], url.strip()))
        return [(kind, label, url) for _, kind, label, url in sorted(ranked)]

    @property
    def alias(self) -> str:
        """The paper's own codename, for a surface with no room for a title.

        A comparison's fork names each branch by this, beside the arXiv id.
        Optional, and empty is a real answer rather than a gap: a paper whose
        method the authors never name gets no alias and is shown by its id
        alone, which is what `tracks/analysis/AUTHORING.md` §1 rung 4 refuses to let
        anyone invent their way out of.
        """
        return self.front.get("alias", "").strip()

    @property
    def venue(self) -> str:
        """Where the paper was accepted (`CoRL 2026 (Oral)`), or "" for a preprint.

        Set only under the venue rule (`.claude/prompts/find-venue.txt`) — the venue's own
        accepted list, or the paper's arXiv record stating the acceptance —
        and always with `venue_source`, the page that says it.
        """
        return self.front.get("venue", "").strip()

    @property
    def venue_source(self) -> str:
        return self.front.get("venue_source", "").strip()

    @property
    def metric(self) -> str:
        """The result the paper is remembered by, in one printable fragment.

        `399.5 → 129.2 ms`, `25 Hz 폐루프`. The number is always *in* the
        summary already, but as prose — a card cannot pull it out of a sentence,
        so the rewrite states it once as its own field. Optional: a paper whose
        contribution is not a single number leaves it empty rather than having
        one invented for it.
        """
        return self.front.get("metric", "").strip()

    @property
    def proofread(self) -> int | None:
        """How many `/proofread` rounds this version has been through, or None.

        `proofread: none` is a rewrite as `/analyze` left it. The page header
        prints either, so a reader knows which they are reading, and
        `corpus.json` carries it for `/compare` and `/ideate`, which read
        rewrites as their sources.
        """
        value = self.front.get("proofread", "").strip()
        return int(value) if value.isdigit() else None

    @property
    def term_count(self) -> int:
        """`terms:` as a number — it is authored as a count and printed as one."""
        try:
            return int(str(self.front.get("terms", "")).strip())
        except ValueError:
            return 0

    @property
    def figure_count(self) -> int:
        return len(frontmatter.as_list(self.front.get("figures", "")))

    @property
    def read_minutes(self) -> int:
        """Minutes of prose, at 500 자/분.

        Fenced blocks are excluded on purpose. Term panels are collapsed until
        the reader opens one, quizzes are answered rather than read, and a
        figure is looked at — counting all three would roughly double the
        number and promise a longer sit than the page actually asks for. What
        is left is the text you read top to bottom, which is what the estimate
        is for.
        """
        prose = _FENCE.sub("", self.article or self.body)
        return max(1, round(len(_SPACE.sub("", prose)) / 500))

    @property
    def tagline(self) -> str:
        """One line saying what the paper does, under the body's thesis H1.

        The thesis line is ours — a claim, often a metaphor — and on its own it
        does not tell a reader which paper they are about to read. This is the
        sentence that does, under the paper's own title in the page header.
        """
        return self.front.get("tagline", "")

    @property
    def summary_md(self) -> str:
        """The summary as authored — emphasis and math intact, for search and `corpus.json`."""
        return self.front.get("summary", "")

    @property
    def preview(self) -> str:
        """The summary flattened for the page's `<meta>` description."""
        return plain_text(self.front.get("summary", ""))

    @property
    def search_key(self) -> str:
        """The identity fields, compacted — a hit here outranks one in the body."""
        return _haystack([
            self.stem, self.title, self.tagline, self.authors, self.metric,
            *self.filed,
            *(PILLAR_NAMES[p] for p in self.filed if p in PILLAR_NAMES),
            *(PILLAR_GLOSS[p] for p in self.filed if p in PILLAR_GLOSS),
        ])

    @property
    def search_hay(self) -> str:
        """Everything the analysis list's filter may match, compacted (`HAY_MAX` cap)."""
        return _haystack(_fragments(self))


# ── Math → plain text ───────────────────────────────────────────────────────
# A card preview is clamped plain text: no KaTeX runs there. Deleting the math
# is not an option — a summary routinely *opens* with it (`$`\pi\mathbf{R}^{2}`$
# 는 …`), and dropping that decapitates the sentence. These flatten to a
# readable unicode approximation instead. Not a TeX engine: anything
# unrecognised degrades to its own letters rather than vanishing.
_TEX_SYMBOL = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ",
    "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ",
    "tau": "τ", "phi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Sigma": "Σ",
    "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω", "ell": "ℓ",
    "times": "×", "cdot": "·", "pm": "±", "mid": "|", "in": "∈",
    "to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "neq": "≠",
    "approx": "≈", "sim": "∼", "infty": "∞", "partial": "∂", "nabla": "∇",
    "sum": "Σ", "prod": "Π", "circ": "∘", "cup": "∪", "cap": "∩",
    "quad": " ", "qquad": " ", ",": " ", ";": " ", " ": " ", "%": "%",
}
# `\mathbb{R}` / `{\rm SO}` / `\operatorname{softmax}` — the wrapper is styling,
# only the letters inside survive a trip through plain text.
_TEX_FONT = re.compile(
    r"\\(?:math(?:bb|cal|rm|bf|it|frak|sf|tt|scr)|text(?:rm|bf|it|sf|tt)?"
    r"|bm|boldsymbol|operatorname\*?)\s*\{([^{}]*)\}"
)
_TEX_FONT_INNER = re.compile(r"\{\s*\\(?:rm|bf|it|sf|tt|cal)\s+([^{}]*)\}")
_TEX_CMD = re.compile(r"\\([A-Za-z]+|[,;% ])")
_SUP = {**{d: c for d, c in zip("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")},
        "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾", "n": "ⁿ", "i": "ⁱ"}
_SUB = {**{d: c for d, c in zip("0123456789", "₀₁₂₃₄₅₆₇₈₉")},
        "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎", ".": "."}


def _script(body: str, table: dict) -> str | None:
    """Unicode super/subscript, or None when a character has no such form."""
    out = []
    for ch in body:
        if ch not in table:
            return None
        out.append(table[ch])
    return "".join(out) if out else None


def tex_to_text(tex: str) -> str:
    """Flatten inline TeX to a readable unicode approximation."""
    # Unwrapping leaves the inner letters butted against whatever preceded the
    # wrapper, and `\pi\mathbf{R}` would then read as one command `\piR`. A NUL
    # holds the boundary open until the command pass is done.
    prev = None
    while prev != tex:                       # nested wrappers: \mathrm{\mathbb{R}}
        prev = tex
        tex = _TEX_FONT.sub("\0" + r"\1", tex)
        tex = _TEX_FONT_INNER.sub("\0" + r"\1", tex)
    tex = _TEX_CMD.sub(lambda m: _TEX_SYMBOL.get(m.group(1), m.group(1)), tex)
    tex = tex.replace("\0", "")

    def script(m: re.Match[str], table: dict) -> str:
        body = m.group(1) or m.group(2)
        return _script(body, table) or f"{m.group(0)[0]}{body}"

    tex = re.sub(r"\^\{([^{}]*)\}|\^(\w)", lambda m: script(m, _SUP), tex)
    tex = re.sub(r"_\{([^{}]*)\}|_(\w)", lambda m: script(m, _SUB), tex)
    return tex.replace("{", "").replace("}", "").replace("\\", "").strip()


def plain_text(md: str, limit: int = 240) -> str:
    """Strip markup for a plain-text card preview."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\$`([^`]*)`\$", lambda m: tex_to_text(m.group(1)), text)
    text = re.sub(r"[*_`>#]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


# ── Search haystack ─────────────────────────────────────────────────────────
# What the analysis list's filter can match a query against. The card preview is 240
# clamped characters — a preview, not an index — so a reader searching for a
# term the rewrite spends a whole section on finds nothing. The haystack is
# built instead from the parts of a rewrite that *name* things: headings, term
# panels, figure captions, the summary in full. The prose that explains them is
# left out; it is where lexical matching pays the most bytes for the least
# recall.
#
# Two fields per paper, because where a word appears is itself a signal:
# `search_key` is the identity (title, tagline, authors, metric, id, axes), and
# `search_hay` is everything. A hit in the first outranks a hit in the second.
#
# Both are emitted **compacted** — lowercased with whitespace and punctuation
# removed — so the browser never has to normalise a 7 KB string per keystroke,
# and so a Korean particle glued to a query word ("힘제어를") still finds the
# text that spells it apart ("힘 제어"). Fragments are joined with `·`, which
# survives compaction and stops a phrase from matching across two of them.
HAY_JOIN = " · "
HAY_MAX = 8000

_HEADING = re.compile(r"^#{1,4}[ \t]+(.+?)[ \t]*$", re.M)
_FENCE_KIND = re.compile(r"^```probe-([a-z]+)[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
# JSON string values, escapes intact — the fences are hand-authored JSON and a
# `\"` inside a Korean sentence is ordinary.
_JSON_STR = r'"{}"\s*:\s*"((?:[^"\\]|\\.)*)"'
# The keys that carry named content across every fence kind the surfaces use.
HAY_KEYS = ("title", "body", "caption", "claim", "label", "note")

_PUNCT = re.compile(r"[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ·]+")


def compact(text: str) -> str:
    """Lowercase, strip whitespace and punctuation, keep `·` as the barrier.

    The one normalisation both sides of the match run through: the build calls
    it on the haystack, `match.js` calls its twin on the query.
    """
    return _PUNCT.sub("", text.lower())


def _fragments(paper: "Paper") -> list[str]:
    """The named parts of one rewrite, in the order a reader meets them."""
    source = paper.body
    out = [
        paper.stem, paper.title, paper.tagline, paper.authors, paper.metric,
        *paper.filed,
        *(PILLAR_NAMES[p] for p in paper.filed if p in PILLAR_NAMES),
        *(PILLAR_GLOSS[p] for p in paper.filed if p in PILLAR_GLOSS),
        plain_text(paper.summary_md, limit=10_000),
    ]
    # Headings carry both languages — `### 한글 제목 | English · Subtitle` — and
    # the English half is often the only place the paper's own term appears.
    out += [h.replace("|", " ") for h in _HEADING.findall(paper.article or source)]
    # Term panels are the 한/영 bridge: `title` is `flow matching`, `body` is the
    # Korean explanation. They are the highest-value bytes in here.
    for _kind, payload in _FENCE_KIND.findall(source):
        for key in HAY_KEYS:
            out += [
                v.replace('\\"', '"')
                for v in re.findall(_JSON_STR.format(key), payload)
            ]
    return out


def _haystack(fragments: list[str]) -> str:
    """Compacted, deduplicated, capped."""
    seen: set[str] = set()
    kept: list[str] = []
    for frag in fragments:
        piece = compact(plain_text(frag, limit=2_000))
        if not piece or piece in seen:
            continue
        seen.add(piece)
        kept.append(piece)
    return compact(HAY_JOIN).join(kept)[:HAY_MAX]


# ── Discovery ───────────────────────────────────────────────────────────────

def discover(partial: bool = False) -> tuple[list[Paper], list[str]]:
    """Every `tracks/analysis/<id>.md`, plus the problems found reading them.

    `partial` says the build is a subset (`--only`). Its analysis list lists
    only that subset and is never the one deployed, so a merge order it cannot
    read is not a defect in what it builds: the missing history is printed as
    a note rather than reported as a problem, and `--strict` judges the pages
    the subset does build. A full build — the one `deploy-site.yml` publishes
    — still reports it, because there it would publish a wrong 최근.
    """
    papers: list[Paper] = []
    problems: list[str] = []
    if not ANALYSIS_DIR.is_dir():
        return papers, problems

    # A rewrite the walk does not know — the file is there, no commit adds it —
    # is one being previewed before it lands, so it ranks above everything that
    # has: it is the next thing to arrive, and locally it is already here.
    # Imported here: `decisions` imports this module.
    from .decisions import harvest_decisions, recorded_pillars
    questions = harvest_decisions()
    recorded = recorded_pillars()
    landed, no_history = landings()
    pending = Landing(rank=len(landed) + 1, date="")

    for path in sorted(ANALYSIS_DIR.glob("*.md")):
        if path.name == "AUTHORING.md":
            continue
        stem = path.stem
        if not ID_RE.match(stem):
            problems.append(f"tracks/analysis/{path.name}: name is not an arXiv id — skipped")
            continue
        try:
            front, body = frontmatter.parse(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"tracks/analysis/{path.name}: {exc}")
            continue

        declared = front.get("analysis_of", "")
        if declared and declared != stem:
            # A copy-paste that landed a rewrite under the wrong id would
            # otherwise publish one paper's text under another's title.
            problems.append(
                f"tracks/analysis/{path.name}: analysis_of is '{declared}' "
                f"but the file is '{stem}'"
            )
            continue
        for required in ("title", "summary", "tagline"):
            if not front.get(required):
                problems.append(f"tracks/analysis/{path.name}: missing `{required}`")
        # `generated` dates the rewrite on every surface that has not landed
        # yet, and separates two that land in one commit, so a value the parser
        # cannot read is not a cosmetic slip — it prints an empty day and drops
        # the rewrite below its equals without saying so.
        if not _GENERATED.match(front.get("generated", "").strip()):
            problems.append(
                f"tracks/analysis/{path.name}: `generated` is "
                f"{front.get('generated', '')!r} — write it as "
                f"`YYYY-MM-DD HH:MM`, the clock as you write the rewrite"
            )
        # Like `appendix:`, a declaration the build cannot verify, so it is
        # required rather than defaulted: "never proofread" has to be said as
        # `none`, or a rewrite nobody checked reads like one somebody did.
        if not _PROOFREAD.match(front.get("proofread", "").strip()):
            problems.append(
                f"tracks/analysis/{path.name}: `proofread` is "
                f"{front.get('proofread', '')!r} — write the number of "
                f"`/proofread` rounds this version has been through, or `none`"
            )
        problems += _venue_problems(path.name, front)
        problems += _ask_problems(path.name, front, questions, recorded)
        problems += _source_coverage(path.name, front, body)

        article, surfaces = split_surfaces(body)
        paper = Paper(stem=stem, path=path, front=front, body=body,
                      article=article, landing=landed.get(stem, pending))
        if "glance" not in surfaces:
            problems.append(
                f"tracks/analysis/{path.name}: no `::: glance` section — a rewrite "
                f"publishes two surfaces and this one would ship an empty tab"
            )
        else:
            paper.glance, found = glance_mod.parse(surfaces["glance"])
            problems += [f"tracks/analysis/{path.name}: {line}" for line in found]
        problems += _tagline_echo(path.name, paper.title, paper.tagline)
        if len(paper.metric) > METRIC_MAX:
            problems.append(
                f"tracks/analysis/{path.name}: `metric` is {len(paper.metric)} chars — "
                f"keep it under {METRIC_MAX}, it prints on one 결과 line"
            )
        if len(paper.alias) >= ALIAS_MAX:
            problems.append(
                f"tracks/analysis/{path.name}: `alias` is {len(paper.alias)} chars — "
                f"keep it under {ALIAS_MAX}. A name that long is the title, and "
                f"the surfaces that print an alias print it where a title does "
                f"not fit"
            )
        papers.append(paper)

    if papers and no_history:
        line = (f"tracks/analysis/: {no_history} — the analysis list orders by `generated:` "
                f"instead of by the order the rewrites landed")
        if partial:
            print(f"note: {line} (a partial build's analysis list is never published)",
                  file=sys.stderr)
        else:
            problems.append(line)
    return papers, problems


# ── Tagline ─────────────────────────────────────────────────────────────────
# The tagline prints directly under the title — on the analysis list's row and on the
# paper page's masthead. The title is right there, so a
# tagline that opens by naming the paper again spends its one line saying what
# the line above it already said, and the pair reads as a stutter.

def _tagline_echo(name: str, title: str, tagline: str) -> list[str]:
    """The paper's own name, restated in the line printed under it."""
    if not title or not tagline:
        return []
    head = title.split(":")[0].strip()
    # A `Name: What it does` title puts the codename before the colon; a title
    # with no colon has no separable name, so only its first word can echo.
    echo = head if (":" in title and len(head.split()) <= 5) else title.split()[0]
    if len(echo) < 2:
        return []
    line = tagline.strip()
    if echo.lower() in line.lower():
        return [
            f"tracks/analysis/{name}: `tagline` repeats the title's own name "
            f"({echo!r}) — the title prints directly above it, so the tagline "
            f"only has to say what the paper does"
        ]
    return []


# ── Source coverage ─────────────────────────────────────────────────────────
# The build cannot fetch the paper, so it cannot know what a rewrite left on
# the table. What it CAN do is hold the author's own declarations to the body:
# `figures:` and `appendix:` are the two places a rewrite states what it drew
# on, and a declaration nothing reads back drifts from the body silently.

_FIG_ID = re.compile(r'^\s*\{\s*"id"\s*:\s*"([^"]+)"', re.M)
# The glance cites a figure by id inside its own fences, so the `figures:`
# list is checked against both surfaces at once — one list, or a figure shown
# on the glance quietly stops being part of what the rewrite says it read.
_FIG_REF = re.compile(r'"figure"\s*:\s*"([^"]+)"')


def _venue_problems(name: str, front: dict[str, str]) -> list[str]:
    """`venue:` and `venue_source:` come as a pair, each in its shape.

    A venue without the page that says it is an acceptance nobody can check,
    and a source without a venue is a pair half-removed.
    """
    from .venues import VENUE_RE

    venue = front.get("venue", "").strip()
    source = front.get("venue_source", "").strip()
    if not venue and not source:
        return []
    if not venue or not source:
        return [f"tracks/analysis/{name}: `venue` and `venue_source` come as a pair — "
                f"write both or neither"]
    out = []
    if not VENUE_RE.match(venue):
        out.append(f"tracks/analysis/{name}: `venue` is {venue!r} — write "
                   f"`<VENUE> <YEAR>`, with ` (Oral)`, ` (Spotlight)` or "
                   f"` (Highlight)` when the source states the tier")
    if not re.match(r"^https://\S+$", source):
        out.append(f"tracks/analysis/{name}: `venue_source` is {source!r} — the https "
                   f"page that states the acceptance")
    return out


def _ask_problems(name: str, front: dict[str, str],
                  questions: dict[str, tuple[int, str]],
                  recorded: set[str]) -> list[str]:
    """`asks:` in shape, and the filing it has to justify.

    A pillar is a claim that the paper bears on it, and nothing in the prose
    can be held to that claim. The record can: a pillar the site files the
    paper under needs a line saying the paper changes or compares something one
    of that pillar's questions asks about. A rewrite may go without the record
    only while every pillar it is filed under lists its threads by hand:
    a `recorded` pillar has no other list.
    """
    filed = PILLAR_RE.findall(front.get("pillars", ""))[:FILED_PILLARS]
    if "asks" not in front:
        return [f"tracks/analysis/{name}: filed under {p}, whose threads are read "
                f"from `asks` — the rewrite has none"
                for p in filed if p in recorded]
    asks, bad = parse_asks(front["asks"])
    out = [f"`asks` line is not `D# | verb | what | evidence`: {line!r}" for line in bad]
    for a in asks:
        if a.code not in questions:
            out.append(f"`asks` names {a.code}, which no pillar file asks")
        if a.verb not in ASK_VERBS:
            out.append(f"`asks` {a.code}: verb {a.verb!r} — one of {', '.join(ASK_VERBS)}")
        if a.verb == "compares" and not a.evidence:
            out.append(f"`asks` {a.code}: `compares` needs the result of each side")
        for label, text, limit in (("what", a.what, ASK_WHAT_MAX),
                                   ("evidence", a.evidence, ASK_EVIDENCE_MAX)):
            if len(text) > limit:
                out.append(f"`asks` {a.code}: {label} is {len(text)} chars — "
                           f"keep it within {limit}")
    earned = {f"P{questions[a.code][0]}" for a in asks
              if a.code in questions and a.verb in FILING_VERBS}
    for pillar in filed:
        if pillar not in earned:
            out.append(f"filed under {pillar}, but no `asks` line changes or "
                       f"compares anything {pillar} asks about")
    return [f"tracks/analysis/{name}: {line}" for line in out]


def _source_coverage(name: str, front: dict, body: str) -> list[str]:
    problems: list[str] = []

    declared = set(frontmatter.as_list(front.get("figures", "")))
    cited = {
        m.group(1)
        for block in re.findall(r"```probe-figure\n(.*?)```", body, re.S)
        for m in [_FIG_ID.search(block)] if m
    }
    cited |= {m.group(1).strip() for m in _FIG_REF.finditer(body) if m.group(1).strip()}
    for fid in sorted(cited - declared):
        problems.append(
            f"tracks/analysis/{name}: figure `{fid}` is cited but missing from "
            f"`figures:` — the list is the rewrite's record of what it read, "
            f"across both surfaces"
        )
    for fid in sorted(declared - cited):
        problems.append(
            f"tracks/analysis/{name}: `figures:` declares `{fid}` but no surface shows "
            f"it — drop it, or cite it from the body or the glance"
        )

    # The glance cites a figure by id and takes the URL from the body's own
    # `probe-figure` (that is what keeps one figure on one hotlink). An id the
    # body never declares therefore resolves to no URL and the card publishes
    # with its caption and an empty space where the figure was.
    known = set(figure_urls(body))
    _, surfaces = split_surfaces(body)
    for fid in sorted({m.group(1).strip() for m in _FIG_REF.finditer(surfaces.get("glance", ""))}):
        if fid and fid not in known:
            problems.append(
                f"tracks/analysis/{name}: the glance cites figure `{fid}` but no "
                f"`probe-figure` in the body declares its URL — the card would "
                f"publish an empty frame. Cite it from the body too, or drop it"
            )

    # `appendix:` is a declaration, not something the build can verify against
    # the paper — but an author who has to write the list has to look, and the
    # sections most often skipped (limitations, the rig, the training recipe,
    # the per-task tables) live exactly there. `appendix: none` is a valid
    # answer for a paper that has none; silence is not.
    if "appendix" not in front:
        problems.append(
            f"tracks/analysis/{name}: missing `appendix:` — list the appendix sections "
            f"this rewrite drew on (e.g. `[A, B, D.2, G]`), or `none` if the "
            f"paper has no appendix"
        )
    return problems


def figure_urls(body: str) -> dict[str, str]:
    """`{figure id: url}` from the body's `probe-figure` fences.

    The glance cites a figure by id and takes the URL from here, so one figure
    keeps one hotlink: the body already declared where it lives, and a second
    URL on another surface could drift from it with nothing noticing.
    """
    out: dict[str, str] = {}
    for block in re.findall(r"```probe-figure\n(.*?)```", body, re.S):
        fid = _FIG_ID.search(block)
        url = re.search(r'"url"\s*:\s*"([^"]+)"', block)
        if fid and url:
            out.setdefault(fid.group(1).strip(), url.group(1).strip())
    return out


# Which of a rewrite's figures stands for the paper on the list: an overview or
# architecture figure over a results chart. The words are read off the opening
# of each caption, where a figure says what it is; an appendix figure never
# stands for the paper, and the method sections and Figures 1–3 lean ahead.
_FIG_POS = ("개요", "구조", "아키텍처", "파이프라인", "프레임워크", "전체 구성", "전체 흐름", "모듈",
            "overview", "architecture", "pipeline", "framework")
_FIG_NEG = ("성공률", "그래프", "곡선", "결과", "비교", "ablation", "절제", "분포", "표준편차", "오차",
            "정확도", "실험", "scaling", "스케일링", "시각화", "예시", "사례", "실패", "실기 구성",
            "롤아웃", "분석")


def main_figure(body: str) -> dict | None:
    """The one figure the list previews for a paper — `{url, caption, source}`.

    Taken from the body's `probe-figure` fences, so the preview hotlinks the
    URL the page itself shows. None when the rewrite declares no figure.
    """
    figs = []
    for block in re.findall(r"```probe-figure\n(.*?)```", body, re.S):
        try:
            d = json.loads(block)
        except ValueError:
            continue
        if d.get("url"):
            figs.append(d)
    if not figs:
        return None

    def score(item):
        i, d = item
        cap, src, fid = d.get("caption", ""), d.get("source", ""), d.get("id", "")
        low = cap.lower()
        s = (sum(3 for k in _FIG_POS if k in low[:90]) + sum(1 for k in _FIG_POS if k in low)
             - sum(2 for k in _FIG_NEG if k in low[:90]))
        m = re.search(r"figure\s*(\d+)", src, re.I)
        s += {1: 1, 2: 2, 3: 1}.get(int(m.group(1)) if m else 99, 0)
        sec = re.search(r"§\s*(\d+)", src)
        if sec and sec.group(1) in ("2", "3", "4"):
            s += 1
        if re.search(r"부록|appendix", src, re.I) or re.search(r"\.A\d|^A\d|Pt0\.A", fid):
            s -= 4
        return (s, -i)

    best = max(enumerate(figs), key=score)[1]
    return {"url": best["url"], "caption": best.get("caption", "").strip(), "source": best.get("source", "").strip()}


def figure_sources(body: str) -> dict[str, str]:
    """`{figure id: source}` from the body's `probe-figure` fences — where in
    the original each figure stands (`Figure 3, 원문 §3.2`). A comparison that
    shows a paper's figure prints this beside it rather than restating it."""
    out: dict[str, str] = {}
    for block in re.findall(r"```probe-figure\n(.*?)```", body, re.S):
        fid = _FIG_ID.search(block)
        src = re.search(r'"source"\s*:\s*"([^"]+)"', block)
        if fid and src:
            out.setdefault(fid.group(1).strip(), src.group(1).strip())
    return out


# ── Neighbours ──────────────────────────────────────────────────────────────

# An open-question citation — `D`, one digit, two capitals, standing alone — the
# same token `check-decision-refs.py` and the page's tooltips read.
DREF = re.compile(r"(?<![A-Za-z0-9_])D\d[A-Z]{2}(?![A-Za-z0-9])")


def decision_weights(papers: list[Paper], retired=frozenset()) -> dict[str, float]:
    """`{code: log(n / df)}` over the live open-question codes the corpus cites.

    What two rewrites share is only as specific as the rarest thing they
    share: a code most of the corpus argues about says two papers belong to
    this corpus, one three rewrites argue about says they bear on the same
    open question. Retired codes weigh nothing — they name no question left.
    """
    df: dict[str, int] = {}
    for p in papers:
        for d in p.decisions:
            if d not in retired:
                df[d] = df.get(d, 0) + 1
    n = len(papers)
    return {d: math.log(n / k) for d, k in df.items()}


def score(a: Paper, b: Paper, weights: dict[str, float]) -> float:
    """How near two rewrites sit — the shared open-question codes, each weighed
    by `decision_weights`, plus one per shared pillar.

    The open questions are the one vocabulary here a human keeps: every code is a
    question the team wrote down, so two rewrites citing it are about the same
    thing in the same words. A pillar is coarser — two papers sharing P5 may
    only both be policies — so it counts once and a rare code counts more.

    The one ranking rule for "which papers are near this one": the page's
    neighbour row, `corpus.json`, `site/query.py` and `/compare`'s candidate
    list all read it from here, so a reader and an agent asking the same
    question get the same order.
    """
    shared = set(a.decisions) & set(b.decisions)
    return round(sum(weights.get(d, 0.0) for d in shared)
                 + len(set(a.pillars) & set(b.pillars)), 1)


def related(paper: Paper, corpus: list[Paper], weights: dict[str, float],
            limit: int = 3) -> list[Paper]:
    """The nearest few rewrites by `score`.

    Papers with nothing in common are dropped rather than padded out to
    `limit`: an unrelated suggestion costs more trust than an empty row costs
    space.
    """
    scored = []
    for other in corpus:
        if other.stem == paper.stem:
            continue
        points = score(paper, other, weights)
        if points:
            scored.append((points, other.order_key, other))
    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in scored[:limit]]


# Any of the three arXiv shapes a rewrite writes, anywhere in the body — prose
# links and ```probe-lineage rails alike.
_ARXIV_IN_BODY = re.compile(r"arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})")


# How many of a pillar's tracked rewrites seed a scouting run's citation pass
# (`tracks/scouting/AUTHORING.md` §5-6). Each seed costs one Semantic Scholar call,
# one at a time across the run, so the number bounds the run's slowest leg.
SEEDS = 8


def tracked(papers: list[Paper]) -> dict[str, list[Paper]]:
    """{`P<n>`: rewrites} — each pillar's tracked literature, newest first.

    A pillar tracks every rewrite the site files under it (`filed`), so the
    set follows the corpus with nothing kept by hand. The order is
    `generated_at`, when the rewrite was written rather than when the paper
    was: the most recent reading is the operator's current interest, and the
    first `SEEDS` of the list are the papers a scouting run expands. Read off
    the front matter alone, so a shallow clone orders it the same way.
    """
    out: dict[str, list[Paper]] = {}
    for paper in sorted(papers, key=lambda p: (p.generated_at, p.stem), reverse=True):
        for code in paper.filed:
            if code in PILLAR_NAMES:
                out.setdefault(code, []).append(paper)
    return out


def citations(papers: list[Paper]) -> dict[str, list[Paper]]:
    """`{cited id: [rewrites citing it]}`, newest first.

    The inbound half of a sibling citation. A rewrite names the papers it
    stands on and the site marks those links, but the paper being stood on has
    no way of knowing — so the corpus is read once here and each paper's page
    can print who reached for it. Self-citation is dropped: a rewrite linking
    its own arXiv page is citing the paper, not another rewrite.
    """
    out: dict[str, list[Paper]] = {}
    for paper in papers:
        for aid in sorted(set(_ARXIV_IN_BODY.findall(paper.body))):
            if aid != paper.stem:
                out.setdefault(aid, []).append(paper)
    known = {p.stem for p in papers}
    return {
        aid: sorted(citers, key=lambda p: p.order_key, reverse=True)
        for aid, citers in out.items() if aid in known
    }
