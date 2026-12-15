"""Warn, loudly and early, when vendored browser assets or the sheets build are missing.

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

UTILITY = Path(__file__).resolve().parents[2] / "utility"
SCRIPT = UTILITY / "vendor_assets.py"
JUPYTERLITE_SCRIPT = UTILITY / "build_jupyterlite.py"


def _load(script: Path):
    spec = importlib.util.spec_from_file_location(script.stem, script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _expected_files() -> list[Path]:
    return _load(SCRIPT).expected_files()


def _jupyterlite_files() -> list[Path]:
    return _load(JUPYTERLITE_SCRIPT).expected_files()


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


@register()
def jupyterlite_present(app_configs, **kwargs):
    """/practice/sheets/ frames a JupyterLite build that is not committed either."""
    if not JUPYTERLITE_SCRIPT.is_file():
        return []
    missing = [
        p for p in _jupyterlite_files() if not p.is_file() or p.stat().st_size == 0
    ]
    if not missing:
        return []
    return [
        CheckWarning(
            "The JupyterLite build is missing, so /practice/sheets/ will show an "
            "empty frame (e.g. " + missing[0].name + ").",
            hint="Run: uv run python utility/build_jupyterlite.py (needs network once)",
            id="pyverse.W002",
        ),
    ]
