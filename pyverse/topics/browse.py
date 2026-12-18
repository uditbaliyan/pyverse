"""Shared two-level browse model: tiles grouped under headings, no pagination.

Every directory page (Quiz, Black Box, Parsons, Predict the Output, Notebook
Challenges, ...) renders through `browse_context()` -> topics/browse.html, so
they all look like the Problems page and stay one click per level.
"""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

PYTHON_BASICS = "Python Basics"
DSA = "Data Structures & Algorithms"

# Single source of truth for the section a practice topic sits under.
# Order here = display order. Reuse it from the Problems page too.
SECTIONS: list[tuple[str, list[str]]] = [
    (PYTHON_BASICS, [
        "Warm-up", "Control Flow & Loops", "Comprehensions", "Numbers",
        "Strings", "Lists & Arrays", "Pattern Printing", "Grids & Matrices",
    ]),
    (DSA, [
        "Arrays & Hashing", "Two Pointers", "Sliding Window", "Stack",
        "Binary Search", "Sorting", "Linked Lists", "Recursion",
        "Backtracking", "Bit Manipulation",
    ]),
]
_ORDER = {t: (si, ti) for si, (_, ts) in enumerate(SECTIONS) for ti, t in enumerate(ts)}
_SECTION_OF = {t: name for name, ts in SECTIONS for t in ts}
OTHER = "More"


@dataclass(frozen=True)
class Tile:
    title: str
    href: str
    count: int = 0
    blurb: str = ""


@dataclass
class Group:
    title: str = ""
    tiles: list[Tile] = field(default_factory=list)


def group_by_section(tiles: Iterable[Tile]) -> list[Group]:
    """Group practice-topic tiles under Python Basics / DSA, in curriculum order."""
    buckets: OrderedDict[str, list[Tile]] = OrderedDict((n, []) for n, _ in SECTIONS)
    buckets[OTHER] = []
    for t in tiles:
        buckets[_SECTION_OF.get(t.title, OTHER)].append(t)
    for name, items in buckets.items():
        items.sort(key=lambda t: _ORDER.get(t.title, (99, 0)) if name != OTHER else (0, 0))
    return [Group(n, ts) for n, ts in buckets.items() if ts]


def group_by(tiles: Iterable[Tile], key: Callable[[Tile], str]) -> list[Group]:
    """Group by an arbitrary label, keeping first-seen order."""
    out: OrderedDict[str, list[Tile]] = OrderedDict()
    for t in tiles:
        out.setdefault(key(t), []).append(t)
    return [Group(n, ts) for n, ts in out.items()]


def single(tiles: Iterable[Tile]) -> list[Group]:
    return [Group("", list(tiles))]


def browse_context(
    *,
    title: str,
    crumbs: list[tuple[str, str | None]],
    groups: list[Group],
    tile_noun: str = "topics",
    item_noun: str = "items",
    lede: str = "",
    callout: dict | None = None,
    filter_min: int = 12,
) -> dict:
    tiles = [t for g in groups for t in g.tiles]
    n_items = sum(t.count for t in tiles)
    return {
        "title": title,
        "crumbs": crumbs,
        "groups": groups,
        "lede": lede,
        "callout": callout,  # {"text":..., "href":..., "label":...}
        "meta": f"{len(tiles)} {tile_noun} · {n_items} {item_noun}",
        "show_filter": len(tiles) > filter_min,
    }
