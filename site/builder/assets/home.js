(function () {
"use strict";

try { sessionStorage.setItem("probe.home.entered", "1"); } catch (e) { }

const now = new Date();
const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
const until = (iso) => Math.round((Date.parse(iso) - today) / 864e5);
const still = Probe.calm.matches;

const box = document.querySelector("[data-events]");
if (box) {
  box.querySelectorAll(".hm-ev").forEach((ev) => {
    ev.hidden = until(ev.dataset.end) < 0;
    const n = until(ev.dataset.start);
    ev.querySelector("[data-dday]").textContent = n <= 0 ? "진행 중" : `D-${n}`;
    ev.classList.toggle("is-near", n <= Number(box.dataset.near));
  });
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
  box.hidden = !pads;
}

function playAxes() {
  const list = document.querySelector(".hm-pl");
  if (!list || still) return;
  const icons = [...list.querySelectorAll(".hm-pchip .chip")];
  const TAKE = 3200;  // the scene length in `pillar-p<n>.svg`
  const PACE = 3000, REST = 1000;
  let on = null, off = 0, turn = 0, inView = false, held = false, next = 0;

  // A browser never rewinds an image it already holds: each take needs a new URL; `#go` starts it.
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
    if (on?.icon === icon) return;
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
    } catch (e) { if (on === take) stop(); }
  }
  function wait(ms) { clearTimeout(next); next = setTimeout(step, ms); }
  function step() {
    if (!inView || held) return;
    const card = document.querySelector(".axp:not([hidden])");
    if (!document.hidden && !card) { play(icons[turn]); turn = (turn + 1) % icons.length; }
    wait(PACE);
  }

  // A tap reports a pointerenter with no leave after it.
  const hover = (icon, on) => (e) => {
    if (e.pointerType !== "mouse") return;
    held = on;
    if (on) play(icon); else wait(PACE);
  };
  icons.forEach((icon) => {
    icon.addEventListener("pointerenter", hover(icon, true));
    icon.addEventListener("pointerleave", hover(icon, false));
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

function squash() {
  mark.classList.remove("w-on");
  void mark.getBoundingClientRect();
  mark.classList.add("w-on");
}

function dress() {
  const within = (iso, from, to) => until(iso) >= from && until(iso) <= to;
  const hour = now.getHours();
  const due = [...document.querySelectorAll(".hm-ev.deadline:not([hidden])")]
    .find((ev) => within(ev.dataset.start, 0, 3));

  function news(key, value, first) {
    if (!value) return {};
    let kept = null;
    try { kept = localStorage.getItem(key); } catch (e) { }
    const keep = () => Probe.store(key, value);
    if (kept === null) keep();
    return { fresh: kept === null ? first : kept !== value, keep };
  }
  const run = news("probe.home.run.v1", host.dataset.run, within(host.dataset.run, -1, 0));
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

const stage = document.querySelector("[data-intro]");
const first = !document.documentElement.classList.contains("hm-entered");
if (stage && first && !still && !document.hidden) intro();
else { if (stage) stage.hidden = true; dress(); playAxes(); }

function intro() {
  const home = mark.parentNode;
  const skip = stage.querySelector(".hm-in-skip");
  const lanes = stage.querySelectorAll(".hm-in-lane");
  const hits = [...stage.querySelectorAll(".hm-in-hit")];
  const timers = [];
  const at = (ms, fn) => timers.push(setTimeout(fn, ms));
  let over = false;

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

  // The lane's content is drawn twice, so one animation period covers half its width.
  const narrow = innerWidth < 680;
  const spots = {
    distinguish: {}, adapt: {}, fade: {},
    analysis: { 1: [50, 64] },
    compare: narrow ? { 1: [27, 62], 2: [73, 62], 3: [50, 80] } : { 1: [22, 64], 2: [50, 64], 3: [78, 64] },
    idea: narrow ? { 1: [27, 80], 2: [73, 80], 3: [50, 87] } : { 1: [20, 66], 2: [50, 84], 3: [80, 66] },
  };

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
      put(h, `${spot[0]}%`, `${spot[1]}%`, pick(p === "idea" ? .9 : 1.3), "1");
    });
    if (p === "idea") wire();
    if (p === "distinguish") fight();
  }

  const art = stage.querySelector(".hm-in-art");
  const idea = stage.querySelector(".hm-in-idea");
  const wires = stage.querySelector(".hm-in-wires");
  const run = (el, frames, ms = 5000) => el.animate(frames, { duration: ms, fill: "both" });
  function stand(i) {
    const row = hits[i].querySelector(".hm-in-row");
    const [x, y] = spots.idea[i];
    return { x: x / 100 * innerWidth - hits[i].offsetWidth / 2, w: row.offsetWidth, y: y / 100 * innerHeight };
  }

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
    // 4600 ms and these offsets follow the `in-glow` animation in home.css.
    const rubs = wires.querySelectorAll(".rub"), tries = wires.querySelectorAll(".try");
    [[.22, .52], [.22, .38], [.38, .52]].forEach((starts, k) => {
      const steps = [[0, 101, 0]];
      starts.forEach((t) => steps.push([t, 101, 0], [t + .005, 98, 1], [t + .06, 0, 1], [t + .09, 0, 1], [t + .12, 0, 0], [t + .121, 101, 0]));
      steps.push([1, 101, 0]);
      run(rubs[k], steps.map(([offset, strokeDashoffset]) => ({ offset, strokeDashoffset })), 4600);
      run(tries[k], steps.map(([offset, , opacity]) => ({ offset, opacity })), 4600);
    });
  }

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
    const blows = [[.29, .45, 0, 2], [.44, .55, 0, 3], [HIT, 1.3, X * .15, 9]];
    run(pow, [{ offset: 0, opacity: 0 }, ...blows.flatMap(([t, big, x]) => [
      { offset: t - .001, opacity: 0, scale: .2, rotate: "0deg", translate: to(x) }, { offset: t, opacity: 1, scale: .5 * big, translate: to(x) },
      { offset: t + .03, opacity: 1, scale: 1.15 * big, rotate: "12deg", translate: to(x) },
      { offset: t + .09, opacity: 0, scale: 1.35 * big, rotate: "20deg", translate: to(x) }]), { offset: 1, opacity: 0 }]);
    run(art, [{ offset: 0, translate: "0 0" }, ...blows.flatMap(([t, , , n]) => [
      { offset: t, translate: "0 0" }, { offset: t + .01, translate: to(n, -n / 2) }, { offset: t + .025, translate: to(-n, n / 2) },
      { offset: t + .04, translate: to(n / 2) }, { offset: t + .055, translate: "0 0" }]), { offset: 1, translate: "0 0" }]);
  }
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
  ["analysis", "compare", "idea", "distinguish", "adapt", "fade"].forEach((p, i) =>
    at(6000 + 5000 * i, () => phase(p)));
  at(32000, done);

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
