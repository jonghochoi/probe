/* 탐색's deck — the recommended papers, leafed sideways.
 *
 * `leaf.js` moves it and `scout.css` draws each card from `--d`, its distance
 * from the open one. A card at the side comes to the front when pressed or
 * focused; the one in front answers as `scout.js` has it, opening its detail.
 * Past either end stands the neighbouring run: a further ← or →, or the link
 * that takes the step's place, goes there, and the newer one opens on its last
 * card (`#end`), so leafing back reads on without a jump.
 */
(function () {
"use strict";

const fan = document.querySelector("[data-fan]");
if (!fan) return;
const scroller = fan.querySelector("[data-fan-sc]");
const cards = [...scroller.querySelectorAll(".card")];
const nav = fan.querySelector(".fan-nav");
const [back, on] = nav.querySelectorAll("[data-step]");
const newer = nav.querySelector("[data-newer]"), older = nav.querySelector("[data-older]");
const last = cards.length - 1;

function draw(places) {
  const front = leaf.front();
  cards.forEach((card, i) => {
    const d = places[i][0], off = Math.abs(d) >= 5;
    card.classList.toggle("is-front", i === front);
    if (off && card.classList.contains("is-off")) return;
    card.style.setProperty("--d", d.toFixed(4));
    card.classList.toggle("is-off", off);
  });
  nav.querySelector("[data-fan-n]").textContent = `${front + 1} / ${cards.length}`;
  back.disabled = front === 0;
  on.disabled = front === last;
  if (newer) { newer.hidden = front > 0; back.hidden = !newer.hidden; }
  if (older) { older.hidden = front < last; on.hidden = !older.hidden; }
}

const leaf = ProbeLeaf({
  box: fan, scroller, side: "scrollLeft", draw,
  step: () => parseFloat(getComputedStyle(fan).getPropertyValue("--step")),
  size: () => cards.length, place: (i, at) => [i - at], reach: () => 6,
});

scroller.addEventListener("click", (e) => {
  const i = cards.indexOf(e.target.closest(".card"));
  if (i < 0 || i === leaf.front()) return;
  e.preventDefault();
  leaf.go(i);
});
scroller.addEventListener("focusin", (e) => {
  if (e.target.matches(":focus-visible")) leaf.go(cards.indexOf(e.target.closest(".card")));
});
nav.addEventListener("click", (e) => {
  const b = e.target.closest("[data-step]");
  if (b) leaf.go(leaf.front() + Number(b.dataset.step));
});

addEventListener("keydown", (e) => {
  const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
  if (!by || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
  if (e.target !== document.body && !fan.contains(e.target)) return;
  // The detail or a dialog over the page keeps the keys.
  if (document.documentElement.classList.contains("sd-on") || document.querySelector("dialog[open]")) return;
  const to = leaf.front() + by, run = to < 0 ? newer : to > last ? older : null;
  e.preventDefault();
  if (run && !e.repeat) { location.assign(run.href); return; }
  if (to < 0 || to > last) return;
  if (scroller.contains(document.activeElement)) {
    cards[to].classList.remove("is-off");   // a hidden card takes no focus
    cards[to].querySelector("[data-detail]").focus({ preventScroll: true });
  }
  leaf.go(to);
});

if (location.hash === "#end") {
  history.replaceState(null, "", location.pathname + location.search);
  leaf.stand(last);
} else leaf.stand();
})();
