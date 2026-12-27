"""Archive members are untrusted: read in memory only, never extracted or executed."""

from __future__ import annotations

import gzip
import io
import posixpath
import re
import tarfile
from itertools import pairwise

from builder.arxiv import (
    Figure, Paper, Section, Table, Unavailable, bib_line, cache_read, cache_write, download,
    markdown_table, split_id, squeeze,
)

SRC_BASE = "https://arxiv.org/e-print"
ABS_BASE = "https://arxiv.org/abs"

# .cls / .sty are read for zero-argument macros: house classes define words the body uses.
_TEXT_MEMBER = (".tex", ".bib", ".bbl", ".cls", ".sty")
_MAX_INPUT_DEPTH = 8


def latest_version(paper_id: str) -> str:
    page = download(f"{ABS_BASE}/{paper_id}").decode("utf-8", errors="replace")
    found = [int(n) for n in re.findall(r"\[v(\d+)\]", page)]
    if not found:
        raise Unavailable(f"{ABS_BASE}/{paper_id} → no version history on the page")
    return f"{paper_id}v{max(found)}"


def fetch_source(paper_id: str) -> tuple[str, dict[str, str]]:
    bare, version = split_id(paper_id)
    version = bare + version if version else latest_version(bare)
    url = f"{SRC_BASE}/{version}"
    key = f"eprint-{version}"
    raw = cache_read(key, versioned=True)
    if raw is None:
        raw = download(url)
        if raw.startswith(b"%PDF"):
            raise Unavailable(f"{url} → PDF-only submission, no LaTeX source")
        cache_write(key, raw)
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tar:
            files = {posixpath.normpath(member.name.lstrip("/")):
                     tar.extractfile(member).read().decode("utf-8", errors="replace")
                     for member in tar.getmembers()
                     if member.isfile() and member.name.lower().endswith(_TEXT_MEMBER)}
    except tarfile.TarError:
        # A single-file submission is one gzipped .tex, not an archive.
        try:
            text = gzip.decompress(raw).decode("utf-8", errors="replace")
        except OSError:
            text = raw.decode("utf-8", errors="replace")
        if text.startswith("%PDF"):
            raise Unavailable(f"{url} → PDF-only submission, no LaTeX source")
        files = {"main.tex": text}
    if not any(n.endswith(".tex") for n in files):
        raise Unavailable(f"{url} → no .tex file in the source")
    return version, files


_BRACES = re.compile(r"(?<!\\)[{}]")
_BRACKETS = re.compile(r"[\[\]]")


def _closing(text: str, start: int, delimiters: re.Pattern) -> int:
    """Where the group opening at `start` closes, -1 when it never does."""
    depth = 0
    for m in delimiters.finditer(text, start):
        depth += 1 if m[0] in "{[" else -1
        if depth == 0:
            return m.start()
    return -1


def _group(text: str, start: int) -> tuple[str, int]:
    m = re.compile(r"[ \t\n]*\{").match(text, start)
    if not m:
        return "", start
    close = _closing(text, m.end() - 1, _BRACES)
    if close < 0:
        return text[m.end():], len(text)
    return text[m.end():close], close + 1


def _optional(text: str, start: int) -> int:
    m = re.compile(r"[ \t]*\[").match(text, start)
    close = _closing(text, m.end() - 1, _BRACKETS) if m else -1
    return close + 1 if close >= 0 else start


def _command_arg(text: str, name: str) -> str:
    m = re.search(rf"\\{name}(?![A-Za-z])\*?\s*", text)
    if not m:
        return ""
    return _group(text, _optional(text, m.end()))[0]


def _strip_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", text)


def _resolve(files: dict[str, str], base: str, name: str) -> str | None:
    name = name.strip()
    for cand in (name, name + ".tex"):
        for path in (posixpath.normpath(posixpath.join(base, cand)),
                     posixpath.normpath(cand)):
            if path in files:
                return path
    return None


def _root(files: dict[str, str]) -> str:
    roots = [n for n, t in files.items()
             if n.endswith(".tex") and re.search(r"^\s*\\documentclass",
                                                 _strip_comments(t), re.M)]
    if not roots:
        return min((n for n in files if n.endswith(".tex")), key=len)
    return min(roots, key=lambda n: (n.count("/"), len(n), n))


def _expand_inputs(files: dict[str, str], path: str, depth: int = 0) -> str:
    text = _strip_comments(files[path])
    if depth >= _MAX_INPUT_DEPTH:
        return text
    base = posixpath.dirname(path)

    def sub(m: re.Match) -> str:
        target = _resolve(files, base, m.group(2))
        return _expand_inputs(files, target, depth + 1) if target else ""

    return re.sub(r"\\(input|include|subfile)\s*\{([^}]*)\}", sub, text)


# A source that restyles these still means them, so they are never expanded.
_STRUCTURE = {"section", "subsection", "subsubsection", "appendix", "title", "abstract",
              "caption", "label"}


def _macros(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    rx = re.compile(r"\\(?:re)?newcommand\*?\s*\{?\\([A-Za-z]+)\}?(\s*\[)?|\\def\\([A-Za-z]+)(\s*[#\[])?")
    for m in rx.finditer(text):
        name = m.group(1) or m.group(3)
        if m.group(2) or m.group(4) or name in _STRUCTURE:
            continue
        body, _ = _group(text, m.end())
        if body:
            out[name] = body
    return out


def _apply_macros(text: str, macros: dict[str, str]) -> str:
    rx = re.compile(r"\\([A-Za-z]+)(\{\})?")
    for _ in range(4):
        text = rx.sub(lambda m: macros.get(m[1], m[0]), text)
    return text


_KEEP_ARG = ("textbf", "textit", "emph", "texttt", "textsc", "textrm", "textsf",
             "underline", "mbox", "text", "textnormal", "uline", "textup")
_DROP_ARG = ("label", "vspace", "hspace", "vspace*", "hspace*", "bibliographystyle",
             "bibliography", "addcontentsline", "pagestyle", "thispagestyle",
             "setlength", "nonumfootnote", "phantomsection")
_DROP_BARE = ("centering", "noindent", "maketitle", "clearpage",
              "newpage", "small", "footnotesize", "scriptsize", "tiny", "large",
              "Large", "normalsize", "raggedright", "raggedleft", "hline",
              "toprule", "midrule", "bottomrule", "par", "medskip", "smallskip",
              "bigskip", "ignorespaces", "appendix", "tableofcontents",
              "justifying", "FloatBarrier")
_DISPLAY_ENVS = ("equation", "equation*", "align", "align*", "gather", "gather*",
                 "multline", "multline*", "eqnarray", "eqnarray*", "displaymath")
_LIST_ENVS = ("itemize", "enumerate", "description", "compactitem", "compactenum")


def _replace_cmd(text: str, names: tuple[str, ...], fn) -> str:
    rx = re.compile(r"\\(" + "|".join(map(re.escape, names)) + r")(?![A-Za-z*])")
    out, pos = [], 0
    for m in rx.finditer(text):
        if m.start() < pos:
            continue
        arg_at = _optional(text, m.end())
        arg, end = _group(text, arg_at)
        out.append(text[pos:m.start()])
        out.append(fn(m.group(1), arg, text, end))
        pos = end if end != arg_at else m.end()
    out.append(text[pos:])
    return "".join(out)


def _detex(text: str, labels: dict[str, tuple[str, str]]) -> str:
    for env in _DISPLAY_ENVS:
        e = re.escape(env)
        text = re.sub(rf"\\begin\{{{e}\}}(.*?)\\end\{{{e}\}}",
                      lambda m: "\n$" + re.sub(r"\\label\{[^}]*\}", "", m.group(1)).strip() + "$\n",
                      text, flags=re.S)
    text = re.sub(r"\\\[(.*?)\\\]", lambda m: "\n$" + m.group(1).strip() + "$\n", text, flags=re.S)
    text = re.sub(r"\$\$(.*?)\$\$", lambda m: "\n$" + m.group(1).strip() + "$\n", text, flags=re.S)
    text = re.sub(r"\\\((.*?)\\\)", lambda m: "$" + m.group(1) + "$", text, flags=re.S)

    def cite(_n, arg, *_):
        return "[" + ", ".join(k.strip() for k in arg.split(",")) + "]"

    def ref(name, arg, *_):
        out = []
        for key in (k.strip() for k in arg.split(",")):
            kind, number = labels.get(key, ("", key))
            if name == "eqref":
                out.append(f"({number})")
            elif name in ("cref", "Cref", "autoref") and kind:
                out.append(f"{kind} {number}")
            else:
                out.append(number)
        return ", ".join(out)

    text = _replace_cmd(text, ("cite", "citep", "citet", "citealp", "citeauthor",
                               "citeyear", "parencite", "textcite", "autocite"), cite)
    text = _replace_cmd(text, ("ref", "autoref", "cref", "Cref", "eqref", "pageref",
                               "nameref"), ref)
    text = _last_of(text, "href", 2)
    text = _replace_cmd(text, ("url",), lambda _n, arg, *_: arg)
    text = _replace_cmd(text, ("footnote",), lambda _n, arg, *_: f" ({arg})")
    text = _replace_cmd(text, ("paragraph", "subparagraph"), lambda _n, arg, *_: f"\n\n{arg} ")
    text = _replace_cmd(text, _DROP_ARG, lambda *_: "")
    text = re.sub(r"\\(" + "|".join(_DROP_BARE) + r")(?![A-Za-z])\s*", "", text)
    for _ in range(3):
        text = _replace_cmd(text, _KEEP_ARG, lambda _n, arg, *_: arg)
    text = re.sub(r"\\begin\{(" + "|".join(_LIST_ENVS) + r")\}(\[[^\]]*\])?", "\n", text)
    text = re.sub(r"\\end\{(" + "|".join(_LIST_ENVS) + r")\}", "\n", text)
    text = re.sub(r"\\item\s*(\[([^\]]*)\])?\s*",
                  lambda m: "\n- " + (f"**{m.group(2)}** " if m.group(2) else ""), text)
    text = re.sub(r"\\(begin|end)\{(center|flushleft|flushright|minipage|small|quote)\}(\{[^}]*\})?",
                  "", text)
    text = re.sub(r"\\xspace(?![A-Za-z])", "", text)
    text = text.replace("{,}", ",").replace("{}", "")
    text = text.replace("\\\\", "\n").replace("~", " ")
    text = re.sub(r"\\([%&#_$])", r"\1", text)
    text = text.replace("``", "\u201c").replace("''", "\u201d").replace("---", "\u2014")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_top(text: str, sep: str) -> list[str]:
    parts, depth, i, last = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        if c == "\\" and not text.startswith(sep, i):
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0 and text.startswith(sep, i):
            parts.append(text[last:i])
            i += len(sep)
            last = i
            continue
        i += 1
    parts.append(text[last:])
    return parts


def _last_of(text: str, name: str, nargs: int) -> str:
    out, pos = [], 0
    for m in re.finditer(rf"\\{name}(?![A-Za-z])", text):
        if m.start() < pos:
            continue
        end, arg = m.end(), ""
        for _ in range(nargs):
            arg, end = _group(text, _optional(text, end))
        out.append(text[pos:m.start()] + arg)
        pos = end
    out.append(text[pos:])
    return "".join(out)


_TABULAR_ARGS = {"tabular": 1, "tabular*": 2, "tabularx": 2, "tabulary": 2, "longtable": 1}
_TABULAR = re.compile(r"\\begin\{(tabular\*?|tabularx|tabulary|longtable)\}")


def _tabular_markdown(body: str, labels: dict[str, tuple[str, str]]) -> str:
    grids, pos = [], 0
    while m := _TABULAR.search(body, pos):
        start = _optional(body, m.end())
        for _ in range(_TABULAR_ARGS[m.group(1)]):
            start = _group(body, _optional(body, start))[1]
        close = body.find(f"\\end{{{m.group(1)}}}", start)
        pos = close if close > 0 else len(body)
        grids.append(_grid_markdown(body[start:pos], labels))
    return "\n\n".join(filter(None, grids))


def _grid_markdown(grid: str, labels: dict[str, tuple[str, str]]) -> str:
    rows = []
    for line in _split_top(grid, "\\\\"):
        line = re.sub(r"\\(hline|toprule|midrule|bottomrule|cline\{[^}]*\}|"
                      r"cmidrule(\([^)]*\))?\{[^}]*\}|addlinespace(\[[^]]*\])?)", "", line)
        line = _last_of(line, "multicolumn", 3)
        line = _last_of(line, "multirow", 3)
        line = _last_of(line, "rotatebox", 2)
        line = _replace_cmd(line, ("shortstack", "makecell"),
                            lambda _n, a, *_: a.replace("\\\\", " "))
        rows.append([_detex(c, labels).replace("\n", " ").replace("|", "\\|").strip()
                     for c in _split_top(line, "&")])
    return markdown_table(rows)


_LEVEL = {"section": 1, "subsection": 2, "subsubsection": 3}
_FLOAT = re.compile(r"\\begin\{(figure\*?|wrapfigure|table\*?|wraptable)\}(.*?)\\end\{\1\}", re.S)
_NUMBERED_EQ = re.compile(r"\\begin\{(equation|align|gather|multline|eqnarray)\}(.*?)\\end\{\1\}", re.S)
_SUBFLOAT = re.compile(r"\\begin\{(subfigure|subtable)\}.*?\\end\{\1\}", re.S)
_LABEL = re.compile(r"\\label\{([^}]*)\}")
_HEAD = re.compile(r"\\(section|subsection|subsubsection)(\*?)|\\appendix(?![A-Za-z])")


_CAPTION = re.compile(r"\\caption(?![A-Za-z*])")
_CONTENT = re.compile(r"\\includegraphics|" + _TABULAR.pattern)


_BOXED = re.compile(r"\\begin\{minipage\}((?:(?!\\(?:begin|end)\{minipage\}).)*?)"
                    r"\\captionof\{(table|figure)\}(.*?)\\end\{minipage\}", re.S)


def _float_boxes(doc: str) -> str:
    """A minipage outside any float that `\\captionof` numbers becomes the float it stands for."""
    def box(text: str) -> str:
        return _BOXED.sub(lambda m: f"\\begin{{{m[2]}}}{m[1]}\\caption{m[3]}\\end{{{m[2]}}}", text)

    out, pos = [], 0
    for m in _FLOAT.finditer(doc):
        out += [box(doc[pos:m.start()]), m[0]]
        pos = m.end()
    return "".join([*out, box(doc[pos:])])


def _captioned(body: str) -> list[tuple[int, str]]:
    """(offset, text) per numbered caption: one float can hold several figures or tables."""
    flat = _SUBFLOAT.sub(lambda m: " " * len(m[0]), body)
    captions = [m.start() for m in _CAPTION.finditer(flat)]
    content = [m.start() for m in _CONTENT.finditer(flat)]
    if len(captions) < 2 or not content:
        return [(0, body)]
    if captions[0] < content[0]:
        cuts = captions[1:]
    else:
        cuts = [next((c for c in content if c > at), after) for at, after in pairwise(captions)]
    return [(a, body[a:b]) for a, b in pairwise([0, *cuts, len(body)])]


def _letter(n: int) -> str:
    return chr(ord("A") + n - 1) if 1 <= n <= 26 else str(n)


def parse_source(version: str, files: dict[str, str]) -> Paper:
    paper_id = version.split("v")[0]
    full = _expand_inputs(files, _root(files))
    macros = {}
    for name, text in sorted(files.items(), key=lambda kv: not kv[0].endswith((".cls", ".sty"))):
        if name.endswith((".tex", ".cls", ".sty")):
            macros.update(_macros(_strip_comments(text)))
    full = _apply_macros(full, macros)
    title = squeeze(_command_arg(full, "title").replace("\\\\", " "))
    doc = re.search(r"\\begin\{document\}(.*?)(\\end\{document\}|$)", full, re.S)
    doc = doc.group(1) if doc else full

    am = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", full, re.S)
    if am:
        abstract = am.group(1)
        doc = doc.replace(am.group(0), "")
    else:
        cm = re.search(r"\\abstract\s*(?=\{)", full)
        abstract, end = _group(full, cm.end()) if cm else ("", 0)
        if cm:
            doc = doc.replace(full[cm.start():end], "")

    doc = _float_boxes(doc)
    heads: list[tuple[int, Section]] = []
    labels: dict[str, tuple[str, str]] = {}
    in_app, counts, unnumbered = False, [0, 0, 0], 0
    for m in _HEAD.finditer(doc):
        if not m.group(1):
            in_app, counts = True, [0, 0, 0]
            continue
        level, prefix = _LEVEL[m.group(1)], "A" if in_app else "S"
        head_title, end = _group(doc, _optional(doc, m.end()))
        if m.group(2):
            unnumbered += 1
            number = ""
            if level > 1 or in_app:
                sid = f"{prefix}{counts[0] if level > 1 else 0}.x{unnumbered}"
            else:
                sid = f"Sx{unnumbered}"
        else:
            counts[level - 1:] = [counts[level - 1] + 1] + [0] * (3 - level)
            first = _letter(counts[0]) if in_app else str(counts[0])
            number = ".".join([first, *map(str, counts[1:level])])
            sid = f"{prefix}{counts[0]}" + "".join(
                f".{'S' * (k + 1)}{counts[k]}" for k in range(1, level))
        heads.append((m.start(), Section(id=sid, level=level, number=number, title=head_title)))
        if number:
            for lab in re.match(r"(\s*\\label\{[^}]*\})*", doc[end:])[0].split("\\label")[1:]:
                labels[lab.strip(" \n{}")] = ("App." if in_app else "Sec.", number)

    floats = []
    seen = {"Table": 0, "Fig.": 0}
    for m in _FLOAT.finditer(doc):
        kind = "Table" if "table" in m.group(1) else "Fig."
        for offset, body in _captioned(m.group(2)):
            seen[kind] += 1
            number = str(seen[kind])
            for lab in _LABEL.findall(body):
                labels.setdefault(lab, (kind, number))
            floats.append((m.start() + offset, kind, number, body))

    n_eq = 0
    for m in _NUMBERED_EQ.finditer(doc):
        rows = _split_top(m.group(2), "\\\\") if m.group(1) != "equation" else [m.group(2)]
        for row in rows:
            if re.search(r"\\(nonumber|notag)\b", row) or not row.strip():
                continue
            n_eq += 1
            for lab in _LABEL.findall(row):
                labels.setdefault(lab, ("Eq.", str(n_eq)))

    for m in _LABEL.finditer(doc):
        above = next((s for at, s in reversed(heads) if at < m.start() and s.number), None)
        if above:
            labels.setdefault(m.group(1), ("App." if above.id.startswith("A") else "Sec.", above.number))

    figures, tables = [], []
    for start, kind, number, body in floats:
        # A subfigure's caption and label precede the float's own.
        own = _SUBFLOAT.sub("", body)
        caption = _detex(_command_arg(own, "caption"), labels).replace("\n", " ")
        label = (_LABEL.findall(own) or [""])[-1]
        section = next((s.id for at, s in reversed(heads) if at < start), "")
        if kind == "Table":
            tables.append(Table(id=label or f"T{number}", number=number, caption=caption,
                                markdown=_tabular_markdown(body, labels), section=section))
        else:
            figures.append(Figure(id=label or f"F{number}", url="", number=number,
                                  caption=caption, section=section))

    stripped = _FLOAT.sub("", doc)
    marks = [m for m in _HEAD.finditer(stripped) if m.group(1)]
    stops = [m.start() for m in marks[1:]] + [len(stripped)]
    sections = [s for _, s in heads][:len(marks)]
    for m, stop, section in zip(marks, stops, sections):
        body_at = _group(stripped, _optional(stripped, m.end()))[1]
        section.title = _detex(section.title, labels).replace("\n", " ")
        section.text = _detex(stripped[body_at:stop], labels)
    return Paper(id=paper_id, version=version, title=title,
                 abstract=_detex(abstract, labels),
                 sections=[s for s in sections if s.title or s.text],
                 figures=figures, tables=tables, source="tex",
                 bib=bibliography(files))


def bibliography(files: dict[str, str]) -> list[str]:
    entries: list[str] = []
    for suffix, separator in ((".bbl", r"\\bibitem"), (".bib", r"\n\s*@")):
        texts = [text for name, text in files.items() if name.endswith(suffix)]
        for text in texts:
            entries += re.split(separator, "\n" + _strip_comments(text))[1:]
        if texts:
            break
    return [bib_line(re.sub(r"\\[A-Za-z]+\s*|[{}]", " ", entry)) for entry in entries]


def load_source(paper_id: str) -> Paper:
    return parse_source(*fetch_source(paper_id))
