"""``/playground/<library>/``: an editor and an output box. No questions, no grading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from django.contrib.staticfiles import finders
from django.http import Http404
from django.shortcuts import render

from pyverse.catalog.views import _breadcrumbs
from pyverse.playground import hashcodec
from pyverse.playground.libraries import PYODIDE_CDN_URL
from pyverse.playground.libraries import get_library
from pyverse.playground.libraries import load_libraries

PYODIDE_DIR = "vendor/pyodide/0.27.7/"
# What the browser downloads before the first program can run.
RUNTIME_FILES = (
    "pyodide.js",
    "pyodide.asm.js",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
)


@lru_cache(maxsize=1)
def runtime_bytes() -> int | None:
    """Size of the vendored runtime files, or ``None`` if one is not vendored."""
    total = 0
    for name in RUNTIME_FILES:
        found = finders.find(PYODIDE_DIR + name)
        if not found:
            return None
        total += Path(found).stat().st_size
    return total


def size_label(size: int | None) -> str:
    if not size:
        return ""
    return f"{round(size / 1_000_000)} MB"


def library_page(request, slug):
    library = get_library(slug)
    if library is None:
        raise Http404
    full = [("Home", "/"), (f"{library.title} Playground", library.path)]
    ctx = {
        "library": library,
        "size_label": "" if library.needs_cdn else size_label(runtime_bytes()),
        "needs_cdn": library.needs_cdn,
        "pyodide_cdn_url": PYODIDE_CDN_URL,
        "libraries": load_libraries(),
        "hash_max": hashcodec.MAX_ENCODED_CHARS,
        "runtime_payload": {
            "packages": list(library.packages),
            "preload": list(library.preload),
            "datasets": [
                {"path": d.path, "content": d.content} for d in library.datasets
            ],
        },
        "page_config": {
            "slug": library.slug,
            "hashMax": hashcodec.MAX_ENCODED_CHARS,
            "examples": [{"title": e.title, "code": e.code} for e in library.examples],
        },
        "seo_title": f"{library.title} Playground: run {library.title} in your browser",
        "seo_description": library.description,
        "trail": full[:-1],
        "current": f"{library.title} Playground",
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "playground/library.html", ctx)
