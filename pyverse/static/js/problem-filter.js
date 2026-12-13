/* Problem topic page: search + difficulty + progress + pattern filter.
 *
 * A topic is ONE page listing every problem (no /page/N/ URLs): the export is
 * static, so filtering happens here. Without JS the learner just sees the whole
 * list; the bar stays `hidden` until this script enables it.
 *
 * DOM: [data-problem-filter] bar; [data-row] rows carry data-title,
 * data-difficulty, data-patterns ("a|b"). Solved state is read from the row's
 * [data-dot] (painted by practice-nav.js after IndexedDB answers), so we
 * re-apply whenever a dot changes.
 */
(function () {
  "use strict";
  var bar = document.querySelector("[data-problem-filter]");
  var list = document.querySelector("[data-problem-list]");
  if (!bar || !list) return;

  var rows = Array.prototype.slice.call(list.querySelectorAll("[data-row]"));
  var q = bar.querySelector("[data-filter-q]");
  var diffBtns = Array.prototype.slice.call(bar.querySelectorAll("[data-filter-diff]"));
  var stateBtns = Array.prototype.slice.call(bar.querySelectorAll("[data-filter-state]"));
  var pattern = bar.querySelector("[data-filter-pattern]");
  var clear = bar.querySelector("[data-filter-clear]");
  var status = bar.querySelector("[data-filter-status]");
  var empty = list.querySelector("[data-filter-empty]");
  var f = { q: "", diff: "", state: "", pattern: "" };

  function stateOf(row) {
    var dot = row.querySelector("[data-dot]");
    var s = dot ? dot.getAttribute("data-state") : "todo";
    return s === "solved" ? "solved" : "todo";
  }

  function render() {
    var shown = 0, number = 0;
    rows.forEach(function (row) {
      var ok =
        (!f.q || row.getAttribute("data-title").indexOf(f.q) !== -1) &&
        (!f.diff || row.getAttribute("data-difficulty") === f.diff) &&
        (!f.state || stateOf(row) === f.state) &&
        (!f.pattern ||
          row.getAttribute("data-patterns").split("|").indexOf(f.pattern) !== -1);
      row.parentNode.hidden = !ok;
      if (ok) {
        shown += 1;
        var n = row.querySelector(".font-mono");
        if (n) n.textContent = String(++number);
      }
    });
    var active = !!(f.q || f.diff || f.state || f.pattern);
    if (clear) clear.hidden = !active;
    if (empty) empty.hidden = shown > 0;
    if (status) status.textContent = active ? "Showing " + shown + " of " + rows.length + " problems" : "";
    diffBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-filter-diff") === f.diff)); });
    stateBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-filter-state") === f.state)); });
  }

  function toggle(key, value) { f[key] = f[key] === value ? "" : value; render(); }

  if (q) q.addEventListener("input", function () { f.q = q.value.trim().toLowerCase(); render(); });
  diffBtns.forEach(function (b) { b.addEventListener("click", function () { toggle("diff", b.getAttribute("data-filter-diff")); }); });
  stateBtns.forEach(function (b) { b.addEventListener("click", function () { toggle("state", b.getAttribute("data-filter-state")); }); });
  if (pattern) pattern.addEventListener("change", function () { f.pattern = pattern.value; render(); });
  if (clear) clear.addEventListener("click", function () {
    f = { q: "", diff: "", state: "", pattern: "" };
    if (q) q.value = "";
    if (pattern) pattern.value = "";
    render();
  });

  // Progress dots arrive asynchronously: re-apply when one changes.
  if (window.MutationObserver) {
    new MutationObserver(function () { if (f.state) render(); }).observe(list, {
      subtree: true, attributes: true, attributeFilter: ["data-state"],
    });
  }
  bar.hidden = false;
  render();
})();
