(function () {
"use strict";

const html = document.documentElement;

document.addEventListener("click", (e) => {
  const ref = e.target.closest(".tref");
  const def = ref && ref.nextElementSibling;
  if (def && def.matches(".tbox")) {
    def.hidden = !def.hidden;
    ref.setAttribute("aria-expanded", !def.hidden);
  }

  const opt = e.target.closest(".qopt");
  const quiz = opt && opt.closest("[data-quiz]:not([data-answered])");
  if (!quiz) return;
  quiz.dataset.answered = "";
  quiz.querySelectorAll(".qopt").forEach((o) => {
    o.dataset.chosen = o === opt ? "1" : "0";
    o.disabled = true;
  });
  quiz.querySelector(".qwhy").hidden = false;
});

const tabs = [...document.querySelectorAll(".tabs .tab")];
if (tabs.length) runTabs();

function runTabs() {
  const tabList = document.querySelector(".tab-list");
  const tabsWrap = document.querySelector(".tabs-wrap");
  const paperHead = document.querySelector(".paper-head");
  const panelOf = (tab) => document.getElementById(tab.getAttribute("aria-controls"));
  const leftAt = {};
  let current = "", turn = 0;

  const ink = document.createElement("i");
  ink.className = "tab-ink";
  ink.setAttribute("aria-hidden", "true");
  tabList.appendChild(ink);
  tabList.classList.add("has-ink");
  function placeInk(glide) {
    const tab = tabs.find((t) => t.dataset.tab === current);
    if (!glide) ink.style.transition = "none";
    ink.style.transform = `translateX(${tab.offsetLeft}px) scaleX(${tab.offsetWidth})`;
    if (!glide) { void ink.offsetWidth; ink.style.transition = ""; }
  }

  function dockY(panel) {
    const bars = (parseFloat(getComputedStyle(tabsWrap).top) || 0) + tabsWrap.offsetHeight;
    return Math.max(0, panel.getBoundingClientRect().top + scrollY - bars);
  }

  function swap(key, push) {
    const from = current;
    if (from) leftAt[from] = scrollY;
    current = key;
    tabs.forEach((tab) => {
      tab.setAttribute("aria-selected", tab.dataset.tab === key);
      panelOf(tab).hidden = tab.dataset.tab !== key;
    });
    if (from) {
      const panel = panelOf(tabs.find((t) => t.dataset.tab === key));
      scrollTo({ top: leftAt[key] ?? Math.min(scrollY, dockY(panel)), behavior: "instant" });
    }
    if (push) history.replaceState(null, "", key === "glance" ? location.pathname : `#${key}`);
    placeInk(!!from && !Probe.calm.matches);
  }

  function showSurface(key, push) {
    if (key === current) return;
    if (!push || Probe.calm.matches || !document.startViewTransition) { swap(key, push); return; }
    const mine = ++turn;
    const r = paperHead.getBoundingClientRect();
    const seen = r.bottom > 0 && r.top < innerHeight;
    html.classList.add("is-turning");
    if (seen) paperHead.style.viewTransitionName = "probe-head";
    document.startViewTransition(() => {
      swap(key, push);
      if (seen && paperHead.getBoundingClientRect().top !== r.top) paperHead.style.viewTransitionName = "";
    }).finished.then(() => {
      if (mine !== turn) return;
      html.classList.remove("is-turning");
      paperHead.style.viewTransitionName = "";
    });
  }

  function surfaceForHash() {
    const hash = location.hash.slice(1);
    const target = document.getElementById(hash);
    const tab = tabs.find((t) => panelOf(t).contains(target)) || tabs.find((t) => t.dataset.tab === hash);
    showSurface(tab ? tab.dataset.tab : "glance", false);
    // The browser already scrolled while the panel was hidden.
    if (target) target.scrollIntoView();
  }

  tabs.forEach((tab) => tab.addEventListener("click", () => showSurface(tab.dataset.tab, true)));
  surfaceForHash();
  addEventListener("hashchange", surfaceForHash);
  new ResizeObserver(() => placeInk(false)).observe(tabList);
  document.fonts.ready.then(() => placeInk(false));
}

const full = document.getElementById("p-full") || document.querySelector(".cmp-read");
const toc = full.querySelector(".toc");
const strip = full.querySelector(".actstrip");
const actLinks = strip ? [...strip.querySelectorAll(".as-link")] : [];
const targetOf = (link) => document.getElementById(link.getAttribute("href").slice(1));
const acts = actLinks.map(targetOf);
const groups = [...toc.querySelectorAll(".ms-g")];
const secs = [...toc.querySelectorAll(".ms-sec")].map((a) => ({ el: targetOf(a), group: a.closest(".ms-g") }));
let hereId = null, hereGroup = null, hereAct = -1;

function setCurrent(link, on) {
  if (on) link.setAttribute("aria-current", "true");
  else link.removeAttribute("aria-current");
}

function keepInView(link) {
  const box = strip.querySelector(".as-links");
  if (box.scrollWidth <= box.clientWidth) return;
  const left = link.offsetLeft, right = left + link.offsetWidth, pad = 12;
  if (left < box.scrollLeft) box.scrollLeft = left - pad;
  else if (right > box.scrollLeft + box.clientWidth) box.scrollLeft = right - box.clientWidth + pad;
}

let ticking = false;
function follow() {
  ticking = false;
  if (full.hidden) return;
  const line = 40 + Math.max(0, ...[...document.querySelectorAll(".site-nav, .tabs-wrap, .actstrip")]
    .filter((bar) => bar.offsetHeight).map((bar) => bar.getBoundingClientRect().bottom));
  const passed = (el) => el.getBoundingClientRect().top < line;
  const act = Math.max(0, acts.filter(passed).length - 1);
  if (act !== hereAct && strip) {
    hereAct = act;
    actLinks.forEach((a, i) => setCurrent(a, i === act));
    keepInView(actLinks[act]);
  }
  const group = groups[act];
  const sec = secs.filter((s) => s.group === group && passed(s.el)).pop();
  const id = sec ? sec.el.id : "";
  if (id === hereId && group === hereGroup) return;
  hereId = id; hereGroup = group;
  document.querySelectorAll(".toc .ms-sec").forEach((a) => setCurrent(a, a.getAttribute("href") === `#${id}`));
  document.querySelectorAll(".toc").forEach((t) =>
    t.querySelectorAll(".ms-g").forEach((g, i) => g.classList.toggle("on", i === act)));
}
function soon() {
  if (ticking) return;
  ticking = true;
  requestAnimationFrame(follow);
}
addEventListener("scroll", soon, { passive: true });
addEventListener("resize", soon);
addEventListener("hashchange", soon);
tabs.forEach((tab) => tab.addEventListener("click", soon));
follow();

let timer = 0;
function setOpen(on, wait) {
  clearTimeout(timer);
  timer = setTimeout(() => toc.classList.toggle("is-open", on), wait);
}
toc.addEventListener("mouseenter", () => setOpen(true, 200));
toc.addEventListener("mouseleave", () => setOpen(false, 400));
toc.addEventListener("focusin", () => setOpen(true, 0));
toc.addEventListener("focusout", (e) => { if (!toc.contains(e.relatedTarget)) setOpen(false, 0); });
toc.addEventListener("click", (e) => { if (e.target.closest("a")) setOpen(false, 0); });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && toc.classList.contains("is-open")) setOpen(false, 0);
});

if (!strip) return;
const open = strip.querySelector("[data-toc-open]");
const sheet = document.createElement("div");
sheet.className = "toc-sheet"; sheet.hidden = true;
sheet.setAttribute("role", "dialog");
sheet.setAttribute("aria-modal", "true");
sheet.setAttribute("aria-label", "목차");
sheet.innerHTML = '<div class="toc-sheet-in"><div class="toc-sheet-h">목차' +
  `<button type="button" class="toc-sheet-x" aria-label="닫기">${Probe.CLOSE}</button></div></div>`;
sheet.firstChild.append(toc.cloneNode(true));
document.body.appendChild(sheet);
const x = sheet.querySelector(".toc-sheet-x");
function close() {
  if (sheet.hidden) return;
  sheet.hidden = true;
  open.focus({ preventScroll: true });
}
open.hidden = false;
open.addEventListener("click", () => { sheet.hidden = false; x.focus({ preventScroll: true }); });
x.addEventListener("click", close);
sheet.addEventListener("click", (e) => { if (e.target === sheet || e.target.closest("a")) sheet.hidden = true; });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
document.addEventListener("probe:palette-open", close);
})();
