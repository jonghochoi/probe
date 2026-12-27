/* The analysis list's filter and its deep-link state. The card beside the
 * list, and which paper the reader is on, are `stack.js`.
 *
 * The rows are already in the DOM — this only toggles `hidden` and reorders
 * nodes inside the one list container, each month's band with its rows.
 * Nothing is fetched and nothing is templated, so the page works from
 * `file://` and degrades to "every paper, newest first" with JS off.
 *
 * Matching runs over two compacted haystacks the build put on every row —
 * the paper's identity and everything the rewrite names — so a term the
 * rewrite defines is findable even though the card only prints a summary. How
 * a query is read before it meets them is `match.js`, which the ⌘K palette
 * reads the same query with.
 *
 * This page is also the only one that knows the whole corpus, so it is where
 * the 새 글 set (`window.ProbeShelf`, the dot before a row's date) is kept
 * honest: it seeds the set on first sight (silently — arriving to be told
 * every paper is new is not news) and prunes ids that have left the site.
 *
 * Only one 연구 축 is on at a time: an axis is where a paper is filed, so
 * two of them at once is not a narrower question but a vaguer one, and the
 * union it returns reads as no filter at all. Pressing the axis that is
 * already on turns it off.
 *
 * A change of filter is played rather than swapped (see "What a filter did"):
 * the rows on screen slide to where the new order puts them, and the count
 * rolls over. A query the address carries stands in the axis line as a token
 * whose × drops it.
 *
 * Filter state lives in the URL hash (`#q=<query>&p=P<n>`) so a view can be
 * bookmarked and shared, and `replaceState` keeps it out of the back-button
 * history — Back should leave the page, not undo a keystroke. The list has no
 * search box — a word search is ⌘K's — so a query reaches it only through the
 * address.
 */

(function () {
"use strict";

const root = document.querySelector("[data-corpus]");
const bar = document.querySelector("[data-filters]");
if (!root || !bar) return;

const list = root.querySelector("[data-rows]");
const cards = [...root.querySelectorAll("[data-card]")];
const months = [...list.querySelectorAll("[data-month]")];
const browse = root.querySelector("[data-browse]");
const emptyMsg = root.querySelector("[data-empty]");
const partialMsg = root.querySelector("[data-partial]");
// The two readouts close the axis line: what the filter leaves behind is a
// fact about the list, said where the list is filtered from.
const countEl = document.querySelector("[data-result-count]");
const whenEl = document.querySelector("[data-corpus-when]");
// The analysis list has no search box — a word search is ⌘K's — so a query arrives
// only through the address (`#q=`), and the box is read when a page has one.
const input = document.querySelector("[data-q]");
const resetBtns = [...document.querySelectorAll("[data-reset]")];
const plineItems = document.querySelector("[data-pline]");
const statEl = countEl && countEl.parentNode;

/* The query an address carries filters the list as much as an axis does, so it
 * is said where the axes are: the first item of the axis line, with the × that
 * drops it. The build prints nothing for it — with no script there is no query
 * to show — so the script makes the one button it needs. */
const qtok = document.createElement("button");
qtok.type = "button"; qtok.className = "rail-item pline-q"; qtok.hidden = true;
qtok.setAttribute("data-q-clear", "");
qtok.innerHTML = '<b></b><span class="pline-x" aria-hidden="true">×</span>';
if (plineItems) plineItems.prepend(qtok);

const shelf = window.ProbeShelf;
const stack = window.ProbeStack({ root, list, pane: root.querySelector("[data-pane]") });

const state = { q: "", pillar: "" };

/* ── State ↔ URL ──────────────────────────────────────────────────────── */
function readHash() {
  const h = new URLSearchParams(location.hash.replace(/^#/, ""));
  // `t=` in a link names words to narrow by. The list has one text filter, so
  // they join the query — `#t=tactile,flow-matching` lands as the search
  // `tactile flow-matching` — and the first repaint writes the hash back
  // without them.
  const words = (h.get("t") || "").split(",").filter(Boolean);
  state.q = [h.get("q") || "", ...words].filter(Boolean).join(" ");
  // One axis, and a link that names several is read for the first of them.
  state.pillar = (h.get("p") || "").split(",").filter(Boolean)[0] || "";
}

function writeHash() {
  const h = new URLSearchParams();
  if (state.q) h.set("q", state.q);
  if (state.pillar) h.set("p", state.pillar);
  const hash = h.toString();
  // The entry's state is `stack.js`'s: the paper to come back to.
  history.replaceState(history.state, "", hash ? `#${hash}` : location.pathname + location.search);
}

function syncControls() {
  if (input && input.value !== state.q) input.value = state.q;
  document.querySelectorAll("[data-facet-pillar]").forEach((b) => {
    const pressed = b.dataset.facetPillar === state.pillar ? "true" : "false";
    if (b.getAttribute("aria-pressed") === pressed) return;
    // The fill changes in the same frame as the label (index.css `is-snap`).
    b.classList.add("is-snap");
    b.setAttribute("aria-pressed", pressed);
    requestAnimationFrame(() => requestAnimationFrame(() => b.classList.remove("is-snap")));
  });
  qtok.hidden = !state.q;
  qtok.querySelector("b").textContent = `‘${state.q}’`;
  qtok.title = state.q;
  qtok.setAttribute("aria-label", `검색어 ‘${state.q}’ 지우기`);
}

/* ── Query normalisation ──────────────────────────────────────────────── */
/* The compaction and the particle strip are `match.js` — the palette asks the
 * same question of the same corpus, and one rule is what keeps the two
 * surfaces from answering it differently.
 */
const { parse, inFragment } = window.ProbeMatch;

/* ── Matching ─────────────────────────────────────────────────────────── */
/* Where a word lands is itself a signal: `data-key` is the paper's identity
 * (title, tagline, authors, metric, id, axes) and `data-hay` is everything the
 * rewrite names — headings, term panels, figure captions. A title hit and a
 * footnote hit are not the same claim, so they do not score the same.
 */
const KEY_HIT = 3, HAY_HIT = 1;

function facetOk(card) {
  // `data-pillars` is `Paper.filed` — the two axes the row's own chips print
  // and the axis line counted — so the list a click opens is as long as the number
  // that was clicked.
  if (state.pillar && !card.dataset.pillars.split(" ").includes(state.pillar)) return false;
  return true;
}

function score(card, terms) {
  const key = card.dataset.key || "", hay = card.dataset.hay || "";
  let total = 0, hit = 0;
  for (const term of terms) {
    const inKey = inFragment(key, term);
    if (inKey || inFragment(hay, term)) { hit += 1; total += inKey ? KEY_HIT : HAY_HIT; }
  }
  return { total, hit };
}

/* ── Order ────────────────────────────────────────────────────────────── */
function ordered(shown, scored) {
  // `data-order` is the build's own order key — the day the row
  // prints, then the rank the rewrite landed at, zero-padded so a string
  // compare reproduces it — and the id breaks a tie the same way the build does: 최신순 has
  // to land on the list the page shipped with, not one row off it.
  const byOrder = (a, b) =>
    b.dataset.order.localeCompare(a.dataset.order) ||
    b.dataset.id.localeCompare(a.dataset.id);
  // A query asks a question, and "newest" is not an answer to it: while one
  // stands, the list ranks by how well a paper answers it.
  if (scored) return shown.slice().sort((a, b) => b._score - a._score || byOrder(a, b));
  return shown.slice().sort(byOrder);
}

/* ── Apply ────────────────────────────────────────────────────────────── */
function apply() {
  const terms = parse(state.q);
  const dirty = !!(state.q || state.pillar);

  const pool = cards.filter(facetOk);
  let shown = pool, partial = false;
  if (terms.length) {
    pool.forEach((card) => {
      const { total, hit } = score(card, terms);
      card._score = total;
      card._hit = hit;
    });
    // Every term must land — typing more narrows, which is what a reader
    // expects. But a query nobody wrote for is the normal case here: one wrong
    // word ("액션청킹 촉각") should not empty a corpus that answers most of it.
    // So when nothing matches in full, the bar drops to "any term" and the page
    // says so, rather than showing 0편 and letting the reader conclude we have
    // never read anything on the subject.
    shown = pool.filter((card) => card._hit === terms.length);
    if (!shown.length) {
      shown = pool.filter((card) => card._hit > 0);
      partial = shown.length > 0;
    }
  }

  const scored = terms.length > 0;
  const rows = ordered(shown, scored);

  const kept = new Set(rows);
  cards.forEach((card) => { card.hidden = !kept.has(card); });
  // Each month's band goes in ahead of its first row; a query's answer runs by
  // relevance, under a band of its own. Rows filtered out keep their DOM
  // position, which is enough because nothing hidden is ever painted.
  const count = new Map();
  const monthOf = (row) => (scored ? "" : row.dataset.order.slice(0, 7));
  rows.forEach((row) => count.set(monthOf(row), (count.get(monthOf(row)) || 0) + 1));
  const band = new Map(months.map((m) => [m.dataset.month, m]));
  months.forEach((m) => {
    m.hidden = !count.has(m.dataset.month);
    m.querySelector("[data-month-n]").textContent = `${count.get(m.dataset.month) || 0}편`;
  });
  let at = null;
  rows.forEach((row) => {
    if (monthOf(row) !== at) { at = monthOf(row); list.appendChild(band.get(at)); }
    list.appendChild(row);
  });
  stack.set(rows);

  const visible = shown.length;
  countEl.textContent = visible === cards.length ? `${visible}편` : `${visible} / ${cards.length}편`;
  if (partialMsg) partialMsg.hidden = !partial;
  if (emptyMsg) emptyMsg.hidden = visible > 0;
  browse.hidden = visible < 1;
  resetBtns.forEach((b) => { b.hidden = !dirty; });
  // The date describes the corpus, not the subset a filter leaves behind.
  if (whenEl) whenEl.hidden = dirty;
}

/* ── What a filter did ────────────────────────────────────────────────── */
/* A filter re-sorts the list in one frame, and a list that is simply different
 * reads as a page that reloaded rather than an answer to the click. So around
 * a change the rows on screen are measured, the change is applied, and each is
 * played from where it stood: a row that stays slides to its new place, one
 * that leaves fades where it was, one that arrives rises into its slot, and the
 * count at the line's end rolls over to the new number with a moment of the
 * accent. Leaving is quicker than arriving — what goes is already understood.
 *
 * Only what was or is in the list's frame plays: a row past its edge has no
 * place the reader saw. Every timing is a
 * token from `site.css`, read back here so the two cannot drift.
 *
 * Reduced motion keeps the news and drops the travel: nothing slides, arrivals
 * and the count fade in quickly, the count still takes the accent, and the
 * query token still comes and goes. A browser without `el.animate` swaps. */
const still = matchMedia("(prefers-reduced-motion: reduce)");
const canPlay = typeof Element.prototype.animate === "function";
const tok = getComputedStyle(document.documentElement);
const ms = (name, fallback) => parseFloat(tok.getPropertyValue(name)) || fallback;
const EASE = tok.getPropertyValue("--ease-out").trim() || "cubic-bezier(.16,1,.3,1)";
const T_MOVE = ms("--dur-long", 280), T_IN = ms("--dur-mid", 200), T_OUT = ms("--dur-micro", 120);
// Arrivals wait until what leaves is half gone from their slot, then follow
// one another down the list — but the last starts no more than a beat after
// the first: a longer stagger is a wait.
const STEP = 24, STAGGER_CAP = 96;

let playing = [], ghosts = [];

function play(el, frames, opts) {
  const a = el.animate(frames, Object.assign({ easing: EASE }, opts));
  playing.push(a);
  return a;
}

/* What left is gone from the layout the moment the change lands, so it fades
 * as a stand-in: a copy that holds nothing a script or a reader can reach,
 * laid over the spot the original held. */
function ghost(copy, rect, host) {
  const box = host.getBoundingClientRect();
  copy.removeAttribute("id"); copy.hidden = false;
  [copy, ...copy.querySelectorAll("*")].forEach((el) => {
    [...el.attributes].forEach((at) => { if (at.name.startsWith("data-")) el.removeAttribute(at.name); });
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
  return copy;
}

function played(change) {
  if (!canPlay) { change(); return; }
  const reduce = still.matches;
  const frame = list.getBoundingClientRect();
  const seen = (r) => r.height > 0 && r.bottom > frame.top && r.top < frame.bottom;

  // Before: measured mid-flight if a previous change is still playing, so a
  // second click carries each row on from where it is, not from where it was
  // headed.
  const was = new Map();
  cards.forEach((card) => {
    if (card.hidden) return;
    const r = card.getBoundingClientRect();
    if (seen(r)) was.set(card, r);
  });
  const statWas = statEl && { text: statEl.textContent, when: whenEl && whenEl.hidden,
                              rect: statEl.getBoundingClientRect(), copy: statEl.cloneNode(true) };
  const tokWas = !qtok.hidden && { rect: qtok.getBoundingClientRect(), copy: qtok.cloneNode(true) };
  const pills = plineItems ? [...plineItems.children].filter((el) => el !== qtok) : [];
  const pillsWas = pills.map((el) => el.getBoundingClientRect().left);

  playing.forEach((a) => a.cancel()); playing = [];
  ghosts.forEach((g) => g.remove()); ghosts = [];

  change();

  // The rows, in the order they now stand.
  let arriving = 0;
  [...list.children].forEach((card) => {
    if (card.hidden || !card.hasAttribute("data-card")) return;
    const r = card.getBoundingClientRect();
    const from = was.get(card);
    if (from) {
      was.delete(card);
      const dy = from.top - r.top;
      if (!reduce && Math.abs(dy) > 1) {
        play(card, [{ transform: `translateY(${dy}px)` }, { transform: "none" }], { duration: T_MOVE });
      }
    } else if (seen(r)) {
      // Without the leavers' fade there is nothing to cover, so the arrivals
      // start part-way in rather than leave the list blank for a frame.
      if (reduce) play(card, [{ opacity: .4 }, { opacity: 1 }], { duration: T_OUT });
      else play(card, [{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }],
                { duration: T_IN, delay: T_OUT / 2 + Math.min(arriving++ * STEP, STAGGER_CAP), fill: "backwards" });
    }
  });
  // What is left in `was` was on screen and is now off the list.
  if (!reduce) was.forEach((r, card) => {
    const g = ghost(card.cloneNode(true), r, list);
    play(g, [{ opacity: 1 }, { opacity: 0 }], { duration: T_OUT, fill: "forwards" })
      .onfinish = () => g.remove();
  });

  // The count rolls: the old reading lifts away where it stood while the new
  // one rises into place, tinted with the accent for a moment.
  if (statWas && (statWas.text !== statEl.textContent || statWas.when !== (whenEl && whenEl.hidden))) {
    if (!reduce) {
      const g = ghost(statWas.copy, statWas.rect, bar);
      play(g, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(-6px)" }],
           { duration: T_OUT, fill: "forwards" }).onfinish = () => g.remove();
      play(statEl, [{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }],
           { duration: T_IN, delay: T_OUT / 2, fill: "backwards" });
    } else {
      play(statEl, [{ opacity: 0 }, { opacity: 1 }], { duration: T_OUT });
    }
    const ink = getComputedStyle(document.documentElement).getPropertyValue("--accent-ink").trim();
    const rest = getComputedStyle(countEl).color;
    if (ink) play(countEl, [{ color: ink }, { color: rest }], { duration: T_MOVE });
  }

  // The query token: it arrives in its slot and the axes make room for it, or
  // it fades where it was and the axes close the gap.
  const tokNow = !qtok.hidden;
  if (!!tokWas !== tokNow) {
    if (tokNow) {
      play(qtok, reduce ? [{ opacity: 0 }, { opacity: 1 }]
                        : [{ opacity: 0, transform: "scale(.9)" }, { opacity: 1, transform: "none" }],
           { duration: reduce ? T_OUT : T_IN });
    } else if (!reduce) {
      const g = ghost(tokWas.copy, tokWas.rect, bar);
      play(g, [{ opacity: 1, transform: "none" }, { opacity: 0, transform: "scale(.9)" }],
           { duration: T_OUT, fill: "forwards" }).onfinish = () => g.remove();
    }
    // Closing the gap waits until the token is half gone, so the two do not
    // cross.
    const wait = tokNow ? 0 : T_OUT / 2;
    if (!reduce) pills.forEach((el, i) => {
      const dx = pillsWas[i] - el.getBoundingClientRect().left;
      if (Math.abs(dx) > 1) play(el, [{ transform: `translateX(${dx}px)` }, { transform: "none" }],
                                 { duration: T_IN, delay: wait, fill: "backwards" });
    });
  }
}

/* Every control that routes through here — an axis, the
 * query's × — changes the state the address carries, so it is written back,
 * and is played; the first paint swaps. */
function refresh(filtered) {
  const paint = () => { syncControls(); shelf && shelf.paint(); apply(); };
  if (filtered) played(paint); else paint();
  writeHash();
}

/* ── Wiring ───────────────────────────────────────────────────────────── */
let debounce = null;
if (input) input.addEventListener("input", () => {
  state.q = input.value;
  if (debounce) clearTimeout(debounce);
  // Filtering is instant; the delay is only so the hash does not get
  // rewritten on every keystroke.
  apply();
  debounce = setTimeout(writeHash, 250);
});

document.addEventListener("click", (e) => {
  const p = e.target.closest("[data-facet-pillar]");
  // The axis is a radio the reader can also switch off: pressing the one
  // that is on clears it, pressing another moves to it.
  if (p) {
    const k = p.dataset.facetPillar;
    state.pillar = state.pillar === k ? "" : k;
    refresh(true);
  }
  else if (e.target.closest("[data-reset]")) {
    state.q = ""; state.pillar = "";
    refresh(true);
  }
  // The query token's ×: the query goes, the axis stays.
  else if (e.target.closest("[data-q-clear]")) {
    state.q = "";
    refresh(true);
  }
});

addEventListener("hashchange", () => {
  played(() => { readHash(); syncControls(); apply(); });
  // A `t=` that `readHash` folded into the query leaves the address with it.
  if (new URLSearchParams(location.hash.replace(/^#/, "")).has("t")) writeHash();
});

// Where a page has a search box, `/` focuses it and Escape clears it.
addEventListener("keydown", (e) => {
  if (!input) return;
  if (e.key === "/" && document.activeElement !== input && !e.metaKey && !e.ctrlKey) {
    e.preventDefault(); input.focus(); input.select();
  } else if (e.key === "Escape" && document.activeElement === input) {
    state.q = ""; refresh(); input.blur();
  }
});

/* The axis line scrolls sideways once its axes outrun it; its fade says so
 * until the end is in view. */
if (plineItems) {
  const edge = () => bar.classList.toggle("at-end",
    plineItems.scrollLeft + plineItems.clientWidth >= plineItems.scrollWidth - 4);
  plineItems.addEventListener("scroll", edge, { passive: true });
  addEventListener("resize", edge);
  edge();
}

// Seed or prune before the first paint, so a first visit never flashes a
// badge it is about to withdraw.
if (shelf) shelf.Corpus.sync(cards.map((card) => card.dataset.id));

readHash();
refresh();
})();
