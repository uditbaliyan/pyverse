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


def lab_url(path: str | None = None) -> str:
    """The JupyterLite app, optionally opened on one file (``chapter/dir/x.ipynb``)."""
    return f"{static(LAB)}?path={quote(path or START_HERE)}"


def lab(request):
    """`/notebooks/lab/`: the challenges as real notebooks in JupyterLab."""
    full = [
        ("Home", "/"),
        ("Notebook Challenges", data.BASE),
        ("Jupyter", f"{data.BASE}lab/"),
    ]
    ctx = {
        "lab_url": lab_url(),
        "seo_title": "Notebook challenges in a real Jupyter, in your browser",
        "seo_description": (
            "The notebook challenges as real Jupyter notebooks, with unit tests and "
            "reference solutions. Python runs in your browser; nothing to install."
        ),
        "trail": full[:-1],
        "current": "Jupyter",
        "breadcrumb_ld": _breadcrumbs(request, full),
        # The frame is always rendered (the export crawler then fails loudly on a
        # missing build); in development a visible hint beats a blank rectangle.
        "build_hint": settings.DEBUG and finders.find(LAB) is None,
    }
    return render(request, "notebooks/lab.html", ctx)


def index(request):
    full = [("Home", "/"), ("Notebook Challenges", data.BASE)]
    ctx = {
        "chapters": [
            {
                **c,
                "url": data.chapter_path(c["key"]),
                "keys": [i.key for i in c["challenges"]],
            }
            for c in data.chapters()
        ],
        "total": len(data.load_all()),
        "meta": f"{len(data.chapters())} chapters · {len(data.load_all())} challenges",
        "seo_title": "Notebook Challenges: classic problems, solved in your browser",
        "seo_description": (
            "Interview-style problems laid out like a notebook: read the problem, "
            "write code in a cell, run the unit test, then check the reference "
            "solution. Python runs in your browser."
        ),
        "trail": full[:-1],
        "current": "Notebook Challenges",
        "breadcrumb_ld": _breadcrumbs(request, full),
        "lab_page": f"{data.BASE}lab/",
        "lab_full": lab_url(),
    }
    return render(request, "notebooks/index.html", ctx)


def chapter(request, chapter):
    """`/notebooks/<chapter>/`: the challenges of one chapter."""
    found = data.get_chapter(chapter)
    if found is None:
        raise Http404
    full = [
        ("Home", "/"),
        ("Notebook Challenges", data.BASE),
        (found["title"], data.chapter_path(chapter)),
    ]
    count = len(found["challenges"])
    ctx = {
        "chapter": found,
        "count": count,
        "meta_line": f"{count} challenge{'' if count == 1 else 's'}",
        "seo_title": f"{found['title']}: notebook challenges",
        "seo_description": (
            f"{count} {found['title']} interview problems as notebook challenges: "
            "write code in a cell, run the unit test, check the reference solution."
        ),
        "trail": full[:-1],
        "current": found["title"],
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "notebooks/chapter.html", ctx)


def challenge(request, chapter, slug):
    item = data.get(chapter, slug)
    if item is None:
        raise Http404
    prev_item, next_item = data.neighbours(item)
    full = [
        ("Home", "/"),
        ("Notebook Challenges", data.BASE),
        (item.chapter_title, data.chapter_path(item.chapter)),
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
        # The same challenge as real notebook files in JupyterLite (new tab).
        "jupyter_challenge": lab_url(
            f"{item.source['path']}/{item.source['challenge']}",
        ),
        "jupyter_solution": lab_url(f"{item.source['path']}/{item.source['solution']}"),
        "seo_title": f"{item.name}: {item.chapter_title} notebook challenge",
        "seo_description": item.title,
        "trail": full[:-1],
        "current": item.name,
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "notebooks/challenge.html", ctx)
