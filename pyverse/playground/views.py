"""``/playground/<library>/``: an editor and an output box. No questions, no grading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from django.contrib.staticfiles import finders
from django.http import Http404
from django.shortcuts import render

from pyverse.catalog.views import _breadcrumbs
from pyverse.playground import hashcodec
from pyverse.playground.libraries import EMBEDDED_TOOLS
from pyverse.playground.libraries import PYODIDE_CDN_URL
from pyverse.playground.libraries import get_library
from pyverse.playground.libraries import get_tool
from pyverse.playground.libraries import load_libraries
from pyverse.playground.tables import read_tables
from pyverse.playground.tables import used_by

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


def hub(request):
    """``/playground/``: one card per library, then one per embedded tool."""
    runtime = size_label(runtime_bytes())
    cards = []
    # Plain Python first (the others build on it), then the rest by title.
    libraries = sorted(
        load_libraries(),
        key=lambda x: (x.slug != "python", x.title.lower()),
    )
    for library in libraries:
        meta = f"{len(library.examples)} examples"
        if library.needs_cdn:
            meta += " · loads Python from a CDN"
        elif runtime:
            meta += f" · first run downloads {runtime}"
        cards.append(
            {
                "title": library.title,
                "description": library.description,
                "path": library.path,
                "kind": "Editor",
                "meta": meta,
                "cta": f"Open {library.title}",
            },
        )
    cards.extend(
        {
            "title": tool.title,
            "description": tool.description,
            "path": tool.path,
            "kind": tool.kind,
            "meta": f"Runs in your browser · embedded from {urlparse(tool.src).netloc}",
            "cta": f"Open {tool.title}",
        }
        for tool in EMBEDDED_TOOLS
    )
    full = [("Home", "/"), ("Playground", "/playground/")]
    ctx = {
        "cards": cards,
        "seo_title": "Python Playground: Python, NumPy, pandas and Jupyter online",
        "seo_description": (
            "Free in-browser playgrounds for Python, NumPy and pandas, plus a full "
            "JupyterLab notebook. Nothing to install, nothing graded, nothing saved."
        ),
        "trail": full[:-1],
        "current": "Playground",
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "playground/hub.html", ctx)


def library_or_tool(request, slug):
    """An embedded tool's page, else the library editor (404 for neither)."""
    tool = get_tool(slug)
    if tool is not None:
        return tool_page(request, tool)
    return library_page(request, slug)


def tool_page(request, tool):
    full = [("Home", "/"), ("Playground", "/playground/"), (tool.title, tool.path)]
    ctx = {
        "tool": tool,
        "seo_title": f"{tool.title}: run it in your browser",
        "seo_description": tool.description,
        "trail": full[:-1],
        "current": tool.title,
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "playground/embed.html", ctx)


def schema_tables(library):
    if library.language != "sql":
        return []
    return read_tables("".join(d.content for d in library.datasets))


def challenge_code(challenge, mark="--", tables=()):
    """The editor's starting text; the engine grades by the first line."""
    lines = [f"challenge: {challenge['id']}", challenge["prompt"]]
    lines += used_by(challenge["solution"], tables)
    return "".join(f"{mark} {line}\n" for line in lines) + "\n"


def sql_practice(request):
    """``/practice/sql/``: every SQL challenge, each opening in the SQLite editor."""
    library = get_library("sqlite")
    tables = schema_tables(library)
    groups = [
        (
            level,
            [
                {**c, "hash": hashcodec.fragment(challenge_code(c, tables=tables))}
                for c in library.challenges
                if c["difficulty"] == level
            ],
        )
        for level in ("Easy", "Medium", "Hard")
    ]
    full = [("Home", "/"), ("Practice", "/practice/"), ("SQL", "/practice/sql/")]
    ctx = {
        "groups": groups,
        "path": library.path,
        "total": len(library.challenges),
        "trail": full[:-1],
        "current": "SQL",
        "breadcrumb_ld": _breadcrumbs(request, full),
        "seo_title": "SQL practice: graded interview-style problems",
        "seo_description": "Solve SQL problems in your browser and get them checked.",
    }
    return render(request, "playground/sql_practice.html", ctx)


def library_page(request, slug):
    library = get_library(slug)
    if library is None:
        raise Http404
    full = [
        ("Home", "/"),
        ("Playground", "/playground/"),
        (f"{library.title} Playground", library.path),
    ]
    engine, mark = "", "--" if library.language == "sql" else "//"
    if library.language != "python":
        source = Path(__file__).parent / "engines" / f"{library.language}.py"
        engine = source.read_text(encoding="utf-8")
    tables = schema_tables(library)
    examples = [{"title": e.title, "code": e.code} for e in library.examples]
    examples += [
        {
            "title": f"Challenge ({c['difficulty']}): {c['title']}",
            "code": challenge_code(c, mark, tables),
        }
        for c in library.challenges
    ]
    ctx = {
        "library": library,
        "tables": tables,
        "size_label": "" if library.needs_cdn else size_label(runtime_bytes()),
        "needs_cdn": library.needs_cdn,
        "pyodide_cdn_url": PYODIDE_CDN_URL,
        "libraries": load_libraries(),
        "tools": EMBEDDED_TOOLS,
        "hash_max": hashcodec.MAX_ENCODED_CHARS,
        "runtime_payload": {
            "packages": list(library.packages),
            "preload": list(library.preload),
            "engine": engine,
            "challenges": list(library.challenges),
            "datasets": [
                {"path": d.path, "content": d.content} for d in library.datasets
            ],
        },
        "page_config": {
            "slug": library.slug,
            "hashMax": hashcodec.MAX_ENCODED_CHARS,
            "language": library.language,
            "examples": examples,
        },
        "seo_title": f"{library.title} Playground: run {library.title} in your browser",
        "seo_description": library.description,
        "trail": full[:-1],
        "current": f"{library.title} Playground",
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "playground/library.html", ctx)
