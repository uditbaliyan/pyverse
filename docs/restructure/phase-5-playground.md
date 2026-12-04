# Phase 5: Playground (findings and decisions)

## How Python runs in the browser today (verified in code)

| Page | Runtime | Pyodide loaded from |
|---|---|---|
| Problem (`coding/problem_page.html`), Lab (`labs/lab_page.html`), Lesson (`lms/lesson_page.html`) | `static/js/pyverse-runtime.js` → worker `static/js/pyverse-runner.js` | **vendored**: `data-pyodide="{% static 'vendor/pyodide/0.27.7/pyodide.js' %}"` |
| `pyverse-runner.js` itself | default `PYODIDE_URL` | `https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js`, used **only** if a page passes no `pyodideUrl` (none of the shipped pages does) |
| `labs/static/labs/js/gym-worker.js` | own worker | `https://cdn.jsdelivr.net/pyodide/v<version>/full/pyodide.js`: a third-party fetch. Wired in through `labs/gym_models.py` (`static("labs/js/gym-worker.js")`). Existing fact, reported; untouched (labs are out of scope) |

`utility/vendor_assets.py` vendors, for Pyodide 0.27.7: `pyodide.js`, `pyodide.asm.js`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json` (about 13.5 MB). **Core only: no package wheels.** No CSP is configured in settings or templates. The third-party hosts already on every page (Google Fonts, `cdn.jsdelivr.net` for Alpine) are identical on the playground page; it adds none. After the runtime is loaded, running code needs no network (verified, below). A page reload offline depends on the HTTP cache of the host; there is no service worker.

## What was built

- `pyverse/playground/`: `libraries.py` (strict TOML schema, `LibraryError` lists every problem), `library_configs/python.toml`, `views.py`, `urls.py`, `hashcodec.py`, `templatetags/playground_tags.py`, `check_playground` command.
- `static/js/playground-worker.js`: a worker speaking the **same protocol** as `pyverse-runner.js` (`init`/`ready`/`fatal`, `exec`/`result`/`error`), so the page side is the unchanged `pyverse-runtime.js` (watchdog, restart, `pyverse:runtime` events). It exists because `pyverse-runner.js`'s `exec` calls the Practice grader (`_pyExec`), which a plain program run does not have. No new runtime, same vendored Pyodide, no CDN fallback.
- `static/js/playground.js` (page), `static/js/playground-hash.js` (share format), `templates/playground/library.html`, `templates/playground/open_in_playground.html`.
- Share format: `#code=<tag>.<body>`; tag `z` = raw-deflate (`CompressionStream("deflate-raw")`), tag `b` = plain UTF-8; body is unpadded base64url. Python twin in `hashcodec.py` so server-rendered links are valid in static HTML. Links over 6000 characters are not offered. Decoding is capped at 100,000 bytes (decompression-bomb guard).
- The runtime is injected by `playground.js` on the first **Run**, not by the page markup.

## Gate for pandas, NumPy, Matplotlib (step 8): NOT enabled, needs approval

All three are in the vendored `pyodide-lock.json` (Pyodide 0.27.7, Python 3.12.7), but their wheels are **not** vendored; loading them today would fetch from a third-party host. Wheel sizes (measured from the official `pyodide-0.27.7.tar.bz2` release archive):

| Package | Version | With dependencies |
|---|---|---|
| numpy | 2.0.2 | 3.1 MB |
| pandas | 2.2.3 | 9.5 MB (pandas, numpy, pytz, python-dateutil, six) |
| matplotlib | 3.8.4 | 12.9 MB (13 wheels incl. numpy, pillow, fonttools, kiwisolver, contourpy) |
| all three | | 18.6 MB on top of the ~13.5 MB core |

To enable: vendor the wheels listed in the lock file (the npm `pyodide` package does not contain them; they come from the GitHub release archive or the CDN), then add the package names to `ENABLED_PACKAGES` in `libraries.py` and write `library_configs/<slug>.toml`. Until then a config naming a package fails validation. Matplotlib also needs an output surface (canvas/figure display) the playground does not have yet. Sample datasets must be synthetic and are written by `datasets` entries in the config (supported by the worker, none shipped).
