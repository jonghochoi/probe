/* The card beside the analysis list: the paper the reader is on, with the next
 * few behind it.
 *
 * A row carries its card in a `<template>`; the ones near the reader are stood
 * in the pane and the rest are not there, so only their figures load. A mouse
 * resting on a row, a wheel that brings one under it, an arrow key, focus and
 * a press on a card behind all move the same one place, and `index.css` moves
 * the cards by `--d`. A press on a row only brings its card; the arrow at the
 * end of the row the reader is on opens the paper, and so do Enter and a press
 * that asks for a new tab.
 *
 *   ProbeStack({ root, list, pane })  →  { set(rows) }   // the rows now shown
 *
 * The paper the reader left for is kept on the history entry, so coming back
 * lands on it.
 */
(function () {
"use strict";

const AHEAD = 3;    // how many cards show behind the open one
const KEEP = 12;    // how far from it a card stays built

window.ProbeStack = function ({ root, list, pane }) {
  const built = new Map();   // row → its card
  let rows = [], cur = -1, timer = 0, lastY = -1;

  function build(row) {
    const card = row.querySelector("template").content.firstElementChild.cloneNode(true);
    card.row = row;
    window.ProbeShelf && window.ProbeShelf.paint(card);
    pane.append(card);
    built.set(row, card);
    return card;
  }

  function pose(card, d) {
    card.style.setProperty("--d", Math.max(-1, Math.min(AHEAD + 1, d)));
    card.classList.toggle("is-on", d === 0);
    card.classList.toggle("is-past", d < 0);
    card.classList.toggle("is-far", d > AHEAD);
    // Only the open card is read or tabbed into; one behind is all one press.
    for (const part of card.children) part.inert = d !== 0;
  }

  function show(i) {
    i = Math.max(0, Math.min(rows.length - 1, i));
    if (i === cur || !rows.length) return;
    const fresh = [];
    for (let j = Math.max(0, i - 1); j <= Math.min(rows.length - 1, i + AHEAD); j++) {
      if (built.has(rows[j])) continue;
      const card = build(rows[j]);
      pose(card, j < i ? -1 : AHEAD + 1);
      fresh.push(card);
    }
    if (fresh.length) pane.offsetWidth;   // so a new card moves in from there
    if (rows[cur]) mark(rows[cur], false);
    cur = i;
    mark(rows[cur], true);
    list.querySelectorAll("[data-at]").forEach((el) => { el.textContent = `${i + 1} / ${rows.length}`; });
    const place = new Map(rows.map((row, j) => [row, j - i]));
    built.forEach((card, row) => {
      const d = place.get(row);
      if (Math.abs(d) > KEEP) { card.remove(); built.delete(row); } else pose(card, d);
    });
  }

  // One stop for the Tab key, the way a list is one thing.
  function mark(row, on) {
    row.classList.toggle("is-on", on);
    row.querySelectorAll(".row-go, .row-open, .rowstar, .chip").forEach((el) => { el.tabIndex = on ? 0 : -1; });
  }

  function reveal() {
    const row = rows[cur], band = list.querySelector("[data-month]:not([hidden])").offsetHeight;
    const top = row.offsetTop - band, end = row.offsetTop + row.offsetHeight + 8;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (end > list.scrollTop + list.clientHeight) list.scrollTop = end - list.clientHeight;
  }

  const rowAt = (el) => { const row = el && el.closest(".row"); return row ? rows.indexOf(row) : -1; };

  list.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || e.clientY === lastY) return;
    // On its way across to the card the mouse passes over rows it is not
    // after, and on its way to a row's arrow it stops on the one it is.
    const across = e.movementX > Math.abs(e.movementY);
    lastY = e.clientY;
    const i = rowAt(e.target);
    clearTimeout(timer);
    if (i >= 0) timer = setTimeout(() => show(i), across ? 200 : 60);
  });
  list.addEventListener("pointerleave", () => clearTimeout(timer));
  list.addEventListener("wheel", (e) => {
    const { clientX, clientY } = e;
    clearTimeout(timer);
    timer = setTimeout(() => {
      const i = rowAt(document.elementFromPoint(clientX, clientY));
      if (i >= 0) show(i);
    }, 130);
  }, { passive: true });
  list.addEventListener("focusin", (e) => {
    const i = e.target.matches(":focus-visible") ? rowAt(e.target) : -1;
    if (i >= 0) show(i);
  });
  list.addEventListener("click", (e) => {
    const i = e.target.closest(".row-go") ? rowAt(e.target) : -1;
    if (i < 0 || !e.detail || e.metaKey || e.ctrlKey || e.shiftKey) return;
    clearTimeout(timer);
    e.preventDefault();
    show(i);
  });

  pane.addEventListener("click", (e) => {
    const card = e.target.closest(".sheet");
    if (!card) return;
    if (card.row !== rows[cur]) { show(rows.indexOf(card.row)); reveal(); return; }
    if (e.target.closest("[data-figopen]")) openFigure(card.row);
  });

  // The paper being left for, for the way back.
  root.addEventListener("click", (e) => {
    if (e.target.closest(".row-go, .row-open, .sheet a") && !e.defaultPrevented && rows[cur]) {
      history.replaceState({ at: rows[cur].dataset.id }, "", location.href);
    }
  });

  const KEYS = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10, Home: -Infinity, End: Infinity };
  addEventListener("keydown", (e) => {
    if (!(e.key in KEYS) || !rows.length || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
    // The list is the page's one thing, so its keys work before anything is
    // focused, and from the axis line; a field or a dialog keeps its own.
    if (e.target !== document.body && !root.contains(e.target)) return;
    if (document.querySelector("dialog[open]")) return;
    e.preventDefault();
    clearTimeout(timer);
    const held = list.contains(document.activeElement);
    show(cur + KEYS[e.key]);
    if (held) rows[cur].querySelector(".row-go").focus({ preventScroll: true });
    reveal();
  });

  /* ── The figure whole ──────────────────────────────────────────────── */
  const box = document.querySelector("[data-figbox]");
  function openFigure(row) {
    box.querySelector("img").src = row.dataset.fig;
    box.querySelector(".figbox-c").textContent = row.dataset.figCap || "";
    box.querySelector(".figbox-s").textContent = row.dataset.figSrc || "";
    box.showModal();
  }
  // It closes on its button, Escape, or a press on the dimmed page around it.
  box.addEventListener("click", (e) => {
    if (e.target === box || e.target.closest("[data-figbox-close]")) box.close();
  });
  document.addEventListener("probe:palette-open", () => { if (box.open) box.close(); });

  let first = true;
  return {
    set(next) {
      clearTimeout(timer);
      if (rows[cur]) mark(rows[cur], false);
      built.forEach((card) => card.remove());
      built.clear();
      rows = next; cur = -1;
      if (first) list.querySelectorAll(".row").forEach((row) => mark(row, false));
      if (!rows.length) return;
      const back = first && history.state && history.state.at;
      first = false;
      // A new set of cards stands where it belongs at once.
      pane.classList.add("is-set");
      show(Math.max(0, rows.findIndex((row) => row.dataset.id === back)));
      list.scrollTop = 0;
      if (cur) reveal();
      pane.offsetWidth;
      pane.classList.remove("is-set");
    },
  };
};
})();
