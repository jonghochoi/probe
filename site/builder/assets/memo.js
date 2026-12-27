/* Memo layer — localStorage draft + publish to GitHub Discussions.
 *
 * Scope of "local": the browser you are looking at right now. GitHub Pages is
 * static, so there is no server to hold a memo; a draft lives in this browser
 * profile on this device only, and is lost if you clear site data. The publish
 * button is the durable path — it moves the memo into the repository, where it
 * syncs across devices and can be read back.
 *
 * Publishing goes through a prefilled `discussions/new` URL: the page never
 * posts on the reader's behalf, it opens GitHub with the memo already filled.
 */

(function () {
"use strict";

const KEY = (id) => `probe.memo.v1.${id}`;
const INDEX_KEY = "probe.memo.index.v1";
const DEBOUNCE_MS = 800;
const BODY_LIMIT = 6000;

const MemoStore = {
  load(id) {
    try {
      const raw = localStorage.getItem(KEY(id));
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  },

  save(id, patch) {
    const prev = this.load(id) || { v: 1, paperId: id, body: "", published: null };
    const next = { ...prev, ...patch, v: 1, paperId: id, updatedAt: new Date().toISOString() };
    try {
      if (!next.body || !next.body.trim()) {
        this.remove(id);
        return next;
      }
      localStorage.setItem(KEY(id), JSON.stringify(next));
      const idx = this.list();
      if (!idx.includes(id)) localStorage.setItem(INDEX_KEY, JSON.stringify([...idx, id]));
      emit("probe:memo-saved", { id, updatedAt: next.updatedAt });
    } catch (e) {
      // Never fail silently — a quota error must become a visible CTA.
      emit("probe:memo-error", { id, reason: e && e.name === "QuotaExceededError" ? "quota" : "serialize" });
    }
    return next;
  },

  list() {
    try { return JSON.parse(localStorage.getItem(INDEX_KEY) || "[]"); }
    catch (e) { return []; }
  },

  remove(id) {
    try {
      localStorage.removeItem(KEY(id));
      localStorage.setItem(INDEX_KEY, JSON.stringify(this.list().filter((x) => x !== id)));
      emit("probe:memo-cleared", { id });
    } catch (e) {}
  },

  exportAll(format = "json") {
    const memos = this.list().map((id) => this.load(id)).filter(Boolean);
    if (format === "json") {
      return JSON.stringify({ v: 1, exportedAt: new Date().toISOString(), memos }, null, 2);
    }
    return memos.map((m) =>
      `## ${m.title || m.paperId}\n\`tracks/analysis/${m.paperId}.md\` · ${m.updatedAt.slice(0, 10)}\n\n${m.body}\n`
    ).join("\n---\n\n");
  },

  importJSON(text, { merge = true } = {}) {
    const data = JSON.parse(text);
    let n = 0;
    for (const m of data.memos || []) {
      if (!m.paperId) continue;
      if (!merge || !this.load(m.paperId)) { this.save(m.paperId, m); n++; }
    }
    return n;
  },
};

function emit(name, detail) {
  document.dispatchEvent(new CustomEvent(name, { detail }));
}

function download(filename, text, type = "application/json") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ── Panel wiring ─────────────────────────────────────────────────────── */
const root = document.querySelector("[data-memo-root]");
if (root) {
  const id = root.dataset.paperId;
  const title = root.dataset.paperTitle || id;
  const input = root.querySelector("[data-memo-input]");
  const status = root.querySelector("[data-memo-status]");
  const anchorEl = root.querySelector("[data-memo-anchor]");
  const fab = document.querySelector("[data-memo-fab]");
  const scrim = document.querySelector("[data-scrim]");
  let timer = null;
  let anchor = "";

  const stored = MemoStore.load(id);
  if (stored) {
    input.value = stored.body || "";
    anchor = stored.anchor || "";
    setStatus(`저장됨 · ${stored.updatedAt.slice(0, 10)}`);
    showAnchor();
  }
  refreshFab();

  function setStatus(text) { if (status) status.textContent = text; }

  function refreshFab() {
    if (!fab) return;
    const has = !!(input.value && input.value.trim());
    fab.dataset.hasMemo = has ? "1" : "0";
    const c = fab.querySelector(".count");
    if (c) c.textContent = has ? "1" : "";
  }

  function showAnchor() {
    if (!anchorEl) return;
    if (!anchor) { anchorEl.hidden = true; return; }
    const el = document.getElementById(anchor);
    // A section heading carries its English keyword line as `.en` inside the
    // same element; the label is the Korean title alone, as the contents
    // print it. Built as nodes, so a title with `<` in it stays text.
    const en = el && el.querySelector(".en");
    const label = el ? (en ? el.textContent.replace(en.textContent, "") : el.textContent).trim() : anchor;
    const link = document.createElement("a");
    link.href = `#${anchor}`;
    link.textContent = label;
    anchorEl.hidden = false;
    anchorEl.replaceChildren("📍 ", link, " 을(를) 읽던 중");
  }

  function flush() {
    if (timer) { clearTimeout(timer); timer = null; }
    MemoStore.save(id, { body: input.value, title, anchor });
    refreshFab();
  }


  input.addEventListener("input", () => {
    if (undoKept) endUndo(root.querySelector('[data-memo-action="clear"]'));
    setStatus("입력 중…");
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => { flush(); setStatus("저장됨"); }, DEBOUNCE_MS);
    refreshFab();
  });

  // A fast tab-close must not lose a draft.
  addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });
  addEventListener("beforeunload", flush);

  // Freeze the section the reader was on when they start writing. Two levels,
  // section and sub-point — an act is a divider band, not a heading, so it has
  // no id to anchor to. (`h3` was the section tag before the spine changed.)
  const heads = () => [...document.querySelectorAll('.article h2.h-sec, .article h4.h-sub[id]')];
  let topmost = "";
  const obs = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) topmost = e.target.id; });
  }, { rootMargin: "-120px 0px -75% 0px" });
  const observeHeads = () => heads().forEach((h) => obs.observe(h));
  observeHeads();

  input.addEventListener("focus", () => {
    if (!anchor && topmost) { anchor = topmost; showAnchor(); }
  });

  /* Open / close */
  // Closed, the panel sits off-screen but would still hold four tab stops;
  // `inert` (set in the markup too) takes them out until it opens. Focus that
  // was inside goes back to the button that opened it.
  function open(v) {
    const had = root.contains(document.activeElement);
    root.dataset.open = v ? "1" : "0";
    root.inert = !v;
    if (scrim) scrim.dataset.open = v ? "1" : "0";
    if (v) input.focus();
    else if (had && fab) fab.focus();
  }
  if (fab) fab.addEventListener("click", () => open(root.dataset.open !== "1"));
  if (scrim) scrim.addEventListener("click", () => open(false));
  const shut = root.querySelector("[data-memo-close]");
  if (shut) shut.addEventListener("click", () => open(false));
  addEventListener("keydown", (e) => { if (e.key === "Escape") open(false); });
  document.addEventListener("probe:palette-open", () => open(false));

  /* Actions */
  root.querySelectorAll("[data-memo-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.memoAction;
      if (action === "publish") return publish();
      if (action === "export") {
        return download(`probe-memo-${id}.md`, MemoStore.exportAll("md"), "text/markdown");
      }
      if (action === "clear") return undoKept ? restore(btn) : clear(btn);
    });
  });

  /* Delete without asking, then offer the way back. A `confirm()` dialog
   * stops the reader on the one press they meant, and some in-app browsers
   * answer it with `false` before it is ever shown; an undo costs nothing
   * on the press they meant and catches the one they did not. The button
   * itself becomes 되돌리기 for the window, so the way back sits where the
   * pointer already is. Typing ends the window — the draft is the newer
   * thing then. */
  const UNDO_MS = 6000;
  let undoKept = null, undoTimer = null;

  function clear(btn) {
    const kept = MemoStore.load(id);
    input.value = ""; anchor = ""; showAnchor();
    MemoStore.remove(id); refreshFab();
    if (!kept) { setStatus("삭제했습니다"); return; }
    undoKept = kept;
    btn.textContent = "되돌리기";
    setStatus("삭제했습니다");
    undoTimer = setTimeout(() => endUndo(btn), UNDO_MS);
  }

  function restore(btn) {
    const kept = undoKept;
    endUndo(btn);
    MemoStore.save(id, kept);
    input.value = kept.body || ""; anchor = kept.anchor || ""; showAnchor();
    refreshFab(); setStatus("되돌렸습니다");
  }

  function endUndo(btn) {
    if (undoTimer) clearTimeout(undoTimer);
    undoKept = null; undoTimer = null;
    btn.textContent = "삭제";
  }

  function publish() {
    flush();
    const body = buildBody();
    const base = root.dataset.discussionsNew;
    if (!base) return;
    const url = new URL(base);
    url.searchParams.set("title", `[${id}] ${title}`);
    if (body.length <= BODY_LIMIT) {
      url.searchParams.set("body", body);
      window.open(url.toString(), "_blank", "noopener");
    } else {
      navigator.clipboard.writeText(body).then(
        () => { setStatus("메모가 길어 클립보드에 복사했습니다 — 붙여넣기 하세요"); },
        () => { setStatus("클립보드 복사 실패 — 수동 복사가 필요합니다"); }
      );
      window.open(url.toString(), "_blank", "noopener");
    }
    MemoStore.save(id, { published: { url: url.toString(), at: new Date().toISOString() } });
  }

  function buildBody() {
    const link = root.dataset.paperUrl || "";
    const where = anchor ? `\n읽던 위치: \`#${anchor}\`` : "";
    return `> ${title}\n> ${link}${where}\n\n${input.value}`;
  }

  document.addEventListener("probe:memo-error", (e) => {
    if (e.detail.reason === "quota") {
      setStatus("저장 공간이 가득 찼습니다 — 내보내고 정리해 주세요");
    } else {
      setStatus("저장에 실패했습니다");
    }
  });
}

// The memos hub page reuses the store; no bundler, so it goes on window.
window.ProbeMemo = { MemoStore, download };
})();
