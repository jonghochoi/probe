(function () {
"use strict";

const root = document.querySelector("[data-scout]");

const dw = document.createElement("div");
dw.className = "sd-dw"; dw.hidden = true;
dw.innerHTML = '<div class="sd-bg" data-sd-close></div>' +
  '<section class="sd-p" role="dialog" aria-modal="true"></section>';
document.body.appendChild(dw);
const panel = dw.querySelector(".sd-p");
let host = null, back = null;

function close() {
  if (dw.hidden) return;
  dw.hidden = true; panel.innerHTML = "";
  document.documentElement.classList.remove("sd-on");
  host.classList.remove("is-open");
  if (location.hash.startsWith("#p-")) history.replaceState(null, "", location.pathname + location.search);
  if (back) back.focus({ preventScroll: true });
  host = back = null;
}

function open(id, from) {
  const src = document.getElementById("p-" + id);
  if (!src) return;
  close();
  const art = src.cloneNode(true);
  art.removeAttribute("id");
  art.querySelector(".sd-top").insertAdjacentHTML("beforeend",
    `<button type="button" class="sd-x" data-sd-close aria-label="닫기">${Probe.CLOSE}</button>`);
  art.querySelectorAll("[data-dx-pane]").forEach((p, i) => { p.hidden = i > 0; });
  panel.appendChild(art);
  panel.setAttribute("aria-label", art.querySelector("h2").textContent);
  panel.scrollTop = 0;
  dw.hidden = false;
  document.documentElement.classList.add("sd-on");
  host = root.querySelector(`[data-open="${CSS.escape(id)}"]`);
  host.classList.add("is-open");
  back = from;
  history.replaceState(null, "", "#p-" + id);
  panel.querySelector(".sd-x").focus({ preventScroll: true });
}

const cal = root.querySelector("[data-scout-cal]");
const months = [...cal.querySelectorAll(".sn-month")];
let shown = 0;
function showMonth(i) {
  shown = i;
  months.forEach((m, k) => {
    m.hidden = k !== shown;
    const [older, newer] = m.querySelectorAll("[data-cal]");
    older.disabled = k === months.length - 1;
    newer.disabled = k === 0;
  });
}
showMonth(months.findIndex((m) => m.dataset.month === cal.querySelector(".sn-cal").dataset.here));

const line = root.querySelector(".hang");
const items = line.querySelector("[data-pline]");
const on = items.querySelector('[aria-current="page"]');
const runs = [...items.querySelectorAll("a")];
const view = items.getBoundingClientRect(), at = on.getBoundingClientRect();
items.scrollLeft += at.left + at.width / 2 - view.left - view.width / 2;
const edge = () => {
  line.classList.toggle("more-r", items.scrollLeft + items.clientWidth < items.scrollWidth - 4);
  const right = items.getBoundingClientRect().right + 1;
  const older = runs.filter((a) => a.getBoundingClientRect().right > right).length;
  line.querySelector("[data-cal-word]").textContent = older ? "이전" : "전체";
  line.querySelector("[data-cal-n]").textContent = older || runs.length;
};
items.addEventListener("scroll", edge, { passive: true });
addEventListener("resize", edge);
addEventListener("load", edge);
items.addEventListener("wheel", (e) => {
  if (e.ctrlKey || Math.abs(e.deltaX) >= Math.abs(e.deltaY)) return;
  const max = items.scrollWidth - items.clientWidth;
  const to = items.scrollLeft + e.deltaY * (e.deltaMode === 1 ? 16 : 1);
  if (max <= 0 || (to <= 0 && items.scrollLeft <= 0) || (to >= max && items.scrollLeft >= max)) return;
  e.preventDefault();
  items.scrollLeft = to;
}, { passive: false });
edge();

document.addEventListener("click", (e) => {
  if (e.target.closest("[data-sd-close]")) { close(); return; }
  const tab = e.target.closest("[data-dx-tab]");
  if (tab) {
    const box = tab.closest(".dx");
    box.querySelectorAll("[data-dx-tab]").forEach((b) => b.setAttribute("aria-selected", b === tab));
    box.querySelectorAll("[data-dx-pane]").forEach((p) => { p.hidden = p.dataset.dxPane !== tab.dataset.dxTab; });
    return;
  }
  const step = e.target.closest("[data-cal]");
  if (step) { showMonth(shown + Number(step.dataset.cal)); return; }
  if (!cal.contains(e.target)) cal.open = false;
  // `defaultPrevented`: fan.js took the press to bring a card forward.
  if (!root.contains(e.target) || e.defaultPrevented) return;
  const link = e.target.closest("[data-detail]");
  const card = e.target.closest("[data-open]");
  if (link) { e.preventDefault(); open(link.dataset.detail, link); }
  else if (card && !e.target.closest("a, button")) open(card.dataset.open, card.querySelector("[data-detail]"));
});

document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (!dw.hidden) close();
  else if (cal.open) { cal.open = false; cal.querySelector("summary").focus(); }
});

document.addEventListener("probe:palette-open", close);

if (location.hash.startsWith("#p-")) open(decodeURIComponent(location.hash.slice(3)));
})();
