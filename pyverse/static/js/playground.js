/* Playground page: editor, examples, run, share link. Loaded on /playground/<library>/ only.
 *
 * The Python runtime is NOT loaded with the page. The first press of Run injects
 * pyverse-runtime.js (which starts the worker and Pyodide); until then the page is
 * an editor and a size notice. After "ready" no network is needed to run code.
 */
(function () {
  "use strict";

  var app = document.getElementById("pg-app");
  if (!app) return;
  var Hash = window.PlaygroundHash;
  var config = JSON.parse(document.getElementById("pg-config").textContent);
  var textarea = document.getElementById("pg-code");
  var output = document.getElementById("pg-out");
  var statusEl = document.getElementById("pg-status");
  var runBtn = document.getElementById("pg-run");
  var shareBtn = document.getElementById("pg-share");
  var clearBtn = document.getElementById("pg-clear");
  var traceBtn = document.getElementById("pg-trace");
  if (traceBtn && config.language !== "python") traceBtn.hidden = true;
  var traceSection = document.getElementById("trace-section");
  var examples = document.getElementById("pg-examples");
  var shareRow = document.getElementById("pg-share-row");
  var shareUrl = document.getElementById("pg-share-url");

  var editor = null;
  var running = false;
  var runtime = null; // Promise<boolean>, set by the first Run

  function setState(state) {
    app.dataset.state = state;
  }

  function say(text) {
    statusEl.textContent = text;
  }

  function absolute(url) {
    return new URL(url, document.baseURI).href;
  }

  function getCode() {
    return editor ? editor.getValue() : textarea.value;
  }

  function setCode(code) {
    if (editor) editor.setValue(code);
    else textarea.value = code;
  }

  // prefix: the line that asks the SQL engine to grade (Submit).
  function program(prefix) {
    var head = typeof prefix === "string" ? prefix : "";
    if (config.inputVar) {
      var input = document.getElementById("pg-input").value;
      head = config.inputVar + " = " + JSON.stringify(input) + "\n" + head;
    }
    var tail = typeof prefix === "string" ? config.submitSuffix || "" : "";
    return head + getCode() + tail;
  }

  function run(prefix) {
    if (running) return;
    running = true;
    runBtn.disabled = true;
    output.textContent = "";
    delete output.dataset.status;
    ensureRuntime()
      .then(function (ok) {
        if (!ok) {
          output.textContent = "The Python runtime could not start. Reload the page to try again.";
          output.dataset.status = "ERROR";
          return null;
        }
        setState("running");
        say("Running…");
        return window.PyverseRuntime.exec(program(prefix), false, "{}").then(function (result) {
          var meta = {};
          try {
            meta = JSON.parse(result[0]);
          } catch (error) {
            meta = {};
          }
          output.textContent = result[1] || (meta.status === "OK" ? "(the program printed nothing)" : "");
          output.dataset.status = meta.status || "ERROR";
          setState("ready");
          say(meta.status === "OK" ? "Done in " + meta.latency + " ms." : "Finished with an error.");
        });
      })
      .then(
        function () {
          running = false;
          runBtn.disabled = false;
        },
        function () {
          running = false;
          runBtn.disabled = false;
        }
      );
  }

  // Trace: step through the whole program line by line (the Labs tracer, in the
  // same worker as Run). Needs the tracer include and tutor-view.js on the page.
  function trace() {
    if (running || !traceSection || !window.PyverseLab) return;
    running = true;
    runBtn.disabled = true;
    traceBtn.disabled = true;
    ensureRuntime()
      .then(function (ok) {
        if (!ok) {
          say("The Python runtime could not start. Reload the page to try again.");
          return null;
        }
        say("Tracing…");
        return window.PyverseRuntime.labTrace(getCode()).then(function (raw) {
          traceSection.classList.remove("hidden");
          window.PyverseLab.show(raw);
          window.PyverseLab.setMode("line");
          traceSection.scrollIntoView({ behavior: "smooth", block: "start" });
          setState("ready");
          say("Traced. Step with Forward and Back.");
        });
      })
      .then(
        function () {
          running = false;
          runBtn.disabled = false;
          traceBtn.disabled = false;
        },
        function (error) {
          say("Tracing failed: " + error);
          running = false;
          runBtn.disabled = false;
          traceBtn.disabled = false;
        }
      );
  }

  // First Run: add the runtime script. pyverse-runtime.js reads its own data-*
  // attributes (document.currentScript) and starts the worker straight away.
  function ensureRuntime() {
    if (runtime) return runtime;
    runtime = new Promise(function (resolve) {
      var size = app.dataset.sizeLabel;
      say("Loading Python" + (size ? " (about " + size + ", first time only)" : "") + "…");
      setState("loading");
      document.addEventListener("pyverse:runtime", function (event) {
        var state = event.detail.state;
        if (state === "ready") {
          setState("ready");
          if (!running) say("Python is ready.");
          resolve(true);
        } else if (state === "restarting") {
          setState("loading");
          say("Restarting Python…");
        } else if (state === "failed") {
          setState("failed");
          say("Python failed to start: " + (event.detail.error || "unknown error"));
          resolve(false);
        }
      });
      var script = document.createElement("script");
      script.src = absolute(app.dataset.runtimeSrc);
      script.setAttribute("data-worker", absolute(app.dataset.workerSrc));
      script.setAttribute("data-pyodide", absolute(app.dataset.pyodideSrc));
      script.onerror = function () {
        setState("failed");
        say("Could not load the Python runtime.");
        resolve(false);
      };
      document.body.appendChild(script);
    });
    return runtime;
  }

  function loadFromHash() {
    if (!Hash) return Promise.resolve(false);
    var wanted = /^#?code=/.test(location.hash);
    return Hash.decode(location.hash).then(function (code) {
      if (code === null) {
        if (wanted) say("The code in this link could not be read.");
        return false;
      }
      if (code !== getCode()) setCode(code);
      say("Loaded the code from the link.");
      return true;
    });
  }

  function share() {
    Hash.encode(getCode()).then(function (value) {
      if (value.length > config.hashMax) {
        say("This program is too long to share as a link.");
        return;
      }
      history.replaceState(null, "", "#code=" + value);
      shareUrl.value = location.href;
      shareRow.hidden = false;
      shareUrl.select();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(location.href).then(
          function () {
            say("Link copied.");
          },
          function () {
            say("Link ready: copy it from the box.");
          }
        );
      } else {
        say("Link ready: copy it from the box.");
      }
    });
  }

  function build() {
    if (window.CodeMirror) {
      editor = window.CodeMirror.fromTextArea(textarea, {
        mode: { python: "python", sql: "text/x-sqlite" }[config.language] || null,
        lineNumbers: true,
        indentUnit: 4,
        matchBrackets: true,
        autoCloseBrackets: true,
        styleActiveLine: true,
        extraKeys: {
          "Ctrl-/": "toggleComment",
          "Cmd-/": "toggleComment",
          "Shift-Tab": "indentLess",
          "Ctrl-Enter": function () {
            run();
          },
          "Cmd-Enter": function () {
            run();
          },
          Tab: function (cm) {
            if (cm.somethingSelected()) cm.indentSelection("add");
            else cm.replaceSelection("    ", "end");
          },
        },
      });
      var columns = [];
      JSON.parse(document.getElementById("pyverse-payload").textContent).datasets.forEach(function (dataset) {
        (dataset.content.match(/CREATE TABLE [^;]+/g) || []).forEach(function (ddl) {
          columns = columns.concat(ddl.slice(13).match(/[A-Za-z_]\w+/g) || []);
        });
      });
      if (window.PyverseComplete) window.PyverseComplete(editor, columns);
    } else {
      textarea.addEventListener("keydown", function (event) {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") run();
      });
    }
    config.examples.forEach(function (example, index) {
      var option = document.createElement("option");
      option.value = String(index);
      option.textContent = example.title;
      examples.appendChild(option);
    });
    examples.addEventListener("change", function () {
      var picked = config.examples[Number(examples.value)];
      if (!picked) return;
      setCode(picked.code);
      history.replaceState(null, "", location.pathname + location.search);
      shareRow.hidden = true;
      say("Loaded the example \u201c" + picked.title + "\u201d.");
      examples.value = "";
    });
    runBtn.addEventListener("click", function () {
      run();
    });
    var submitBtn = document.getElementById("pg-submit");
    if (submitBtn) {
      submitBtn.addEventListener("click", function () {
        run(config.submitPrefix);
      });
    }
    if (traceBtn) traceBtn.addEventListener("click", trace);
    shareBtn.addEventListener("click", share);
    clearBtn.addEventListener("click", function () {
      setCode(config.starter || "");
      output.textContent = "";
      history.replaceState(null, "", location.pathname + location.search);
      shareRow.hidden = true;
      say("Editor cleared.");
    });
    window.addEventListener("hashchange", loadFromHash);
    app.hidden = false;
    setState("idle");
    loadFromHash();
  }

  build();
  if (editor) editor.refresh(); // it was created while the page part was hidden
})();
