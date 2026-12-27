/* Search box + one dropdown per facet for any server-rendered list.
 *
 *   <div data-lf data-lf-facets="level:Level,topic:Topic" [data-lf-progress]>
 *     <div data-lf-group>                       optional; hidden when empty
 *       <li data-lf-item data-title="two sum" data-level="Easy"
 *           data-topic="Arrays|Hashing" data-slug="two-sum">
 *
 * Options are read from the items, so there is no second list to maintain.
 * data-lf-progress adds a Solved / Unsolved dropdown (PyverseProgress).
 * Without JavaScript the whole list shows and no controls appear. */
(() => {
  "use strict";
  const ORDER = ["easy", "medium", "hard"];
  const rank = (v) => {
    const i = ORDER.indexOf(v.toLowerCase());
    return i < 0 ? ORDER.length : i;
  };
  const values = (item, key) => (item.getAttribute(`data-${key}`) || "").split("|").filter(Boolean);

  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  }

  async function init(root, n) {
    const items = [...root.querySelectorAll("[data-lf-item]")];
    if (!items.length) return;
    const bar = el("div", { className: "mb-6 flex flex-wrap items-end gap-4" });
    const field = (label, control) => {
      control.id = `lf-${n}-${bar.childElementCount}`;
      bar.append(el("div", { className: "min-w-[12rem] flex-1" },
        el("label", { className: "form-label", htmlFor: control.id, textContent: label }), control));
    };

    const search = el("input", { type: "search", className: "form-control", autocomplete: "off" });
    field("Search", search);

    const selects = [];
    const addSelect = (key, label, options, read) => {
      if (options.length < 2) return;
      const select = el("select", { className: "form-select" }, new Option("All", ""));
      options.forEach((o) => select.append(new Option(o.charAt(0).toUpperCase() + o.slice(1), o)));
      field(label, select);
      selects.push({ select, read: read || ((item) => values(item, key)) });
    };
    (root.dataset.lfFacets || "").split(",").filter(Boolean).forEach((spec) => {
      const [key, label] = spec.split(":");
      const found = [...new Set(items.flatMap((item) => values(item, key)))];
      found.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      addSelect(key, label, found);
    });

    if (root.hasAttribute("data-lf-progress") && window.PyverseProgress) {
      let map = {};
      try {
        map = await window.PyverseProgress.statusMap();
      } catch {
        map = {};
      }
      addSelect("progress", "Progress", ["solved", "unsolved"],
        (item) => [map[item.dataset.slug] === "solved" ? "solved" : "unsolved"]);
    }

    const status = el("p", { className: "mb-3 font-mono text-xs text-muted" });
    status.setAttribute("role", "status");
    const empty = el("p", {
      className: "font-mono text-sm font-bold text-ink",
      textContent: "Nothing matches. Clear the search or set the dropdowns to All.",
      hidden: true,
    });
    const anchor = root.querySelector("[data-lf-bar]");
    if (anchor) anchor.replaceWith(bar, status, empty);
    else root.prepend(bar, status, empty);

    const apply = () => {
      const query = search.value.trim().toLowerCase();
      let shown = 0;
      items.forEach((item) => {
        const hit = (!query || (item.dataset.title || "").toLowerCase().includes(query))
          && selects.every(({ select, read }) => !select.value || read(item).includes(select.value));
        item.hidden = !hit;
        if (hit) shown += 1;
      });
      root.querySelectorAll("[data-lf-group]").forEach((group) => {
        group.hidden = !group.querySelector("[data-lf-item]:not([hidden])");
      });
      empty.hidden = shown > 0;
      status.textContent = shown === items.length ? `${shown} shown` : `${shown} of ${items.length} shown`;
    };
    bar.addEventListener("input", apply);
    bar.addEventListener("change", apply);
    apply();
  }

  // Deferred script: the document is parsed by the time this runs.
  document.querySelectorAll("[data-lf]").forEach(init);
})();
