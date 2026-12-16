"""``/problems/``: the flat directory, one canonical page per problem, landing pages."""

from __future__ import annotations

from django.http import Http404
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.template.response import TemplateResponse

from pyverse.catalog import problems as pb
from pyverse.catalog.views import _breadcrumbs
from pyverse.coding.models import CodingProblem
from pyverse.taxonomy import Difficulty


def _highlight(code):
    from pyverse.common.highlight import highlight_block  # noqa: PLC0415

    code = (code or "").strip("\n")
    return highlight_block(code, "python") if code else ""


def problem_detail(request, slug):
    """The existing problem template at the canonical URL."""
    from pyverse.topics.models import PracticeHubPage  # noqa: PLC0415

    problem = get_object_or_404(CodingProblem, slug=slug, status="published")
    hub = PracticeHubPage.objects.live().first()
    if hub is None:
        raise Http404
    return TemplateResponse(
        request,
        "coding/problem_page.html",
        {
            # `page` still feeds the SEO title/description and the page chrome;
            # the breadcrumb is the problem's own, not the Practice hub's tree.
            "page": hub,
            "problem": problem,
            "topic": problem.topic,
            "payload": problem.grading_payload(),
            "solution_html": _highlight(problem.solution_code),
            **_crumbs(request, [], problem.title),
        },
    )


def problem_editorial(request, slug):
    """``/problems/<slug>/editorial/``: approaches, code and the reference trace."""
    problem = get_object_or_404(CodingProblem, slug=slug, status="published")
    if not problem.has_editorial:
        raise Http404
    from pyverse.topics.models import PracticeHubPage  # noqa: PLC0415

    hub = PracticeHubPage.objects.live().first()
    if hub is None:
        raise Http404
    from pyverse.common.highlight import highlight_numbered_block  # noqa: PLC0415

    approaches = []
    for block in problem.editorial_approaches:
        value = block.value
        code = (value.get("code") or "").strip("\n")
        approaches.append(
            {
                "value": value,
                "code_html": highlight_numbered_block(code, "python") if code else "",
            },
        )
    solution = problem.solution_code.strip("\n")
    # Not `problem=`: that pins the canonical URL to the problem page. This page
    # is its own canonical, with its own title and description.
    from pyverse import seo  # noqa: PLC0415

    meta = seo.meta_for(
        request=request,
        page=hub,
        overrides={
            "title": f"Editorial: {problem.title} | PyVerse",
            "description": (
                f"Approaches, complexity and a step-by-step trace for "
                f"{problem.title}. Python, runs in your browser."
            ),
        },
    )
    if meta.get("canonical"):
        meta["canonical"] = seo.canonical_for(request, routed_path=request.path)
    return TemplateResponse(
        request,
        "coding/editorial_page.html",
        {
            "page": hub,
            "seo": meta,
            "problem": problem,
            "payload": problem.grading_payload(),
            "approaches": approaches,
            "solution_html": (
                highlight_numbered_block(solution, "python") if solution else ""
            ),
            **_crumbs(
                request,
                [(problem.title, problem.canonical_url)],
                "Editorial",
            ),
        },
    )


def index_json(request):
    return HttpResponse(
        pb.build_index(pb.load()),
        content_type="application/json",
    )


def _crumbs(request, trail, current):
    full = [("Home", "/"), ("Problems", "/problems/"), *trail, (current, request.path)]
    return {
        "trail": full[:-1],
        "current": current,
        "breadcrumb_ld": _breadcrumbs(request, full),
    }


def directory(request):
    d = pb.load()
    ctx = {
        "difficulties": [
            (diff, Difficulty(diff).label)
            for diff in pb.DIFFICULTIES
            if any(r.difficulty == diff for r in d.rows)
        ],
        "total": len(d.rows),
        "seo_title": "Problems: every Python practice problem",
        "seo_description": (
            "Filter every PyVerse coding problem by difficulty, subject, pattern, "
            "technique, company and sheet."
        ),
        "trail": [("Home", "/")],
        "current": "Problems",
        "breadcrumb_ld": _breadcrumbs(
            request,
            [("Home", "/"), ("Problems", "/problems/")],
        ),
    }
    return render(request, "catalog/problems_directory.html", ctx)


def _landing(request, rows, heading, intro, current):
    if not rows:
        raise Http404
    ctx = {
        "rows": rows,
        "heading": heading,
        "intro": intro,
        "seo_title": f"{heading} | Problems",
        "seo_description": intro,
        **_crumbs(request, [], current),
    }
    return render(request, "catalog/problems_landing.html", ctx)


def by_difficulty(request, difficulty):
    if difficulty not in pb.DIFFICULTIES:
        raise Http404
    d = pb.load()
    label = Difficulty(difficulty).label
    rows = [r for r in d.rows if r.difficulty == difficulty]
    return _landing(
        request,
        rows,
        f"{label} problems",
        f"{len(rows)} {label.lower()} Python practice problems.",
        label,
    )


def by_subject(request, slug_path):
    d = pb.load()
    title = dict(d.subjects).get(slug_path)
    if title is None:
        raise Http404
    rows = [
        r
        for r in d.rows
        if r.subject_path == slug_path or r.subject_path.startswith(slug_path + "/")
    ]
    return _landing(
        request,
        rows,
        f"{title} problems",
        f"{len(rows)} Python practice problems in {title}.",
        title,
    )


def by_pattern(request, slug):
    d = pb.load()
    name = dict(d.patterns).get(slug)
    if name is None:
        raise Http404
    rows = [r for r in d.rows if any(s == slug for s, _ in r.patterns)]
    return _landing(
        request,
        rows,
        f"{name} problems",
        f"{len(rows)} Python practice problems that use the {name} pattern.",
        name,
    )


def by_sheet(request, slug):
    d = pb.load()
    sheet = next((s for s in d.sheets if s.slug == slug), None)
    if sheet is None:
        raise Http404
    by_uid = {r.uid: r for r in d.rows}
    rows = [by_uid[u] for u in sheet.uids]  # the sheet's own order
    blurb = sheet.description or f"A curated list of {len(rows)} problems."
    return _landing(
        request,
        rows,
        sheet.title,
        f"{blurb} Solve these in order.",
        sheet.title,
    )


#: The well-known interview lists come first on /sheets/, in this order.
FAMOUS_SHEETS = (
    "blind-75",
    "neetcode-150",
    "grind-75",
    "striver-sde-sheet",
    "striver-a2z",
    "love-babbar-450",
)


def sheets_index(request):
    """`/sheets/`: every curated sheet with its questions, in the sheet's own order."""
    d = pb.load()
    by_uid = {r.uid: r for r in d.rows}
    entries = {s.slug: (s, [by_uid[u] for u in s.uids]) for s in d.sheets}
    famous = [entries.pop(slug) for slug in FAMOUS_SHEETS if slug in entries]
    groups = [
        (title, items)
        for title, items in (
            ("Famous interview sheets", famous),
            ("Beginner and practice sheets", list(entries.values())),
        )
        if items
    ]
    full = [("Home", "/"), ("Sheets", "/sheets/")]
    ctx = {
        "groups": groups,
        "seo_title": "Sheets: Blind 75, NeetCode 150, Striver, beginner problem lists",
        "seo_description": (
            "Curated Python problem sheets, in order: Blind 75, NeetCode 150, "
            "Grind 75, Striver SDE and A2Z, Love Babbar 450, and beginner sheets."
        ),
        "trail": full[:-1],
        "current": "Sheets",
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "catalog/sheets_index.html", ctx)
