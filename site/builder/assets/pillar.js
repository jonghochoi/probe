(function () {
"use strict";

const { axes: AXES, pillars: NAMES, pillarGloss: GLOSS, papers } = window.ProbeIndex;
const { esc, chip, root: ROOT } = Probe;
const PHONE = matchMedia("(max-width: 720px)");
const HOVER = matchMedia("(hover: hover)");
const MORE = 5;

const DECS = {}, CITED = {};
Object.keys(AXES).forEach((p) => AXES[p].decisions.forEach(([id, title]) => { DECS[id] = { p, title }; }));
papers.forEach((p) => (p.d || []).forEach((d) => { (CITED[d] = CITED[d] || []).push(p); }));
const acts = document.querySelector("[data-paper-acts]");
const SELF = acts && acts.dataset.paperId;

const box = document.createElement("div");
box.className = "axp"; box.hidden = true;
document.body.appendChild(box);
document.documentElement.classList.add("axp-on");
let cur = null, byHover = false, openT = 0, shutT = 0;

const inDialog = (el) => !!el.closest('[aria-modal="true"]');
const paperHref = (id) => `${esc(ROOT)}p/${esc(id)}/index.html`;
const picture = (code) => `${ROOT}assets/pillar-${code.toLowerCase()}.svg${Probe.version}`;

function frame(cls, label, hue, lead, names, sections) {
  return `<div class="${cls}" role="dialog" aria-label="${esc(label)}" style="--pc:var(--${hue.toLowerCase()})">` +
    `<header class="axp-h">${lead}<div class="axp-names">${names}</div>` +
    `<button type="button" class="axp-x" data-axp-close aria-label="닫기">${Probe.CLOSE}</button></header>` +
    `${sections}</div>`;
}

const section = (name, n, body) =>
  n ? `<section class="axp-decs"><h3>${name}<span>${n}</span></h3>${body}</section>` : "";

function axisCard(code) {
  const { intro, seeds = [], decisions } = AXES[code];
  return frame("axp-p", `${code} ${NAMES[code] || ""}`, code,
    `<img class="axp-pic" src="${esc(picture(code))}" alt="" width="60" height="60">`,
    `<b>${esc(NAMES[code] || code)}</b><div class="axp-sub">${chip(code)}<span>${esc(GLOSS[code])}</span></div>`,
    (intro ? `<p class="axp-intro">${esc(intro)}</p>` : "") +
    section("스카우팅 씨앗", seeds.length, `<div class="axp-seeds">${seeds.map(([id, name]) =>
      `<a class="axp-seed" href="${paperHref(id)}" title="${esc(name)}">${esc(name)}</a>`).join("")}</div>`) +
    section("열린 질문", decisions.length, `<ul>${decisions.map(([id, title]) =>
      `<li><span class="axp-dt">${esc(title)}</span><span class="axp-dc">${esc(id)}</span></li>`).join("")}</ul>`));
}

function decisionCard(code, tip) {
  const d = DECS[code];
  const others = (CITED[code] || []).filter((p) => p.id !== SELF);
  const items = others.slice(0, MORE).map((p) => `<li><a href="${paperHref(p.id)}">${esc(p.title)}</a></li>`);
  if (others.length > MORE) items.push(`<li class="axp-dc">외 ${others.length - MORE}편</li>`);
  return frame("axp-p axp-d", code, d ? d.p : "pna", d ? chip(d.p) : "",
    `<span class="axp-code">${esc(code)}${d ? ` · ${esc(NAMES[d.p])}` : ""}</span><b>${esc(d ? d.title : tip)}</b>`,
    section("같은 질문을 다룬 글", others.length, `<ul>${items.join("")}</ul>`));
}

// A browser never rewinds an image it holds, so each copy gets a new URL.
const drawings = {};
let loopUrl = "";
async function loop(code) {
  if (Probe.calm.matches) return;
  const pic = box.querySelector(".axp-pic");
  try {
    if (!drawings[code]) {
      const r = await fetch(picture(code));
      if (!r.ok) return;
      drawings[code] = (await r.text())
        .replace("</style>", "svg:target *{animation-iteration-count:infinite!important}</style>");
    }
    if (!pic.isConnected || box.hidden) return;
    URL.revokeObjectURL(loopUrl);
    loopUrl = URL.createObjectURL(new Blob([drawings[code]], { type: "image/svg+xml" }));
    const ready = new Image();
    ready.src = `${loopUrl}#go`;
    await ready.decode();
    pic.src = ready.src;
  } catch (e) { }
}

function place() {
  if (box.hidden || box.classList.contains("axp-sheet")) return;
  const p = box.querySelector(".axp-p");
  const r = cur.getBoundingClientRect();
  const w = p.offsetWidth, h = p.offsetHeight;
  const below = r.bottom + 8 + h <= innerHeight - 12;
  const top = below ? r.bottom + 8 : Math.max(12, r.top - h - 8);
  const left = Math.min(Math.max(12, r.left), document.documentElement.clientWidth - w - 12);
  p.style.left = `${left}px`;
  p.style.top = `${top}px`;
  p.style.setProperty("--ox", `${Math.round(r.left + r.width / 2 - left)}px`);
  p.style.setProperty("--oy", below ? "0px" : "100%");
}

function hold(hover) {
  byHover = hover;
  box.classList.toggle("axp-peek", hover);
  if (!hover) box.querySelector(".axp-x").focus({ preventScroll: true });
}

function open(el, hover) {
  const over = inDialog(el), sheet = PHONE.matches && !over;
  const { d, tip, p } = el.dataset;
  // The dialog shares this card's z-level, so the card must follow it in the DOM.
  if (over) document.body.appendChild(box);
  box.className = `axp ${sheet ? "axp-sheet" : "axp-pop"}`;
  box.innerHTML = `<div class="axp-bg" data-axp-close></div>${d ? decisionCard(d, tip) : axisCard(p)}`;
  box.hidden = false;
  cur = el;
  document.documentElement.classList.toggle("axp-lock", sheet);
  place();
  if (!d) loop(p);
  hold(hover);
}

function close() {
  if (box.hidden) return;
  const back = !byHover && cur;
  box.hidden = true; cur = null; byHover = false;
  document.documentElement.classList.remove("axp-lock");
  if (back) back.focus({ preventScroll: true });
}

const drefAt = (node) => {
  const el = node.closest("abbr.dref[data-d]");
  return box.contains(el) ? null : el;
};
const triggerAt = (node) => {
  const el = node.closest(".chip.pillar[data-p]");
  return drefAt(node) || (el && !box.contains(el) && !inDialog(el) && AXES[el.dataset.p] ? el : null);
};

const inCard = (n) => !!n && !!n.closest(".axp-p");
document.addEventListener("pointerover", (e) => {
  if (!HOVER.matches) return;
  const el = drefAt(e.target);
  if (el) {
    clearTimeout(shutT);
    if (cur !== el) { clearTimeout(openT); openT = setTimeout(() => open(el, true), 400); }
  } else if (byHover && inCard(e.target)) clearTimeout(shutT);
});
document.addEventListener("pointerout", (e) => {
  if (!HOVER.matches) return;
  if (drefAt(e.target)) clearTimeout(openT);
  if (!byHover || inCard(e.relatedTarget) || cur.contains(e.relatedTarget)) return;
  clearTimeout(shutT); shutT = setTimeout(close, 300);
});

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-axp-close]")) { close(); return; }
  const el = triggerAt(e.target);
  if (el) {
    e.preventDefault(); e.stopPropagation(); clearTimeout(openT);
    if (cur !== el) open(el, false);
    else if (byHover) hold(false);
    else close();
  } else if (!box.contains(e.target)) close();
}, true);

function arm() {
  document.querySelectorAll("abbr.dref:not([data-d])").forEach((el) => {
    el.dataset.d = el.textContent.trim();
    el.dataset.tip = el.title;
    el.removeAttribute("title");
  });
  document.querySelectorAll("abbr.dref, .chip.pillar[data-p]").forEach((el) => {
    if (el.matches(".chip") && inDialog(el)) {
      ["tabindex", "role", "aria-haspopup"].forEach((a) => el.removeAttribute(a));
    } else if (triggerAt(el) && !el.hasAttribute("tabindex")) {
      el.setAttribute("tabindex", "0");
      el.setAttribute("role", "button");
      el.setAttribute("aria-haspopup", "dialog");
    }
  });
}
arm();
new MutationObserver(arm).observe(document.body, { childList: true, subtree: true });

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !box.hidden) { e.stopImmediatePropagation(); close(); return; }
  const el = (e.key === "Enter" || e.key === " ") && triggerAt(e.target);
  if (!el) return;
  e.preventDefault(); e.stopPropagation();
  open(el, false);
}, true);
addEventListener("scroll", place, { passive: true });
document.addEventListener("probe:palette-open", close);
addEventListener("resize", close);
})();
