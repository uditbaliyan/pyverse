/* Dedicated worker for the Playground: runs a plain Python program.
 *
 * Same message protocol as pyverse-runner.js, so the page side is the existing
 * pyverse-runtime.js (watchdog, restart, `pyverse:runtime` events) unchanged:
 *
 *   main -> worker  {type:"init", sources, payload:"<json>", pyodideUrl}
 *                   {type:"exec", id, code, isSubmit, customJson}
 *                   {type:"lab",  id, code, limit}   trace a whole program (the Gym)
 *   worker -> main  {type:"ready"} | {type:"fatal", error}
 *                   {type:"result", id, value:[metaJson, log]} | {type:"error", id, error}
 *
 * `payload` is {packages, preload, datasets}. The Pyodide URL must come from the
 * page (the vendored copy); there is deliberately no CDN fallback here.
 * `input()` sees end-of-file: there is no keyboard prompt in a worker.
 */
"use strict";

// The tracer (`includes/tracer_runtime.html`) is the Practice/Labs Python, written
// for PyScript on the main thread. Same shim as pyverse-runner.js gives it the few
// browser objects it touches, so the Gym traces with the one shipped tracer.
var payloadText = "";
self.window = self;
self.document = {
  createElement: function () {
    return {};
  },
  head: { appendChild: function () {} },
  body: { dataset: {} },
  getElementById: function (id) {
    return { textContent: id === "pyverse-payload" ? payloadText : "" };
  },
};

var MAX_LOG = 200000; // characters shown
var MAX_BYTES = 800000; // bytes kept while a program runs (an endless print loop)
var pyodide = null;
var runProgram = null;
var bytes = [];
var clipped = false;

var HARNESS = [
  "import sys, traceback",
  "def _pg_run(code):",
  "    g = {'__name__': '__main__'}",
  "    ok = True",
  "    try:",
  "        exec(compile(code, '<playground>', 'exec'), g)",
  "    except SystemExit:",
  "        pass",
  "    except BaseException:",
  "        et, ev, tb = sys.exc_info()",
  "        traceback.print_exception(et, ev, tb.tb_next)",
  "        ok = False",
  "    finally:",
  "        sys.stdout.flush()",
  "        sys.stderr.flush()",
  "    return ok",
].join("\n");

// Raw bytes, not "batched" lines: batched mode holds an unterminated line (an
// input() prompt, print(end="")) until the next newline, so it would surface in
// the NEXT run's output. stdout and stderr share one sink, which keeps their order.
function collect(byte) {
  if (bytes.length < MAX_BYTES) bytes.push(byte & 255);
  else clipped = true;
}

self.onmessage = async function (event) {
  var msg = event.data;
  try {
    if (msg.type === "init") {
      if (!msg.pyodideUrl) throw new Error("no Pyodide URL was given");
      payloadText = msg.payload || "";
      var config = JSON.parse(msg.payload || "{}");
      importScripts(msg.pyodideUrl);
      pyodide = await self.loadPyodide();
      pyodide.setStdout({ raw: collect });
      pyodide.setStderr({ raw: collect });
      pyodide.setStdin({
        stdin: function () {
          return undefined;
        },
      });
      if (config.packages && config.packages.length) await pyodide.loadPackage(config.packages);
      (config.datasets || []).forEach(function (file) {
        var parts = file.path.split("/");
        var dir = parts.slice(0, -1).join("/");
        if (dir) pyodide.FS.mkdirTree(dir);
        pyodide.FS.writeFile(file.path, file.content);
      });
      pyodide.runPython(HARNESS);
      var sources = msg.sources || [];
      for (var i = 0; i < sources.length; i += 1) {
        await pyodide.runPythonAsync(sources[i]);
      }
      runProgram = pyodide.globals.get("_pg_run");
      if (config.engine) {
        pyodide.globals.set("_CHALLENGES_JSON", JSON.stringify(config.challenges || []));
        pyodide.runPython(config.engine);
        runProgram = pyodide.globals.get("_pg_engine");
      }
      (config.preload || []).forEach(function (name) {
        pyodide.runPython("import " + name);
      });
      self.postMessage({ type: "ready" });
      return;
    }
    if (msg.type === "lab") {
      // Trace a whole program line by line (same JSON as the Labs page).
      if (typeof self._pvTrace !== "function") throw new Error("the tracer is not loaded on this page");
      self.postMessage({ type: "result", id: msg.id, value: String(self._pvTrace(msg.code || "", msg.limit || null)) });
      return;
    }
    if (msg.type === "exec") {
      bytes = [];
      clipped = false;
      var started = Date.now();
      var ok = runProgram(msg.code || "");
      var text = new TextDecoder("utf-8").decode(Uint8Array.from(bytes));
      if (clipped || text.length > MAX_LOG) text = text.slice(0, MAX_LOG) + "\n… output truncated";
      var meta = JSON.stringify({ status: ok ? "OK" : "ERROR", latency: Date.now() - started });
      self.postMessage({ type: "result", id: msg.id, value: [meta, text] });
    }
  } catch (error) {
    var detail = String((error && error.message) || error);
    self.postMessage(
      msg.type === "init" ? { type: "fatal", error: detail } : { type: "error", id: msg.id, error: detail }
    );
  }
};
