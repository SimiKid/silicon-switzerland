// Day mode is the standard on every page; night mode only when the reader picks it.
// Loaded in <head> so the page never flashes in the wrong colours. Buttons with
// data-theme-set="light" or "dark" switch it, and the choice is remembered on this device.
(function () {
  const KEY = "theme";
  const NAMES = { de: ["Tagmodus", "Nachtmodus"], fr: ["Mode jour", "Mode nuit"], it: ["Modalità giorno", "Modalità notte"], en: ["Day mode", "Night mode"] };
  const root = document.documentElement;
  let theme = "light";
  try { if (localStorage.getItem(KEY) === "dark") theme = "dark"; } catch { /* storage can be blocked */ }
  root.dataset.theme = theme;

  function sync() {
    const names = NAMES[(root.lang || "en").slice(0, 2)] || NAMES.en;
    for (const button of document.querySelectorAll("[data-theme-set]")) {
      const name = names[button.dataset.themeSet === "dark" ? 1 : 0];
      button.setAttribute("aria-pressed", String(button.dataset.themeSet === root.dataset.theme));
      button.setAttribute("aria-label", name);
      button.title = name;
    }
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest && event.target.closest("[data-theme-set]");
    if (!button) return;
    root.dataset.theme = button.dataset.themeSet;
    try { localStorage.setItem(KEY, button.dataset.themeSet); } catch { /* ignore */ }
    sync();
  });
  document.addEventListener("DOMContentLoaded", sync);
  new MutationObserver(sync).observe(root, { attributes: true, attributeFilter: ["lang"] }); // labels follow the language
})();
