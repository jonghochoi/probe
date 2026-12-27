from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from . import frontmatter

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ANALYSIS_DIR = REPO_ROOT / "tracks" / "analysis"

ID_RE = re.compile(r"^\d{4}\.\d{4,5}$")
_GENERATED = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?")
_PROOFREAD = re.compile(r"^(?:none|[1-9]\d*)$")
UNCLASSIFIED = "미분류"

_FENCE = re.compile(r"^```.*?^```", re.S | re.M)
_SPACE = re.compile(r"\s")

_GLANCE = re.compile(r"^:::[ \t]*glance[ \t]*\n(.*?)^:::[ \t]*$", re.M | re.S)

METRIC_MAX = 40
ALIAS_MAX = 24

# Adding a pillar also touches the CSS `--p<n>` tokens and `assets/pillar-p<n>.svg`.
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

FILED_PILLARS = 2

ASK_VERBS = {"compares": "비교했다", "changes": "바꿨다", "uses": "그대로 썼다"}
FILING_VERBS = ("compares", "changes")
ASK_WHAT_MAX = 60
ASK_EVIDENCE_MAX = 90

# kind → (label, sort rank); `components.SRC_MARKS` is keyed by the same kinds
LINK_KINDS = {
    "arxiv": ("arXiv", 0),
    "site": ("Page", 1),
    "code": ("Code", 2),
    "weights": ("Model", 3),
    "data": ("Dataset", 4),
    "demo": ("Demo", 5),
}


_LANDED = re.compile(r"^(?:tracks/)?analysis/(\d{4}\.\d{4,5})\.md$")
_RELANDS = re.compile(r"^analysis:\s+(?:add|update)\s+(\d{4}\.\d{4,5})\b")


@dataclass(frozen=True)
class Landing:
    rank: int
    date: str


def landings() -> tuple[dict[str, Landing], str]:
    """`{arxiv id: Landing}` from git, or an empty map and the reason.
    The corpus moved from `analysis/` byte for byte, so `-M100%` hides the move and the old path supplies the dates.
    """
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(REPO_ROOT), *args],
                              capture_output=True, text=True, timeout=60)

    try:
        shallow = git("rev-parse", "--is-shallow-repository")
        if shallow.returncode != 0:
            return {}, f"git is unreadable here ({_git_error(shallow)})"
        if shallow.stdout.strip() == "true":
            return {}, "the clone is shallow, so the merge order is not in it"
        walk = git("log", "-M100%", "--name-status", "--format=%x00%cI %s",
                   "--", "tracks/analysis", "analysis")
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
    code: str
    verb: str
    what: str
    evidence: str


def parse_asks(value: str) -> tuple[list[Ask], list[str]]:
    asks, bad = [], []
    for line in filter(None, (l.strip() for l in value.split("\n"))):
        cells = [c.strip() for c in line.split("|")]
        if len(cells) in (3, 4) and all(cells[:3]):
            asks.append(Ask(*cells[:3], cells[3] if len(cells) == 4 else ""))
        else:
            bad.append(line)
    return asks, bad


def front_field(key: str) -> property:
    return property(lambda self: self.front.get(key, "").strip())


def front_list(key: str) -> property:
    return property(lambda self: frontmatter.as_list(self.front.get(key, "")))


class Document:
    """What a rewrite and a comparison read off their front matter alike."""
    path: Path
    front: dict

    tagline = front_field("tagline")
    summary_md = front_field("summary")

    @property
    def title(self) -> str:
        return self.front.get("title", "").strip() or self.path.stem

    @property
    def preview(self) -> str:
        return plain_text(self.summary_md)

    @cached_property
    def pillars(self) -> list[str]:
        return PILLAR_RE.findall(self.front.get("pillars", ""))

    @cached_property
    def generated_at(self) -> str:
        m = _GENERATED.match(self.front.get("generated", "").strip())
        return f"{m.group(1)} {m.group(2) or '00:00'}" if m else ""


@dataclass
class Paper(Document):
    stem: str                    # arXiv id — the file name
    path: Path
    front: dict
    body: str
    article: str = ""            # the body with `::: glance` carved out
    glance: object | None = None
    landing: Landing | None = None

    authors = front_field("authors")
    published = front_field("published")
    alias = front_field("alias")
    venue = front_field("venue")
    venue_source = front_field("venue_source")
    metric = front_field("metric")
    figures = front_list("figures")

    @cached_property
    def filed(self) -> list[str]:
        return self.pillars[:FILED_PILLARS] or [UNCLASSIFIED]

    @property
    def primary(self) -> str:
        return self.filed[0]

    @cached_property
    def decisions(self) -> list[str]:
        return sorted(set(DREF.findall(self.body)) | {a.code for a in self.asks})

    @cached_property
    def asks(self) -> list[Ask]:
        return parse_asks(self.front.get("asks", ""))[0]

    @property
    def date(self) -> str:
        return (self.landing.date if self.landing else "") or self.generated_at[:10]

    @cached_property
    def order_key(self) -> tuple[int, str, str]:
        return (self.landing.rank if self.landing else 0, self.generated_at, self.stem)

    @property
    def order_token(self) -> str:
        rank, generated, _ = self.order_key
        return f"{rank:06d} {generated}"

    @property
    def links(self) -> list[tuple[str, str, str]]:
        ranked = []
        for item in frontmatter.as_list(self.front.get("links", "")):
            kind, _, url = item.partition("|")
            key = kind.strip().lower()
            spec = LINK_KINDS.get(key)
            if spec and url.strip():
                ranked.append((spec[1], key, spec[0], url.strip()))
        return [(kind, label, url) for _, kind, label, url in sorted(ranked)]

    @property
    def proofread(self) -> int | None:
        value = self.front.get("proofread", "").strip()
        return int(value) if value.isdigit() else None

    @property
    def term_count(self) -> int:
        try:
            return int(self.front.get("terms", ""))
        except ValueError:
            return 0

    @property
    def figure_count(self) -> int:
        return len(self.figures)

    @property
    def read_minutes(self) -> int:
        prose = _FENCE.sub("", self.article or self.body)
        return max(1, round(len(_SPACE.sub("", prose)) / 500))

    @property
    def names(self) -> list[str]:
        """The texts a query matches first, the head of the full haystack too."""
        known = [p for p in self.filed if p in PILLAR_NAMES]
        return [self.stem, self.title, self.tagline, self.authors, self.metric, *self.filed,
                *(PILLAR_NAMES[p] for p in known), *(PILLAR_GLOSS[p] for p in known)]

    @property
    def search_key(self) -> str:
        return _haystack(self.names)

    @property
    def search_hay(self) -> str:
        out = [*self.names, plain_text(self.summary_md, limit=10_000)]
        out += [h.replace("|", " ") for h in _HEADING.findall(self.article or self.body)]
        for payload in _PROBE_FENCE.findall(self.body):
            for key in HAY_KEYS:
                out += [v.replace('\\"', '"')
                        for v in re.findall(_JSON_STR.format(key), payload)]
        return _haystack(out)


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


def tex_to_text(tex: str) -> str:
    # The NUL keeps `\pi\mathbf{R}` from reading as one command `\piR` once unwrapped.
    prev = None
    while prev != tex:
        prev = tex
        tex = _TEX_FONT.sub("\0" + r"\1", tex)
        tex = _TEX_FONT_INNER.sub("\0" + r"\1", tex)
    tex = _TEX_CMD.sub(lambda m: _TEX_SYMBOL.get(m.group(1), m.group(1)), tex)
    tex = tex.replace("\0", "")

    def script(m: re.Match[str], table: dict) -> str:
        body = m.group(1) or m.group(2) or ""
        if body and all(ch in table for ch in body):
            return "".join(table[ch] for ch in body)
        return f"{m.group(0)[0]}{body}"

    tex = re.sub(r"\^\{([^{}]*)\}|\^(\w)", lambda m: script(m, _SUP), tex)
    tex = re.sub(r"_\{([^{}]*)\}|_(\w)", lambda m: script(m, _SUB), tex)
    return tex.replace("{", "").replace("}", "").replace("\\", "").strip()


def plain_text(md: str, limit: int = 240) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\$`([^`]*)`\$", lambda m: tex_to_text(m.group(1)), text)
    text = re.sub(r"[*_`>#]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


HAY_JOIN = " · "
HAY_MAX = 8000

_HEADING = re.compile(r"^#{1,4}[ \t]+(.+?)[ \t]*$", re.M)
_PROBE_FENCE = re.compile(r"^```probe-[a-z]+[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
_JSON_STR = r'"{}"\s*:\s*"((?:[^"\\]|\\.)*)"'
HAY_KEYS = ("title", "body", "caption", "claim", "label", "note")

_PUNCT = re.compile(r"[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ·]+")


def compact(text: str) -> str:
    """Must match `compact` in assets/match.js, except that this keeps `·`."""
    return _PUNCT.sub("", text.lower())


def _haystack(fragments: list[str]) -> str:
    kept = dict.fromkeys(compact(plain_text(frag, limit=2_000)) for frag in fragments)
    return compact(HAY_JOIN).join(filter(None, kept))[:HAY_MAX]


def discover(partial: bool = False) -> tuple[list[Paper], list[str]]:
    papers: list[Paper] = []
    problems: list[str] = []
    if not ANALYSIS_DIR.is_dir():
        return papers, problems

    # Both import this module.
    from . import glance
    from .decisions import harvest_decisions, recorded_pillars
    questions = harvest_decisions()
    recorded = recorded_pillars()
    landed, no_history = landings()
    pending = Landing(rank=len(landed) + 1, date="")

    for path in sorted(ANALYSIS_DIR.glob("*.md")):
        if path.name == "AUTHORING.md":
            continue
        stem, where = path.stem, f"tracks/analysis/{path.name}"
        if not ID_RE.match(stem):
            problems.append(f"{where}: name is not an arXiv id — skipped")
            continue
        try:
            front, body = frontmatter.parse(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"{where}: {exc}")
            continue
        declared = front.get("analysis_of", "")
        if declared and declared != stem:
            problems.append(f"{where}: analysis_of is '{declared}' but the file is '{stem}'")
            continue

        surfaces = _GLANCE.findall(body)
        paper = Paper(stem=stem, path=path, front=front, body=body,
                      article=_GLANCE.sub("", body), landing=landed.get(stem, pending))
        found = [
            *_record_problems(front), *_venue_problems(paper),
            *_ask_problems(paper, questions, recorded),
            *_source_coverage(paper, surfaces[-1] if surfaces else ""),
        ]
        if surfaces:
            paper.glance, lines = glance.parse(surfaces[-1])
            found += lines
        else:
            found.append("no `::: glance` section — a rewrite publishes two surfaces "
                         "and this one would ship an empty tab")
        found += _header_problems(paper)
        problems += [f"{where}: {line}" for line in found]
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


def _record_problems(front: dict[str, str]) -> list[str]:
    out = [f"missing `{key}`" for key in ("title", "summary", "tagline") if not front.get(key)]
    for key, shape, why in (
        ("generated", _GENERATED, "write it as `YYYY-MM-DD HH:MM`, the clock as you "
                                  "write the rewrite"),
        ("proofread", _PROOFREAD, "write the number of `/proofread` rounds this version "
                                  "has been through, or `none`"),
    ):
        if not shape.match(front.get(key, "").strip()):
            out.append(f"`{key}` is {front.get(key, '')!r} — {why}")
    return out


def _header_problems(paper: Paper) -> list[str]:
    out = []
    head, colon, _ = paper.title.partition(":")
    echo = head.strip() if colon and len(head.split()) <= 5 else paper.title.split()[0]
    if len(echo) >= 2 and echo.lower() in paper.tagline.lower():
        out.append(f"`tagline` repeats the title's own name ({echo!r}) — the title prints "
                   f"directly above it, so the tagline only has to say what the paper does")
    if len(paper.metric) > METRIC_MAX:
        out.append(f"`metric` is {len(paper.metric)} chars — keep it under {METRIC_MAX}, "
                   f"it prints on one 결과 line")
    if len(paper.alias) >= ALIAS_MAX:
        out.append(f"`alias` is {len(paper.alias)} chars — keep it under {ALIAS_MAX}. A name "
                   f"that long is the title, and the surfaces that print an alias print it "
                   f"where a title does not fit")
    return out


def _venue_problems(paper: Paper) -> list[str]:
    from .venues import VENUE_RE

    venue, source = paper.venue, paper.venue_source
    if not venue and not source:
        return []
    if not venue or not source:
        return ["`venue` and `venue_source` come as a pair — write both or neither"]
    out = []
    if not VENUE_RE.match(venue):
        out.append(f"`venue` is {venue!r} — write `<VENUE> <YEAR>`, with ` (Oral)`, "
                   f"` (Spotlight)` or ` (Highlight)` when the source states the tier")
    if not re.match(r"^https://\S+$", source):
        out.append(f"`venue_source` is {source!r} — the https page that states the acceptance")
    return out


def _ask_problems(paper: Paper, questions: dict[str, tuple[int, str]],
                  recorded: set[str]) -> list[str]:
    filed = paper.pillars[:FILED_PILLARS]
    if "asks" not in paper.front:
        return [f"filed under {p}, whose threads are read from `asks` — the rewrite has none"
                for p in filed if p in recorded]
    asks, bad = parse_asks(paper.front["asks"])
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
    return out + [f"filed under {p}, but no `asks` line changes or compares anything {p} "
                  f"asks about" for p in filed if p not in earned]


_FIG_BLOCK = re.compile(r"```probe-figure\n(.*?)```", re.S)
_FIG_ID = re.compile(r'^\s*\{\s*"id"\s*:\s*"([^"]+)"', re.M)
_FIG_REF = re.compile(r'"figure"\s*:\s*"\s*([^"]*[^"\s])\s*"')


def _source_coverage(paper: Paper, glance: str) -> list[str]:
    declared = set(paper.figures)
    cited = {m.group(1) for block in _FIG_BLOCK.findall(paper.body)
             if (m := _FIG_ID.search(block))} | set(_FIG_REF.findall(paper.body))
    out = [f"figure `{fid}` is cited but missing from `figures:` — the list is the "
           f"rewrite's record of what it read, across both surfaces"
           for fid in sorted(cited - declared)]
    out += [f"`figures:` declares `{fid}` but no surface shows it — drop it, or cite it "
            f"from the body or the glance" for fid in sorted(declared - cited)]
    out += [f"the glance cites figure `{fid}` but no `probe-figure` in the body declares "
            f"its URL — the card would publish an empty frame. Cite it from the body too, "
            f"or drop it"
            for fid in sorted(set(_FIG_REF.findall(glance)) - set(figure_urls(paper.body)))]
    if "appendix" not in paper.front:
        out.append("missing `appendix:` — list the appendix sections this rewrite drew on "
                   "(e.g. `[A, B, D.2, G]`), or `none` if the paper has no appendix")
    return out


def _figure_field(body: str, key: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for block in _FIG_BLOCK.findall(body):
        fid = _FIG_ID.search(block)
        value = re.search(rf'"{key}"\s*:\s*"([^"]+)"', block)
        if fid and value:
            out.setdefault(fid.group(1).strip(), value.group(1).strip())
    return out


def figure_urls(body: str) -> dict[str, str]:
    return _figure_field(body, "url")


def figure_sources(body: str) -> dict[str, str]:
    return _figure_field(body, "source")


_FIG_POS = ("개요", "구조", "아키텍처", "파이프라인", "프레임워크", "전체 구성", "전체 흐름", "모듈",
            "overview", "architecture", "pipeline", "framework")
_FIG_NEG = ("성공률", "그래프", "곡선", "결과", "비교", "ablation", "절제", "분포", "표준편차", "오차",
            "정확도", "실험", "scaling", "스케일링", "시각화", "예시", "사례", "실패", "실기 구성",
            "롤아웃", "분석")


def main_figure(body: str) -> dict | None:
    figs = []
    for block in _FIG_BLOCK.findall(body):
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


DREF = re.compile(r"(?<![A-Za-z0-9_])D\d[A-Z]{2}(?![A-Za-z0-9])")


def decision_weights(papers: list[Paper], retired=frozenset()) -> dict[str, float]:
    df = Counter(d for p in papers for d in p.decisions if d not in retired)
    n = len(papers)
    return {d: math.log(n / k) for d, k in df.items()}


def score(a: Paper, b: Paper, weights: dict[str, float]) -> float:
    """The one nearness rule: the neighbour row, corpus.json, query.py and /compare all rank by it."""
    shared = set(a.decisions) & set(b.decisions)
    return round(sum(weights.get(d, 0.0) for d in shared)
                 + len(set(a.pillars) & set(b.pillars)), 1)


def related(paper: Paper, corpus: list[Paper], weights: dict[str, float],
            limit: int = 3) -> list[Paper]:
    scored = [(points, other.order_key, other) for other in corpus
              if other.stem != paper.stem and (points := score(paper, other, weights))]
    scored.sort(key=lambda row: row[:2], reverse=True)
    return [other for _, _, other in scored[:limit]]


_ARXIV_IN_BODY = re.compile(r"arxiv\.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})")


SEEDS = 8


def tracked(papers: list[Paper]) -> dict[str, list[Paper]]:
    out: dict[str, list[Paper]] = {}
    for paper in sorted(papers, key=lambda p: (p.generated_at, p.stem), reverse=True):
        for code in paper.filed:
            if code in PILLAR_NAMES:
                out.setdefault(code, []).append(paper)
    return out


def citations(papers: list[Paper]) -> dict[str, list[Paper]]:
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
