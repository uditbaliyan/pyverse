"""Build the ContentItem index from the source models.

Idempotent: upsert by uid, never delete, missing or unpublished sources become
retired. A published source without a subject fails the whole rebuild and
writes nothing.
"""

from __future__ import annotations

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject
from pyverse.catalog.tabs import PAGE_SIZE
from pyverse.catalog.tabs import PROBLEMS
from pyverse.catalog.tabs import PUZZLES
from pyverse.catalog.tabs import QUESTIONS
from pyverse.taxonomy import Difficulty

_RANK = {Difficulty.EASY: 0, Difficulty.MEDIUM: 1, Difficulty.HARD: 2}
PUBLISHED = ItemStatus.PUBLISHED
RETIRED = ItemStatus.RETIRED


class MissingSubjectError(Exception):
    def __init__(self, uids):
        self.uids = sorted(uids)
        super().__init__(
            f"{len(self.uids)} published item(s) have no subject: "
            + ", ".join(self.uids[:20])
            + (" ..." if len(self.uids) > 20 else ""),  # noqa: PLR2004
        )


def subject_paths() -> dict[int, str]:
    """``{subject pk: 'area/subject'}`` in one query."""
    subjects = list(Subject.objects.all())
    by_path = {s.path: s for s in subjects}
    step = Subject.steplen
    out = {}
    for s in subjects:
        slugs = [by_path[s.path[: i * step]].slug for i in range(1, s.depth)]
        out[s.pk] = "/".join([*slugs, s.slug])
    return out


def subject_url(slug_path: str, tab: str = QUESTIONS, page: int = 1) -> str:
    url = f"/question-bank/{slug_path}/"
    if tab != QUESTIONS:
        url += f"{tab}/"
    if page > 1:
        url += f"page/{page}/"
    return url


def _sources():
    """Yield dicts describing every source row, in display order per tab."""
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415
    from pyverse.quiz.models import Question  # noqa: PLC0415

    qs = Question.objects.select_related("quiz").order_by(
        "quiz__slug",
        "sort_order",
        "uid",
    )
    for q in qs:
        live = q.status == PUBLISHED and q.quiz.status == PUBLISHED
        yield {
            "obj": q,
            "uid": q.uid,
            "kind": q.kind or q.item_kind,
            "tab": QUESTIONS,
            "live": live,
            "title": " ".join(q.text.split())[:255],
            "difficulty": q.quiz.difficulty,
            "meta": {"quiz": q.quiz.slug, "quiz_title": q.quiz.title},
        }
    puzzles = sorted(
        ParsonsProblem.objects.all(),
        key=lambda p: (p.position, p.slug),
    )
    for p in puzzles:
        yield {
            "obj": p,
            "uid": p.uid,
            "kind": "puzzle",
            "tab": PUZZLES,
            "live": p.status == PUBLISHED,
            "title": p.title,
            "difficulty": p.difficulty,
            "meta": {"concept": p.concept},
        }
    problems = sorted(
        CodingProblem.objects.prefetch_related(
            "companies",
            "patterns",
            "techniques",
        ),
        key=lambda p: (_RANK.get(p.difficulty, 9), p.slug),
    )
    for p in problems:
        yield {
            "obj": p,
            "uid": p.uid,
            "kind": "problem",
            "tab": PROBLEMS,
            "live": p.status == PUBLISHED,
            "title": p.title,
            "difficulty": p.difficulty,
            "meta": {
                "slug": p.slug,
                "companies": sorted(t.name for t in p.companies.all()),
                "patterns": sorted(t.name for t in p.patterns.all()),
                "techniques": sorted(t.name for t in p.techniques.all()),
            },
            "url": p.canonical_url,
        }


def _place(src, paths, counters) -> tuple[int, str]:
    """1-based rank inside (subject, tab) and the item's canonical location."""
    if not src["live"]:
        return 0, src.get("url", "")
    obj = src["obj"]
    key = (obj.subject_id, src["tab"])
    counters[key] = position = counters.get(key, 0) + 1
    if src.get("url"):
        return position, src["url"]
    page = (position - 1) // PAGE_SIZE + 1
    url = subject_url(paths[obj.subject_id], src["tab"], page)
    return position, url + "#" + src["uid"].replace(":", "-")


def _differs(item, values) -> bool:
    for f, v in values.items():
        current = item.content_type_id if f == "content_type" else getattr(item, f)
        if current != (v.pk if f == "content_type" else v):
            return True
    return False


@transaction.atomic
def rebuild() -> dict[str, int]:
    paths = subject_paths()
    rows, missing = [], []
    for src in _sources():
        obj = src["obj"]
        if src["live"] and not obj.subject_id:
            missing.append(src["uid"])
        rows.append(src)
    if missing:
        raise MissingSubjectError(missing)

    existing = {i.uid: i for i in ContentItem.objects.all()}
    ctypes = {}
    counters: dict[tuple[int, str], int] = {}
    seen, stats = set(), {"created": 0, "updated": 0, "retired": 0}
    for src in rows:
        obj = src["obj"]
        live = src["live"]
        position, url = _place(src, paths, counters)
        ct = ctypes.setdefault(type(obj), ContentType.objects.get_for_model(obj))
        values = {
            "kind": src["kind"],
            "subject_id": obj.subject_id,
            "difficulty": src["difficulty"],
            "title": src["title"],
            "url_path": url,
            "status": PUBLISHED if live else RETIRED,
            "updated_at": obj.updated_at,
            "position": position,
            "meta": src["meta"],
            "content_type": ct,
            "object_id": obj.pk,
        }
        seen.add(src["uid"])
        item = existing.get(src["uid"])
        if item is None:
            ContentItem.objects.create(uid=src["uid"], **values)
            stats["created"] += 1
            continue
        if _differs(item, values):
            for f, v in values.items():
                setattr(item, f, v)
            item.save()
            stats["updated"] += 1
    # Source rows that vanished entirely: retire, never delete.
    for uid, item in existing.items():
        if uid not in seen and item.status != RETIRED:
            item.status, item.position = RETIRED, 0
            item.save(update_fields=["status", "position"])
            stats["retired"] += 1
    return stats
