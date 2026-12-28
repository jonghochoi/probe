(function () {
"use strict";

const bar = document.querySelector("[data-filters]");
const crate = document.querySelector("[data-crate]");
if (!bar || !crate) return;
const scroller = crate.querySelector("[data-crate-sc]");
const cards = [...crate.querySelector("[data-cards]").children];
const recent = Number(crate.dataset.recent);
const list = document.querySelector("[data-cmp-list]");
const rows = list ? [...list.querySelectorAll("[data-row]")] : [];
const items = bar.querySelector("[data-pline]");
let on = "";
let kept = cards.map((_, i) => i);
let shown = kept.slice(0, recent);

const step = () => parseFloat(getComputedStyle(crate).getPropertyValue("--step"));

const seenNow = () => Math.min(shown.length - 1,
  Number(getComputedStyle(crate).getPropertyValue("--back")));
let seen = seenNow();

function lay(i) {
  const last = shown.length - 1, near = Math.min(3, Math.floor(seen / 2));
  return Math.round(Math.max(Math.min(i, near),
    Math.min(seen - Math.min(last - i, near), last > 0 ? seen * i / last : 0)));
}

const VARS = ["d", "s", "f", "o"];
function placeAt(i, at) {
  const a = Math.floor(at), t = at - a;
  const one = (k) => [i - k, lay(k), i < k ? 1 : 0, i === k ? 1 : 0];
  const from = one(a);
  return t ? one(a + 1).map((v, j) => from[j] + (v - from[j]) * t) : from;
}

function draw(places) {
  const front = leaf.front();
  shown.forEach((id, i) => {
    const card = cards[id], [d, s] = places[i];
    const slot = seen - s - d;
    const off = slot <= -1 || slot >= seen + 1;
    card.classList.toggle("is-front", i === front);
    if (off && card.classList.contains("is-off")) return;
    VARS.forEach((v, j) => card.style.setProperty(`--${v}`, places[i][j].toFixed(4)));
    card.classList.toggle("is-off", off);
  });
}

const leaf = ProbeLeaf({
  box: crate, scroller, side: "scrollTop", step, draw,
  size: () => shown.length, place: placeAt, reach: () => seen + 2,
});

const placeOf = (el) => shown.indexOf(cards.indexOf(el.closest(".card")));

scroller.addEventListener("click", (e) => {
  const card = e.target.closest(".card");
  if (!card || e.metaKey || e.ctrlKey || e.shiftKey) return;
  const i = placeOf(card);
  const pick = i === leaf.front() && e.target.closest("[data-paper]");
  if (pick) { e.preventDefault(); gather(pick); return; }
  if (i === leaf.front()) return;
  e.preventDefault();
  leaf.go(i);
});
// :focus-visible only: a press focuses the card too, and its click already moves it.
scroller.addEventListener("focusin", (e) => {
  if (e.target.matches(".card:focus-visible")) leaf.go(placeOf(e.target));
});

const KEYS = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1, PageDown: 5, PageUp: -5,
               Home: -Infinity, End: Infinity };
addEventListener("keydown", (e) => {
  if (crate.hidden || !(e.key in KEYS) || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.target !== document.body && !crate.contains(e.target) && !bar.contains(e.target)) return;
  if (document.querySelector("dialog[open]")) return;
  const box = crate.getBoundingClientRect();
  if (box.top + box.height / 2 < 0) return;
  const aim = Math.max(0, Math.min(shown.length - 1, leaf.front() + KEYS[e.key]));
  if (aim === leaf.front()) return;
  e.preventDefault();
  if (scroller.contains(document.activeElement)) {
    cards[shown[aim]].classList.remove("is-off");   // a hidden card takes no focus
    cards[shown[aim]].focus({ preventScroll: true });
  }
  leaf.go(aim);
});

let paper = null;
const token = document.createElement("button");
token.type = "button"; token.className = "axtab axtab-q";
token.innerHTML = '<b></b><span class="axtab-x" aria-hidden="true">×</span>';

function apply(open = null) {
  kept = [];
  cards.forEach((card, i) => {
    const keep = (!on || card.dataset.pillars.split(" ").includes(on))
      && (!paper || card.dataset.papers.split(" ").includes(paper.id));
    if (keep) kept.push(i);
  });
  shown = kept.slice(0, recent);
  cards.forEach((card, i) => { card.hidden = !shown.includes(i); });
  bar.querySelectorAll("[data-facet-pillar]").forEach((b) => {
    b.setAttribute("aria-pressed", !paper && b.dataset.facetPillar === on);
  });
  const count = bar.querySelector("[data-result-count]");
  count.hidden = !paper;
  count.textContent = `${kept.length}편`;
  bar.querySelector("[data-corpus-when]").hidden = !!(paper || on);
  document.querySelector("[data-empty]").hidden = kept.length > 0;
  crate.hidden = !kept.length;
  if (list) {
    const older = new Set(kept.slice(recent));
    rows.forEach((row, i) => { row.hidden = !older.has(i); });
    list.hidden = !older.size;
  }
  crate.style.setProperty("--n", Math.max(1, shown.length));
  crate.querySelectorAll("[data-paper]").forEach((b) => {
    b.setAttribute("aria-pressed", b.dataset.paper === paper?.id);
  });
  if (paper) {
    token.firstChild.textContent = paper.name;
    token.setAttribute("aria-label", `${paper.name} 모아 보기 끝내기`);
    items.prepend(token);
  } else token.remove();
  Probe.reveal(items, paper ? token : bar.querySelector('[aria-pressed="true"]'));
  seen = seenNow();
  cards.forEach((card) => card.classList.remove("is-off", "is-front"));
  leaf.stand(Math.max(0, shown.indexOf(cards.indexOf(open))));
}

function gather(b) {
  paper = paper?.id === b.dataset.paper ? null : { id: b.dataset.paper, name: b.dataset.name };
  on = "";
  apply(b.closest(".card"));
}
crate.querySelectorAll("[data-paper]").forEach((b) => {
  b.setAttribute("role", "button");
  b.tabIndex = 0;
  b.setAttribute("aria-pressed", "false");
  b.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" && e.key !== " ") return;
    e.preventDefault(); e.stopPropagation();
    gather(b);
  });
});
token.addEventListener("click", () => {
  paper = null;
  apply(cards[shown[leaf.front()]]);
});

bar.addEventListener("click", (e) => {
  const b = e.target.closest("[data-facet-pillar]");
  if (!b) return;
  on = on === b.dataset.facetPillar ? "" : b.dataset.facetPillar;
  paper = null;
  apply();
});

Probe.watchEnd(items, bar);

addEventListener("resize", () => { seen = seenNow(); leaf.stand(leaf.front()); });
leaf.stand();
})();
