"""Notebook challenges: ``content/notebooks/<chapter>/<slug>.json``.

Read-only and database-free, like the playground libraries: the files are the
source of truth, a malformed one fails the build, and the sitemap/export read the
same list. ``manage.py import_icc_notebooks`` writes them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "content" / "notebooks"
BASE = "/notebooks/"

# Display order of chapters; an unknown chapter sorts last.
CHAPTER_ORDER = (
    "arrays-strings",
    "linked-lists",
    "stacks-queues",
    "graphs-trees",
    "sorting-searching",
    "recursion-dynamic",
    "bit-manipulation",
    "math-probability",
    "online-judges",
)
REQUIRED = (
    "chapter", "chapter_title", "slug", "order", "name", "title",
    "constraints_html", "cases_html", "algorithm_html",
    "prelude", "starter", "test", "solution", "source",
)  # fmt: skip


@dataclass(frozen=True)
class Challenge:
    chapter: str
    chapter_title: str
    slug: str
    order: int
    name: str
    title: str  # the one-sentence problem statement
    constraints_html: str
    cases_html: str
    algorithm_html: str
    prelude: str  # helper module the notebook loaded with %run, inlined
    starter: str
    test: str
    solution: str
    source: dict

    @property
    def key(self) -> str:
        return f"{self.chapter}/{self.slug}"

    @property
    def path(self) -> str:
        return f"{BASE}{self.key}/"


def _chapter_rank(chapter: str) -> int:
    try:
        return CHAPTER_ORDER.index(chapter)
    except ValueError:
        return len(CHAPTER_ORDER)


@lru_cache(maxsize=1)
def load_all() -> tuple[Challenge, ...]:
    found = []
    for file in sorted(ROOT.glob("*/*.json")):
        raw = json.loads(file.read_text(encoding="utf-8"))
        missing = [k for k in REQUIRED if k not in raw]
        if missing:
            msg = f"{file}: missing {', '.join(missing)}"
            raise ValueError(msg)
        if raw["slug"] != file.stem or raw["chapter"] != file.parent.name:
            msg = f"{file}: chapter/slug do not match the file path"
            raise ValueError(msg)
        found.append(Challenge(**{k: raw[k] for k in REQUIRED}))
    found.sort(key=lambda c: (_chapter_rank(c.chapter), c.order, c.slug))
    return tuple(found)


def get(chapter: str, slug: str) -> Challenge | None:
    return next((c for c in load_all() if (c.chapter, c.slug) == (chapter, slug)), None)


def chapters() -> list[dict]:
    """``[{key, title, challenges: [Challenge, …]}]`` in display order."""
    out: dict[str, dict] = {}
    for c in load_all():
        out.setdefault(
            c.chapter,
            {"key": c.chapter, "title": c.chapter_title, "challenges": []},
        )
        out[c.chapter]["challenges"].append(c)
    return list(out.values())


def chapter_path(key: str) -> str:
    return f"{BASE}{key}/"


def get_chapter(key: str) -> dict | None:
    return next((c for c in chapters() if c["key"] == key), None)


def neighbours(challenge: Challenge) -> tuple[Challenge | None, Challenge | None]:
    same = [c for c in load_all() if c.chapter == challenge.chapter]
    i = same.index(challenge)
    return (same[i - 1] if i else None, same[i + 1] if i + 1 < len(same) else None)


def sitemap_entries() -> list[tuple[str, None]]:
    """``(path, lastmod)``: the index, every chapter and every challenge."""
    return [
        (BASE, None),
        *[(chapter_path(c["key"]), None) for c in chapters()],
        *[(c.path, None) for c in load_all()],
    ]
