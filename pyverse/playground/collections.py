"""Pages built from ``repos/*.json`` (see ``utility/import_repos.py``)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from django.http import Http404
from django.shortcuts import render

from pyverse.playground.libraries import get_library

DATA = Path(__file__).parent / "repos"
SITE = "https://github.com/"
# kind: title, lede, credit (author, repo, licence), has an editor
KINDS = {
    "gotchas": (
        "Python gotchas",
        "Guess what the code does, then flip.",
        ("Satwik Kansal", "satwikkansal/wtfpython", "WTFPL"),
        False,
    ),
    "system-design": (
        "System design cards",
        "Answer out loud, then flip.",
        ("Donne Martin", "donnemartin/system-design-primer", "CC BY 4.0"),
        False,
    ),
    "exercises": (
        "Exercise track",
        "Small exercises, checked by tests.",
        ("Exercism", "exercism/python", "MIT"),
        True,
    ),
    "algorithms": (
        "Algorithm library",
        "Read an implementation, change it, run it.",
        ("TheAlgorithms contributors", "TheAlgorithms/Python", "MIT"),
        True,
    ),
    "regex": ("Regex gym", "Write a pattern that passes every case.", None, True),
}


@lru_cache
def items(kind: str) -> dict:
    rows = json.loads((DATA / f"{kind}.json").read_text("utf-8"))
    return {row["slug"]: row for row in rows}


# What a row's "group" means, for the kinds that have one.
GROUP_LABELS = {"gotchas": "Section", "exercises": "Level", "algorithms": "Category"}
LEVELS = ("Easy", "Medium", "Hard")


def sections(kind: str) -> list[dict]:
    """``[{"name", "rows"}]``; one unnamed section when a kind has no groups."""
    found = {}
    for row in items(kind).values():
        found.setdefault(row.get("group", ""), []).append(row)
    names = sorted(found, key=LEVELS.index) if kind == "exercises" else found
    return [{"name": name, "rows": found[name]} for name in names]


def paths() -> list[str]:
    return [f"/practice/{kind}/" for kind in KINDS]


def index(request, kind):
    title, lede, credit, _ = KINDS[kind]
    ctx = {
        "kind": kind,
        "title": title,
        "lede": lede,
        "credit": credit,
        "site": SITE,
        "total": len(items(kind)),
        "sections": sections(kind),
        "group_label": GROUP_LABELS.get(kind),
    }
    return render(request, "playground/collection_list.html", ctx)


def detail(request, kind, slug):
    from pyverse.playground.views import _workspace  # noqa: PLC0415 (cycle)

    title, lede, credit, editor = KINDS[kind]
    order = list(items(kind))
    if slug not in order:
        raise Http404
    item = items(kind)[slug]
    ctx = {
        "kind": kind,
        "item": item,
        "credit": credit,
        "site": SITE,
        "following": order[(order.index(slug) + 1) % len(order)],
    }
    if not editor:
        return render(
            request,
            "playground/collection_card.html",
            {**ctx, "title": title, "lede": lede},
        )
    config = {"starter": item["starter"]}
    if item.get("tests"):
        config |= {"submitPrefix": "", "submitSuffix": item["tests"]}
    return _workspace(
        request,
        get_library("puzzle-solver") or get_library("python"),
        config,
        [(title, f"/practice/{kind}/")],
        item["title"],
        starter=item["starter"],
        submit=bool(item.get("tests")),
        **ctx,
    )
