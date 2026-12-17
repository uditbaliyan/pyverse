/* Progress on the sheet pages, from the same browser store the problem pages write
 * (PyverseProgress.statusMap(): { slug: "solved" | "attempted" }). Without the store, or
 * without IndexedDB, nothing changes: the pages are complete without this script. */
(function () {
  "use strict";
  if (!window.PyverseProgress) return;

  function solvedIn(slugs, map) {
    return slugs.filter((slug) => map[slug] === "solved").length;
  }

  window.PyverseProgress.statusMap().then((map) => {
    // /sheets/: a bar on every card.
    document.querySelectorAll("[data-sheet-slugs]").forEach((card) => {
      const slugs = card.dataset.sheetSlugs.split(",").filter(Boolean);
      const solved = solvedIn(slugs, map);
      if (!solved) return;
      const box = card.querySelector(".sh-progress");
      box.querySelector(".sh-bar > i").style.width = Math.round((100 * solved) / slugs.length) + "%";
      box.querySelector(".sh-count").textContent = solved + " / " + slugs.length + " solved";
      box.hidden = false;
    });

    // /problems/list/<slug>/: a tick and a strike-through on every solved question.
    const table = document.querySelector("[data-sheet-questions]");
    if (!table) return;
    const slugs = table.dataset.sheetQuestions.split(",").filter(Boolean);
    table.querySelectorAll("tr[data-slug]").forEach((row) => {
      const status = map[row.dataset.slug];
      if (status === "solved") {
        row.classList.add("sh-solved");
        row.querySelector(".sh-mark").textContent = "✓";
      } else if (status === "attempted") {
        row.querySelector(".sh-mark").textContent = "•";
      }
    });
    const solved = solvedIn(slugs, map);
    if (solved) {
      const summary = document.querySelector(".sh-summary");
      summary.querySelector("b").textContent = solved + " / " + slugs.length;
      summary.hidden = false;
    }
  }).catch(() => {});
})();
