/* 형광펜 — the reader's own marks on a rewrite's 상세, kept in this browser.
 *
 * Select a passage and a 형광펜 button appears under it; press it and the
 * passage takes the band 요약 draws under a stanza's lead. Press a marked
 * passage and the button offers 지우기 instead. The memo panel lists every
 * mark on the page, and a mark in the list takes the reader back to it.
 *
 * Scope of "local" is the memo layer's: `localStorage`, this browser profile
 * on this device, so a cleared site or a second browser starts empty.
 *
 * A mark is drawn by wrapping its text in `<mark class="hl-m">`, which takes
 * `.gn-lead`'s band. Only text nodes are wrapped, a segment per node, so no
 * element the build wrote moves or loses its id; each repaint unwraps every
 * mark first, so the article between marks is the markup the build wrote.
 * A formula is one unit: KaTeX positions the boxes inside it, so a mark that
 * touches an inline formula wraps the whole formula rather than the text in
 * it, and the band runs on under it. A display equation is a block of its
 * own and is never wrapped; a mark across one is the text on either side.
 *
 * A mark is stored as the text it covers plus the text on either side, not
 * as a DOM path: a rewrite is proofread and republished, and a path into last
 * week's markup points at nothing. On load each mark is found again by its
 * quote, the neighbouring text choosing between repeats; one whose quote is
 * gone stays in the list as 찾을 수 없음 until the reader removes it.
 */

(function () {
"use strict";

const view = document.querySelector("#p-full .view");
const memo = document.querySelector("[data-memo-root]");
if (!view || !memo) return;

const paperId = memo.dataset.paperId;
const KEY = `probe.hl.v1.${paperId}`;
const CTX = 32;          // characters of context kept on each side
const MIN = 2;           // a shorter selection is a stray click, not a mark

/* ── Store ─────────────────────────────────────────────────────────── */
const Store = {
  load() {
    try {
      const raw = localStorage.getItem(KEY);
      const v = raw ? JSON.parse(raw) : null;
      return v && Array.isArray(v.items) ? v.items : [];
    } catch (e) { return []; }
  },
  save(items) {
    try {
      if (items.length) localStorage.setItem(KEY, JSON.stringify({ v: 1, paperId, items }));
      else localStorage.removeItem(KEY);
      return true;
    } catch (e) { return false; }
  },
};

/* ── The article as one string ─────────────────────────────────────── */
// Every text node the reader can see, in order, with its offset in the
// joined string. KaTeX's MathML copy is skipped: it repeats each formula for
// screen readers, and counting it would put every offset after a formula on
// a character nobody can select.
let nodes = [], text = "";
function index() {
  nodes = []; text = "";
  const walk = document.createTreeWalker(view, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => n.parentElement.closest(".katex-mathml, script, style, template")
      ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT,
  });
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    nodes.push({ node: n, start: text.length });
    text += n.data;
  }
}

// A DOM range → offsets in `text`. The range's own boundaries may sit on an
// element (a triple-click ends on the next paragraph's start), so the
// offsets are read off the first and last text nodes it touches.
function offsetsOf(range) {
  let start = -1, end = -1;
  for (const { node, start: at } of nodes) {
    if (!range.intersectsNode(node)) continue;
    if (start < 0) start = at + (node === range.startContainer ? range.startOffset : 0);
    end = at + (node === range.endContainer ? range.endOffset : node.data.length);
  }
  if (start < 0 || end <= start) return null;
  // Whitespace at either edge is the selection's slack, not the reader's
  // choice, and would print as a band under a line break.
  while (start < end && /\s/.test(text[start])) start++;
  while (end > start && /\s/.test(text[end - 1])) end--;
  return end - start >= MIN ? { start, end } : null;
}

// Wrap `text[start:end]` in marks, one per text node it crosses and one per
// inline formula it touches. The segments are collected before any node is
// split, since a split changes the list being walked; a segment of
// whitespace alone is left out, because a mark between two blocks would open
// a line box of its own.
function wrap(start, end, id) {
  const segs = [];
  for (const { node, start: s } of nodes) {
    const e = s + node.data.length;
    if (e <= start || s >= end) continue;
    const k = node.parentElement.closest(".katex");
    if (k) {
      if (!k.closest(".katex-display") && segs[segs.length - 1] !== k) segs.push(k);
      continue;
    }
    const a = Math.max(start, s) - s, b = Math.min(end, e) - s;
    if (node.data.slice(a, b).trim()) segs.push([node, a, b]);
  }
  return segs.map((seg) => {
    let part = seg;
    if (Array.isArray(seg)) {
      const [node, a, b] = seg;
      if (b < node.data.length) node.splitText(b);
      part = a > 0 ? node.splitText(a) : node;
    }
    const m = document.createElement("mark");
    m.className = "hl-m";
    m.dataset.hl = id;
    part.replaceWith(m);
    m.appendChild(part);
    return m;
  });
}

function unwrap() {
  const parents = new Set();
  view.querySelectorAll("mark.hl-m").forEach((m) => {
    parents.add(m.parentNode);
    m.replaceWith(...m.childNodes);
  });
  parents.forEach((p) => p.normalize());
}

// Where a stored mark sits now: its old offset if the quote is still there,
// else the repeat of the quote whose surroundings match best.
function locate(item) {
  const len = item.quote.length;
  if (text.substr(item.start, len) === item.quote) return item.start;
  let best = -1, score = -1;
  for (let i = text.indexOf(item.quote); i >= 0; i = text.indexOf(item.quote, i + 1)) {
    let s = 0;
    const before = text.slice(Math.max(0, i - CTX), i);
    const after = text.slice(i + len, i + len + CTX);
    while (s < item.prefix.length && before[before.length - 1 - s] === item.prefix[item.prefix.length - 1 - s]) s++;
    let t = 0;
    while (t < item.suffix.length && after[t] === item.suffix[t]) t++;
    const sc = s + t - Math.abs(i - item.start) / 1e6;   // ties go to the nearer one
    if (sc > score) { score = sc; best = i; }
  }
  return best;
}

function sectionAt(node) {
  const heads = view.querySelectorAll("h2.h-sec[id]");
  let id = "", label = "";
  for (const h of heads) {
    if (h.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING) {
      id = h.id;
      const en = h.querySelector(".en");
      label = (en ? h.textContent.replace(en.textContent, "") : h.textContent).trim();
    } else break;
  }
  return { id, label };
}

/* ── Paint ─────────────────────────────────────────────────────────── */
let items = Store.load();
let marks = new Map();           // item.id → its <mark> elements, for the ones found

function paint() {
  unwrap();
  index();
  const found = items.filter((it) => {
    const at = locate(it);
    if (at >= 0) it.start = at;
    return at >= 0;
  });
  marks = new Map();
  // Wrapping splits text nodes but changes no text, so each mark's offsets
  // still hold; only the node list is read again.
  for (const it of found) {
    index();
    const els = wrap(it.start, it.start + it.quote.length, it.id);
    if (!els.length) continue;
    els[0].classList.add("hl-s");
    els[els.length - 1].classList.add("hl-e");
    marks.set(it.id, els);
  }
  renderList();
}

function add(range) {
  index();
  const off = offsetsOf(range);
  if (!off) return;
  // A new mark that overlaps old ones absorbs them: two bands touching on
  // the page are one passage to the reader.
  let { start, end } = off;
  items = items.filter((it) => {
    const s = it.start, e = it.start + it.quote.length;
    if (!marks.has(it.id) || e < start || s > end) return true;
    start = Math.min(start, s); end = Math.max(end, e);
    return false;
  });
  const sec = sectionAt(range.startContainer);
  items.push({
    id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
    quote: text.slice(start, end),
    prefix: text.slice(Math.max(0, start - CTX), start),
    suffix: text.slice(end, end + CTX),
    start, sec: sec.id, secLabel: sec.label,
    at: new Date().toISOString(),
  });
  items.sort((a, b) => a.start - b.start);
  commit();
}

function remove(id) {
  items = items.filter((it) => it.id !== id);
  commit();
}

function commit() {
  const ok = Store.save(items);
  paint();
  if (!ok) note("저장에 실패했습니다 — 저장 공간을 확인해 주세요");
}

/* ── The button ────────────────────────────────────────────────────── */
// One button, two jobs: 형광펜 under a fresh selection, 지우기 over a mark.
// It sits under the passage rather than above it, where a phone puts its
// own copy menu.
const tool = document.createElement("button");
tool.type = "button";
tool.className = "hl-tool";
tool.hidden = true;
document.body.appendChild(tool);
let pending = null;      // { kind: "add", range } | { kind: "remove", id }

function show(kind, rect, payload) {
  pending = { kind, ...payload };
  tool.textContent = kind === "add" ? "형광펜" : "지우기";
  tool.dataset.kind = kind;
  tool.hidden = false;
  const w = tool.offsetWidth;
  const x = Math.min(Math.max(8, rect.left + rect.width / 2 - w / 2), document.documentElement.clientWidth - w - 8);
  tool.style.left = `${x + scrollX}px`;
  tool.style.top = `${rect.bottom + scrollY + 8}px`;
}
function hide() { tool.hidden = true; pending = null; }

// Pressing the button must not clear the selection it acts on.
tool.addEventListener("pointerdown", (e) => e.preventDefault());
tool.addEventListener("click", () => {
  if (!pending) return;
  if (pending.kind === "add") { add(pending.range); getSelection().removeAllRanges(); }
  else remove(pending.id);
  hide();
});

function selectionInView() {
  const sel = getSelection();
  if (!sel.rangeCount || sel.isCollapsed) return null;
  const r = sel.getRangeAt(0);
  return view.contains(r.commonAncestorContainer) ? r : null;
}

let settle = null;
document.addEventListener("selectionchange", () => {
  clearTimeout(settle);
  settle = setTimeout(() => {
    const r = selectionInView();
    if (r) {
      const rects = r.getClientRects();
      show("add", rects[rects.length - 1] || r.getBoundingClientRect(), { range: r.cloneRange() });
    } else if (pending && pending.kind === "add") hide();
  }, 180);
});

// A press on a mark, with nothing selected, offers to take it away. The
// button goes under the line that was pressed, not under the whole mark.
view.addEventListener("click", (e) => {
  if (selectionInView() || e.target.closest("a, button, summary, input, label")) return;
  const m = e.target.closest("mark.hl-m");
  if (!m) return hide();
  const rects = [...m.getClientRects()];
  const hit = rects.find((b) => e.clientY >= b.top && e.clientY <= b.bottom) || rects[rects.length - 1];
  show("remove", hit, { id: m.dataset.hl });
});
document.addEventListener("pointerdown", (e) => {
  if (pending && pending.kind === "remove" && e.target !== tool) hide();
});
addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
// The button is placed in page coordinates, so scrolling carries it with the
// text; a resize reflows the text out from under it.
addEventListener("resize", hide);

/* ── The list, in the memo panel ───────────────────────────────────── */
const box = document.createElement("section");
box.className = "memo-hl";
box.innerHTML = '<h4>형광펜 <span class="memo-hl-n"></span></h4><ol></ol>';
memo.insertBefore(box, memo.querySelector(".memo-note"));
const list = box.querySelector("ol");
const count = box.querySelector(".memo-hl-n");

function note(msg) {
  const s = memo.querySelector("[data-memo-status]");
  if (s) s.textContent = msg;
}

function renderList() {
  box.hidden = !items.length;
  count.textContent = items.length ? String(items.length) : "";
  list.replaceChildren(...items.map((it) => {
    const li = document.createElement("li");
    const found = marks.has(it.id);
    const go = document.createElement("button");
    go.type = "button";
    go.className = "memo-hl-go";
    go.disabled = !found;
    const q = document.createElement("span");
    q.className = "memo-hl-q";
    q.textContent = it.quote;
    const where = document.createElement("span");
    where.className = "memo-hl-w";
    where.textContent = found ? (it.secLabel || "") : "찾을 수 없음 — 본문이 고쳐졌습니다";
    go.append(q, where);
    go.addEventListener("click", () => jump(it.id));
    const x = document.createElement("button");
    x.type = "button";
    x.className = "memo-hl-x";
    x.textContent = "지우기";
    x.setAttribute("aria-label", `형광펜 지우기: ${it.quote.slice(0, 30)}`);
    x.addEventListener("click", () => remove(it.id));
    li.append(go, x);
    return li;
  }));
}

function jump(id) {
  const els = marks.get(id);
  if (!els) return;
  const close = memo.querySelector("[data-memo-close]");
  if (close) close.click();
  const tab = document.querySelector('[data-tab="full"]');
  if (tab && document.getElementById("p-full").hidden) tab.click();
  requestAnimationFrame(() => {
    els[0].scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });
}

// Another tab of the same browser marking the same paper.
addEventListener("storage", (e) => { if (e.key === KEY) { items = Store.load(); paint(); } });

paint();
})();
