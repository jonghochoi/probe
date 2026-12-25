/* The nav's pill and the card it opens (`components.nav_island()`).
 *
 * The pill's magnifier belongs to `palette.js`; this file owns the other
 * button, which opens the card under the pill. `site.css` draws the pop, the
 * presses and every mark; this file toggles `is-open`, `inert` and
 * `aria-expanded`, and moves focus, and builds nothing.
 *
 * The card closes on Escape, on its own ✕, on a press outside it, when focus
 * leaves it, on following one of its links and on switching the desktop view.
 */
(function () {
  const isl = document.querySelector("[data-isl]");
  if (!isl) return;
  const card = isl.querySelector("#isl-card");
  const btn = isl.querySelector("[data-isl-open]");
  let open = false;

  function show(on, restore) {
    if (on === open) return;
    open = on;
    card.inert = !on;
    isl.classList.toggle("is-open", on);
    btn.setAttribute("aria-expanded", String(on));
    if (on) card.focus({ preventScroll: true });
    else if (restore) btn.focus({ preventScroll: true });
  }

  btn.addEventListener("click", () => show(!open));
  card.addEventListener("click", (e) => {
    if (e.target.closest("[data-isl-close], [data-desktop-toggle]")) show(false, true);
    else if (e.target.closest("a")) show(false);
  });
  document.addEventListener("pointerdown", (e) => { if (open && !isl.contains(e.target)) show(false); });
  isl.addEventListener("focusout", (e) => {
    if (open && e.relatedTarget && !isl.contains(e.relatedTarget)) show(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && open) show(false, true);
  });
})();

/* 데스크톱 버전 보기 — a phone's page laid out at desktop width, as a browser's
 * own desktop-site option does it. The head's boot script holds the switch
 * (`probeDesktop`) and applies the stored choice before the first paint; this
 * answers the card's button, stores the choice under `probe.desktop`, and
 * keeps the reader's place.
 *
 * The page switches in place rather than reloading: a reload restores the zoom
 * the reader left, so the wide page would open magnified on its corner. The
 * layout has moved by the `resize` that follows, and there whatever stood
 * mid-screen is brought back to it. */
(function () {
  const btn = document.querySelector("[data-desktop-toggle]");
  const root = document.documentElement;
  if (!btn) return;
  const mark = () => btn.setAttribute("aria-pressed", String(root.hasAttribute("data-desktop")));
  mark();

  function hold() {
    const main = document.getElementById("main");
    const el = main && scrollY > 0 && document.elementsFromPoint(innerWidth / 2, innerHeight / 2)
      .find((n) => main.contains(n));
    if (!el) return;
    const was = el.getBoundingClientRect();
    const at = (innerHeight / 2 - was.top) / was.height;
    addEventListener("resize", () => {
      const now = el.getBoundingClientRect();
      if (now.height) scrollBy({ top: now.top + at * now.height - innerHeight / 2, behavior: "instant" });
    }, { once: true });
  }

  btn.addEventListener("click", () => {
    const on = !root.hasAttribute("data-desktop");
    try { if (on) localStorage.setItem("probe.desktop", "1"); else localStorage.removeItem("probe.desktop"); }
    catch (e) { /* blocked storage: this page alone switches */ }
    hold();
    window.probeDesktop(on);
    mark();
  });
  // A page the browser kept whole for Back still wears the view it was left in.
  addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    try { window.probeDesktop(!!localStorage.getItem("probe.desktop")); } catch (err) { /* as it was */ }
    mark();
  });
})();

/* How many papers this browser has starred, on 서재 in the row and in the
 * phone's menu — shown only when there is at least one. The count is read
 * straight from the shelf's store (`shelf.js`), because every page has the nav
 * and not every page loads the shelf; it follows a star toggled on this page
 * and one toggled in another tab. */
(function () {
  const slots = document.querySelectorAll("[data-star-count]");
  if (!slots.length) return;
  function paint() {
    let n = 0;
    try {
      const map = JSON.parse(localStorage.getItem("probe.stars.v1") || "{}");
      if (map && typeof map === "object" && !Array.isArray(map)) n = Object.keys(map).length;
    } catch (e) { /* blocked or unreadable storage: no count */ }
    slots.forEach((s) => {
      s.hidden = !n;
      s.textContent = n ? String(n) : "";
      if (n) s.setAttribute("aria-label", `즐겨찾기 ${n}편`); else s.removeAttribute("aria-label");
    });
  }
  document.addEventListener("probe:shelf-change", paint);
  addEventListener("storage", (e) => { if (!e.key || e.key === "probe.stars.v1") paint(); });
  paint();
})();
