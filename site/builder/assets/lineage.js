(function () {
"use strict";

const { esc } = Probe;
const box = document.getElementById("lin-tree");
const frame = box.parentNode;
const { me, before, after } = JSON.parse(document.getElementById("lin-data").textContent);

const ym = (id) => `20${id.slice(0, 2)}.${id.slice(2, 4)}`;

const EXT = '<svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.7" ' +
  'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6.5 3.5H3.5v9h9V9.5"/>' +
  '<path d="M9.5 3h3.5v3.5M13 3 7.5 8.5"/></svg>';

function mark(n) {
  return n.x ? `<span class="lt-ext">${EXT}</span>`
             : `<span class="lt-ax">${/^P\d$/.test(n.l) ? n.l : "–"}</span>`;
}

function cell(n) {
  return `<a class="lt-n${n.x ? " is-out" : ""}" href="${esc(n.h)}"` +
    `${n.x ? ' target="_blank" rel="noopener noreferrer"' : ""} data-rail="${n.r}" data-lane="${n.l}" ` +
    `title="${esc(n.n)} · ${ym(n.id)}">${mark(n)}<span>${esc(n.n)}</span></a>`;
}

function group(list, name, cls) {
  if (!list.length) return "";
  return `<span class="lt-sub"><svg class="k-line${cls}" viewBox="0 0 34 10" width="34" height="10" aria-hidden="true">` +
    `<path d="M1 5H26"/><path class="k-head" d="M25 1.5 32 5 25 8.5Z"/></svg>${name}</span>` +
    list.map(cell).join("");
}

function column(name, list) {
  return `<div class="lt-col${list.length ? "" : " is-empty"}"><span class="lt-h">${name}<b>${list.length}</b></span>` +
    group(list.filter((n) => n.r), "계보", "") + group(list.filter((n) => !n.r), "언급", " is-text") + "</div>";
}

box.innerHTML = column("선행", before) +
  `<div class="lt-me" data-lane="${me.l}"><p class="lt-who">${mark(me)}${esc(me.n)}</p>` +
  `<p class="lt-tag">${esc(me.t)}</p><p class="lt-meta"><span>${ym(me.id)}</span></p></div>` +
  column("후속", after) + "<svg></svg>";

const narrow = matchMedia("(max-width: 760px)");
const [left, middle, right, wires] = box.children;
const panes = [left, right];
let cur = before.length ? 0 : 1, width = 0, settle = 0;

const tabs = document.createElement("div");
tabs.className = "lt-tabs";
tabs.setAttribute("role", "group");
tabs.setAttribute("aria-label", "계보 이동");
tabs.innerHTML = [["선행", before.length], ["후속", after.length]].map(([name, n], i) =>
  `<button type="button" data-pane="${i}"${n ? "" : " disabled"}><span>${name}</span><b>${n}</b></button>`).join("");
frame.insertBefore(tabs, box);

const place = (i) => panes.filter((el) => !el.classList.contains("is-empty")).indexOf(panes[i]);

function point(i) {
  cur = i;
  [...tabs.children].forEach((b, j) => b.setAttribute("aria-current", j === cur));
}

function fit() {
  const cs = getComputedStyle(box);
  box.style.height = narrow.matches
    ? `${panes[cur].offsetHeight + parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom)}px` : "";
}

tabs.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  point(+b.dataset.pane);
  box.scrollTo({ left: place(cur) * box.clientWidth, behavior: "smooth" });
  if (tabs.getBoundingClientRect().top < 0) tabs.scrollIntoView({ block: "start", behavior: "smooth" });
});
box.addEventListener("scroll", () => {
  if (!narrow.matches || !box.clientWidth) return;
  const at = Math.round(box.scrollLeft / box.clientWidth);
  point(place(0) === at ? 0 : 1);
  clearTimeout(settle);
  settle = setTimeout(fit, 90);
}, { passive: true });
point(cur);

function lines() {
  const b = box.getBoundingClientRect();
  if (!b.width) return;
  if (narrow.matches) {
    wires.innerHTML = "";
    if (box.clientWidth !== width) { width = box.clientWidth; box.scrollLeft = place(cur) * width; }
    fit();
    return;
  }
  width = 0; box.style.height = "";
  const at = (el) => {
    const r = el.getBoundingClientRect();
    return { l: r.left - b.left, r: r.right - b.left, y: r.top - b.top + r.height / 2 };
  };
  const line = (a, z, el) => {
    const dx = z.l - a.r, x = z.l - 7, cls = el.dataset.rail === "1" ? "" : " is-text";
    return `<path class="lt-edge${cls}" d="M${a.r} ${a.y}C${a.r + dx / 2} ${a.y} ${x - dx / 2} ${z.y} ${x} ${z.y}"/>` +
      `<path class="lt-head${cls}" d="M${x} ${z.y - 3.5}L${z.l} ${z.y}L${x} ${z.y + 3.5}Z"/>`;
  };
  const mid = at(middle);
  wires.setAttribute("width", b.width);
  wires.setAttribute("height", b.height);
  wires.innerHTML = [...left.querySelectorAll(".lt-n")].map((el) => line(at(el), mid, el)).join("") +
    [...right.querySelectorAll(".lt-n")].map((el) => line(mid, at(el), el)).join("");
  frame.scrollLeft = Math.max(0, (box.scrollWidth - frame.clientWidth) / 2);
}

const walk = box.closest("[data-walk]");
walk.querySelector("[data-walk-still]").hidden = true;
walk.querySelector("[data-walk-key]").hidden = true;
frame.hidden = false;
lines();
new ResizeObserver(lines).observe(box);
})();
