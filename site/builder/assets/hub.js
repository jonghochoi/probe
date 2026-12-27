(function () {
"use strict";

const { MemoStore, download } = window.ProbeMemo;
const { Stars, Reads, Marks, paint } = window.ProbeShelf;
const { esc } = Probe;
const main = document.querySelector("[data-hub]");
const status = main.querySelector("[data-hub-status]");
const tabs = [...main.querySelectorAll("[data-shelf-tab]")];
const PAPERS = new Map(window.ProbeIndex.papers.map((p) => [p.id, p]));

const titleOf = (id, fallback) => PAPERS.get(id)?.title || fallback || id;

function rowHtml(id, { when, hash = "", sub, subCls = "", end }) {
  const meta = PAPERS.get(id);
  const text = `<span class="tl-t">${esc(titleOf(id))}` +
    `${Reads.has(id) ? '<span class="sh-tag">읽음</span>' : ""}</span>` +
    (sub ? `<span class="tl-g${subCls}">${sub}</span>` : "");
  return `<li class="tl-row" data-read-of="${esc(id)}">` +
    `<time class="tl-id" datetime="${esc(when)}">${esc((when || "").slice(5, 10).replace("-", "."))}</time>` +
    `<a class="tl-id sh-id" href="https://arxiv.org/abs/${esc(id)}" target="_blank" rel="noopener" title="arXiv 초록">${esc(id)}</a>` +
    (meta ? `<a class="tl-main" href="../p/${esc(id)}/index.html${esc(hash)}">${text}</a>`
      : `<span class="tl-main gone">${text}<span class="sh-note">사이트에 없는 논문입니다</span></span>`) +
    `<span class="tl-p">${end ?? (meta ? meta.pillars.map(Probe.chip).join("") : "")}</span></li>`;
}

// What each tab holds: its table's columns, its rows and what an empty one says.
const SHELVES = {
  stars: {
    head: ["저장", "arXiv", "논문 · 한 줄", "연구 축"],
    empty: "아직 즐겨찾기한 논문이 없습니다. 분석 목록의 별이나 논문 페이지의 즐겨찾기 버튼을 누르면 여기에 모입니다.",
    rows() {
      const all = Stars.all();
      return Stars.list().map((id) => rowHtml(id, { when: all[id].at, sub: esc(PAPERS.get(id)?.tagline) }));
    },
  },
  marks: {
    head: ["저장", "arXiv", "논문 · 책갈피 자리", "연구 축"],
    empty: "아직 책갈피가 없습니다. 논문 상세 탭의 목차에서 섹션 옆 깃발을 누르면 여기에 남습니다.",
    rows() {
      const all = Marks.all();
      return Marks.list().map((id) => rowHtml(id, {
        when: all[id].at, hash: `#${all[id].anchor}`,
        sub: `<span class="sh-mk">${Probe.FLAG}${esc(all[id].label)}</span>`,
      }));
    },
  },
  memos: {
    head: ["고침", "arXiv", "논문 · 메모", "상태"],
    empty: "아직 메모가 없습니다. 논문 페이지의 메모 버튼으로 남기면 여기에 모입니다.",
    rows() {
      return MemoStore.all()
        .sort((a, b) => (b.updatedAt || "").localeCompare(a.updatedAt || ""))
        .map((m) => rowHtml(m.paperId, {
          when: m.updatedAt, sub: esc(m.body), subCls: " sh-memo",
          end: m.published ? `<span class="sh-tag is-pub" title="${esc(m.published.at.slice(0, 10))}">게시됨</span>` : "",
        }));
    },
  },
};

const panelOf = (key) => main.querySelector(`[data-shelf-panel="${key}"]`);

function render() {
  let kept = Reads.list().length;
  tabs.forEach((tab) => {
    const { head, empty, rows } = SHELVES[tab.dataset.shelfTab];
    const list = rows();
    kept += list.length;
    tab.querySelector("[data-tab-count]").textContent = list.length;
    panelOf(tab.dataset.shelfTab).innerHTML = list.length
      ? `<div class="tframe"><div class="tl-head" aria-hidden="true">${head.map((h) => `<span>${h}</span>`).join("")}</div>` +
        `<ul class="tl">${list.join("")}</ul></div>`
      : `<p class="sh-empty">${empty}</p>`;
  });
  main.querySelectorAll("[data-hub-action]").forEach((btn) => { btn.disabled = !kept; });
  paint(main);
}

const moreBtn = main.querySelector("[data-hub-more]");
const menu = main.querySelector("[data-hub-menu]");
function openMenu(on) {
  menu.hidden = !on;
  moreBtn.setAttribute("aria-expanded", on);
}
document.addEventListener("click", (e) => {
  if (moreBtn.contains(e.target)) openMenu(menu.hidden);
  else if (e.target.closest("[data-hub-action]") || !menu.contains(e.target)) openMenu(false);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !menu.hidden) { openMenu(false); moreBtn.focus(); }
});

function showTab(hash) {
  const key = hash in SHELVES ? hash : "stars";
  tabs.forEach((tab) => {
    const on = tab.dataset.shelfTab === key;
    tab.setAttribute("aria-selected", on);
    panelOf(tab.dataset.shelfTab).hidden = !on;
  });
}

tabs.forEach((tab) => tab.addEventListener("click", () => {
  const key = tab.dataset.shelfTab;
  showTab(key);
  history.replaceState(null, "", key === "stars" ? location.pathname : `#${key}`);
}));

// Older `v` envelopes carry fewer keys and must still import.
function snapshot() {
  return JSON.stringify({
    v: 3,
    exportedAt: new Date().toISOString(),
    memos: MemoStore.all(),
    stars: Stars.all(),
    reads: Reads.all(),
    marks: Marks.all(),
  }, null, 2);
}

function snapshotMd() {
  const listed = (name, shelf, note) => {
    const all = shelf.all();
    const lines = shelf.list().map((id) => `- ${titleOf(id, all[id].title)} (\`${id}\`) — ${note(id, all[id])}\n`);
    return lines.length ? `## ${name}\n\n${lines.join("")}` : "";
  };
  return [
    listed("즐겨찾기", Stars, (id) => (Reads.has(id) ? "읽음" : "안 읽음")),
    listed("책갈피", Marks, (id, mark) => mark.label),
    MemoStore.markdown(),
  ].filter(Boolean).join("\n---\n\n");
}

// Adds what this browser lacks and returns how many of each it added.
function restore({ memos = [], stars, reads, marks }) {
  const add = (records, isKept, put) => {
    let n = 0;
    for (const [id, rec] of Object.entries(records || {})) {
      if (isKept(id, rec)) continue;
      put(id, rec);
      n++;
    }
    return n;
  };
  return {
    memos: add(memos, (_, m) => !m.paperId || MemoStore.load(m.paperId), (_, m) => MemoStore.save(m.paperId, m)),
    stars: add(stars, Stars.has, (id, rec) => Stars.set(id, true, rec?.title)),
    // An envelope entry with `done: false` was opened, not read.
    reads: add(reads, (id, rec) => !rec || rec.done === false || Reads.has(id),
      (id, rec) => Reads.set(id, true, rec.title)),
    marks: add(marks, (id, rec) => !rec?.anchor || Marks.has(id),
      (id, rec) => Marks.toggle(id, rec.anchor, rec.label, rec.title)),
  };
}

const EXPORTS = {
  "export-json": ["json", snapshot, "application/json"],
  "export-md": ["md", snapshotMd, "text/markdown"],
};
main.querySelectorAll("[data-hub-action]").forEach((btn) => btn.addEventListener("click", (e) => {
  const [ext, text, type] = EXPORTS[btn.dataset.hubAction];
  const name = `probe-shelf-${new Date().toISOString().slice(0, 10)}.${ext}`;
  download(name, text(), type);
  // `detail` is 0 for keyboard activation, which must keep its focus.
  if (e.detail) btn.blur();
  status.textContent = `${name} 내보냄`;
}));

const file = main.querySelector("[data-hub-import]");
file.addEventListener("change", async () => {
  if (!file.files[0]) return;
  const text = await file.files[0].text();
  try {
    const n = restore(JSON.parse(text));
    status.textContent = `메모 ${n.memos} · 즐겨찾기 ${n.stars} · 읽음 ${n.reads} · ` +
      `책갈피 ${n.marks} 가져옴 (기존 기록은 유지)`;
    render();
  } catch (err) {
    status.textContent = "가져오기 실패 — JSON 형식이 아닙니다";
  }
  file.value = "";
  openMenu(false);
});

document.addEventListener("probe:shelf-change", render);
document.addEventListener("probe:shelf-error", (e) => { status.textContent = e.detail; });

const showHash = () => showTab(location.hash.slice(1));
render();
showHash();
addEventListener("hashchange", showHash);
})();
