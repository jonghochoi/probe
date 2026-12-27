// Classic script sharing `window.ProbeMatch`: must load before filter.js and palette.js.

(function () {
"use strict";

// Must match `corpus.compact` in the build; `·` is the haystack's fragment barrier, so queries drop it.
const DROP = /[^0-9a-z가-힣ㄱ-ㅎㅏ-ㅣ]+/g;

function compact(s) {
  return s.toLowerCase().normalize("NFC").replace(DROP, "");
}

// Longest first, so "으로" never loses to "로".
const PARTICLES = [
  "으로부터", "로부터", "에서는", "에게서", "이라는", "으로는", "까지", "부터",
  "처럼", "보다", "에서", "에게", "한테", "이나", "으로", "라는", "라고", "이란",
  "은", "는", "이", "가", "을", "를", "의", "에", "와", "과", "로", "도", "만", "랑",
].sort((a, b) => b.length - a.length);

function bare(term) {
  const tail = PARTICLES.find((p) => term.length > p.length + 1 && term.endsWith(p)) || "";
  return term.slice(0, term.length - tail.length);
}

function parse(q) {
  return q.split(/\s+/).map(compact).filter(Boolean).map((t) => ({ t, b: bare(t) }));
}

function inFragment(fragment, term) {
  return fragment.includes(term.t) || fragment.includes(term.b);
}

window.ProbeMatch = { compact, parse, inFragment };
})();
