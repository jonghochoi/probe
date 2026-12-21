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
 * index, reads, compares, finds an idea, squares it up against the papers
 * it compared and turns a rewrite into slides in about thirty-two seconds, then
 * lands in its row and is dressed as above.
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
  });
  if (!left) box.hidden = true;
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
else { if (stage) stage.hidden = true; dress(); }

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
  const PICK = "left 1.3s cubic-bezier(.65,0,.35,1), top 1.3s cubic-bezier(.65,0,.35,1), opacity .6s ease";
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
    idea: narrow ? { 1: [26, 80], 2: [50, 90], 3: [74, 80] } : { 1: [20, 64], 2: [50, 82], 3: [80, 64] },
  };
  spots.distinguish = spots.idea;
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
      h.classList.toggle("cmp", p !== "analysis" && !!spot);
      if (!spot) { h.style.opacity = "0"; return; }
      h.classList.add("pick");
      put(h, `${spot[0]}%`, `${spot[1]}%`, PICK, p === "idea" || p === "distinguish" ? ".45" : "1");
    });
  }
  // A scouted id lights where it is, and the eyes go to it.
  function light(h) {
    h.classList.add("seen");
    h.style.opacity = "1";
    const a = h.firstElementChild.getBoundingClientRect();
    const m = mark.getBoundingClientRect();
    const clamp = (v) => Math.max(-1, Math.min(1, v));
    mark.style.setProperty("--in-px", `${(clamp((a.left + a.width / 2 - m.left - m.width / 2) / (innerWidth * .3)) * 4.5).toFixed(2)}px`);
    mark.style.setProperty("--in-py", `${(clamp((a.top + a.height / 2 - m.top - m.height / 2) / (innerHeight * .4)) * 4).toFixed(2)}px`);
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
    }, 600);
  }
  function onKey(e) { if (e.key === "Escape") done(); }
  function onHide() { if (document.hidden) done(); }
  stage.addEventListener("click", done);
  document.addEventListener("keydown", onKey);
  document.addEventListener("visibilitychange", onHide);
}
})();
