/* The theme and the reader's colour — the nav card's 화면 button and its
   colour cards, and the theme shortcut. Every page has the card, so this is
   loaded everywhere.
   The initial `data-theme` and `data-accent` are already set by the inline
   boot script in the document head; this marks whether 화면 is pressed and
   which colour is picked, answers a press, a pick and the shortcut, and
   stores the choice. `site.css` draws every mark from those attributes, so
   this file never touches layout. 상아 is the default palette and is stored
   as no key at all, and a stored key that names no pick on the card falls
   back to it. */

(function () {
  "use strict";
  var root = document.documentElement;
  var toggles = document.querySelectorAll("[data-theme-toggle]");
  var accents = document.querySelectorAll("[data-accent-pick]");

  // A key with no pick on the card is a colour the site does not draw, so
  // the page wears the default and the key is forgotten.
  var picked = root.getAttribute("data-accent");
  if (picked && !document.querySelector('[data-accent-pick="' + picked + '"]')) setAccent("");

  function mark() {
    var t = root.getAttribute("data-theme") || "light";
    var a = root.getAttribute("data-accent") || "";
    for (var i = 0; i < toggles.length; i++)
      toggles[i].setAttribute("aria-pressed", String(t === "dark"));
    for (var j = 0; j < accents.length; j++)
      accents[j].setAttribute("aria-checked", String(accents[j].getAttribute("data-accent-pick") === a));
  }

  // Every token changes at once, so every transition that names a colour
  // would start at once too and finish a beat after the page. The class
  // (`site.css`) holds them off for the frame the change lands in.
  function still() {
    root.classList.add("theme-switching");
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { root.classList.remove("theme-switching"); });
    });
  }

  function setTheme(mode) {
    try { localStorage.setItem("probe.theme", mode); } catch (e) {}
    still();
    root.setAttribute("data-theme", mode);
    mark();
  }

  function setAccent(key) {
    still();
    if (key) root.setAttribute("data-accent", key); else root.removeAttribute("data-accent");
    try { if (key) localStorage.setItem("probe.accent", key); else localStorage.removeItem("probe.accent"); } catch (e) {}
    mark();
  }

  document.addEventListener("click", function (e) {
    if (e.target.closest("[data-theme-toggle]")) {
      setTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
      return;
    }
    var a = e.target.closest("[data-accent-pick]");
    if (a) setAccent(a.getAttribute("data-accent-pick"));
  });

  addEventListener("keydown", function (e) {
    if ((e.metaKey || e.ctrlKey) && e.shiftKey && (e.key === "l" || e.key === "L")) {
      e.preventDefault();
      setTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    }
  });

  // Which key the 화면 button's tooltip names is the one thing about it the
  // build cannot know — the same reasoning `palette.js` swaps the search
  // shortcut by.
  if (/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent)) {
    var tips = document.querySelectorAll('[title*="Ctrl+Shift+L"]');
    for (var k = 0; k < tips.length; k++) tips[k].title = tips[k].title.replace("Ctrl+Shift+L", "⌘⇧L");
  }

  mark();
})();
