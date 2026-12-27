(function () {
"use strict";

const AHEAD = 3;
const KEEP = 12;

window.ProbeStack = function ({ root, list, pane }) {
  const built = new Map();
  let rows = [], cur = -1, timer = 0, lastY = -1;

  function build(row) {
    const card = row.querySelector("template").content.firstElementChild.cloneNode(true);
    card.row = row;
    window.ProbeShelf.paint(card);
    pane.append(card);
    built.set(row, card);
    return card;
  }

  function pose(card, d) {
    card.style.setProperty("--d", Math.max(-1, Math.min(AHEAD + 1, d)));
    card.classList.toggle("is-on", d === 0);
    card.classList.toggle("is-past", d < 0);
    card.classList.toggle("is-far", d > AHEAD);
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
    if (fresh.length) pane.offsetWidth;   // forces a reflow so a new card transitions in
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

  const rowAt = (el) => rows.indexOf(el && el.closest(".row"));

  list.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse" || e.clientY === lastY) return;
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

  root.addEventListener("click", (e) => {
    if (e.target.closest(".row-go, .row-open, .sheet a") && !e.defaultPrevented && rows[cur]) {
      history.replaceState({ at: rows[cur].dataset.id }, "", location.href);
    }
  });

  const KEYS = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10, Home: -Infinity, End: Infinity };
  addEventListener("keydown", (e) => {
    if (!(e.key in KEYS) || !rows.length || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target !== document.body && !root.contains(e.target)) return;
    if (document.querySelector("dialog[open]")) return;
    e.preventDefault();
    clearTimeout(timer);
    const held = list.contains(document.activeElement);
    show(cur + KEYS[e.key]);
    if (held) rows[cur].querySelector(".row-go").focus({ preventScroll: true });
    reveal();
  });

  const box = document.querySelector("[data-figbox]");
  function openFigure(row) {
    box.querySelector("img").src = row.dataset.fig;
    box.querySelector(".figbox-c").textContent = row.dataset.figCap || "";
    box.querySelector(".figbox-s").textContent = row.dataset.figSrc || "";
    box.showModal();
  }
  box.addEventListener("click", (e) => {
    if (e.target === box || e.target.closest("[data-figbox-close]")) box.close();
  });
  document.addEventListener("probe:palette-open", () => box.close());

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
      const back = first && history.state?.at;
      first = false;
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
