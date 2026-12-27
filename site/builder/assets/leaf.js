/* Leafing — what 비교's drawer and 탐색's deck move by.
 *
 * A native scroller, one card to `step`, says where the reader is going; each
 * card then glides from where it is to its place there, on one critically
 * damped spring. So a wheel, a finger, a key and a press on a card are all one
 * thing, a wheel notch — which arrives as one jump of the scroll — is still a
 * movement, and a press on a card far off is a single move rather than a trip
 * through every card between.
 *
 *   ProbeLeaf({ box,       // takes `is-moving` while anything glides
 *               scroller, side,       // `scrollTop` or `scrollLeft`
 *               step, size,           // px to a card; how many cards
 *               place(i, at),         // card `i`'s numbers with `at` open
 *               draw(places),         // puts them on the page
 *               reach })              // the furthest a glide starts from
 */
(function () {
"use strict";

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const STIFF = 15;   // per second; a turn takes about a third of one

window.ProbeLeaf = function ({ box, scroller, side, step, size, place, draw, reach }) {
  let target = 0;    // where the scroll says to be, in cards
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
    if (calm.matches) { put(to); return; }
    // Past everything in sight only the last stretch is glided.
    if (Math.abs(to - from) > far) put(to - Math.sign(to - from) * far);
    if (!frame) { then = performance.now(); frame = requestAnimationFrame(glide); }
  }

  function go(i) {
    const to = fit(i);
    scroller[side] = to * step();
    steer(to);
  }

  // Left between two cards it settles on the nearer — after a pause, so it
  // never fights a wheel or a finger that is still going.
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
    /* The card open, or about to be. */
    front: () => Math.round(target),
    /* Stand at card `i` — or where the scroll already is — with no glide. */
    stand(i = Math.round(scroller[side] / step())) {
      target = fit(i);
      scroller[side] = target * step();
      put(target);
    },
  };
};
})();
