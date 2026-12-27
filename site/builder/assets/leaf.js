(function () {
"use strict";

const STIFF = 15;

window.ProbeLeaf = function ({ box, scroller, side, step, size, place, draw, reach }) {
  let target = 0;
  let places = [], speeds = [];
  let then = 0, frame = 0, rest = 0, held = false;
  const fit = (i) => Math.max(0, Math.min(size() - 1, i));

  function put(at) {
    places = Array.from({ length: size() }, (_, i) => place(i, at));
    speeds = places.map((p) => p.map(() => 0));
    draw(places);
  }

  function glide(now) {
    const dt = Math.min(.05, (now - then) / 1000), e = Math.exp(-STIFF * dt);
    then = now;
    let done = true;
    places.forEach((p, i) => {
      const to = place(i, target), speed = speeds[i];
      p.forEach((v, j) => {
        const x = v - to[j], c = speed[j] + STIFF * x;
        if (Math.abs(x) < .001 && Math.abs(speed[j]) < .01) { p[j] = to[j]; speed[j] = 0; return; }
        p[j] = to[j] + (x + c * dt) * e;
        speed[j] = (speed[j] - STIFF * c * dt) * e;
        done = false;
      });
    });
    draw(places);
    frame = done ? 0 : requestAnimationFrame(glide);
    box.classList.toggle("is-moving", !done);
  }

  function steer(to) {
    const from = Math.round(target), far = reach();
    target = to;
    if (Probe.calm.matches) { put(to); return; }
    if (Math.abs(to - from) > far) put(to - Math.sign(to - from) * far);
    if (!frame) { then = performance.now(); frame = requestAnimationFrame(glide); }
  }

  function go(i) {
    const to = fit(i);
    scroller[side] = to * step();
    steer(to);
  }

  function settle() {
    clearTimeout(rest);
    rest = setTimeout(() => { if (!held) go(Math.round(target)); }, 140);
  }
  scroller.addEventListener("scroll", () => { steer(fit(scroller[side] / step())); settle(); }, { passive: true });
  scroller.addEventListener("touchstart", () => { held = true; }, { passive: true });
  ["touchend", "touchcancel"].forEach((t) => scroller.addEventListener(t, () => {
    held = false;
    settle();
  }, { passive: true }));

  return {
    go,
    front: () => Math.round(target),
    stand(i = Math.round(scroller[side] / step())) {
      target = fit(i);
      scroller[side] = target * step();
      put(target);
    },
  };
};
})();
