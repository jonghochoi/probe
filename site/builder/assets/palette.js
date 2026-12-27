(function () {
"use strict";

const { papers, comparisons, pillars: NAMES, pillarGloss: GLOSS } = window.ProbeIndex;
const { compact, parse, inFragment } = window.ProbeMatch;
const { esc } = Probe;

function build(doc) {
  const paper = !!doc.id;
  const key = doc.id || doc.slug, of = doc.of || [];
  const words = (list) => list.map((s) => compact(s || "")).filter(Boolean);
  return {
    ...doc, paper,
    href: `${Probe.root}${paper ? "p" : "c"}/${key}/index.html`,
    tail: paper ? key : of.join(" · "),
    head: compact(doc.title),
    // Lists, not one joined string: `compact` strips any separator, so terms would match across fields.
    fields: [[3, words([key, doc.title])],
             [2, words([...doc.pillars, ...doc.pillars.flatMap((p) => [NAMES[p], GLOSS[p]]), ...of])],
             [1, words([doc.tagline])]],
  };
}

// Both arrays arrive newest first from the build; the stable sort keeps same-date order.
const ROWS = [...papers, ...comparisons].map(build)
  .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));

const LIMIT = 20;
const RECENT = 8;

function score(row, terms) {
  let total = 0, hit = 0;
  for (const term of terms) {
    const best = row.fields.find(([, words]) => words.some((w) => inFragment(w, term)));
    if (!best) continue;
    hit += 1;
    total += best[0];
    if (row.head.startsWith(term.t) || row.head.startsWith(term.b)) total += 2;
  }
  return { row, total, hit };
}

function search(q) {
  const terms = parse(q);
  if (!terms.length) return { rows: ROWS.slice(0, RECENT), label: "최근 " };
  const scored = ROWS.map((row) => score(row, terms)).filter((s) => s.hit);
  const whole = scored.filter((s) => s.hit === terms.length);
  const partial = !whole.length && scored.length;
  return {
    rows: (partial ? scored : whole).sort((a, b) => b.total - a.total).map((s) => s.row),
    label: partial ? "일부만 일치 · " : "",
  };
}

const root = document.createElement("div");
root.className = "cmdk";
root.hidden = true;
root.innerHTML =
  '<div class="cmdk-scrim" data-cmdk-dismiss></div>' +
  '<div class="cmdk-box" role="dialog" aria-modal="true" aria-label="논문·비교 찾기">' +
    '<div class="cmdk-head">' +
      '<svg class="cmdk-icon" viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" focusable="false">' +
        '<circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" stroke-width="1.6"/>' +
        '<path d="M10.4 10.4 14 14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>' +
      '</svg>' +
      '<input class="cmdk-input" type="text" role="combobox" aria-expanded="true" ' +
        'aria-controls="cmdk-list" aria-autocomplete="list" autocomplete="off" ' +
        'spellcheck="false" placeholder="제목 · 태그 · 연구 축 · arXiv id">' +
      '<button type="button" class="cmdk-esc" data-cmdk-dismiss aria-label="닫기">' +
        '<span class="k">esc</span><span class="x">' +
        '<svg class="ico ico-close" viewBox="0 0 16 16" width="13" height="13" ' +
          'fill="none" stroke="currentColor" stroke-width="1.6" ' +
          'stroke-linecap="round" aria-hidden="true" focusable="false">' +
          '<path d="M3.8 3.8 12.2 12.2M12.2 3.8 3.8 12.2"/></svg></span></button>' +
    '</div>' +
    '<ul class="cmdk-list" id="cmdk-list" role="listbox" aria-label="검색 결과"></ul>' +
    '<p class="cmdk-foot"><span data-cmdk-note></span>' +
      '<span class="cmdk-keys" aria-hidden="true" data-cmdk-keys></span></p>' +
  '</div>';

const input = root.querySelector(".cmdk-input");
const list = root.querySelector(".cmdk-list");
document.body.appendChild(root);

let result, active = 0, opener = null;

function shelfMarks(id) {
  const shelf = window.ProbeShelf;
  if (!shelf) return "";
  return (shelf.Stars.has(id)
      ? `<span class="cmdk-star" title="즐겨찾기" aria-label="즐겨찾기">${shelf.STAR}</span>` : "") +
    (shelf.Reads.has(id) ? '<span class="cmdk-read" aria-label="읽음">읽음</span>' : "");
}

function option(row, i) {
  return `<li role="presentation"><a class="cmdk-row" role="option" id="cmdk-o-${i}" data-i="${i}" ` +
    `aria-selected="false" href="${esc(row.href)}">` +
    `<span class="cmdk-marks">${row.paper ? shelfMarks(row.id) : '<span class="cmdk-kind">비교</span>'}</span>` +
    `<span class="cmdk-main"><span class="cmdk-title">${esc(row.title)}</span>` +
    `<span class="cmdk-line">${esc(row.tagline)}</span></span>` +
    `<span class="cmdk-meta">${row.pillars.map(Probe.chip).join("")}` +
    `<span class="cmdk-id">${esc(row.tail)}</span></span></a></li>`;
}

function draw() {
  list.innerHTML = result.rows.slice(0, LIMIT).map(option).join("") ||
    '<li class="cmdk-none" role="presentation">찾는 글이 없습니다. 제목의 한 단어나 arXiv id 로 다시 해보세요.</li>';
  root.querySelector("[data-cmdk-note]").textContent = `${result.label}${result.rows.length}편`;
  root.querySelector("[data-cmdk-keys]").textContent = "↑↓ 이동 · ↵ 열기 · esc 닫기";
  activate(active);
}

const rows = () => [...list.querySelectorAll(".cmdk-row")];

function activate(i) {
  const all = rows();
  if (!all.length) { input.removeAttribute("aria-activedescendant"); return; }
  active = (i + all.length) % all.length;
  all.forEach((el, j) => el.setAttribute("aria-selected", j === active));
  input.setAttribute("aria-activedescendant", all[active].id);
  all[active].scrollIntoView({ block: "nearest" });
}

function typed() {
  result = search(input.value);
  active = 0;
  draw();
}

function open() {
  if (!root.hidden) return;
  Probe.emit("probe:palette-open");
  opener = document.activeElement;
  root.hidden = false;
  document.documentElement.classList.add("cmdk-on");
  input.value = "";
  typed();
  input.focus();
}

function close() {
  if (root.hidden) return;
  root.hidden = true;
  document.documentElement.classList.remove("cmdk-on");
  opener.focus();
}

input.addEventListener("input", typed);

root.addEventListener("click", (e) => {
  const row = e.target.closest(".cmdk-row") && !e.metaKey && !e.ctrlKey && !e.shiftKey;
  if (row || e.target.closest("[data-cmdk-dismiss]")) close();
});

list.addEventListener("pointermove", (e) => {
  const row = e.pointerType === "mouse" && e.target.closest(".cmdk-row");
  if (row && +row.dataset.i !== active) activate(+row.dataset.i);
});

const KEYS = {
  ArrowDown: () => activate(active + 1),
  ArrowUp: () => activate(active - 1),
  Escape: close,
  Tab: () => input.focus(),
};
root.addEventListener("keydown", (e) => {
  // Korean IME: the first Enter only commits the syllable.
  if (e.isComposing || e.keyCode === 229) return;
  const row = e.key === "Enter" && rows()[active];
  if (!row && !KEYS[e.key]) return;
  e.preventDefault();
  if (row) { close(); row.click(); } else KEYS[e.key]();
});

addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && !e.altKey && e.key.toLowerCase() === "k") {
    e.preventDefault();
    if (root.hidden) open(); else close();
  }
});

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-cmdk-open]")) { e.preventDefault(); open(); }
});

document.addEventListener("probe:shelf-change", () => { if (!root.hidden) draw(); });
})();
