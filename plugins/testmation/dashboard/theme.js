// Light or Dark before the first paint (loaded in <head>, so the page never flashes the wrong theme).
// The user's pick is remembered as localStorage "tm_dash_theme"; without one the system setting decides.
(function () {
  "use strict";
  let theme = null;
  try {
    const stored = localStorage.getItem("tm_dash_theme");
    if (stored === "light" || stored === "dark") theme = stored;
  } catch (e) { /* storage blocked: follow the system */ }
  if (!theme) theme = window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
})();
