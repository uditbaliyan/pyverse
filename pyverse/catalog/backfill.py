"""Shared helpers for the uid backfill data migrations (kept out of the migrations
so the three apps stay identical)."""

from pyverse.catalog.uids import question_uid


def simple(model, prefix, kind):
    """uid = ``<prefix>:<slug>`` for every row that lacks one."""
    for row in model.objects.filter(uid__isnull=True).iterator():
        row.uid = f"{prefix}:{row.slug}"
        row.kind = kind
        model.objects.filter(pk=row.pk).update(uid=row.uid, kind=row.kind)


def questions(question_model):
    """mcq:<quiz-slug>-<8 hex>, in display order so collisions resolve the same
    way on every database."""
    taken: dict[int, set[str]] = {}
    qs = question_model.objects.select_related("quiz").order_by(
        "quiz_id",
        "sort_order",
        "pk",
    )
    for q in qs.iterator():
        seen = taken.setdefault(q.quiz_id, set())
        if q.uid:
            seen.add(q.uid)
            continue
        uid = question_uid(q.quiz.slug, q.text, seen)
        kind = "tf" if q.question_type == "true_false" else "mcq"
        question_model.objects.filter(pk=q.pk).update(uid=uid, kind=kind)


def resolve_pending_uids():
    """Replace ``pending:`` placeholders left by ``loaddata`` with real uids."""
    from django.apps import apps  # noqa: PLC0415

    from pyverse.catalog.models import PENDING  # noqa: PLC0415
    from pyverse.catalog.models import ItemIdentity  # noqa: PLC0415

    fixed = 0
    for model in apps.get_models():
        if not issubclass(model, ItemIdentity):
            continue
        for row in model.objects.filter(uid__startswith=PENDING).order_by("pk"):
            row.uid = ""
            row.ensure_identity()
            model.objects.filter(pk=row.pk).update(uid=row.uid)
            fixed += 1
    return fixed
