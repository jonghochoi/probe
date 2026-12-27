(function () {
"use strict";

const { load, store, esc, headLabel } = Probe;
const view = document.querySelector("#p-full .view");
const memo = document.querySelector("[data-memo-root]");
const paperId = memo.dataset.paperId;
const KEY = `probe.hl.v1.${paperId}`;
const CTX = 32;
const MIN = 2;

function stored() {
  const kept = load(KEY);
  return kept && Array.isArray(kept.items) ? kept.items : [];
}

// KaTeX's MathML copy repeats each formula; counting it would shift every later offset.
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

// A range boundary may sit on an element (triple-click), so read offsets off the text nodes it touches.
function offsetsOf(range) {
  let start = -1, end = -1;
  for (const { node, start: at } of nodes) {
    if (!range.intersectsNode(node)) continue;
    if (start < 0) start = at + (node === range.startContainer ? range.startOffset : 0);
    end = at + (node === range.endContainer ? range.endOffset : node.data.length);
  }
  if (start < 0 || end <= start) return null;
  while (start < end && /\s/.test(text[start])) start++;
  while (end > start && /\s/.test(text[end - 1])) end--;
  return end - start >= MIN ? { start, end } : null;
}

// Collect segments before splitting any node: a split changes the list being walked.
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

function locate(item) {
  const len = item.quote.length;
  if (text.substr(item.start, len) === item.quote) return item.start;
  const { prefix, suffix } = item;
  let best = -1, most = -1;
  for (let i = text.indexOf(item.quote); i >= 0; i = text.indexOf(item.quote, i + 1)) {
    let before = 0, after = 0;
    while (before < prefix.length && text[i - 1 - before] === prefix[prefix.length - 1 - before]) before++;
    while (after < suffix.length && text[i + len + after] === suffix[after]) after++;
    const score = before + after - Math.abs(i - item.start) / 1e6;
    if (score > most) { most = score; best = i; }
  }
  return best;
}

function sectionAt(node) {
  const head = [...view.querySelectorAll("h2.h-sec[id]")]
    .filter((h) => h.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING).pop();
  return head ? { sec: head.id, secLabel: headLabel(head) } : { sec: "", secLabel: "" };
}

let items = stored();
let marks = new Map();

function paint() {
  unwrap();
  index();
  const found = items.filter((it) => {
    const at = locate(it);
    if (at >= 0) it.start = at;
    return at >= 0;
  });
  marks = new Map();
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
  let { start, end } = off;
  items = items.filter((it) => {
    const s = it.start, e = it.start + it.quote.length;
    if (!marks.has(it.id) || e < start || s > end) return true;
    start = Math.min(start, s); end = Math.max(end, e);
    return false;
  });
  items.push({
    id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
    quote: text.slice(start, end),
    prefix: text.slice(Math.max(0, start - CTX), start),
    suffix: text.slice(end, end + CTX),
    start, ...sectionAt(range.startContainer),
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
  const failure = store(KEY, items.length && JSON.stringify({ v: 1, paperId, items }));
  paint();
  if (failure) {
    memo.querySelector("[data-memo-status]").textContent = "저장에 실패했습니다 — 저장 공간을 확인해 주세요";
  }
}

const tool = document.createElement("button");
tool.type = "button";
tool.className = "hl-tool";
tool.hidden = true;
document.body.appendChild(tool);
let pending = null;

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

// Keeps the press from clearing the selection it acts on.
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
addEventListener("resize", hide);

const box = document.createElement("section");
box.className = "memo-hl";
box.innerHTML = '<h4>형광펜 <span class="memo-hl-n"></span></h4><ol></ol>';
memo.insertBefore(box, memo.querySelector(".memo-note"));
const list = box.querySelector("ol");
const count = box.querySelector(".memo-hl-n");

function renderList() {
  box.hidden = !items.length;
  count.textContent = items.length ? String(items.length) : "";
  list.replaceChildren(...items.map((it) => {
    const li = document.createElement("li");
    const els = marks.get(it.id);
    li.innerHTML = `<button type="button" class="memo-hl-go"${els ? "" : " disabled"}>` +
      `<span class="memo-hl-q">${esc(it.quote)}</span>` +
      `<span class="memo-hl-w">${els ? esc(it.secLabel) : "찾을 수 없음 — 본문이 고쳐졌습니다"}</span></button>` +
      `<button type="button" class="memo-hl-x" aria-label="형광펜 지우기: ${esc(it.quote.slice(0, 30))}">지우기</button>`;
    const [go, x] = li.children;
    go.addEventListener("click", () => jump(els[0]));
    x.addEventListener("click", () => remove(it.id));
    return li;
  }));
}

function jump(el) {
  memo.querySelector("[data-memo-close]").click();
  document.getElementById("t-full").click();
  requestAnimationFrame(() =>
    el.scrollIntoView({ block: "center", behavior: Probe.calm.matches ? "auto" : "smooth" }));
}

addEventListener("storage", (e) => { if (e.key === KEY) { items = stored(); paint(); } });

paint();
})();
