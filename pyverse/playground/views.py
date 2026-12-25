"""``/playground/<library>/``: an editor and an output box. No questions, no grading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from django.contrib.staticfiles import finders
from django.http import Http404
from django.shortcuts import render

from pyverse.catalog.views import _breadcrumbs
from pyverse.playground import advent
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
    """``/practice/sql/``: the SQL problem list."""
    rows = sql_sheet()
    full = [("Home", "/"), ("Practice", "/practice/"), ("SQL", "/practice/sql/")]
    ctx = {
        "rows": rows,
        "trail": full[:-1],
        "current": "SQL",
        "breadcrumb_ld": _breadcrumbs(request, full),
        "seo_title": "SQL practice: graded interview-style problems",
        "seo_description": "Solve SQL problems in your browser and get them checked.",
    }
    return render(request, "playground/sql_practice.html", ctx)


def runtime_payload(library):
    engine = ""
    if library.language != "python":
        source = Path(__file__).parent / "engines" / f"{library.language}.py"
        engine = source.read_text(encoding="utf-8")
    return {
        "packages": list(library.packages),
        "preload": list(library.preload),
        "engine": engine,
        "challenges": list(library.challenges),
        "datasets": [{"path": d.path, "content": d.content} for d in library.datasets],
    }


def _workspace(request, library, page_config, trail, current, **extra):
    """A problem on the left, editor and output on the right."""
    full = [("Home", "/"), ("Practice", "/practice/"), *trail, (current, request.path)]
    ctx = {
        "runtime_payload": runtime_payload(library),
        "page_config": {
            "slug": library.slug,
            "hashMax": hashcodec.MAX_ENCODED_CHARS,
            "language": library.language,
            "examples": [],
            **page_config,
        },
        "library": library,
        "pyodide_cdn_url": PYODIDE_CDN_URL,
        "trail": full[:-1],
        "current": current,
        "breadcrumb_ld": _breadcrumbs(request, full),
        "seo_title": f"{current} | PyVerse",
        "seo_description": f"Solve {current} in your browser.",
        **extra,
    }
    challenge = extra.get("challenge")
    if challenge:  # send only what this problem needs: the club data is large
        payload = ctx["runtime_payload"]
        payload["challenges"] = [challenge]
        if challenge["id"].split("-")[0] != "club":
            payload["datasets"] = [
                d for d in payload["datasets"] if d["path"] != "club.sql"
            ]
    return render(request, "playground/workspace.html", ctx)


CATEGORIES = (
    "Interview classics",
    "Basics",
    "Joins and subqueries",
    "Aggregation",
    "Modifying data",
    "Strings",
    "Dates",
    "Recursive",
)


def sql_sheet():
    """Every SQL challenge in the order it is meant to be solved."""
    rank = ["Easy", "Medium", "Hard"].index
    return sorted(
        ({"category": CATEGORIES[0], **c} for c in get_library("sqlite").challenges),
        key=lambda c: (
            CATEGORIES.index(c["category"]),
            rank(c["difficulty"]) if c["category"] == CATEGORIES[0] else 0,
        ),
    )


def sql_problem(request, problem):
    library = get_library("sqlite")
    challenges = sql_sheet()
    ids = [c["id"] for c in challenges]
    if problem not in ids:
        raise Http404
    i = ids.index(problem)
    challenge = challenges[i]
    every = schema_tables(library)
    used = used_by(challenge["solution"], every)
    starter = f"-- {challenge['title']}\n"
    if challenge.get("check"):
        starter += (
            "-- Submit checks the table after your change. Add a SELECT to see it.\n"
        )
    return _workspace(
        request,
        library,
        {"starter": starter, "submitPrefix": f"-- challenge: {problem}\n"},
        [("SQL", "/practice/sql/")],
        challenge["title"],
        challenge=challenge,
        tables=[t for t in every if any(u.startswith(t["name"] + "(") for u in used)],
        starter=starter,
        previous=ids[i - 1] if i else None,
        following=ids[i + 1] if i + 1 < len(ids) else None,
    )


def advent_day(request, year, day):
    if day not in dict(advent.years()).get(year, ()):
        raise Http404
    starter = (
        "# Your puzzle input is in the string puzzle_input.\n"
        "lines = puzzle_input.splitlines()\nprint(len(lines))\n"
    )
    return _workspace(
        request,
        get_library("puzzle-solver") or get_library("python"),
        {"starter": starter, "inputVar": "puzzle_input"},
        [("Advent of Code", "/practice/advent-of-code/")],
        f"{year} Day {day}",
        aoc_url=f"https://adventofcode.com/{year}/day/{day}",
        starter=starter,
    )


def library_page(request, slug):
    library = get_library(slug)
    if library is None:
        raise Http404
    full = [
        ("Home", "/"),
        ("Playground", "/playground/"),
        (f"{library.title} Playground", library.path),
    ]
    mark = "--" if library.language == "sql" else "//"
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
        "runtime_payload": runtime_payload(library),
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
