(function () {
"use strict";

const isl = document.querySelector("[data-isl]");
const card = isl.querySelector("#isl-card");
const btn = isl.querySelector("[data-isl-open]");
let open = false;

function show(on, restore) {
  if (on === open) return;
  open = on;
  card.inert = !on;
  isl.classList.toggle("is-open", on);
  btn.setAttribute("aria-expanded", on);
  if (on) card.focus({ preventScroll: true });
  else if (restore) btn.focus({ preventScroll: true });
}

btn.addEventListener("click", () => show(!open));
card.addEventListener("click", (e) => {
  if (e.target.closest("[data-isl-close], [data-desktop-toggle]")) show(false, true);
  else if (e.target.closest("a")) show(false);
});
document.addEventListener("pointerdown", (e) => { if (!isl.contains(e.target)) show(false); });
isl.addEventListener("focusout", (e) => {
  if (e.relatedTarget && !isl.contains(e.relatedTarget)) show(false);
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") show(false, true); });

// Switches in place: a reload would restore the reader's zoom.
const desktop = isl.querySelector("[data-desktop-toggle]");
const isDesktop = () => document.documentElement.hasAttribute("data-desktop");
function setDesktop(on) {
  window.probeDesktop(on);
  desktop.setAttribute("aria-pressed", on);
}
desktop.setAttribute("aria-pressed", isDesktop());

function hold() {
  const main = document.getElementById("main");
  const el = scrollY > 0 && document.elementsFromPoint(innerWidth / 2, innerHeight / 2)
    .find((n) => main.contains(n));
  if (!el) return;
  const was = el.getBoundingClientRect();
  const at = (innerHeight / 2 - was.top) / was.height;
  addEventListener("resize", () => {
    const now = el.getBoundingClientRect();
    if (now.height) scrollBy({ top: now.top + at * now.height - innerHeight / 2, behavior: "instant" });
  }, { once: true });
}

desktop.addEventListener("click", () => {
  const on = !isDesktop();
  Probe.store("probe.desktop", on ? "1" : "");
  hold();
  setDesktop(on);
});
addEventListener("pageshow", (e) => {
  if (e.persisted) setDesktop(!!Probe.load("probe.desktop"));
});

// Reads shelf.js's store directly: not every page loads shelf.js.
const STARS = "probe.stars.v1";
function paintBadge() {
  const n = Object.keys(Probe.loadMap(STARS)).length;
  document.querySelectorAll("[data-star-count]").forEach((s) => {
    s.hidden = !n;
    s.textContent = n || "";
    if (n) s.setAttribute("aria-label", `즐겨찾기 ${n}편`); else s.removeAttribute("aria-label");
  });
}
document.addEventListener("probe:shelf-change", paintBadge);
addEventListener("storage", (e) => { if (!e.key || e.key === STARS) paintBadge(); });
paintBadge();
})();
