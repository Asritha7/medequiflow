// The synchronous head script also owns live updates, so mounting the shell never resets appearance.
(() => {
  const root = document.documentElement;
  const key = "medequiflow.appearance";
  const device = window.matchMedia("(prefers-color-scheme: dark)");
  const options = ["system", "light", "dim", "dark"];
  function apply(preference) {
    root.dataset.preference = preference;
    root.dataset.theme = preference === "system" ? (device.matches ? "dark" : "light") : preference;
    root.style.colorScheme = root.dataset.theme === "light" ? "light" : "dark";
  }
  let saved;
  try { saved = window.localStorage.getItem(key); } catch { /* Storage can be disabled. */ }
  apply(options.includes(saved) ? saved : "system");
  device.addEventListener("change", () => apply(root.dataset.preference));
  window.addEventListener("medequiflow:appearance", ({ detail }) => {
    if (!options.includes(detail)) return;
    apply(detail);
    try { window.localStorage.setItem(key, detail); } catch { /* Keep the in-memory preference. */ }
  });
})();
