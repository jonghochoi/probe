(function () {
"use strict";

const { load, store, headLabel } = Probe;
const KEY = (id) => `probe.memo.v1.${id}`;
const INDEX_KEY = "probe.memo.index.v1";
const DEBOUNCE_MS = 800;
const UNDO_MS = 6000;
const BODY_LIMIT = 6000;

const MemoStore = {
  load: (id) => load(KEY(id)),

  // Returns what to tell the reader when the memo could not be kept.
  save(id, patch) {
    const prev = this.load(id) || { v: 1, paperId: id, body: "", published: null };
    const next = { ...prev, ...patch, v: 1, paperId: id, updatedAt: new Date().toISOString() };
    if (!next.body || !next.body.trim()) { this.remove(id); return ""; }
    const ids = this.ids();
    return store(KEY(id), JSON.stringify(next))
      || (ids.includes(id) ? "" : store(INDEX_KEY, JSON.stringify([...ids, id])));
  },

  ids: () => load(INDEX_KEY) || [],

  all() { return this.ids().map((id) => this.load(id)).filter(Boolean); },

  remove(id) {
    store(KEY(id), null);
    store(INDEX_KEY, JSON.stringify(this.ids().filter((x) => x !== id)));
  },

  markdown() {
    return this.all().map((m) =>
      `## ${m.title || m.paperId}\n\`tracks/analysis/${m.paperId}.md\` · ${m.updatedAt.slice(0, 10)}\n\n${m.body}\n`
    ).join("\n---\n\n");
  },
};

function download(filename, text, type = "application/json") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

window.ProbeMemo = { MemoStore, download };

const root = document.querySelector("[data-memo-root]");
if (!root) return;

const { paperId: id, paperTitle: title, paperUrl, discussionsNew } = root.dataset;
const input = root.querySelector("[data-memo-input]");
const anchorEl = root.querySelector("[data-memo-anchor]");
const clearBtn = root.querySelector('[data-memo-action="clear"]');
const fab = document.querySelector("[data-memo-fab]");
const scrim = document.querySelector("[data-scrim]");
let timer = 0, anchor = "", undoKept = null, undoTimer = 0;

function setStatus(text) { root.querySelector("[data-memo-status]").textContent = text; }

function refreshFab() {
  const has = !!input.value.trim();
  fab.dataset.hasMemo = has ? "1" : "0";
  fab.querySelector(".count").textContent = has ? "1" : "";
}

function setAnchor(to) {
  anchor = to;
  anchorEl.hidden = !anchor;
  if (!anchor) return;
  const el = document.getElementById(anchor);
  const link = document.createElement("a");
  link.href = `#${anchor}`;
  link.textContent = el ? headLabel(el) : anchor;
  anchorEl.replaceChildren("📍 ", link, " 을(를) 읽던 중");
}

function fill(memo) {
  input.value = memo.body || "";
  setAnchor(memo.anchor || "");
  refreshFab();
}

function save(patch) {
  const failure = MemoStore.save(id, patch);
  if (failure) setStatus(failure);
  return !failure;
}

function flush() {
  clearTimeout(timer);
  return save({ body: input.value, title, anchor });
}

const stored = MemoStore.load(id);
if (stored) setStatus(`저장됨 · ${stored.updatedAt.slice(0, 10)}`);
fill(stored || {});

input.addEventListener("input", () => {
  endUndo();
  setStatus("입력 중…");
  clearTimeout(timer);
  timer = setTimeout(() => { if (flush()) setStatus("저장됨"); }, DEBOUNCE_MS);
  refreshFab();
});

addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });
addEventListener("beforeunload", flush);

let topmost = "";
const obs = new IntersectionObserver((entries) => {
  entries.forEach((e) => { if (e.isIntersecting) topmost = e.target.id; });
}, { rootMargin: "-120px 0px -75% 0px" });
document.querySelectorAll(".article h2.h-sec, .article h4.h-sub[id]").forEach((h) => obs.observe(h));

input.addEventListener("focus", () => { if (!anchor) setAnchor(topmost); });

function open(on) {
  const had = root.contains(document.activeElement);
  root.dataset.open = scrim.dataset.open = on ? "1" : "0";
  root.inert = !on;
  if (on) input.focus();
  else if (had) fab.focus();
}
const shut = () => open(false);
fab.addEventListener("click", () => open(root.dataset.open !== "1"));
scrim.addEventListener("click", shut);
root.querySelector("[data-memo-close]").addEventListener("click", shut);
addEventListener("keydown", (e) => { if (e.key === "Escape") shut(); });
document.addEventListener("probe:palette-open", shut);

// No confirm(): some in-app browsers answer it false without showing it.
function clear() {
  const kept = MemoStore.load(id);
  MemoStore.remove(id);
  fill({});
  setStatus("삭제했습니다");
  if (!kept) return;
  undoKept = kept;
  clearBtn.textContent = "되돌리기";
  undoTimer = setTimeout(endUndo, UNDO_MS);
}

function restore() {
  save(undoKept);
  fill(undoKept);
  endUndo();
  setStatus("되돌렸습니다");
}

function endUndo() {
  clearTimeout(undoTimer);
  undoKept = null;
  clearBtn.textContent = "삭제";
}

function publish() {
  flush();
  const where = anchor ? `\n읽던 위치: \`#${anchor}\`` : "";
  const body = `> ${title}\n> ${paperUrl}${where}\n\n${input.value}`;
  const url = new URL(discussionsNew);
  url.searchParams.set("title", `[${id}] ${title}`);
  if (body.length <= BODY_LIMIT) url.searchParams.set("body", body);
  else navigator.clipboard.writeText(body).then(
    () => setStatus("메모가 길어 클립보드에 복사했습니다 — 붙여넣기 하세요"),
    () => setStatus("클립보드 복사 실패 — 수동 복사가 필요합니다"));
  window.open(url.toString(), "_blank", "noopener");
  save({ published: { url: url.toString(), at: new Date().toISOString() } });
}

const ACTIONS = {
  publish,
  export: () => download(`probe-memo-${id}.md`, MemoStore.markdown(), "text/markdown"),
  clear: () => (undoKept ? restore() : clear()),
};
root.querySelectorAll("[data-memo-action]").forEach((btn) =>
  btn.addEventListener("click", ACTIONS[btn.dataset.memoAction]));
})();
