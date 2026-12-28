(function () {
"use strict";

const { parse, inFragment } = window.ProbeMatch;
const shelf = window.ProbeShelf;
const root = document.querySelector("[data-corpus]");
const bar = root.querySelector("[data-filters]");
const list = root.querySelector("[data-rows]");
const cards = [...list.querySelectorAll("[data-card]")];
const months = [...list.querySelectorAll("[data-month]")];
const browse = root.querySelector("[data-browse]");
const countEl = bar.querySelector("[data-result-count]");
const whenEl = bar.querySelector("[data-corpus-when]");
const statEl = countEl.parentNode;
const plineItems = bar.querySelector("[data-pline]");
const pills = [...plineItems.children];

const qtok = document.createElement("button");
qtok.type = "button"; qtok.className = "axtab axtab-q"; qtok.hidden = true;
qtok.setAttribute("data-q-clear", "");
qtok.innerHTML = '<b></b><span class="axtab-x" aria-hidden="true">×</span>';
plineItems.prepend(qtok);

const stack = window.ProbeStack({ root, list, pane: root.querySelector("[data-pane]") });
const state = { q: "", pillar: "" };
const hashParams = () => new URLSearchParams(location.hash.slice(1));

function readHash() {
  const h = hashParams();
  const words = (h.get("t") || "").split(",");
  state.q = [h.get("q"), ...words].filter(Boolean).join(" ");
  state.pillar = (h.get("p") || "").split(",").find(Boolean) || "";
}

function writeHash() {
  const h = new URLSearchParams();
  if (state.q) h.set("q", state.q);
  if (state.pillar) h.set("p", state.pillar);
  const hash = h.toString();
  history.replaceState(history.state, "", hash ? `#${hash}` : location.pathname + location.search);
}

function syncControls() {
  bar.querySelectorAll("[data-facet-pillar]").forEach((b) => {
    const pressed = String(b.dataset.facetPillar === state.pillar);
    if (b.getAttribute("aria-pressed") === pressed) return;
    b.classList.add("is-snap");
    b.setAttribute("aria-pressed", pressed);
    requestAnimationFrame(() => requestAnimationFrame(() => b.classList.remove("is-snap")));
  });
  Probe.reveal(plineItems, bar.querySelector('[aria-pressed="true"]'));
  qtok.hidden = !state.q;
  qtok.querySelector("b").textContent = `‘${state.q}’`;
  qtok.title = state.q;
  qtok.setAttribute("aria-label", `검색어 ‘${state.q}’ 지우기`);
}

/* A script tag rather than fetch(), which file:// blocks. A failed load drops the query. */
function withHaystack(then) {
  if (window.ProbeHaystack || !parse(state.q).length) { then(); return; }
  browse.style.visibility = "hidden";
  const tag = document.createElement("script");
  tag.src = root.dataset.haystack;
  tag.onload = tag.onerror = () => {
    if (!window.ProbeHaystack) state.q = "";
    browse.style.visibility = "";
    then();
  };
  document.head.append(tag);
}

const KEY_HIT = 3, HAY_HIT = 1;

function score(card, terms) {
  const [key, hay] = window.ProbeHaystack?.[card.dataset.id] || ["", ""];
  let total = 0, hit = 0;
  for (const term of terms) {
    const worth = inFragment(key, term) ? KEY_HIT : inFragment(hay, term) ? HAY_HIT : 0;
    if (worth) { hit += 1; total += worth; }
  }
  return { card, total, hit };
}

function apply() {
  const terms = parse(state.q), scored = terms.length > 0;
  const pool = cards
    .filter((card) => !state.pillar || card.dataset.pillars.split(" ").includes(state.pillar))
    .sort((a, b) => b.dataset.order.localeCompare(a.dataset.order) || b.dataset.id.localeCompare(a.dataset.id));

  let rows = pool, partial = false;
  if (scored) {
    const hits = pool.map((card) => score(card, terms)).filter((s) => s.hit);
    const whole = hits.filter((s) => s.hit === terms.length);
    partial = !whole.length && hits.length > 0;
    rows = (partial ? hits : whole).sort((a, b) => b.total - a.total).map((s) => s.card);
  }

  const kept = new Set(rows);
  cards.forEach((card) => { card.hidden = !kept.has(card); });
  const monthOf = (row) => (scored ? "" : row.dataset.order.slice(0, 7));
  months.forEach((m) => {
    const own = rows.filter((row) => monthOf(row) === m.dataset.month);
    m.hidden = !own.length;
    m.querySelector("[data-month-n]").textContent = `${own.length}편`;
    if (own.length) list.append(m, ...own);
  });
  stack.set(rows);

  countEl.hidden = !scored;
  countEl.textContent = (rows.length === cards.length ? "" : `${rows.length} / `) + `${cards.length}편`;
  root.querySelector("[data-partial]").hidden = !partial;
  root.querySelector("[data-empty]").hidden = rows.length > 0;
  browse.hidden = !rows.length;
  if (whenEl) whenEl.hidden = !!(state.q || state.pillar);
}

const tok = getComputedStyle(document.documentElement);
const ms = (name) => parseFloat(tok.getPropertyValue(name));
const EASE = tok.getPropertyValue("--ease-out").trim();
const T_MOVE = ms("--dur-long"), T_IN = ms("--dur-mid"), T_OUT = ms("--dur-micro");
const STEP = 24, STAGGER_CAP = 96;

let playing = [], ghosts = [];

function play(el, from, to, opts) {
  const a = el.animate([from, to], { easing: EASE, ...opts });
  playing.push(a);
  return a;
}

// A copy of `el` as it stands now, which `leave` plays out over the change.
const shot = (el) => ({ rect: el.getBoundingClientRect(), copy: el.cloneNode(true) });

function leave({ rect, copy }, host, transform) {
  const box = host.getBoundingClientRect();
  copy.hidden = false;
  [copy, ...copy.querySelectorAll("*")].forEach((el) => {
    Object.keys(el.dataset).forEach((name) => delete el.dataset[name]);
  });
  copy.classList.add("is-leaving");
  copy.setAttribute("aria-hidden", "true");
  copy.inert = true;
  Object.assign(copy.style, {
    left: `${rect.left - box.left}px`, top: `${rect.top - box.top}px`,
    width: `${rect.width}px`, height: `${rect.height}px`,
  });
  host.appendChild(copy);
  ghosts.push(copy);
  play(copy, { opacity: 1, transform: "none" }, { opacity: 0, transform }, { duration: T_OUT, fill: "forwards" })
    .onfinish = () => copy.remove();
}

function arrive(el, transform, opts) {
  play(el, { opacity: 0, transform }, { opacity: 1, transform: "none" }, { duration: T_IN, ...opts });
}

function slide(el, axis, by, opts) {
  if (Math.abs(by) > 1) play(el, { transform: `translate${axis}(${by}px)` }, { transform: "none" }, opts);
}

function played(change) {
  const reduce = Probe.calm.matches;
  const frame = list.getBoundingClientRect();
  const seen = (r) => r.height > 0 && r.bottom > frame.top && r.top < frame.bottom;

  const was = new Map(cards.map((card) => [card, card.getBoundingClientRect()]).filter(([, r]) => seen(r)));
  const statWas = shot(statEl), statText = statEl.innerText;
  const tokWas = !qtok.hidden && shot(qtok);
  const pillsWas = pills.map((el) => el.getBoundingClientRect().left);

  playing.forEach((a) => a.cancel()); playing = [];
  ghosts.forEach((g) => g.remove()); ghosts = [];

  change();

  let arriving = 0;
  list.querySelectorAll("[data-card]").forEach((card) => {
    const r = card.getBoundingClientRect(), from = was.get(card);
    if (card.hidden) return;
    was.delete(card);
    if (from) { if (!reduce) slide(card, "Y", from.top - r.top, { duration: T_MOVE }); }
    else if (seen(r)) {
      if (reduce) play(card, { opacity: .4 }, { opacity: 1 }, { duration: T_OUT });
      else arrive(card, "translateY(6px)",
        { delay: T_OUT / 2 + Math.min(arriving++ * STEP, STAGGER_CAP), fill: "backwards" });
    }
  });
  if (!reduce) was.forEach((rect, card) => leave({ rect, copy: card.cloneNode(true) }, list, "none"));

  if (statText !== statEl.innerText) {
    if (reduce) play(statEl, { opacity: 0 }, { opacity: 1 }, { duration: T_OUT });
    else {
      leave(statWas, bar, "translateY(-6px)");
      arrive(statEl, "translateY(6px)", { delay: T_OUT / 2, fill: "backwards" });
    }
    play(countEl, { color: tok.getPropertyValue("--accent-ink").trim() },
         { color: getComputedStyle(countEl).color }, { duration: T_MOVE });
  }

  const tokNow = !qtok.hidden;
  if (!!tokWas === tokNow) return;
  if (reduce) {
    if (tokNow) play(qtok, { opacity: 0 }, { opacity: 1 }, { duration: T_OUT });
    return;
  }
  if (tokNow) arrive(qtok, "scale(.9)");
  else leave(tokWas, bar, "scale(.9)");
  pills.forEach((el, i) => slide(el, "X", pillsWas[i] - el.getBoundingClientRect().left,
    { duration: T_IN, delay: tokNow ? 0 : T_OUT / 2, fill: "backwards" }));
}

function paint() { syncControls(); shelf.paint(); apply(); }

document.addEventListener("click", (e) => {
  const facet = e.target.closest("[data-facet-pillar]");
  const reset = e.target.closest("[data-reset]");
  if (!facet && !reset && !e.target.closest("[data-q-clear]")) return;
  if (facet) state.pillar = state.pillar === facet.dataset.facetPillar ? "" : facet.dataset.facetPillar;
  else state.q = "";
  if (reset) state.pillar = "";
  played(paint);
  writeHash();
});

addEventListener("hashchange", () => {
  const folded = hashParams().has("t");
  readHash();
  withHaystack(() => {
    played(() => { syncControls(); apply(); });
    if (folded || !state.q) writeHash();
  });
});

Probe.watchEnd(plineItems, bar);
shelf.Corpus.sync(cards.map((card) => card.dataset.id));

readHash();
withHaystack(() => { paint(); writeHash(); });
})();
