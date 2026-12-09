"""Warn, loudly and early, when the vendored browser assets are missing.

Pyodide (the in-browser Python), CodeMirror and Viz.js are gitignored: a fresh
clone has none of them until `utility/vendor_assets.py` runs. Without them every
page that runs Python dies in the browser (`CodeMirror is not defined`, a 404 on
pyodide.js) and the learner just sees "Loading Python…". This shows up in
`runserver`, `check` and `migrate` instead.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from django.core.checks import Warning as CheckWarning
from django.core.checks import register

SCRIPT = Path(__file__).resolve().parents[2] / "utility" / "vendor_assets.py"


def _expected_files() -> list[Path]:
    spec = importlib.util.spec_from_file_location("vendor_assets", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.expected_files()


@register()
def vendored_assets_present(app_configs, **kwargs):
    if not SCRIPT.is_file():  # an installed package without the repo's utility/
        return []
    missing = [p for p in _expected_files() if not p.is_file() or p.stat().st_size == 0]
    if not missing:
        return []
    return [
        CheckWarning(
            f"{len(missing)} vendored browser file(s) are missing, so Python "
            "will not load in the browser (e.g. " + missing[0].name + ").",
            hint="Run: uv run python utility/vendor_assets.py   (needs npm)",
            id="pyverse.W001",
        ),
    ]
