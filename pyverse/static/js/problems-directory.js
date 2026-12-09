// DEPRECATED (Practice IA, DEVLOG 2026-12-09): old /problems/ table; page retired. Delete in the follow-up.
/* /problems/ directory: filters over /problems/index.json.
 *
 * State lives in the query string (?difficulty=easy&pattern=two-pointers&...)
 * so every filtered view is a shareable URL. `status` comes from the local
 * progress store (PyverseProgress) and never leaves the browser.
 *
 * Index row: [slug, title, difficulty, subject, [patterns], [techniques],
 *             [companies], [sheets]]; vocabularies are [slug, label] pairs.
 */
(() => {
  const app = document.getElementById("pd-app");
  if (!app) return;
  const form = document.getElementById("pd-filters");
  const list = document.getElementById("pd-list");
  const count = document.getElementById("pd-count");
  const more = document.getElementById("pd-more");
  const pageSize = Number(app.dataset.pageSize) || 100;
  const indexUrl = new URL(app.dataset.indexUrl, location.href);
  // Exported pages use relative URLs ending in index.html; a live server does not.
  const exported = !app.dataset.indexUrl.startsWith("/");
  const base = new URL(".", indexUrl);
  const linkFor = (slug) => base + slug + "/" + (exported ? "index.html" : "");

  const AXES = [
    { key: "difficulty", label: "Difficulty", vocab: "d", row: 2, single: true },
    { key: "subject", label: "Subject", vocab: "s", row: 3, single: true, tree: true },
    { key: "pattern", label: "Pattern", vocab: "pa", row: 4 },
    { key: "technique", label: "Technique", vocab: "te", row: 5 },
    { key: "company", label: "Company", vocab: "co", row: 6 },
    { key: "sheet", label: "Sheet", vocab: "sh", row: 7 },
  ];
  const STATUSES = [
    ["solved", "Solved"],
    ["attempted", "Attempted"],
    ["todo", "Not started"],
  ];

  let data;
  let statuses = {};
  let shown = pageSize;
  const params = new URLSearchParams(location.search);
  const state = {};
  AXES.forEach((a) => { state[a.key] = params.get(a.key) || ""; });
  state.status = params.get("status") || "";
  state.q = params.get("q") || "";

  const slugOf = (axis, i) => (axis.vocab === "d" ? data.d[i] : data[axis.vocab][i][0]);
  const labelOf = (axis, i) => (axis.vocab === "d" ? cap(data.d[i]) : data[axis.vocab][i][1]);
  const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  function select(name, label, options) {
    const wrap = document.createElement("label");
    wrap.className = "grid gap-1 font-mono text-[12px] text-muted";
    wrap.append(label);
    const el = document.createElement("select");
    el.name = name;
    el.className = "min-h-11 border border-line bg-paper px-2 text-body-txt sm:min-h-9";
    el.append(new Option("All", ""));
    options.forEach(([value, text]) => el.append(new Option(text, value)));
    el.value = state[name];
    el.addEventListener("change", () => { state[name] = el.value; shown = pageSize; update(); });
    wrap.append(el);
    return wrap;
  }

  function buildForm() {
    const search = document.createElement("label");
    search.className = "grid gap-1 font-mono text-[12px] text-muted";
    search.append("Search");
    const input = document.createElement("input");
    input.type = "search";
    input.name = "q";
    input.value = state.q;
    input.className = "min-h-11 border border-line bg-paper px-2 text-body-txt sm:min-h-9";
    input.addEventListener("input", () => { state.q = input.value; shown = pageSize; update(); });
    search.append(input);
    form.append(search);
    AXES.forEach((axis) => {
      const vocab = axis.vocab === "d" ? data.d.map((d) => [d, cap(d)]) : data[axis.vocab];
      if (!vocab.length) return; // no empty dropdowns
      form.append(select(axis.key, axis.label, vocab.map(([v, t]) => [v, t])));
    });
    form.append(select("status", "Status", STATUSES));
    form.addEventListener("submit", (e) => e.preventDefault());
    form.hidden = false;
  }

  function matches(row) {
    for (const axis of AXES) {
      const want = state[axis.key];
      if (!want) continue;
      const value = row[axis.row];
      if (axis.single) {
        if (axis.key === "subject") {
          const path = data.s[value][0];
          if (path !== want && !path.startsWith(want + "/")) return false;
        } else if (slugOf(axis, value) !== want) {
          return false;
        }
      } else if (!value.some((i) => slugOf(axis, i) === want)) {
        return false;
      }
    }
    if (state.status && (statuses[row[0]] || "todo") !== state.status) return false;
    if (state.q && !row[1].toLowerCase().includes(state.q.trim().toLowerCase())) return false;
    return true;
  }

  function writeUrl() {
    const next = new URLSearchParams();
    Object.entries(state).forEach(([k, v]) => { if (v) next.set(k, v); });
    const qs = next.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
  }

  function render() {
    const rows = data.p.filter(matches);
    list.replaceChildren();
    rows.slice(0, shown).forEach((row) => {
      const li = document.createElement("li");
      li.dataset.slug = row[0];
      const status = statuses[row[0]] || "todo";
      li.dataset.status = status;
      const mark = document.createElement("span");
      mark.setAttribute("aria-hidden", "true");
      mark.textContent = status === "solved" ? "✓ " : status === "attempted" ? "• " : "";
      const a = document.createElement("a");
      a.href = linkFor(row[0]);
      a.className = "font-bold underline underline-offset-4";
      a.textContent = row[1];
      const meta = document.createElement("span");
      meta.className = "font-mono text-[12px] text-muted";
      meta.textContent = " " + cap(data.d[row[2]]) + " · " + data.s[row[3]][1];
      li.append(mark, a, meta);
      list.append(li);
    });
    count.textContent = rows.length + " of " + data.p.length + " problems";
    more.hidden = rows.length <= shown;
  }

  function update() { writeUrl(); render(); }

  more.addEventListener("click", () => { shown += pageSize; render(); });

  fetch(indexUrl)
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(async (json) => {
      data = json;
      if (window.PyverseProgress) {
        try { statuses = await window.PyverseProgress.statusMap(); } catch { statuses = {}; }
      }
      buildForm();
      render();
    })
    .catch(() => { count.textContent = "The problem list could not be loaded. Use the lists below."; });
})();
