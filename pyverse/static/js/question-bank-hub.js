// DEPRECATED (Practice IA, DEVLOG 2026-12-09): Question Bank hub toggle; hub retired. Delete in the follow-up.
// Toggle between the by-subject and by-kind views on /question-bank/.
// Without this script both views are visible.
(() => {
  const bar = document.querySelector("[data-qb-toggle]");
  if (!bar) return;
  const views = document.querySelectorAll("[data-qb-view]");
  const show = (name) => {
    views.forEach((v) => { v.hidden = v.dataset.qbView !== name; });
    bar.querySelectorAll("button").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.view === name));
    });
  };
  bar.hidden = false;
  bar.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-view]");
    if (btn) show(btn.dataset.view);
  });
  show("subject");
})();
