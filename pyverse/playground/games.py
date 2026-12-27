"""Bug Hunt and Big-O quiz, both built from ``content/items/problems/*.toml``.

The problem files are the only thing to maintain. ``bughunt.json`` is generated
from them (``python utility/build_bughunt.py``); a bug whose source line has
since changed is dropped rather than shown.
"""

from __future__ import annotations

import json
import tomllib
import zlib
from functools import lru_cache
from pathlib import Path

from django.http import Http404
from django.shortcuts import render

PROBLEMS = Path(__file__).parents[2] / "content" / "items" / "problems"
BUGS = Path(__file__).parent / "bughunt.json"
CLASSES = ("O(1)", "O(log n)", "O(n)", "O(n log n)", "O(n^2)", "O(2^n)")
VISUALIZERS = {
    "Binary Search": "binary-search",
    "Two Pointers": "two-sum-sorted",
    "Sliding Window": "sliding-window",
    "BFS": "breadth-first-search",
    "DFS": "depth-first-search",
    "Sorting": "merge-sort",
}


@lru_cache(maxsize=1)
def problems() -> dict:
    found = (
        tomllib.loads(f.read_text("utf-8")) for f in sorted(PROBLEMS.glob("*.toml"))
    )
    return {p["slug"]: p for p in found}


def optimal(problem: dict) -> dict | None:
    rows = [a for a in problem.get("approaches", []) if a.get("time_complexity")]
    return next((a for a in rows if a.get("is_optimal")), rows[-1] if rows else None)


@lru_cache(maxsize=1)
def bugs() -> dict:
    """Bugs that still apply to the current solution."""
    out = {}
    for slug, bug in json.loads(BUGS.read_text("utf-8")).items():
        lines = problems().get(slug, {}).get("solution_code", "").strip().splitlines()
        if bug["line"] <= len(lines) and lines[bug["line"] - 1] == bug["fixed"]:
            out[slug] = bug
    return out


@lru_cache(maxsize=1)
def quizzable() -> tuple:
    return tuple(
        s for s, p in problems().items() if p.get("solution_code") and optimal(p)
    )


GAMES = {
    "bug-hunt": ("Bug Hunt", "One line is wrong. Find it.", lambda: tuple(bugs())),
    "big-o": ("Big-O quiz", "What is the time complexity?", quizzable),
}


@lru_cache(maxsize=1)
def swaps() -> dict:
    """Problems with a basic and a best version of the code, in that order."""
    out = {}
    for slug, problem in problems().items():
        steps = []
        rows = problem.get("approaches", [])
        for a in sorted(rows, key=lambda a: bool(a.get("is_optimal"))):
            best = bool(a.get("is_optimal"))
            code = a.get("code") or (problem.get("solution_code") if best else "")
            if code:
                steps.append({**a, "code": code.strip(), "best": best})
        if len(steps) > 1 and steps[-1]["best"]:
            out[slug] = steps
    return out


AREAS = {"dsa": "DSA", "python-basics": "Python basics"}


def listing(slugs) -> dict:
    """List-page context: problems by topic, easiest first inside each."""
    rank = {"easy": 0, "medium": 1, "hard": 2}
    rows = sorted(
        (problems()[s] for s in slugs),
        key=lambda p: (rank.get(p.get("difficulty"), 3), p["title"]),
    )
    sections = {}
    for p in rows:
        area, _, topic = p["subject"].partition("/")
        key = (AREAS.get(area, area), topic.replace("-", " ").capitalize())
        sections.setdefault(key, []).append(p)
    return {
        "total": len(rows),
        "sections": [
            {"area": area, "name": name, "rows": found}
            for (area, name), found in sorted(sections.items())
        ],
    }


def swap_index(request):
    ctx = {
        "game": "pythonic-swap",
        "title": "Pythonic swap",
        "lede": "Read the basic code, then flip the card.",
        **listing(swaps()),
    }
    return render(request, "playground/game_list.html", ctx)


def swap(request, slug):
    order = list(swaps())
    if slug not in order:
        raise Http404
    first, *middle, best = swaps()[slug]
    ctx = {
        "problem": problems()[slug],
        "first": first,
        "middle": middle,
        "best": best,
        "following": order[(order.index(slug) + 1) % len(order)],
    }
    return render(request, "playground/swap.html", ctx)


def paths() -> list[str]:
    return [f"/practice/{game}/" for game in (*GAMES, "pythonic-swap")]


def index(request, game):
    title, lede, slugs = GAMES[game]
    ctx = {"game": game, "title": title, "lede": lede, **listing(slugs())}
    return render(request, "playground/game_list.html", ctx)


def plain(cost: str) -> str:
    """One spelling per class: the files write both O(n²) and O(n^2)."""
    return cost.replace("²", "^2").replace("³", "^3").replace("ⁿ", "^n")


def options(slug: str, answer: str) -> list[str]:
    """The answer plus three others, in an order that is stable per problem."""
    seed = zlib.crc32(slug.encode())
    others = [c for c in CLASSES if c != answer]
    start = seed % len(others)
    picked = (others + others)[start : start + 3]
    picked.insert(seed % 4, answer)
    return picked


def play(request, game, slug):
    title, lede, slugs = GAMES[game]
    order = slugs()
    if slug not in order:
        raise Http404
    problem = problems()[slug]
    approach = optimal(problem) or {}
    bug = bugs().get(slug) if game == "bug-hunt" else None
    if bug:
        lines = problem["solution_code"].strip().splitlines()
        lines[bug["line"] - 1] = bug["broken"]
        answer = bug["line"]
    else:
        lines = (approach.get("code") or problem["solution_code"]).strip().splitlines()
        answer = plain(approach["time_complexity"])
    ctx = {
        "game": game,
        "title": title,
        "lede": lede,
        "problem": problem,
        "approach": approach,
        "lines": lines,
        "bug": bug,
        "answer": {"value": answer},
        "choices": [] if bug else options(slug, answer),
        "visualizer": next(
            (VISUALIZERS[p] for p in problem.get("patterns", []) if p in VISUALIZERS),
            None,
        ),
        "following": order[(order.index(slug) + 1) % len(order)],
    }
    return render(request, "playground/game.html", ctx)
