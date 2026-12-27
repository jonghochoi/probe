(function () {
"use strict";

const places = document.querySelectorAll("[data-paper]");

const frames = [...document.querySelectorAll("[data-figs]")].map((box) => {
  const tabs = [...box.querySelectorAll("[data-figs-tab]")];
  box.querySelector(".figs-tabs").hidden = false;
  box.classList.add("is-live");
  function show(id) {
    if (!tabs.some((t) => t.dataset.figsTab === id)) return;
    tabs.forEach((t) => t.setAttribute("aria-selected", t.dataset.figsTab === id));
    box.querySelectorAll("[data-figs-panel]").forEach((p) => { p.hidden = p.dataset.figsPanel !== id; });
  }
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => show(t.dataset.figsTab));
    t.addEventListener("keydown", (e) => {
      const by = { ArrowRight: 1, ArrowLeft: tabs.length - 1 }[e.key];
      if (!by) return;
      const next = tabs[(i + by) % tabs.length];
      show(next.dataset.figsTab);
      next.focus();
    });
  });
  show(tabs[0].dataset.figsTab);
  return show;
});

function light(id) {
  places.forEach((el) => el.classList.toggle("is-dim", !!id && el.dataset.paper !== id));
}

places.forEach((el) => {
  const id = el.dataset.paper;
  const on = () => {
    light(id);
    if (el.classList.contains("cmp-card")) frames.forEach((show) => show(id));
  };
  const off = () => light("");
  el.addEventListener("mouseenter", on);
  el.addEventListener("mouseleave", off);
  el.addEventListener("focusin", on);
  el.addEventListener("focusout", off);
});
})();
