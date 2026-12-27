(function () {
"use strict";

const { load, loadMap, store, emit, esc, headLabel } = Probe;
const CORPUS_KEY = "probe.corpus.v1";
const RESUME_CHIPS = 3;

function write(key, map) {
  const failure = store(key, JSON.stringify(map));
  if (failure) emit("probe:shelf-error", failure);
  else emit("probe:shelf-change");
}

const now = () => new Date().toISOString();

// One localStorage map of paper id → record, newest `at` first.
function shelfOf(key) {
  const all = () => loadMap(key);
  return {
    all,
    get: (id) => all()[id],
    has: (id) => !!all()[id],
    list() {
      const map = all();
      return Object.keys(map).sort((a, b) => (map[b].at || "").localeCompare(map[a].at || ""));
    },
    put(id, rec) {
      const map = all();
      if (rec) map[id] = rec; else delete map[id];
      write(key, map);
    },
  };
}

// 즐겨찾기 and 읽음: a paper is on the shelf or not.
function flagsOf(key) {
  const shelf = shelfOf(key);
  return {
    ...shelf,
    set(id, on, title) {
      shelf.put(id, on && { at: now(), title: title || shelf.get(id)?.title || id });
    },
  };
}

const Stars = flagsOf("probe.stars.v1");
const Reads = flagsOf("probe.read.v1");

const marks = shelfOf("probe.mark.v1");
const Marks = {
  ...marks,
  toggle(id, anchor, label, title) {
    marks.put(id, marks.get(id)?.anchor === anchor
      ? null : { anchor, label: label || anchor, title: title || id, at: now() });
  },
};

// The papers this reader's list has shown; a paper outside it is new to them.
const Corpus = {
  read() {
    const { seeded, ids } = loadMap(CORPUS_KEY);
    return { seeded: !!seeded, ids: Array.isArray(ids) ? ids : [] };
  },

  save(ids, seeded) { write(CORPUS_KEY, { seeded, ids, at: now() }); },

  sync(corpusIds) {
    const { seeded, ids } = this.read();
    const kept = seeded ? ids.filter((id) => corpusIds.includes(id)) : corpusIds;
    if (!seeded || kept.length !== ids.length) this.save(kept, true);
  },

  mark(id) {
    const { seeded, ids } = this.read();
    if (!ids.includes(id)) this.save([...ids, id], seeded);
  },
};

// Same shape as `components.icon("star")`.
const STAR =
  '<svg class="ico ico-star" viewBox="0 0 16 16" width="15" height="15" ' +
  'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" ' +
  'stroke-linejoin="round" aria-hidden="true" focusable="false">' +
  '<path d="m8 1.9 1.85 3.75 4.15.6-3 2.93.71 4.13L8 11.4l-3.71 1.91.71-4.13' +
  '-3-2.93 4.15-.6Z"/></svg>';

function paint(root = document) {
  const stars = Stars.all(), reads = Reads.all(), corpus = Corpus.read();
  root.querySelectorAll("[data-star]").forEach((el) =>
    el.setAttribute("aria-pressed", !!stars[el.dataset.star]));
  root.querySelectorAll("[data-read-of]").forEach((el) => {
    const id = el.dataset.readOf;
    el.dataset.read = reads[id] ? "done" : "none";
    el.dataset.fresh = corpus.seeded && !corpus.ids.includes(id) ? "1" : "0";
  });
  const strip = root.querySelector("[data-resume]");
  if (strip) paintResume(strip);
}

function paintResume(strip) {
  const ids = Marks.list(), all = Marks.all(), rest = ids.length - RESUME_CHIPS;
  strip.hidden = !ids.length;
  strip.querySelector("[data-resume-chips]").innerHTML = ids.slice(0, RESUME_CHIPS).map((id) => {
    const { anchor, title, label } = all[id];
    return `<a class="resume-chip" href="${esc(`${id}/index.html#${anchor}`)}" title="${esc(title || id)}">` +
      `<b>${esc(id)}</b><span>${esc(label)}</span></a>`;
  }).join("");
  strip.querySelector("[data-resume-all]").textContent = rest > 0 ? `외 ${rest}개 →` : "서재 →";
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-star]");
  if (btn) Stars.set(btn.dataset.star, !Stars.has(btn.dataset.star), btn.dataset.starTitle);
});
document.addEventListener("probe:shelf-change", () => paint());

const acts = document.querySelector("[data-paper-acts]");
if (acts) onPaper(acts.dataset.paperId, acts.dataset.paperTitle);

function onPaper(id, title) {
  const toggle = acts.querySelector("[data-read-toggle]");
  const fab = acts.querySelector("[data-mark-fab]");
  const full = document.getElementById("p-full");
  const heads = full.querySelectorAll("h2.h-sec[id], h4.h-sub[id]");
  let here = heads[0];

  function press(btn, on, name) {
    btn.setAttribute("aria-pressed", on);
    btn.setAttribute("aria-label", name);
    btn.title = name;
  }

  function paintRead() {
    const done = Reads.has(id);
    press(toggle, done, done ? "읽음 해제" : "읽음으로 표시");
  }
  toggle.addEventListener("click", () => Reads.set(id, !Reads.has(id), title));

  Corpus.mark(id);

  document.querySelectorAll(".toc .toc-row").forEach((row) => {
    const anchor = row.querySelector("a").getAttribute("href").slice(1);
    const label = row.querySelector(".ms-t").textContent.trim();
    row.insertAdjacentHTML("beforeend",
      `<button type="button" class="toc-mark" data-mark-at="${esc(anchor)}" aria-pressed="false" ` +
      `aria-label="${esc(label)} 에 책갈피">${Probe.FLAG}</button>`);
    row.lastChild.addEventListener("click", () => Marks.toggle(id, anchor, label, title));
  });

  function paintMarks() {
    const at = Marks.get(id)?.anchor;
    document.querySelectorAll(".toc-mark").forEach((btn) =>
      btn.setAttribute("aria-pressed", btn.dataset.markAt === at));
    const on = !!here && here.id === at;
    press(fab, on, on ? "이 자리의 책갈피 빼기" : "여기에 책갈피");
  }

  const obs = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    here = e.target;
    paintMarks();
  }), { rootMargin: "-120px 0px -75% 0px" });
  heads.forEach((h) => obs.observe(h));
  fab.addEventListener("click", () => { if (here) Marks.toggle(id, here.id, headLabel(here), title); });

  const followSurface = () => { fab.hidden = full.hidden; };
  new MutationObserver(followSurface).observe(full, { attributes: true, attributeFilter: ["hidden"] });
  followSurface();

  paintRead();
  paintMarks();
  document.addEventListener("probe:shelf-change", () => { paintRead(); paintMarks(); });
}

paint();

window.ProbeShelf = { Stars, Reads, Marks, Corpus, paint, STAR };
})();
