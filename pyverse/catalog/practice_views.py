"""Practice views: kept thin. Every screen's data comes from ``catalog.practice``.

``/problems/`` and ``/quiz/`` are topic grids; ``/problems/<area>/<subject>/``
and ``/quiz/<area>/<subject>/`` (each with ``page/<n>/``) are the topic pages.
A learner picks the kind once; no screen mixes kinds.
"""

from __future__ import annotations

import json

from django.http import Http404
from django.shortcuts import redirect
from django.shortcuts import render

from pyverse import seo
from pyverse.catalog import practice

_FIRST_PAGE_N = 2  # ``page/1/`` is the topic URL itself: it must 404


def breadcrumb_ld(request, trail):
    """JSON-LD for the visible trail. ``trail``: ``[(label, path)]``."""
    origin = seo.base_url(request)
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": label, "item": origin + path}
            for i, (label, path) in enumerate(trail, 1)
        ],
    }
    # `<` escaped so the data can never close the script element.
    return json.dumps(ld).replace("<", "\\u003c")


def _chrome(request, kind=None, topic=None, page=1):
    """Breadcrumbs and SEO text shared by every Practice screen."""
    trail = practice.trail(kind, topic)
    title, description = practice.seo_for(kind, topic, page)
    return {
        "trail": trail[:-1],
        "current": trail[-1][0],
        "breadcrumb_ld": breadcrumb_ld(request, trail),
        "seo_title": title,
        "seo_description": description,
    }


def home(request):
    """``/practice/``: two doors (Problems, Quiz) and a "Continue" strip."""
    from pyverse.drills.models import DrillTypePage  # noqa: PLC0415
    from pyverse.drills.problemquiz import KINDS  # noqa: PLC0415

    ctx = {
        **_chrome(request),
        "doors": practice.doors(),
        "continue_topics": practice.continue_data(),
        # Parsons / Black Box / Predict: a secondary strip like Notebooks, not a
        # third door.
        "drill_types": DrillTypePage.objects.live()
        .public()
        .filter(kind__in=[DrillTypePage.Kind.PARSONS, *KINDS])
        .order_by("title"),
    }
    return render(request, "catalog/practice/home.html", ctx)


def grid(request, kind):
    """``/<kind>/``: every non-empty topic, grouped by area."""
    found = practice.areas(kind)
    topic_total = sum(len(a.topics) for a in found)
    total = sum(a.count for a in found)
    ctx = {
        **_chrome(request, kind),
        "kind": kind,
        "label": practice.LABELS[kind],
        "areas": found,
        "topic_total": topic_total,
        "meta": f"{topic_total} topics · {practice.plural(total, kind)}",
    }
    return render(request, "catalog/practice/grid.html", ctx)


def _topic(request, kind, area, subject, number):
    page = practice.page_of(kind, area, subject, number)
    ctx = {
        **_chrome(request, kind, page.topic, page.number),
        "kind": kind,
        "p": page,
        "topic": page.topic,
        "prev_title": f"Page {page.number - 1}",
        "next_title": f"Page {page.number + 1}",
    }
    if kind == practice.PROBLEMS:
        shown = {r["difficulty"] for r in page.rows}
        ctx["difficulty_filters"] = [
            (d, d.capitalize()) for d in ("easy", "medium", "hard") if d in shown
        ]
        ctx["pattern_filters"] = sorted(
            {name for r in page.rows for name in r["patterns"]},
        )
    template = (
        "catalog/practice/topic_problems.html"
        if kind == practice.PROBLEMS
        else "catalog/practice/topic_quiz.html"
    )
    return render(request, template, ctx)


def topic(request, kind, area, subject):
    """``/<kind>/<area>/<subject>/``: page 1."""
    return _topic(request, kind, area, subject, 1)


def topic_page(request, kind, area, subject, number):
    """``/<kind>/<area>/<subject>/page/<n>/``: n >= 2 only."""
    if number < _FIRST_PAGE_N:
        raise Http404
    if kind == practice.PROBLEMS:
        # Problems are one page per topic now; old ``page/<n>/`` links land there.
        return redirect(practice.find_topic(kind, area, subject).url(), permanent=True)
    return _topic(request, kind, area, subject, number)
