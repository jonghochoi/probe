/* 비교's card drawer, the list of the older comparisons under it, and the axis
 * line over both.
 *
 * The drawer (`index.css`) is for what came in lately: the newest few cards,
 * leafed by `leaf.js` and drawn from `--d`, each one's distance behind the
 * open card, and three more numbers beside it. A folded card, behind the open
 * one or already passed, opens when pressed or focused; the open one is a
 * plain link to its comparison. Every comparison past the drawer is a line in
 * the list.
 *
 * One axis at a time keeps the comparisons filed under it — the newest of them
 * in the drawer, the rest in the list — and pressing the axis that is on lets
 * every one back; a paper's name on the open card gathers the comparisons that
 * hold it the same way.
 *
 * With no script the line stands aside, and the drawer's cards are a grid over
 * the list.
 */
(function () {
"use strict";

const bar = document.querySelector("[data-filters]");
const crate = document.querySelector("[data-crate]");
if (!bar || !crate) return;
const scroller = crate.querySelector("[data-crate-sc]");
const cards = [...crate.querySelector("[data-cards]").children];
const count = bar.querySelector("[data-result-count]");
const empty = document.querySelector("[data-empty]");
const recent = Number(crate.dataset.recent);   // how many cards the drawer holds
const list = document.querySelector("[data-cmp-list]");
const rows = list ? [...list.querySelectorAll("[data-row]")] : [];   // one for every card, in its order
let on = "";
let kept = cards.map((_, i) => i);    // indexes into `cards`: what the line lets through
let shown = kept.slice(0, recent);    // the newest of them, front to back in the drawer

const step = () => parseFloat(getComputedStyle(crate).getPropertyValue("--step"));

/* ── Leafing ─────────────────────────────────────────────────────────── */
const seenNow = () => Math.min(shown.length - 1,
  Number(getComputedStyle(crate).getPropertyValue("--back")));
let seen = seenNow();

/* How many folded cards lie in front with card `i` open: the share of the
 * list already passed, but always the last few passed and the next few to
 * come. Whole at every card's place, so a drawer at rest shows no card half
 * gone. */
function lay(i) {
  const last = shown.length - 1, near = Math.min(3, Math.floor(seen / 2));
  return Math.round(Math.max(Math.min(i, near),
    Math.min(seen - Math.min(last - i, near), last > 0 ? seen * i / last : 0)));
}

/* A card's place with the drawer at `at`, as `index.css` reads it: `d` cards
 * behind the open one, `s` folded cards in front, `f` whether it is one of
 * them, `o` whether it is open. Between two cards, a share of each. */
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
    // A card out of sight costs a frame nothing: it is hidden once.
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
// A press focuses its card too, and the click that follows moves it; only a
// focus the keyboard brought is answered here.
scroller.addEventListener("focusin", (e) => {
  if (e.target.matches(".card:focus-visible")) leaf.go(placeOf(e.target));
});

const KEYS = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1, PageDown: 5, PageUp: -5,
               Home: -Infinity, End: Infinity };
addEventListener("keydown", (e) => {
  if (crate.hidden || !(e.key in KEYS) || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
  // Its keys work before anything is focused, and from the axis line; a field
  // or a dialog keeps its own, and so does the page once it has scrolled on to
  // the list or the drawer has no card further that way.
  if (e.target !== document.body && !crate.contains(e.target) && !bar.contains(e.target)) return;
  if (document.querySelector("dialog[open]")) return;
  const box = crate.getBoundingClientRect();
  if (box.top + box.height / 2 < 0) return;
  // Counted from where the last key was going, not from the card passing now.
  const aim = Math.max(0, Math.min(shown.length - 1, leaf.front() + KEYS[e.key]));
  if (aim === leaf.front()) return;
  e.preventDefault();
  if (scroller.contains(document.activeElement)) {
    cards[shown[aim]].classList.remove("is-off");   // a hidden card takes no focus
    cards[shown[aim]].focus({ preventScroll: true });
  }
  leaf.go(aim);
});

/* ── The axis line ───────────────────────────────────────────────────── */
/* One question at a time: an axis, or a paper — whose token stands on the
 * line while its comparisons are gathered. `open` is the card to leave open. */
let paper = null;   // { id, name }
const token = document.createElement("button");
token.type = "button"; token.className = "rail-item pline-q";
token.innerHTML = '<b></b><span class="pline-x" aria-hidden="true">×</span>';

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
    b.setAttribute("aria-pressed", String(b.dataset.facetPillar === on));
  });
  if (count) count.textContent = `${kept.length}편`;
  if (empty) empty.hidden = kept.length > 0;
  crate.hidden = !kept.length;
  if (list) {
    const older = new Set(kept.slice(recent));
    rows.forEach((row, i) => { row.hidden = !older.has(i); });
    list.hidden = !older.size;
  }
  crate.style.setProperty("--n", String(Math.max(1, shown.length)));
  crate.querySelectorAll("[data-paper]").forEach((b) => {
    b.setAttribute("aria-pressed", String(!!paper && b.dataset.paper === paper.id));
  });
  if (paper) {
    token.firstChild.textContent = paper.name;
    token.setAttribute("aria-label", `${paper.name} 모아 보기 끝내기`);
    bar.querySelector("[data-pline]").prepend(token);
  } else token.remove();
  seen = seenNow();
  cards.forEach((card) => card.classList.remove("is-off", "is-front"));
  leaf.stand(Math.max(0, shown.indexOf(cards.indexOf(open))));
}

/* A paper that stands in more than one comparison gathers them from its name
 * on the open card, which stays open; pressed again, the list is whole. */
function gather(b) {
  paper = paper && paper.id === b.dataset.paper ? null : { id: b.dataset.paper, name: b.dataset.name };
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

/* The line scrolls sideways once its axes outrun it; its fade says so until
 * the end is in view. */
const items = bar.querySelector("[data-pline]");
if (items) {
  const edge = () => bar.classList.toggle("at-end",
    items.scrollLeft + items.clientWidth >= items.scrollWidth - 4);
  items.addEventListener("scroll", edge, { passive: true });
  addEventListener("resize", edge);
  edge();
}

addEventListener("resize", () => { seen = seenNow(); leaf.stand(leaf.front()); });
leaf.stand();
})();
