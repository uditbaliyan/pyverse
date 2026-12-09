"""DEPRECATED (Practice IA, see DEVLOG 2026-12-09).

The Question Bank views (hub, subject). Unreachable: their URLs are redirects.
Only `_breadcrumbs` is still imported (by problem_views.py): move it before
deleting this module. Kept for the follow-up patch that deletes it.

Question Bank: the hub and the subject pages (Questions / Puzzles / Problems)."""

from __future__ import annotations

import json

from django.core.paginator import EmptyPage
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render

from pyverse import seo
from pyverse.catalog.directory import hub_context
from pyverse.catalog.directory import load_tree
from pyverse.catalog.directory import published_in
from pyverse.catalog.index import subject_url
from pyverse.catalog.tabs import PAGE_SIZE
from pyverse.catalog.tabs import PROBLEMS
from pyverse.catalog.tabs import PUZZLES
from pyverse.catalog.tabs import QUESTIONS
from pyverse.catalog.tabs import TAB_LABELS
from pyverse.catalog.tabs import TABS
from pyverse.drills.quizitems import options


def _breadcrumbs(request, trail):
    """``trail``: ``[(label, path)]``. Returns the list and its JSON-LD."""
    origin = seo.base_url(request)
    ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i,
                "name": label,
                "item": origin + path,
            }
            for i, (label, path) in enumerate(trail, 1)
        ],
    }
    # `<` escaped so the data can never close the script element.
    return json.dumps(ld).replace("<", "\\u003c")


def hub(request):
    ctx = hub_context()
    trail = [("Home", "/"), ("Question Bank", "/question-bank/")]
    ctx.update(
        title="Question Bank",
        seo_title="Question Bank: Python questions, puzzles and problems",
        seo_description=(
            "Browse Python practice by subject: multiple-choice and true/false "
            "questions, Parsons puzzles and coding problems."
        ),
        trail=trail[:-1],
        current="Question Bank",
        breadcrumb_ld=_breadcrumbs(request, trail),
    )
    return render(request, "catalog/hub.html", ctx)


def _parse(rest: str):
    """``a/b[/puzzles|/problems][/page/<n>]`` -> ``(slug_path, tab, page)``."""
    parts = [p for p in rest.split("/") if p]
    page = 1
    if len(parts) >= 2 and parts[-2] == "page":  # noqa: PLR2004
        if not parts[-1].isdecimal() or int(parts[-1]) < 2:  # noqa: PLR2004
            raise Http404
        page = int(parts[-1])
        parts = parts[:-2]
    tab = QUESTIONS
    if parts and parts[-1] in (PUZZLES, PROBLEMS):
        tab = parts.pop()
    if not parts:
        raise Http404
    return "/".join(parts), tab, page


def _question_rows(items):
    from pyverse.quiz.models import Question  # noqa: PLC0415

    ids = [i.object_id for i in items]
    by_pk = {
        q.pk: q
        for q in Question.objects.filter(pk__in=ids)
        .select_related("quiz")
        .prefetch_related("choices")
    }
    rows = []
    for item in items:
        q = by_pk[item.object_id]
        opts = options(q)
        rows.append(
            {
                "item": item,
                "q": q,
                "anchor": item.uid.replace(":", "-"),
                "options": opts,
                "answers": [o["text"] for o in opts if o["correct"]],
            },
        )
    return rows


def _puzzle_rows(items):
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415

    by_pk = {
        p.pk: p
        for p in ParsonsProblem.objects.filter(pk__in=[i.object_id for i in items])
    }
    rows = []
    for item in items:
        p = by_pk[item.object_id]
        solution = "\n".join(
            "    " * int(b.value["indent"]) + b.value["text"]
            for b in p.lines
            if not b.value["is_distractor"]
        )
        rows.append(
            {
                "item": item,
                "p": p,
                "anchor": item.uid.replace(":", "-"),
                "payload_id": f"parsons-{p.slug}",
                "solution": solution,
            },
        )
    return rows


def subject_page(request, rest):
    slug_path, tab, page = _parse(rest)
    nodes, _ = load_tree()
    node = next((n for n in nodes.values() if n.slug_path == slug_path), None)
    if node is None or not node.total:
        raise Http404
    counts = node.tab_counts()
    if tab != QUESTIONS and not counts[tab]:
        raise Http404
    qs = published_in(node.subject, tab)
    paginator = Paginator(qs, PAGE_SIZE)
    try:
        page_obj = paginator.page(page)
    except EmptyPage as exc:
        raise Http404 from exc
    items = list(page_obj.object_list)
    offset = (page_obj.number - 1) * PAGE_SIZE

    if tab == QUESTIONS:
        rows = _question_rows(items)
    elif tab == PUZZLES:
        rows = _puzzle_rows(items)
    else:
        rows = [{"item": i} for i in items]
    for n, row in enumerate(rows, offset + 1):
        row["number"] = n

    def url(p, t=tab):
        return subject_url(node.slug_path, t, p)

    pages = paginator.num_pages
    tabs = [
        {
            "key": t,
            "label": TAB_LABELS[t],
            "n": counts[t],
            "url": url(1, t),
            "current": t == tab,
        }
        for t in TABS
        if counts[t]
    ]
    label = TAB_LABELS[tab]
    title = f"{node.subject.title}: {label}"
    if page > 1:
        title += f" (Page {page})"
    trail = [("Home", "/"), ("Question Bank", "/question-bank/")]
    by_path = {n.subject.path: n for n in nodes.values()}
    s = node.subject
    step = type(s).steplen
    for depth in range(1, s.depth + 1):
        anc = by_path[s.path[: depth * step]]
        trail.append((anc.subject.title, subject_url(anc.slug_path)))
    ctx = {
        "node": node,
        "subject": node.subject,
        "tab": tab,
        "tabs": tabs,
        "rows": rows,
        "total": paginator.count,
        "page_number": page_obj.number,
        "pages": pages,
        "prev_url": url(page - 1) if page > 1 else "",
        "next_url": url(page + 1) if page < pages else "",
        "page_links": [
            {"number": n, "url": url(n), "current": n == page_obj.number}
            for n in range(1, pages + 1)
        ],
        "kind_label": label,
        "title": title,
        "seo_title": title,
        "seo_description": (
            node.subject.description or f"{label} for {node.subject.title} on PyVerse."
        ),
        "trail": trail[:-1],
        "current": s.title,
        "breadcrumb_ld": _breadcrumbs(request, trail),
    }
    return render(request, "catalog/subject.html", ctx)
