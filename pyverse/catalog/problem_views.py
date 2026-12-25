"""``/problems/``: the flat directory, one canonical page per problem, landing pages."""

from __future__ import annotations

from collections import Counter

from django.http import Http404
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.template.response import TemplateResponse

from pyverse.catalog import problems as pb
from pyverse.catalog.views import _breadcrumbs
from pyverse.coding.models import CodingProblem
from pyverse.playground.libraries import get_library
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

    solution = problem.solution_code.strip("\n")
    approaches = []
    for block in problem.editorial_approaches:
        value = block.value
        code = (value.get("code") or "").strip("\n")
        # The reference solution is the optimal approach without code of its own,
        # or whichever approach's code is that solution verbatim (when the
        # reference is deliberately the simpler method). Either way it is shown
        # here once, labelled, instead of repeating it further down the page.
        if not code and value.get("is_optimal") and solution:
            code = solution
        is_reference = bool(solution) and code == solution
        pythonic_code = (value.get("pythonic_code") or "").strip("\n")
        approaches.append(
            {
                "value": value,
                "is_reference": is_reference,
                "code_html": highlight_numbered_block(code, "python") if code else "",
                "pythonic_code_html": (
                    highlight_numbered_block(pythonic_code, "python")
                    if pythonic_code
                    else ""
                ),
            },
        )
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
            "reference_in_approach": any(a["is_reference"] for a in approaches),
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
    """`/problems/list/<slug>/`: one sheet, each question with practice and video."""
    d = pb.load()
    sheet = next((s for s in d.sheets if s.slug == slug), None)
    if sheet is None:
        raise Http404
    by_uid = {r.uid: r for r in d.rows}
    items = []
    for n, uid in enumerate(sheet.uids, 1):  # the sheet's own order
        row = by_uid[uid]
        video, is_search = sheet.video_for(uid, row.title)
        items.append(
            {"n": n, "row": row, "video": video, "video_is_search": is_search},
        )
    full = [
        ("Home", "/"),
        ("Sheets", "/sheets/"),
        (sheet.title, f"/problems/list/{slug}/"),
    ]
    ctx = {
        "sheet": sheet,
        "kind": _kind(sheet),
        "items": items,
        "stats": _stats([i["row"] for i in items]),
        "slugs": ",".join(i["row"].slug for i in items),
        "seo_title": f"{sheet.title}: {len(items)} questions with practice and videos",
        "seo_description": f"{sheet.description} Practice every question online.",
        "trail": full[:-1],
        "current": sheet.title,
        "breadcrumb_ld": _breadcrumbs(request, full),
    }
    return render(request, "catalog/sheet_detail.html", ctx)


#: The well-known interview lists come first on /sheets/, in this order.
FAMOUS_SHEETS = (
    "blind-75",
    "neetcode-150",
    "grind-75",
    "striver-sde-sheet",
    "striver-a2z",
    "love-babbar-450",
)


def _kind(sheet) -> str:
    return "Interview sheet" if sheet.slug in FAMOUS_SHEETS else "Beginner sheet"


def _stats(rows) -> dict:
    counts = {"easy": 0, "medium": 0, "hard": 0}
    for row in rows:
        if row.difficulty in counts:
            counts[row.difficulty] += 1
    return {"total": len(rows), **counts}


def sheets_index(request):
    """`/sheets/`: one card per sheet (the playground's cards)."""
    d = pb.load()
    by_uid = {r.uid: r for r in d.rows}
    cards = {}
    for sheet in d.sheets:
        rows = [by_uid[u] for u in sheet.uids]
        stats = _stats(rows)
        cards[sheet.slug] = {
            "slug": sheet.slug,
            "title": sheet.title,
            "description": sheet.description,
            "kind": _kind(sheet),
            "path": f"/problems/list/{sheet.slug}/",
            "total": stats["total"],
            "meta": (
                f"{stats['total']} questions · {stats['easy']} easy · "
                f"{stats['medium']} medium · {stats['hard']} hard"
            ),
            "slugs": ",".join(r.slug for r in rows),
        }
    famous = [cards.pop(slug) for slug in FAMOUS_SHEETS if slug in cards]
    groups = [
        (title, items)
        for title, items in (
            ("Interview sheets", famous),
            ("Beginner sheets", list(cards.values())),
        )
        if items
    ]
    # SQL problems are not in the Python problem index, so their card is added here.
    library = get_library("sqlite")
    levels = Counter(c["difficulty"] for c in library.challenges)
    sql = {
        "title": "SQL sheet",
        "kind": "SQL",
        "description": "Basics to recursive queries, with solutions.",
        "path": "/practice/sql/",
        "meta": f"{len(library.challenges)} questions · {levels['Easy']} easy · "
        f"{levels['Medium']} medium · {levels['Hard']} hard",
        "slugs": "",
    }
    groups.append(("SQL sheets", [sql]))
    patterns = []
    for slug, label in d.patterns:
        rows = [r for r in d.rows if any(s == slug for s, _ in r.patterns)]
        stats = _stats(rows)
        patterns.append(
            {
                "slug": f"pattern-{slug}",
                "title": label,
                "kind": "Pattern",
                "description": f"Every {label} problem, from easy to hard.",
                "path": f"/problems/pattern/{slug}/",
                "total": stats["total"],
                "meta": (
                    f"{stats['total']} questions · {stats['easy']} easy · "
                    f"{stats['medium']} medium · {stats['hard']} hard"
                ),
                "slugs": ",".join(r.slug for r in rows),
            },
        )
    if patterns:
        groups.append(("Pattern sheets", patterns))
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
