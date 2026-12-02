from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.utils import timezone

PENDING = "pending:"


class ItemKind(models.TextChoices):
    MCQ = "mcq", "Multiple choice"
    TF = "tf", "True / false"
    OUTPUT = "output", "Predict the output"
    PUZZLE = "puzzle", "Puzzle"
    PROBLEM = "problem", "Problem"
    TRACE = "trace", "Trace"
    QUIZ = "quiz", "Quiz"


class ItemStatus(models.TextChoices):
    PUBLISHED = "published", "Published"
    RETIRED = "retired", "Retired"


class ItemIdentity(models.Model):
    """Stable identity for anything a learner can solve or a directory can list.

    ``uid`` is assigned in ``save()`` and backfilled for old rows by the
    ``*_backfill_uid`` data migrations.
    """

    uid = models.CharField(
        max_length=200,
        unique=True,
        editable=False,
        help_text="Stable id, assigned once. Progress and directories key on it.",
    )
    kind = models.CharField(
        max_length=20,
        choices=ItemKind.choices,
        blank=True,
        editable=False,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=ItemStatus.choices,
        default=ItemStatus.PUBLISHED,
        db_index=True,
        help_text="Seeds never delete: items missing from seed data become retired.",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True, null=True, editable=False)

    class Meta:
        abstract = True

    #: Subclasses set ``item_kind`` and implement ``build_uid``.
    item_kind: str = ""

    def save(self, *args, **kwargs):
        self.ensure_identity()
        super().save(*args, **kwargs)

    def build_uid(self) -> str:
        raise NotImplementedError

    def ensure_identity(self):
        # Assigned once, never recomputed: renaming a slug must not orphan progress.
        if not self.kind:
            self.kind = self.item_kind
        if not self.uid:
            try:
                self.uid = self.build_uid()
            except ObjectDoesNotExist:
                # ``loaddata`` can save a child before its parent exists. Park a
                # unique placeholder; ``resolve_pending_uids`` fixes it afterwards.
                self.uid = f"{PENDING}{self._meta.label_lower}:{self.pk}"
