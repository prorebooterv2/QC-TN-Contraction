/* theme.js — colour themes of every deck. Loaded in <head>, so the page never flashes the wrong one.
 *   D  light ↔ dark (back to the last light or dark theme used)     T  next theme     ?theme=<name>  open with one
 * The choice is kept in this browser and follows into the speaker view. ?export (PDF) ignores it: light unless ?theme= is given.
 * The palettes are in css/theme.css.
 */
(function () {
  "use strict";
  const LIGHT = ["light", "paper", "contrast"], DARK = ["dark", "midnight"], ALL = [...LIGHT, ...DARK];
  const KEY = "deck-theme", root = document.documentElement;
  const params = new URLSearchParams(location.search);
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage blocked: the theme lasts until reload */ } },
  };
  const valid = (t) => (ALL.includes(t) ? t : null);
  const current = () => root.dataset.theme || "light";
  const show = (t) => { root.dataset.theme = t; };
  const isDark = (t) => DARK.includes(t);

  function choose(t) {
    show(t);
    store.set(KEY, t);
    store.set(`${KEY}-${isDark(t) ? "dark" : "light"}`, t);
  }
  let timer;
  function pick(t) {
    choose(t);
    let toast = document.querySelector(".theme-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.className = "theme-toast";
      document.body.appendChild(toast);
    }
    toast.textContent = `Theme: ${t}`;
    toast.classList.add("is-on");
    clearTimeout(timer);
    timer = setTimeout(() => toast.classList.remove("is-on"), 1200);
  }

  const asked = valid(params.get("theme"));
  if (params.has("export")) show(asked || "light");
  else if (asked) choose(asked);
  else show(valid(store.get(KEY)) || "light");
  // another window of the same deck (the speaker view) changed it
  window.addEventListener("storage", (e) => { if (e.key === KEY && valid(e.newValue)) show(e.newValue); });

  window.DeckTheme = {
    names: ALL,
    bindKeys(Reveal) {
      Reveal.addKeyBinding({ keyCode: 68, key: "D", description: "Light / dark theme" }, () => {
        const other = isDark(current()) ? "light" : "dark";
        pick(valid(store.get(`${KEY}-${other}`)) || other);
      });
      Reveal.addKeyBinding({ keyCode: 84, key: "T", description: "Next colour theme" }, () => pick(ALL[(ALL.indexOf(current()) + 1) % ALL.length]));
    },
  };
})();
