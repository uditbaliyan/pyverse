/* Practice screens: topic filter, solved shapes, "Next unsolved". No dependencies.
 *
 * Progress comes from PyverseProgress (IndexedDB). Everything degrades to the
 * plain server-rendered page when storage or this script is unavailable.
 * URLs are only ever read from data-*-href attributes: the static export
 * rewrites those per page, so nothing here may hard-code a root path. */
(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const LABEL = {
    solved: "Solved",
    attempted: "Tried, not solved yet",
    todo: "Not solved yet",
  };

  /* ── /problems/ and /quiz/: "Find a topic" ─────────────────────────── */
  function initFilter() {
    const input = $("[data-topic-filter]");
    if (!input) return;
    const wrap = $("[data-topic-filter-wrap]");
    const status = $("[data-topic-status]");
    const empty = $("[data-topic-empty]");
    const items = $$("[data-topic-item]");
    const areas = $$("[data-area]");
    const select = $("[data-topic-select]");
    if (wrap) wrap.hidden = false; // a filter that cannot work is not shown

    const apply = () => {
      const query = input.value.trim().toLowerCase();
      let shown = 0;
      items.forEach((item) => {
        const group = item.closest("[data-group]")?.dataset.group ?? item.dataset.group;
        const hit = (!query || item.dataset.topicName.includes(query)) && (!select?.value || group === select.value);
        item.hidden = !hit;
        if (hit) shown += 1;
      });
      areas.forEach((area) => {
        area.hidden = !$$("[data-topic-item]", area).some((item) => !item.hidden);
      });
      if (empty) empty.hidden = shown > 0;
      if (status) status.textContent = query || select?.value ? `${shown} of ${items.length} topics` : "";
    };
    input.addEventListener("input", apply);
    select?.addEventListener("change", apply);
    apply(); // a restored form value (Back button) still filters
  }

  /* ── /problems/<area>/<subject>/: dots, count, "Next unsolved" ─────── */
  async function initProblems() {
    const root = $("[data-problem-list]");
    if (!root) return;

    let map = {};
    try {
      map = window.PyverseProgress ? await window.PyverseProgress.statusMap() : {};
    } catch {
      map = {};
    }

    $$("[data-row]", root).forEach((row) => {
      const raw = map[row.dataset.slug];
      const state = raw === "solved" || raw === "attempted" ? raw : "todo";
      const dot = $("[data-dot]", row);
      if (!dot) return;
      dot.dataset.state = state;
      dot.setAttribute("aria-label", LABEL[state]);
      dot.title = LABEL[state];
    });

    // Every problem of the topic, in order, not only the ones on this page.
    const keys = $$("[data-problem-keys] [data-problem-href]", root).map((el) => ({
      slug: el.dataset.slug,
      href: el.dataset.problemHref,
    }));
    const solved = keys.filter((k) => map[k.slug] === "solved").length;

    const progress = $("[data-topic-progress]", root);
    if (progress && keys.length) {
      const base = progress.textContent.trim();
      const page = base.includes("·") ? ` · ${base.split("·").slice(1).join("·").trim()}` : "";
      progress.textContent = `${solved} of ${keys.length} solved${page}`;
    }

    const next = $("[data-next-unsolved]", root);
    if (next) {
      const target = keys.find((k) => map[k.slug] !== "solved");
      if (target) next.href = target.href;
      else next.textContent = "All solved ✓";
    }
  }

  /* ── /practice/: "Continue" — topics the learner has started ───────── */
  async function initContinue() {
    const strip = $("[data-continue]");
    if (!strip) return;
    let map = {};
    try {
      map = window.PyverseProgress ? await window.PyverseProgress.statusMap() : {};
    } catch {
      map = {};
    }
    let quiz = {};
    try {
      quiz = JSON.parse(localStorage.getItem("pv:drillquiz:solved")) || {};
    } catch {
      quiz = {};
    }
    const solvedOf = (kind, slug) => (kind === "problems" ? map[slug] === "solved" : !!quiz[slug]);

    const started = $$("[data-continue-data] [data-topic-href]")
      .map((el) => {
        const kind = el.dataset.kind;
        const slugs = (el.dataset.slugs || "").split(",").filter(Boolean);
        const done = slugs.filter((s) => solvedOf(kind, s)).length;
        const tried = kind === "problems" && slugs.some((s) => map[s] === "attempted");
        return { kind, title: el.dataset.title, href: el.dataset.topicHref, total: slugs.length, done, tried };
      })
      .filter((t) => t.total && t.done < t.total && (t.done > 0 || t.tried))
      .sort((a, b) => b.done - a.done)
      .slice(0, 3);
    if (!started.length) return; // nothing started: the strip stays hidden

    const list = $("[data-continue-list]", strip);
    started.forEach((t) => {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.className = "btn btn-secondary";
      link.href = t.href;
      const unit = t.kind === "problems" ? "solved" : "answered right";
      link.textContent = `${t.title} · ${t.done} of ${t.total} ${unit} →`;
      item.append(link);
      list.append(item);
    });
    strip.hidden = false;
  }

  const start = () => {
    initFilter();
    initProblems();
    initContinue();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
