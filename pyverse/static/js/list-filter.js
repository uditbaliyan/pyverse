/* Search box + one dropdown per facet for any server-rendered list.
 *
 *   <div data-lf data-lf-facets="level:Level,topic:Topic" [data-lf-progress]
 *        [data-lf-page="24"]  show this many per group, then "Show more"
 *        [data-lf-url]>       keep search and dropdowns in the query string
 *     <div|details data-lf-group>               optional; hidden when empty,
 *                                               <details> open while filtering
 *       <li data-lf-item data-title="two sum" data-level="Easy"
 *           data-topic="Arrays|Hashing" data-slug="two-sum"
 *           data-search="extra words the search box matches">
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
      selects.push({ key, select, read: read || ((item) => values(item, key)) });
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
      textContent: "Nothing matches. Clear the search and filters to see everything.",
      hidden: true,
    });
    const clear = el("button", { type: "button", className: "btn btn-sm", textContent: "Clear filters", hidden: true });
    bar.append(clear);
    const anchor = root.querySelector("[data-lf-bar]");
    if (anchor) anchor.replaceWith(bar, status, empty);
    else root.prepend(bar, status, empty);

    // Groups unfold on their own while filtering, then go back to how they were.
    const groups = [...root.querySelectorAll("[data-lf-group]")];
    const pageSize = Number(root.dataset.lfPage) || Infinity;
    const scopes = (groups.length ? groups : [root]).map((node) => {
      const own = [...node.querySelectorAll("[data-lf-item]")];
      const scope = { node, own, limit: pageSize, wasOpen: node.open, more: null };
      if (own.length > pageSize) {
        scope.more = el("button", { type: "button", className: "btn btn-secondary mt-4" });
        scope.more.addEventListener("click", () => {
          const next = own.filter((item) => item.hidden && item.dataset.lfHit)[0];
          scope.limit += pageSize;
          apply();
          next?.querySelector("a")?.focus();
        });
        node.append(scope.more);
      }
      return scope;
    });

    let filtering = false;
    const apply = () => {
      const words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      const active = words.length > 0 || selects.some(({ select }) => select.value);
      let matches = 0;
      scopes.forEach((scope) => {
        let hits = 0;
        scope.own.forEach((item) => {
          const text = `${item.dataset.title || ""} ${item.dataset.search || ""}`.toLowerCase();
          const hit = words.every((word) => text.includes(word))
            && selects.every(({ select, read }) => !select.value || read(item).includes(select.value));
          if (hit) hits += 1;
          item.dataset.lfHit = hit ? "1" : "";
          item.hidden = !hit || hits > scope.limit;
        });
        matches += hits;
        if (scope.more) {
          scope.more.hidden = hits <= scope.limit;
          scope.more.textContent = `Show more (${hits - scope.limit} left)`;
        }
        if (scope.node === root) return;
        scope.node.hidden = hits === 0;
        const count = scope.node.querySelector("[data-lf-count]");
        if (count) count.textContent = hits;
        if (scope.node.tagName === "DETAILS") {
          if (active && !filtering) scope.wasOpen = scope.node.open;
          if (active) scope.node.open = true;
          else if (filtering) scope.node.open = scope.wasOpen;
        }
      });
      filtering = active;
      clear.hidden = !active;
      empty.hidden = matches > 0;
      status.textContent = active ? `${matches} of ${items.length} match` : `${items.length} in total`;
    };

    const keepUrl = root.hasAttribute("data-lf-url");
    const controls = [["q", search], ...selects.map(({ key, select }) => [key, select])];
    const writeUrl = () => {
      const url = new URL(window.location.href);
      controls.forEach(([key, control]) => {
        if (control.value) url.searchParams.set(key, control.value);
        else url.searchParams.delete(key);
      });
      window.history.replaceState(null, "", url);
    };
    const changed = () => {
      scopes.forEach((scope) => { scope.limit = pageSize; });
      apply();
      if (keepUrl) writeUrl();
    };
    if (keepUrl) {
      const query = new URL(window.location.href).searchParams;
      controls.forEach(([key, control]) => {
        const value = query.get(key);
        if (value === null) return;
        control.value = value;
        // A value the dropdown does not have would leave it blank.
        if (control.tagName === "SELECT" && control.selectedIndex < 0) control.value = "";
      });
    }
    bar.addEventListener("input", changed);
    bar.addEventListener("change", changed);
    clear.addEventListener("click", () => {
      controls.forEach(([, control]) => { control.value = ""; });
      changed();
      search.focus();
    });
    apply();
  }

  // Deferred script: the document is parsed by the time this runs.
  document.querySelectorAll("[data-lf]").forEach(init);
})();
