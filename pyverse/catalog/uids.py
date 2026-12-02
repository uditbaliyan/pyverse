"""Stable item identifiers.

A uid is assigned once and never recomputed. Progress, search, sheets and
directories key on it; a primary key must never appear in a URL, DOM id or
storage key.

    problem:<slug>   puzzle:<slug>   quiz:<slug>   mcq:<quiz-slug>-<8 hex>
"""

from __future__ import annotations

import hashlib
import re

_WS = re.compile(r"\s+")


def normalise(text: str) -> str:
    """Case- and whitespace-insensitive form used only to derive a uid."""
    return _WS.sub(" ", (text or "").strip()).casefold()


def question_hash(text: str) -> str:
    return hashlib.sha256(normalise(text).encode("utf-8")).hexdigest()[:8]


def question_uid(quiz_slug: str, text: str, taken: set[str] | None = None) -> str:
    """``mcq:<quiz-slug>-<8 hex>``.

    Two questions with identical normalised text in one quiz would collide;
    the later one gets ``-2``, ``-3`` ... in a deterministic (display) order, so
    the backfill is reproducible.
    """
    base = f"mcq:{quiz_slug}-{question_hash(text)}"
    uid, n = base, 2
    while taken is not None and uid in taken:
        uid = f"{base}-{n}"
        n += 1
    if taken is not None:
        taken.add(uid)
    return uid
