"""Standard library only: the venue routine runs it without the site's dependencies."""
from __future__ import annotations

import difflib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EVENTS = REPO_ROOT / "context" / "EVENTS.md"
UA = "Mozilla/5.0 (compatible; probe-venue)"
TIMEOUT = 60
TIERS = ("Oral", "Spotlight", "Highlight")
NEAR = 0.9

_ACCEPT = re.compile(r"\b(accepted|to appear|published (?:in|at|by)|camera[- ]ready)\b", re.I)
_PENDING = re.compile(r"\b(submitted|under review|in submission|under submission)\b", re.I)
_WORKSHOP = re.compile(r"\bworkshops?\b", re.I)
# The build checks `venue:` with this; the shape is tracks/analysis/AUTHORING.md §1's.
VENUE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9&/.+ -]*[A-Za-z0-9] \d{4}(?: \((?:Oral|Spotlight|Highlight)\))?$")


class Blocked(Exception):
    pass


class Missing(Exception):
    pass


def _get(url: str, tries: int = 3) -> str:
    host = urllib.parse.urlsplit(url).hostname or url
    last = ""
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                charset = resp.headers.get_content_charset() or "utf-8"
                return resp.read().decode(charset, errors="replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 403 and exc.headers.get("x-deny-reason"):
                raise Blocked(host) from exc
            if exc.code == 404:
                raise Missing(url) from exc
            last = f"HTTP {exc.code}"
            if exc.code < 500 and exc.code != 429:
                break
        except (urllib.error.URLError, OSError) as exc:
            # A 403 on CONNECT is the proxy allowlist, not the site.
            if "Tunnel connection failed: 403" in str(exc):
                raise Blocked(host) from exc
            last = str(getattr(exc, "reason", exc))
        time.sleep(2 * 2 ** attempt)
    raise OSError(f"{url} {last}")


def followed(path: Path = EVENTS) -> dict[str, str]:
    venues: dict[str, str] = {}
    if not path.is_file():
        return venues
    in_table = False
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|"):
            in_table = False
        elif cells[:2] == ["학회", "공식 사이트"]:
            in_table = True
        elif in_table and len(cells) >= 2:
            host = urllib.parse.urlsplit(cells[1]).hostname
            if host:
                venues[cells[0]] = host
    return venues


@dataclass
class Entry:
    title: str
    tier: str
    url: str
    arxiv: str = ""


@dataclass
class Edition:
    venue: str
    year: int
    url: str
    entries: list[Entry] = field(default_factory=list)


def _tier(text: str) -> str:
    low = (text or "").lower()
    return next((t for t in TIERS if t.lower() in low), "")


def _text(markup: str) -> str:
    return re.sub(r"<[^>]+>|\s+", " ", markup).strip()


def _miniconf(venue: str, host: str, year: int) -> Edition:
    url = f"https://{host}/static/virtual/data/{venue.lower()}-{year}-orals-posters.json"
    data = json.loads(_get(url))
    rows = data.get("results", [])
    ed = Edition(venue, year, url)
    seen: set[str] = set()
    for r in rows:
        if not r.get("name"):
            continue
        page = r.get("virtualsite_url") or ""
        ed.entries.append(Entry(
            title=r["name"],
            tier=_tier(f"{r.get('decision') or ''} {r.get('eventtype') or ''}"),
            url=f"https://{host}{page}" if page.startswith("/") else url,
        ))
        seen.add(norm(r["name"]))
    if len(rows) < int(data.get("count") or 0):
        # The data file is only the first page of a filling edition and the paged API refuses scripts;
        # papers.html lists every entry but marks an oral by its link alone.
        listing = f"https://{host}/virtual/{year}/papers.html"
        page = _get(listing)
        for m in re.finditer(rf'<a href="(/virtual/{year}/(poster|oral)/\d+)"[^>]*>(.*?)</a>', page, re.S):
            title = html.unescape(_text(m.group(3))).strip()
            if title and norm(title) not in seen:
                seen.add(norm(title))
                ed.entries.append(Entry(title, "Oral" if m.group(2) == "oral" else "",
                                        f"https://{host}{m.group(1)}"))
        ed.url = listing
    if venue == "CVPR":
        _cvf_ids(ed, year)
    return ed


def _cvf_ids(ed: Edition, year: int) -> None:
    try:
        cvf = _cvf(year)
    except (Blocked, Missing, OSError):
        return
    by_title = {norm(e.title): e for e in ed.entries}
    for en in cvf.entries:
        mine = by_title.get(norm(en.title))
        if mine is None:
            ed.entries.append(en)
            by_title[norm(en.title)] = en
        elif en.arxiv:
            mine.arxiv = en.arxiv


def _corl(host: str, year: int) -> Edition:
    url = f"https://{host}/program/accepted-papers"
    page = html.unescape(_get(url))     # The program sits HTML-escaped inside an embed.
    m = re.search(r"<title>\s*CoRL (\d{4})", page)
    served = int(m.group(1)) if m else 0
    if served != year:
        raise Missing(f"{url} (serves CoRL {served or '?'})")
    tier = ""
    best: dict[str, Entry] = {}
    for tok in re.finditer(r'<h3[^>]*class="([^"]*)"|<a href="(https://openreview\.net/forum\?id=[^"]+)"[^>]*>(.*?)</a>', page, re.S):
        if tok.group(1) is not None:
            tier = _tier(tok.group(1))
            continue
        title = _text(tok.group(3))
        strongest = min(tier, best[title].tier, key=(*TIERS, "").index) if title in best else tier
        best[title] = Entry(title, strongest, tok.group(2))
    return Edition("CoRL", year, url, list(best.values()))


def _rss(host: str, year: int) -> Edition:
    url = f"https://{host}/{year}/program/papers/"
    page = _get(url)
    rows = re.findall(rf'<a href="(/{year}/program/papers/\d+/)">\s*<b>(.*?)</b>', page, re.S)
    if not rows:
        raise Missing(f"{url} (no paper rows)")
    return Edition("RSS", year, url, [Entry(html.unescape(title).strip(), "", f"https://{host}{path}")
                                      for path, title in rows])


PAPERCEPT = "ras.papercept.net"
PAPERCEPT_VENUES = ("ICRA", "IROS", "Humanoids")
_NOT_PAPERS = re.compile(r"late[- ]breaking|workshop|tutorial|keynote|plenary|forum|"
                         r"competition|demo|panel|break|ceremony|reception", re.I)


def _papercept(venue: str, host: str, year: int) -> Edition:
    code = f"{venue}{year % 100:02d}"
    base = f"https://{host}/conferences/conferences/{code}/program/"
    glance = f"{base}{code}_ProgramAtAGlanceWeb.html"
    try:
        page = _get(glance)
    except OSError as exc:
        if "HTTP 403" in str(exc):     # PaperCept closes an ended edition's program with a 403.
            raise Missing(f"{glance} (closed)") from exc
        raise
    ed = Edition(venue, year, glance)
    numbers = set(re.findall(rf"{code}_ContentListWeb_(\d+)\.html", page))
    tok = re.compile(r'<tr class="sHdr">\s*<td nowrap>(?P<sess>.*?)</td>'
                     r'|<a name="(?P<anc>[^"]+)">[^<]*Paper'
                     r'|<span class="pTtl">.*?<a [^>]*>(?P<title>.*?)</a>', re.S)
    for name in (f"{code}_ContentListWeb_{n}.html" for n in sorted(numbers, key=int)):
        body = _get(base + name)
        skip, anchor = False, ""
        for m in tok.finditer(body):
            if m.group("sess") is not None:
                head = html.unescape(re.sub(r"<[^>]+>", "", m.group("sess")))
                if "Session" in head:
                    skip = bool(_NOT_PAPERS.search(head))
            elif m.group("anc") is not None:
                anchor = m.group("anc")
            elif not skip:
                title = html.unescape(_text(m.group("title"))).strip()
                if title:
                    ed.entries.append(Entry(title, "", f"{base}{name}#{anchor}"))
    return ed


def _cvf(year: int) -> Edition:
    url = f"https://openaccess.thecvf.com/CVPR{year}?day=all"
    page = _get(url)
    ed = Edition("CVPR", year, url)
    for chunk in page.split('<dt class="ptitle">')[1:]:
        m = re.search(r'<a href="([^"]+)">(.*?)</a>', chunk, re.S)
        if not m:
            continue
        title = html.unescape(_text(m.group(2))).strip()
        aid = re.search(r"arxiv\.org/abs/(\d{4}\.\d{4,5})", chunk)
        ed.entries.append(Entry(title, "", f"https://openaccess.thecvf.com{m.group(1)}",
                                aid.group(1) if aid else ""))
    if not ed.entries:
        raise Missing(f"{url} (no papers)")
    return ed


READERS = {
    **{v: partial(_miniconf, v) for v in ("NeurIPS", "ICLR", "ICML", "CVPR")},
    "CoRL": _corl,
    "RSS": _rss,
    **{v: partial(_papercept, v) for v in PAPERCEPT_VENUES},
}


@dataclass
class Record:
    version: str
    comment: str
    journal_ref: str
    title: str = ""

    @property
    def text(self) -> str:
        return " · ".join(x for x in (self.comment, self.journal_ref) if x)

    @property
    def kind(self) -> str:
        t = self.text
        if _WORKSHOP.search(t):
            return "workshop"
        if _PENDING.search(t) and not _ACCEPT.search(t):
            return "pending"
        if self.journal_ref or _ACCEPT.search(t):
            return "accepted"
        return "tag" if _guess(t, set()) else "none"


def _guess(text: str, names: set[str]) -> str:
    known = names | {n for _, n in _CONTAINERS if n} | {"ECCV", "ICCV", "AAAI", "T-RO"}
    for name in sorted(known, key=lambda n: (-len(n), n)):
        m = re.search(rf"\b{re.escape(name)}\W{{0,2}}'?(\d{{4}}|\d{{2}})\b", text, re.I)
        if m:
            y = m.group(1)
            return f"{name} {y if len(y) == 4 else '20' + y}"
    return ""


def arxiv_records(ids: list[str]) -> dict[str, Record]:
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    out: dict[str, Record] = {}
    for i in range(0, len(ids), 100):
        chunk = ids[i:i + 100]
        url = ("https://export.arxiv.org/api/query?max_results=200&id_list="
               + ",".join(chunk))
        root = ET.fromstring(_get(url))
        for e in root.findall("a:entry", ns):
            vid = (e.findtext("a:id", "", ns) or "").rsplit("/", 1)[-1]
            clean = lambda s: " ".join((s or "").split())
            out[re.sub(r"v\d+$", "", vid)] = Record(vid, clean(e.findtext("x:comment", "", ns)),
                               clean(e.findtext("x:journal_ref", "", ns)),
                               clean(e.findtext("a:title", "", ns)))
        if i + 100 < len(ids):
            time.sleep(3)    # arXiv asks for a pause between API calls.
    return out


# Order matters: workshops first, ECCV before the generic vision patterns its Springer title also meets.
_CONTAINERS = [
    (r"workshop", ""),
    (r"Robotics and Automation Letters", "RA-L"),
    (r"Transactions on Robotics", "T-RO"),
    (r"International Conference on Robotics and Automation|\(ICRA\)", "ICRA"),
    (r"Intelligent Robots and Systems|\(IROS\)", "IROS"),
    (r"Humanoid Robots", "Humanoids"),
    (r"\bECCV\b|European Conference on Computer Vision", "ECCV"),
    (r"Computer Vision and Pattern Recognition|\(CVPR\)", "CVPR"),
    (r"International Conference on Computer Vision|\(ICCV\)", "ICCV"),
    (r"Applications of Computer Vision|\(WACV\)", "WACV"),
    (r"Neural Information Processing Systems", "NeurIPS"),
    (r"Robotics: Science and Systems", "RSS"),
    (r"Conference on Robot Learning", "CoRL"),
    (r"AAAI Conference on Artificial Intelligence", "AAAI"),
    (r"^Science Robotics$", "Science Robotics"),
    (r"International Journal of Robotics Research", "IJRR"),
    (r"Pattern Analysis and Machine Intelligence", "TPAMI"),
]
_PUBLISHED = {"proceedings-article", "journal-article", "book-chapter"}


@dataclass
class Published:
    venue: str
    year: int
    container: str
    url: str


def crossref(titles: list[str]) -> list[Published]:
    want = {norm(x) for x in titles if x}
    out: dict[str, Published] = {}
    for title in dict.fromkeys(x for x in titles if x):
        url = ("https://api.crossref.org/works?rows=5&select=DOI,title,container-title,"
               "type,published,issued&query.bibliographic=" + urllib.parse.quote(title))
        items = json.loads(_get(url)).get("message", {}).get("items", [])
        for it in items:
            doi = it.get("DOI", "")
            if (it.get("type") not in _PUBLISHED or doi.startswith("10.48550/")
                    or not any(norm(x) in want for x in it.get("title", []))):
                continue
            box = " ".join(it.get("container-title", [])).strip()
            name = next((n for pat, n in _CONTAINERS if re.search(pat, box, re.I)), None)
            if name == "" or not box:
                continue
            m = re.search(r"\b(19|20)\d{2}\b", box)
            parts = ((it.get("published") or it.get("issued") or {}).get("date-parts") or [[0]])[0]
            year = int(m.group(0)) if m else int(parts[0] or 0)
            out[doi] = Published(name or "", year, box, f"https://doi.org/{doi}")
        time.sleep(0.2)
    return list(out.values())


@dataclass
class Rewrite:
    id: str
    title: str
    year: int
    venue: str
    source: str


def rewrites(only: list[str] | None = None) -> list[Rewrite]:
    # Imported here: as `__main__` this module has no `site/` on the path yet.
    from . import frontmatter

    out = []
    for path in sorted((REPO_ROOT / "tracks" / "analysis").glob("*.md")):
        if not re.match(r"^\d{4}\.\d{4,5}$", path.stem):
            continue
        if only and path.stem not in only:
            continue
        front, _ = frontmatter.parse(path.read_text(encoding="utf-8"))
        pub = front.get("published", "")
        year = int(pub[:4]) if pub[:4].isdigit() else 2000 + int(path.stem[:2])
        out.append(Rewrite(path.stem, front.get("title", "").strip().strip('"'), year,
                           front.get("venue", "").strip(), front.get("venue_source", "").strip()))
    return out


def norm(title: str) -> str:
    t = unicodedata.normalize("NFKD", title).lower()
    return re.sub(r"[^a-z0-9]", "", t)


def label(venue: str, year: int, tier: str) -> str:
    return f"{venue} {year}" + (f" ({tier})" if tier else "")


def set_venue(stem: str, venue: str, source: str) -> Path:
    if not VENUE_RE.match(venue):
        raise ValueError(f"venue {venue!r} is not `<VENUE> <YEAR>[ (Oral|Spotlight|Highlight)]`")
    if not re.match(r"^https://\S+$", source):
        raise ValueError(f"venue_source {source!r} is not an https URL")
    path = REPO_ROOT / "tracks" / "analysis" / f"{stem}.md"
    lines = path.read_text(encoding="utf-8").split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{path.name}: no front matter")
    close = lines.index("---", 1)
    head = [ln for ln in lines[1:close] if not re.match(r"^venue(_source)?:", ln)]
    at = next((i for i, ln in enumerate(head) if ln.startswith("published:")), None)
    if at is None:
        raise ValueError(f"{path.name}: no `published:` to set the venue under")
    head[at + 1:at + 1] = [f"venue: {venue}", f"venue_source: {source}"]
    path.write_text("\n".join([lines[0], *head, *lines[close:]]), encoding="utf-8")
    return path


def check() -> list[str]:
    """Front-matter problems, then every changed rewrite line that is not one of the two venue keys."""
    from . import corpus

    papers, problems = corpus.discover(partial=True)
    print(len(papers), "rewrites")
    diff = subprocess.run(["git", "diff", "-U0", "HEAD", "--", "tracks/analysis/"], cwd=REPO_ROOT,
                          capture_output=True, text=True, check=True).stdout
    return problems + [f"not a venue line: {ln}" for ln in diff.splitlines()
                       if re.match(r"[+-]", ln)
                       and not re.match(r"\+\+\+ |--- |[+-]venue(_source)?: ", ln)]


def _main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        prog="python3 site/builder/venues.py",
        description="Gather each rewrite's venue evidence — the venues' lists, the "
                    "publisher record, the arXiv record. Prints; writes only with --set.")
    ap.add_argument("--id", action="append", default=[],
                    help="only this rewrite (repeatable); default every rewrite")
    ap.add_argument("--set", nargs=3, metavar=("ID", "VENUE", "SOURCE"),
                    help="write venue/venue_source into tracks/analysis/<ID>.md and exit")
    ap.add_argument("--check", action="store_true",
                    help="check every front matter, and that the working tree changed "
                         "only the two venue keys, and exit")
    a = ap.parse_args(argv)
    if a.check:
        found = check()
        print(*found, sep="\n", end="\n" if found else "")
        return 1 if found else 0
    if a.set:
        try:
            path = set_venue(*a.set)
        except (ValueError, OSError) as exc:
            print(f"venues: {exc}", file=sys.stderr)
            return 1
        print(f"{path.relative_to(REPO_ROOT)}: venue: {a.set[1]}")
        return 0

    corpus = rewrites(a.id or None)
    if not corpus:
        print("no rewrite matched", file=sys.stderr)
        return 2
    venues = followed()
    print("== lists")
    editions, blocked = read_lists(venues, corpus)
    index: dict[str, list[tuple[Edition, Entry]]] = {}
    by_id: dict[str, list[tuple[Edition, Entry]]] = {}
    for ed in editions:
        for en in ed.entries:
            index.setdefault(norm(en.title), []).append((ed, en))
            if en.arxiv:
                by_id.setdefault(en.arxiv, []).append((ed, en))

    try:
        records = arxiv_records([r.id for r in corpus])
    except (Blocked, OSError) as exc:
        print(f"  unreachable: arXiv API {exc}")
        records = {}
    published = publisher_records(corpus, records)

    print("\n== rewrites")
    counts = dict.fromkeys(("add", "correct", "keep", "check", "none"), 0)
    for r in corpus:
        action, lines = judge(r, records.get(r.id), index, by_id,
                              published.get(r.id, []), set(venues))
        counts[action] += 1
        if lines:
            print(f"{r.id}  now: {r.venue or '-'}  \"{r.title[:70]}\"  [{action}]")
            print("\n".join(lines))
    print("\n== " + " · ".join(f"{k} {v}" for k, v in counts.items()))
    if blocked:
        print("blocked hosts: " + ", ".join(sorted(blocked)))
    return 0


def read_lists(venues: dict[str, str], corpus: list[Rewrite]) -> tuple[list[Edition], set[str]]:
    now = time.gmtime().tm_year
    years = sorted({y for r in corpus for y in (r.year - 1, r.year, r.year + 1) if y <= now + 1})
    editions: list[Edition] = []
    blocked: set[str] = set()
    for v, host in venues.items():
        if v not in READERS:
            print(f"  {v:<10} no list — placed by its publisher record or its arXiv record")
            continue
        host = PAPERCEPT if v in PAPERCEPT_VENUES else host
        missing = []
        for y in years:
            if host in blocked:
                break
            try:
                ed = READERS[v](host, y)
            except Blocked:
                blocked.add(host)
                print(f"  blocked: {host} ({v})")
                break
            except Missing:
                missing.append(y)
                continue
            except (OSError, ValueError) as exc:
                print(f"  unreachable: {v} {y} {exc}")
                continue
            if ed.entries:
                editions.append(ed)
                print(f"  {v} {y}  {len(ed.entries):>5} entries  {ed.url}")
            else:
                missing.append(y)
        if missing:
            print(f"  {v} {', '.join(map(str, missing))}  no list (not out, or closed)")
    return editions, blocked


def publisher_records(corpus: list[Rewrite], records: dict[str, Record]) -> dict[str, list[Published]]:
    out: dict[str, list[Published]] = {}
    for r in corpus:
        if r.venue and not r.source.startswith("https://arxiv.org/"):
            continue
        rec = records.get(r.id)
        try:
            out[r.id] = crossref([r.title, rec.title if rec else ""])
        except (Blocked, OSError, ValueError) as exc:
            print(f"  unreachable: Crossref {exc} — publisher records skipped")
            break
    return out


def judge(r: Rewrite, rec: Record | None, index: dict, by_id: dict,
          pubs: list[Published], names: set[str]) -> tuple[str, list[str]]:
    k = norm(r.title)
    latest = norm(rec.title) if rec and rec.title else ""
    found: dict[tuple, str] = {}
    for how, hits in (("id", by_id.get(r.id, [])), ("title", index.get(k, [])),
                      ("arXiv title", index.get(latest, []) if latest != k else [])):
        for ed, en in hits:
            found.setdefault((ed.venue, ed.year, en.tier, en.url), how)
    exact = sorted(found, key=lambda t: (-t[1], t[0]))
    near = [] if exact or not k else difflib.get_close_matches(k, list(index), n=2, cutoff=NEAR)

    lines = []
    if latest and latest != k:
        lines.append(f"   arXiv title now: \"{rec.title}\"")
    for key in exact:
        lines.append(f"   list   {label(*key[:3])}  {key[3]}  (by {found[key]})")
    for nk in near:
        ed, en = index[nk][0]
        lines.append(f"   near   {label(ed.venue, ed.year, en.tier)}  \"{en.title}\"  {en.url}")
    if rec and rec.kind != "none":
        g = _guess(rec.text, names)
        lines.append(f"   arxiv  [{rec.kind}{' → ' + g if g else ''}]  \"{rec.text[:160]}\"  "
                     f"https://arxiv.org/abs/{rec.version}")
    for pb in pubs:
        lines.append(f"   publisher  {pb.venue or '?'} {pb.year}  \"{pb.container[:90]}\"  {pb.url}")

    named = {v for v, *_ in exact} | {pb.venue for pb in pubs}
    if len(named) > 1 or any(not pb.venue for pb in pubs):
        return "check", lines
    if exact or pubs:
        v, y, tier, url = exact[0] if exact else (pubs[0].venue, pubs[0].year, "", pubs[0].url)
        want = label(v, y, tier)
        if r.venue == want and not r.source.startswith("https://arxiv.org/"):
            return "keep", lines
        action = "correct" if r.venue else "add"
        lines.append(f"   → {action}: venue: {want} · venue_source: {url}")
        return action, lines
    if not r.venue and ((rec and rec.kind == "accepted") or near):
        return "check", lines
    return ("keep" if r.venue else "none"), lines


if __name__ == "__main__":
    import os
    import signal
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from builder.venues import _main as main
    sys.exit(main(sys.argv[1:]))
