(function () {
"use strict";

const pupils = document.querySelectorAll(".probe-mark .pupil");
if (!matchMedia("(pointer: fine)").matches || Probe.calm.matches) return;

let frame = null;
addEventListener("pointermove", (e) => {
  frame = frame || requestAnimationFrame(() => {
    frame = null;
    pupils.forEach((pupil) => {
      const box = pupil.ownerSVGElement.getBoundingClientRect();
      if (!box.width) return;
      const dx = e.clientX - (box.left + box.width / 2);
      const dy = e.clientY - (box.top + box.height / 2);
      const d = Math.hypot(dx, dy) || 1;
      // viewBox units: these caps keep the pupil (r 6.4) inside its eye (r 11.7) in components.mark().
      const k = Math.min(d / 220, 1);
      pupil.style.translate = `${(dx / d * 4.5 * k).toFixed(2)}px ${(dy / d * 3.5 * k).toFixed(2)}px`;
    });
  });
}, { passive: true });
})();
