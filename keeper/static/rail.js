// Loaded in the head, before the page draws, so a folded sidebar doesn't flash open.
const root = document.documentElement;
if (localStorage.getItem("rail") === "closed") root.dataset.rail = "closed";

document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.getElementById("rail-toggle");
  const open = document.getElementById("rail-open");
  const phone = matchMedia("(max-width: 1000px)");

  function folded(yes) {
    if (yes) root.dataset.rail = "closed"; else delete root.dataset.rail;
    localStorage.setItem("rail", yes ? "closed" : "open");
    toggle.setAttribute("aria-expanded", String(!yes));
    toggle.setAttribute("aria-label", yes ? "Unfold the sidebar" : "Fold the sidebar");
  }

  function drawer(yes) {
    if (yes) root.dataset.drawer = "open"; else delete root.dataset.drawer;
    open.setAttribute("aria-expanded", String(yes));
  }

  folded(root.dataset.rail === "closed");
  // On a phone the same button closes the menu instead of folding it.
  toggle.addEventListener("click", () => phone.matches ? drawer(false) : folded(root.dataset.rail !== "closed"));
  open.addEventListener("click", () => drawer(true));
  document.getElementById("rail-shade").addEventListener("click", () => drawer(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") drawer(false); });
  for (const a of document.querySelectorAll("#rail a")) a.addEventListener("click", () => drawer(false));
});
