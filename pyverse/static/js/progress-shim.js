/* Legacy progress shim: read-old, write-new.
 * Learners' quiz progress used to be keyed q<pk> in localStorage
 * (pv:drillquiz:solved). Keys are now question uids. On load we translate each
 * legacy key through data/legacy-progress-map.json, add the uid key, and leave
 * the old key in place (old keys stay readable). Idempotent; sets a done flag
 * only after a successful pass, so a failed fetch retries on the next load. */
(() => {
  "use strict";
  if (window.__pvProgressShim) return;
  window.__pvProgressShim = true;
  const SCRIPT = document.currentScript;
  const STORE = "pv:drillquiz:solved";
  const FLAG = "pv:drillquiz:migrated";

  /* Pure, exported for tests: returns a new object, never mutates `solved`. */
  const migrate = (solved, map) => {
    const out = { ...solved };
    for (const [legacy, uid] of Object.entries(map)) {
      if (solved[legacy] && !out[uid]) out[uid] = true;
    }
    return out;
  };
  window.pvMigrateProgress = migrate;

  const run = async () => {
    try {
      if (localStorage.getItem(FLAG)) return;
      const solved = JSON.parse(localStorage.getItem(STORE)) || {};
      if (!Object.keys(solved).some((k) => /^q\d+$/.test(k))) {
        localStorage.setItem(FLAG, "1");
        return;
      }
      const url = SCRIPT?.dataset.map || "/static/data/legacy-progress-map.json";
      const res = await fetch(url);
      if (!res.ok) return;
      localStorage.setItem(STORE, JSON.stringify(migrate(solved, await res.json())));
      localStorage.setItem(FLAG, "1");
      document.dispatchEvent(new Event("pv:progress-migrated"));
    } catch { /* private mode or offline: try again next load */ }
  };
  if (typeof module !== "undefined") module.exports = { migrate };
  else run();
})();
