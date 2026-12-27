/* 첫 화면 — the schedule against the reader's own date, and what the mascot
 * wears.
 *
 * The build prints each date's countdown as of the day it ran, and a page
 * can sit deployed for days after that. This counts again from today, drops
 * what has ended since, and drops the whole group once nothing is left. With
 * no script the build's own count stands.
 *
 * The mascot reads the same day. One costume answers the first thing that
 * holds, in this order: a followed deadline three days out or nearer, a
 * scouting run this browser has not yet been shown, the reader's hour
 * between 23 and 6, a rewrite or comparison this browser has not yet
 * celebrated. When none holds it has nothing to report, and walks the six
 * tracks' costumes instead, one every few seconds, each with that track's
 * newest line — or, for a private track, the command that runs it, since
 * nothing it makes is published. A reader who asked for less motion gets the costume and no
 * walk. With no script it stays the plain mark saying where to start.
 *
 * Both news costumes are counted per browser, because the corpus grows
 * almost daily and runs land twice a week, so anything "from today or
 * yesterday" would be on most visits. What the costume was worn for is kept
 * once it has shown — the run's date (`data-run`) under `probe.home.run.v1`,
 * the newest piece's path (`data-new-key`) under `probe.home.seen.v1`. A
 * browser with nothing kept yet is shown only a run from today or yesterday
 * and a piece from today, and keeps the current value either way so the
 * next one counts from there. A costume that outranks a news costume leaves
 * its value unkept, so the news waits for a quieter visit rather than being
 * spent behind a deadline.
 *
 * The first visit in a session opens on the intro, a screen of its own over
 * this one: the mark is lent to it as the wordmark's O, scouts the drifting
 * index, reads, compares, ties the compared papers into an idea, squares it
 * up against one of them and turns a rewrite into slides in about
 * thirty-two seconds, then lands in its row and is dressed as above.
 *
 * The axis icons move one at a time, in a round that opens on P0 the first
 * time their list is in view, never under the intro. An icon under the
 * pointer plays its scene at once, and the round waits until the pointer
 * leaves. With no script, or for a reader who asked for less motion, they
 * stay still.
 *
 * The first screen settles in as it opens once a session; this marks the
 * session (`probe.home.entered`, sessionStorage) so the head's boot script
 * opens it still on the next visit.
 */
(function () {
"use strict";

try { sessionStorage.setItem("probe.home.entered", "1"); } catch (e) { /* every visit animates */ }

const pad = (n) => String(n).padStart(2, "0");
const now = new Date();
const today = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
const day = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10));
const until = (iso) => Math.round((day(iso) - day(today)) / 864e5);

const box = document.querySelector("[data-events]");
if (box) {
  let left = 0;
  box.querySelectorAll(".hm-ev").forEach((ev) => {
    if (ev.dataset.end < today) { ev.hidden = true; return; }
    left++;
    const n = until(ev.dataset.start);
    const dd = ev.querySelector("[data-dday]");
    if (dd) dd.textContent = n <= 0 ? "진행 중" : `D-${n}`;
    ev.classList.toggle("is-near", n <= Number(box.dataset.near));
  });
  // A dropped row leaves its place to the first one folded under the month, and
  // a month with none left to the next month printed after it.
  let pads = 0;
  box.querySelectorAll(".hm-pad").forEach((pad) => {
    const more = pad.querySelector(".hm-more");
    const live = [...pad.querySelectorAll(".hm-ev:not([hidden])")];
    if (more) {
      live.slice(0, Number(box.dataset.rows)).forEach((ev) => pad.insertBefore(ev, more));
      const rest = live.length - Number(box.dataset.rows);
      if (rest > 0) more.querySelector("[data-more]").textContent = rest;
      else more.remove();
    }
    pad.hidden = !live.length || pads >= Number(box.dataset.pads);
    if (!pad.hidden) pads++;
  });
  if (!left) box.hidden = true;
}

function playAxes() {
  const list = document.querySelector(".hm-pl");
  if (!list || still) return;
  const icons = [].slice.call(list.querySelectorAll(".hm-pchip .chip"));
  const TAKE = 3200;  // the length of a scene in `pillar-p<n>.svg`
  const PACE = 3000, REST = 1000;
  let on = null, off = 0, turn = 0, inView = false, held = false, next = 0;

  // The drawing behind each icon, fetched once. A browser keeps one document
  // per image address and never rewinds it, so every take is given an address
  // of its own; `#go` is what sets the file moving.
  const files = new Map();
  function file(icon) {
    if (!files.has(icon)) {
      const [, url] = getComputedStyle(icon, "::before").backgroundImage.match(/url\("?(.*?)"?\)/) || [];
      files.set(icon, fetch(url).then((r) => (r.ok ? r.blob() : Promise.reject(r.status))));
    }
    return files.get(icon);
  }
  function stop() {
    clearTimeout(off);
    if (!on) return;
    on.icon.style.removeProperty("--pic");
    if (on.url) URL.revokeObjectURL(on.url);
    on = null;
  }
  async function play(icon) {
    if (on && on.icon === icon) return;
    stop();
    const take = on = { icon, url: "" };
    try {
      const drawing = await file(icon);
      if (on !== take) return;
      take.url = URL.createObjectURL(new Blob([drawing], { type: "image/svg+xml" }));
      const ready = new Image();
      ready.src = `${take.url}#go`;
      await ready.decode();
      if (on !== take) return;
      icon.style.setProperty("--pic", `url("${take.url}#go")`);
      off = setTimeout(stop, TAKE);
    } catch (e) { if (on === take) stop(); /* it stays still */ }
  }
  function wait(ms) { clearTimeout(next); next = setTimeout(step, ms); }
  function step() {
    if (!inView || held) return;
    // An open axis card plays its own icon, so the round waits under it.
    const card = document.querySelector(".axp:not([hidden])");
    if (!document.hidden && !card) { play(icons[turn]); turn = (turn + 1) % icons.length; }
    wait(PACE);
  }

  // A tap also reports a pointer, and no leave after it: only a mouse holds.
  icons.forEach((icon) => {
    icon.addEventListener("pointerenter", (e) => {
      if (e.pointerType !== "mouse") return;
      held = true;
      play(icon);
    });
    icon.addEventListener("pointerleave", (e) => {
      if (e.pointerType !== "mouse") return;
      held = false;
      wait(PACE);
    });
  });
  new IntersectionObserver((entries) => {
    const was = inView;
    inView = entries[entries.length - 1].isIntersecting;
    if (inView && !was) wait(REST);
  }, { threshold: .3 }).observe(list);
}

const host = document.querySelector("[data-mascot]");
const mark = host && host.querySelector(".probe-mark");
if (!mark) return;
const bubble = host.querySelector(".hm-bubble");
const lines = {};
host.querySelectorAll("[data-say]").forEach((s) => { lines[s.dataset.say] = s; });
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

function wear(costume, line, swap) {
  const show = () => {
    Object.keys(lines).forEach((k) => { lines[k].hidden = k !== line; });
    bubble.classList.remove("is-swap");
  };
  mark.dataset.w = costume;
  if (!swap || still) { show(); return; }
  squash();
  bubble.classList.add("is-swap");
  setTimeout(show, 200);
}

// A costume goes on with a squash, so the change reads as the mark's own.
function squash() {
  mark.classList.remove("w-on");
  void mark.getBoundingClientRect();
  mark.classList.add("w-on");
}

// What the mark wears for the reader's day — the first thing that holds.
function dress() {
  const recent = (iso) => iso && until(iso) >= -1 && until(iso) <= 0;
  const hour = now.getHours();
  const due = [].slice.call(document.querySelectorAll(".hm-ev.deadline:not([hidden])"))
    .find((ev) => until(ev.dataset.start) >= 0 && until(ev.dataset.start) <= 3);

  // News this browser has not been shown: `first` decides it while nothing
  // is kept yet, and `keep()` marks it shown.
  function news(store, value, first) {
    if (!value) return { fresh: false, keep() {} };
    let kept = null;
    try { kept = localStorage.getItem(store); } catch (e) { /* no storage: `first` decides */ }
    const keep = () => { try { localStorage.setItem(store, value); } catch (e) { /* nothing kept */ } };
    if (kept === null) keep();
    return { fresh: kept === null ? first : kept !== value, keep };
  }
  const run = news("probe.home.run.v1", host.dataset.run, recent(host.dataset.run));
  const piece = news("probe.home.seen.v1", host.dataset.newKey, until(host.dataset.new) === 0);

  if (due && lines.deadline) {
    const n = until(due.dataset.start);
    lines.deadline.querySelector("[data-dl-name]").textContent = due.querySelector("b").textContent;
    lines.deadline.querySelector("[data-dl-n]").textContent = n ? `D-${n}` : "오늘";
    wear("deadline", "deadline");
  } else if (run.fresh && lines.run) {
    wear("scout", "run");
    run.keep();
  } else if ((hour >= 23 || hour < 6) && lines.night) {
    wear("sleep", "night");
  } else if (piece.fresh && lines.new) {
    wear("party", "new");
    piece.keep();
  } else if (!still) {
    // Nothing to report: walk the tracks, the plain mark first.
    const walk = [["", "base"], ["scout", "scout"], ["analysis", "analysis"],
                  ["compare", "compare"], ["idea", "idea"],
                  ["distinguish", "distinguish"], ["adapt", "adapt"]].filter(([, l]) => lines[l]);
    let i = 0;
    setInterval(() => {
      if (document.hidden) return;
      i = (i + 1) % walk.length;
      wear(walk[i][0], walk[i][1], true);
    }, 6000);
  }
}

// The intro (`home.css`, `pages._intro`): the mark is lent to the screen
// and lands in its row before `dress()` picks the day's costume. Only on
// the first visit in a session, in a tab the reader is looking at; the skip
// button, a click on the screen, Escape or leaving the tab ends it at once.
const stage = document.querySelector("[data-intro]");
const first = !document.documentElement.classList.contains("hm-entered");
if (stage && first && !still && !document.hidden) intro();
else { if (stage) stage.hidden = true; dress(); playAxes(); }

function intro() {
  const home = mark.parentNode;
  const skip = stage.querySelector(".hm-in-skip");
  const lanes = stage.querySelectorAll(".hm-in-lane");
  const hits = [].slice.call(stage.querySelectorAll(".hm-in-hit"));
  const timers = [];
  const at = (ms, fn) => timers.push(setTimeout(fn, ms));
  let over = false;

  // An id rides its lane at the lane's own pace — half its width (the row
  // is drawn twice) per period — for as long as the intro can last.
  const RIDE = 33;
  const pick = (s) => `left ${s}s cubic-bezier(.65,0,.35,1), top ${s}s cubic-bezier(.65,0,.35,1), opacity .6s ease`;
  const lane = (h) => lanes[+h.dataset.lane];
  const pace = (h) => lane(h).scrollWidth / 2 / parseFloat(getComputedStyle(lane(h)).animationDuration);
  const put = (h, left, top, move, o) => {
    h.style.transition = move;
    if (left) h.style.left = left;
    if (top) h.style.top = top;
    h.style.opacity = o;
  };
  hits.forEach((h) => put(h, `${h.dataset.x}%`, `calc(${lane(h).style.getPropertyValue("--top")} + 9px)`, "none", ".7"));
  void stage.offsetWidth;
  hits.forEach((h) => put(h, `calc(${h.dataset.x}% - ${(pace(h) * RIDE).toFixed(1)}px)`, "",
                          `left ${RIDE}s linear, opacity .8s ease`, ".7"));

  // Where the read and compared ids are set down, by phase and hit.
  const narrow = innerWidth < 680;
  const spots = {
    analysis: { 1: [50, 64] },
    compare: narrow ? { 1: [27, 62], 2: [73, 62], 3: [50, 80] } : { 1: [22, 64], 2: [50, 64], 3: [78, 64] },
    idea: narrow ? { 1: [27, 80], 2: [73, 80], 3: [50, 87] } : { 1: [20, 66], 2: [50, 84], 3: [80, 66] },
  };
  spots.distinguish = {};
  spots.adapt = {};
  spots.fade = {};

  function phase(p) {
    stage.dataset.p = p;
    mark.dataset.w = p === "fade" ? "" : p;
    squash();
    if (p === "scout") return;
    hits.forEach((h, i) => {
      const spot = spots[p][i];
      h.classList.add("seen");
      h.classList.toggle("read", p === "analysis" && !!spot);
      h.classList.toggle("cmp", p === "compare");
      if (!spot) { h.style.opacity = "0"; return; }
      h.classList.add("pick");
      // Under the idea they are in place before the bulb's first flicker.
      put(h, `${spot[0]}%`, `${spot[1]}%`, pick(p === "idea" ? .9 : 1.3), "1");
    });
    if (p === "idea") wire();
    if (p === "distinguish") fight();
  }

  const art = stage.querySelector(".hm-in-art");
  const idea = stage.querySelector(".hm-in-idea");
  const wires = stage.querySelector(".hm-in-wires");
  const run = (el, frames, ms = 5000) => el.animate(frames, { duration: ms, fill: "both" });
  // Where a hit's row stands under the idea: its left edge, width and line.
  function stand(i) {
    const row = hits[i].querySelector(".hm-in-row");
    const [x, y] = spots.idea[i];
    return { x: x / 100 * innerWidth - hits[i].offsetWidth / 2, w: row.offsetWidth, y: y / 100 * innerHeight };
  }

  // The lines from the three papers to the idea. A dashed one is uncovered
  // by its mask, since its own dashes are taken; `home.css` draws the solid.
  function wire() {
    const cx = innerWidth / 2, cy = idea.offsetTop;
    const cw = idea.offsetWidth / 2, ch = idea.offsetHeight / 2;
    wires.innerHTML = [1, 2, 3].map((i) => {
      const s = stand(i);
      let d;
      if (narrow || i === 2) {
        const x = s.x + s.w / 2, to = cx + (narrow ? [-.6, .6, 0][i - 1] * cw : 0);
        d = `M${x} ${s.y - 18} C${x} ${s.y - 50} ${to} ${cy + ch + 44} ${to} ${cy + ch + 3}`;
      } else {
        const side = i === 1 ? -1 : 1, x = i === 1 ? s.x + s.w + 12 : s.x - 12;
        d = `M${x} ${s.y} C${x - side * 90} ${s.y} ${cx + side * (cw + 90)} ${cy} ${cx + side * (cw + 3)} ${cy}`;
      }
      return `<mask id="in-rub${i}" maskUnits="userSpaceOnUse" x="0" y="0" width="${innerWidth}" height="${innerHeight}">`
        + `<path class="rub" pathLength="100" d="${d}"/></mask><g mask="url(#in-rub${i})"><path class="try" d="${d}"/></g>`
        + `<path class="tie" pathLength="100" d="${d}"/>`;
    }).join("");
    // The pairs 1+2, 2+3 and 1+3, on the bulb's flickers (`in-glow`).
    const rubs = wires.querySelectorAll(".rub"), tries = wires.querySelectorAll(".try");
    [[.22, .52], [.22, .38], [.38, .52]].forEach((starts, k) => {
      const steps = [[0, 101, 0]];
      starts.forEach((t) => steps.push([t, 101, 0], [t + .005, 98, 1], [t + .06, 0, 1], [t + .09, 0, 1], [t + .12, 0, 0], [t + .121, 101, 0]));
      steps.push([1, 101, 0]);
      run(rubs[k], steps.map(([offset, strokeDashoffset]) => ({ offset, strokeDashoffset })), 4600);
      run(tries[k], steps.map(([offset, , opacity]) => ({ offset, opacity })), 4600);
    });
  }

  // One bout: the idea and the paper on its right walk up, stare, feint
  // twice, and the blow lands with the mark's own uppercut, 69 % in.
  function fight() {
    const foe = stage.querySelector(".hm-in-foe"), vs = stage.querySelector(".hm-in-vs"), pow = stage.querySelector(".hm-in-pow");
    const i = narrow ? 2 : 3, from = stand(i);
    foe.firstElementChild.textContent = hits[i].querySelector(".hm-in-id").textContent;
    const y = innerHeight * (narrow ? .65 : .67), dy = y - idea.offsetTop;
    const X = narrow ? innerWidth * .25 : 190, near = X * .42;
    [foe, vs, pow].forEach((el) => { el.style.top = `${y}px`; });
    const HIT = .69, IN = "cubic-bezier(.5,0,.9,.4)", OUT = "cubic-bezier(.1,.7,.3,1)", SOFT = "cubic-bezier(.65,0,.35,1)";
    const to = (x, z = 0) => `${x}px ${z}px`;

    run(wires, [{ opacity: 1 }, { opacity: 0 }], 350);
    run(idea, [
      { offset: 0, translate: to(0), easing: SOFT }, { offset: .15, translate: to(-X, dy) },
      { offset: .25, translate: to(-X, dy), easing: IN }, { offset: .29, translate: to(-near, dy), easing: OUT }, { offset: .36, translate: to(-X, dy) },
      { offset: .4, translate: to(-X, dy), easing: IN }, { offset: .44, translate: to(-near, dy), easing: OUT },
      { offset: .5, translate: to(-X, dy), rotate: "0deg", scale: 1, easing: OUT },
      { offset: .63, translate: to(-X * 1.16, dy), rotate: "-9deg", scale: .94, easing: IN },
      { offset: HIT, translate: to(-near * .5, dy), rotate: "5deg", scale: 1.2, easing: OUT },
      { offset: .84, translate: to(0, dy), rotate: "0deg", scale: 1.3 }, { offset: 1, translate: to(0, dy), rotate: "0deg", scale: 1.25 },
    ]);
    const start = to(from.x + from.w / 2 - innerWidth / 2, from.y - y), gone = to(innerWidth / 2 + 160, -innerHeight * .42);
    run(foe, [
      { offset: 0, opacity: 0, translate: start }, { offset: .04, opacity: 1, translate: start, easing: SOFT }, { offset: .17, opacity: 1, translate: to(X) },
      { offset: .25, translate: to(X), easing: IN }, { offset: .29, translate: to(near), easing: OUT }, { offset: .36, translate: to(X) },
      { offset: .4, translate: to(X), easing: IN }, { offset: .44, translate: to(near), easing: OUT },
      { offset: .5, translate: to(X), rotate: "0deg", easing: OUT }, { offset: .63, translate: to(X * 1.1), rotate: "6deg", easing: IN },
      { offset: HIT, opacity: 1, translate: to(near * 1.1), rotate: "0deg", easing: "cubic-bezier(.2,.6,.5,1)" },
      { offset: .93, opacity: 1, translate: gone, rotate: "620deg" }, { offset: 1, opacity: 0, translate: gone, rotate: "620deg" },
    ]);
    run(vs, [{ offset: 0, opacity: 0 }, { offset: .15, opacity: 0, scale: .5 }, { offset: .19, opacity: 1, scale: 1 },
             { offset: .26, opacity: 1 }, { offset: .28, opacity: 0 }, { offset: 1, opacity: 0 }]);
    // Each contact, by when it lands, the burst's size and place, and the shake.
    const blows = [[.29, .45, 0, 2], [.44, .55, 0, 3], [HIT, 1.3, X * .15, 9]];
    run(pow, [{ offset: 0, opacity: 0 }, ...blows.flatMap(([t, big, x]) => [
      { offset: t - .001, opacity: 0, scale: .2, rotate: "0deg", translate: to(x) }, { offset: t, opacity: 1, scale: .5 * big, translate: to(x) },
      { offset: t + .03, opacity: 1, scale: 1.15 * big, rotate: "12deg", translate: to(x) },
      { offset: t + .09, opacity: 0, scale: 1.35 * big, rotate: "20deg", translate: to(x) }]), { offset: 1, opacity: 0 }]);
    run(art, [{ offset: 0, translate: "0 0" }, ...blows.flatMap(([t, , , n]) => [
      { offset: t, translate: "0 0" }, { offset: t + .01, translate: to(n, -n / 2) }, { offset: t + .025, translate: to(-n, n / 2) },
      { offset: t + .04, translate: to(n / 2) }, { offset: t + .055, translate: "0 0" }]), { offset: 1, translate: "0 0" }]);
  }
  // A scouted id lights where it is, and the eyes go to it.
  function light(h) {
    h.classList.add("seen");
    h.style.opacity = "1";
    const a = h.firstElementChild.getBoundingClientRect();
    const m = mark.getBoundingClientRect();
    const clamp = (v) => Math.max(-1, Math.min(1, v));
    mark.style.setProperty("--in-px", `${(clamp((a.left + a.width / 2 - m.left - m.width / 2) / (innerWidth * .3)) * 4).toFixed(2)}px`);
    mark.style.setProperty("--in-py", `${(clamp((a.top + a.height / 2 - m.top - m.height / 2) / (innerHeight * .4)) * 3.3).toFixed(2)}px`);
  }

  stage.querySelector(".hm-in-mk").appendChild(mark);
  mark.dataset.w = "";
  stage.classList.add("is-live");
  document.documentElement.classList.add("in-lock");
  skip.focus({ preventScroll: true });
  at(1000, () => phase("scout"));
  [1700, 2500, 3300, 4100, 4600].forEach((ms, i) => at(ms, () => light(hits[i])));
  at(6000, () => phase("analysis"));
  at(11000, () => phase("compare"));
  at(16000, () => phase("idea"));
  at(21000, () => phase("distinguish"));
  at(26000, () => phase("adapt"));
  at(31000, () => phase("fade"));
  at(32000, done);

  // The screen fades first and the mark moves home once it is out of sight,
  // so the wordmark never shows without its O.
  function done() {
    if (over) return;
    over = true;
    timers.forEach(clearTimeout);
    document.removeEventListener("keydown", onKey);
    document.removeEventListener("visibilitychange", onHide);
    if (document.activeElement === skip) skip.blur();
    stage.classList.add("is-done");
    setTimeout(() => {
      stage.hidden = true;
      document.documentElement.classList.remove("in-lock");
      mark.style.removeProperty("--in-px");
      mark.style.removeProperty("--in-py");
      home.appendChild(mark);
      mark.dataset.w = "";
      dress();
      squash();
      playAxes();
    }, 600);
  }
  function onKey(e) { if (e.key === "Escape") done(); }
  function onHide() { if (document.hidden) done(); }
  stage.addEventListener("click", done);
  document.addEventListener("keydown", onKey);
  document.addEventListener("visibilitychange", onHide);
}
})();
