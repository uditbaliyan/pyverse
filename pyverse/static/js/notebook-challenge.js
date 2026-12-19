/* Notebook challenges (/notebooks/…).
 *
 *  - Index page: marks the challenges the learner has solved.
 *  - Challenge page: Run / Run tests / Reset, a gated solution, autosave.
 *
 * Python runs through PyverseRuntime.notebook(cells) (js/pyverse-runtime.js): a
 * killable worker, one fresh shared namespace per call (Jupyter's "Run all").
 * Cells sent: [__name__ shim, helper module, your code, (unit test)]. The shim
 * makes `if __name__ == "__main__": main()` in ICC's test files fire.
 *
 * Progress lives in localStorage under `pv-notebook:<chapter>/<slug>` (separate
 * from the Practice IndexedDB store, which is keyed by problem slug).
 */
(function () {
  "use strict";

  function get(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }
  function put(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch (error) {
      /* private mode: nothing is remembered */
    }
  }
  function $(id) {
    return document.getElementById(id);
  }

  function markIndex() {
    var cards = document.querySelectorAll("[data-nb-key]");
    var solved = 0;
    Array.prototype.forEach.call(cards, function (card) {
      if (get("pv-notebook:" + card.getAttribute("data-nb-key")) === "1") {
        card.setAttribute("data-solved", "1");
        solved += 1;
      }
    });
    var tiles = document.querySelectorAll("[data-nb-chapter]");
    Array.prototype.forEach.call(tiles, function (tile) {
      var keys = tile.getAttribute("data-nb-chapter").split(",");
      var n = keys.filter(function (k) { return get("pv-notebook:" + k) === "1"; }).length;
      var out = tile.querySelector("[data-nb-solved]");
      if (out && n) out.textContent = n + " of " + keys.length;
    });
    var line = $("nb-progress");
    if (line) line.textContent = solved + " of " + line.getAttribute("data-total") + " solved";
  }

  var configEl = $("nb-config");
  if (!configEl) {
    markIndex();
    return;
  }

  var cfg = JSON.parse(configEl.textContent);
  var KEY = "pv-notebook:" + cfg.key;
  var area = $("nb-code");
  var editor = null;
  var busy = false;

  function code() {
    return editor ? editor.getValue() : area.value;
  }
  function setCode(text) {
    if (editor) editor.setValue(text);
    else area.value = text;
    put(KEY + ":code", text);
  }

  area.value = get(KEY + ":code") || cfg.starter;
  if (window.CodeMirror) {
    editor = window.CodeMirror.fromTextArea(area, {
      mode: "python",
      lineNumbers: true,
      indentUnit: 4,
      matchBrackets: true,
      autoCloseBrackets: true,
      extraKeys: {
        Tab: function (cm) {
          cm.replaceSelection("    ", "end");
        },
        "Ctrl-Enter": function () {
          run(false);
        },
        "Cmd-Enter": function () {
          run(false);
        },
      },
    });
    editor.on("change", function () {
      put(KEY + ":code", editor.getValue());
    });
  } else {
    area.addEventListener("input", function () {
      put(KEY + ":code", area.value);
    });
  }

  $("nb-solved").hidden = get(KEY) !== "1";
  $("nb-solution").textContent = cfg.solution;

  function setButtons(enabled) {
    $("nb-run").disabled = !enabled;
    $("nb-test").disabled = !enabled;
  }

  function status() {
    var runtime = window.PyverseRuntime;
    var state = runtime ? runtime.state() : { state: "failed", error: "runtime missing" };
    var label = {
      loading: "Loading Python…",
      ready: "Python ready",
      restarting: "Python restarted",
      failed: "Python unavailable" + (state.error ? ": " + state.error : ""),
    }[state.state];
    $("nb-status").textContent = label || "";
    setButtons(state.state === "ready" && !busy);
  }
  document.addEventListener("pyverse:runtime", status);
  status();

  function tail(text) {
    var lines = String(text || "").replace(/\s+$/, "").split("\n");
    return lines.slice(-9).join("\n");
  }

  function show(id, ok, text) {
    var box = $(id);
    box.setAttribute("data-status", ok ? "ok" : "error");
    box.textContent = text || (ok ? "(no output)" : "");
  }

  // Cells: 0 shim, 1 helper, 2 your code, 3 unit test.
  function run(withTest) {
    if (busy || !window.PyverseRuntime || !window.PyverseRuntime.ready()) return;
    busy = true;
    setButtons(false);
    var cells = [
      { type: "code", source: '__name__ = "__main__"' },
      { type: "code", source: cfg.prelude },
      { type: "code", source: code() },
    ];
    if (withTest) cells.push({ type: "code", source: cfg.test });
    var outId = withTest ? "nb-out-test" : "nb-out-code";
    $("nb-status").textContent = "Running…";
    window.PyverseRuntime.notebook(cells)
      .then(function (raw) {
        var result = JSON.parse(raw);
        if (result.error) {
          show(outId, false, result.error);
          return;
        }
        var out = result.cells || [];
        // Show everything up to and including the first cell that raised.
        var text = [];
        var failed = false;
        for (var i = 1; i < out.length && !failed; i += 1) {
          if (i === 1 && !out[i].error) continue; // the helper is quiet when it works
          if (out[i].stdout) text.push(out[i].stdout.replace(/\s+$/, ""));
          if (out[i].error) {
            text.push(tail(out[i].error));
            failed = true;
          }
        }
        show(outId, !failed, text.join("\n"));
        if (withTest && !failed) {
          put(KEY, "1");
          $("nb-solved").hidden = false;
        }
      })
      .catch(function (error) {
        show(outId, false, "RuntimeError: " + error.message);
      })
      .then(function () {
        busy = false;
        status();
      });
  }

  $("nb-run").addEventListener("click", function () {
    run(false);
  });
  $("nb-test").addEventListener("click", function () {
    run(true);
  });
  $("nb-reset").addEventListener("click", function () {
    if (window.confirm("Reset your code to the starting skeleton?")) setCode(cfg.starter);
  });
  $("nb-algo-btn").addEventListener("click", function () {
    $("nb-algo-body").hidden = false;
    $("nb-algo-btn").hidden = true;
  });
  $("nb-reveal").addEventListener("click", function () {
    if (window.confirm("Show the reference solution? The algorithm notes are a gentler hint.")) {
      $("nb-solution-cell").hidden = false;
      $("nb-gate").hidden = true;
    }
  });
  $("nb-use").addEventListener("click", function () {
    setCode(cfg.solution);
  });
})();
