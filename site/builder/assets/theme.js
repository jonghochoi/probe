// Loaded first on every page: `window.Probe` is what the other scripts share.
(function () {
"use strict";

const html = document.documentElement;
const src = new URL(document.currentScript.src);

const ENTITIES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (ch) => ENTITIES[ch]);

// Returns what to tell the reader when the write failed, "" when it did not.
function store(key, value) {
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
    return "";
  } catch (e) {
    return e.name === "QuotaExceededError"
      ? "저장 공간이 가득 찼습니다 — 내보내고 정리해 주세요" : "저장에 실패했습니다";
  }
}

function load(key) {
  try { return JSON.parse(localStorage.getItem(key)); } catch (e) { return null; }
}

window.Probe = {
  root: new URL("..", src).href,
  version: src.search,
  calm: matchMedia("(prefers-reduced-motion: reduce)"),
  esc, store, load,

  loadMap(key) {
    const map = load(key);
    return map && typeof map === "object" && !Array.isArray(map) ? map : {};
  },

  emit(name, detail) { document.dispatchEvent(new CustomEvent(name, { detail })); },

  // A heading's Korean, without the English line it carries.
  headLabel(head) {
    const en = head.querySelector(".en");
    return head.textContent.replace(en ? en.textContent : "", "").trim();
  },

  chip: (code) => `<span class="chip pillar" data-p="${esc(code)}">${esc(code)}</span>`,

  CLOSE: '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" ' +
    'stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="m4 4 8 8M12 4l-8 8"/></svg>',
  FLAG: '<svg viewBox="0 0 16 16" width="11" height="11" aria-hidden="true" ' +
    'focusable="false"><path d="M3.6 1.7h8.8v12.6L8 11.1l-4.4 3.2z"/></svg>',

  // Marks `bar` once its chip strip is scrolled to the end.
  reveal(items, el) {
    const box = items.getBoundingClientRect(), at = el.getBoundingClientRect(), room = 40;
    if (at.left < box.left) items.scrollLeft += at.left - box.left - room;
    else if (at.right > box.right - room) items.scrollLeft += at.right - box.right + room;
  },
  watchEnd(items, bar) {
    const edge = () => bar.classList.toggle("at-end",
      items.scrollLeft + items.clientWidth >= items.scrollWidth - 4);
    items.addEventListener("scroll", edge, { passive: true });
    addEventListener("resize", edge);
    edge();
  },
};

const accents = [...document.querySelectorAll("[data-accent-pick]")];

function mark() {
  document.querySelectorAll("[data-theme-toggle]").forEach((b) =>
    b.setAttribute("aria-pressed", html.dataset.theme === "dark"));
  accents.forEach((b) =>
    b.setAttribute("aria-checked", b.dataset.accentPick === (html.dataset.accent || "")));
}

function still() {
  html.classList.add("theme-switching");
  requestAnimationFrame(() => requestAnimationFrame(() => html.classList.remove("theme-switching")));
}

function flipTheme() {
  const mode = html.dataset.theme === "dark" ? "light" : "dark";
  store("probe.theme", mode);
  still();
  html.dataset.theme = mode;
  mark();
}

function setAccent(key) {
  still();
  if (key) html.dataset.accent = key; else delete html.dataset.accent;
  store("probe.accent", key);
  mark();
}

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-theme-toggle]")) flipTheme();
  const accent = e.target.closest("[data-accent-pick]");
  if (accent) setAccent(accent.dataset.accentPick);
});

addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key.toLowerCase() === "l") {
    e.preventDefault();
    flipTheme();
  }
});

if (/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent)) {
  document.querySelectorAll("[data-theme-toggle][title], [data-cmdk-open][title]").forEach((b) =>
    ["title", "aria-label"].forEach((name) => b.setAttribute(name,
      b.getAttribute(name).replace("Ctrl+Shift+L", "⌘⇧L").replace("Ctrl K", "⌘K"))));
}

if (html.dataset.accent && !accents.some((b) => b.dataset.accentPick === html.dataset.accent)) setAccent("");
mark();
})();
