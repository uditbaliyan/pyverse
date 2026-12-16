"""``/notebooks/`` and ``/notebooks/<chapter>/<slug>/``."""

from __future__ import annotations

from urllib.parse import quote

from django.conf import settings
from django.contrib.staticfiles import finders
from django.http import Http404
from django.shortcuts import render
from django.templatetags.static import static

from pyverse.catalog.views import _breadcrumbs
from pyverse.notebooks import data

# The JupyterLite site built by utility/build_jupyterlite.py (not committed).
LAB = "jupyterlite/lab/index.html"
START_HERE = "Start here.ipynb"


def sheets(request):
    """`/practice/sheets/`: a real JupyterLab in the browser holding the sheets."""
    full = [("Home", "/"), ("Practice", "/practice/"), ("Sheets", "/practice/sheets/")]
    ctx = {
        "lab_url": f"{static(LAB)}?path={quote(START_HERE)}",
        "seo_title": "Sheets: practice notebooks in a real Jupyter, in your browser",
        "seo_description": (
            "110 classic coding challenges as real Jupyter notebooks, with unit "
            "tests and reference solutions. Python runs in your browser; nothing "
            "to install."
        ),
        "trail": full[:-1],
        "current": "Sheets",
        "breadcrumb_ld": _breadcrumbs(request, full),
        # The frame is always rendered (the export crawler then fails loudly on a
        # missing build); in development a visible hint beats a blank rectangle.
        "build_hint": settings.DEBUG and finders.find(LAB) is None,
    }
    return render(request, "notebooks/sheets.html", ctx)


def index(request):
    full = [("Home", "/"), ("Notebook Challenges", data.BASE)]
    ctx = {
        "chapters": data.chapters(),
        "total": len(data.load_all()),
        "seo_title": "Notebook Challenges: classic problems, solved in your browser",
        "seo_description": (
            "Interview-style problems laid out like a notebook: read the problem, "
            "write code in a cell, run the unit test, then check the reference "
            "solution. Python runs in your browser."
        ),
        "trail": full[:-1],
        "current": "Notebook Challenges",
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "notebooks/index.html", ctx)


def challenge(request, chapter, slug):
    item = data.get(chapter, slug)
    if item is None:
        raise Http404
    prev_item, next_item = data.neighbours(item)
    full = [
        ("Home", "/"),
        ("Notebook Challenges", data.BASE),
        (item.chapter_title, f"{data.BASE}#{item.chapter}"),
        (item.name, item.path),
    ]
    ctx = {
        "challenge": item,
        "prev": prev_item,
        "next": next_item,
        # Read by static/js/notebook-challenge.js. The solution ships in the page
        # (static site, no server) and is hidden behind a button, like hidden
        # test cases: a courtesy gate, not a secret.
        "config": {
            "key": item.key,
            "starter": item.starter,
            "prelude": item.prelude,
            "test": item.test,
            "solution": item.solution,
        },
        "seo_title": f"{item.name}: {item.chapter_title} notebook challenge",
        "seo_description": item.title,
        "trail": full[:-1],
        "current": item.name,
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "notebooks/challenge.html", ctx)
