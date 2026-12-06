import re

from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from treebeard.mp_tree import MP_Node

PENDING = "pending:"

#: One segment of a subject URL: lowercase words joined by single hyphens.
SUBJECT_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
#: Subject slugs form URL paths (``/question-bank/<area>/<subject>/``), and these
#: segments already mean something below a subject, so a subject may not use them.
RESERVED_SUBJECT_SLUGS = frozenset({"page", "puzzles", "problems"})


class Subject(MP_Node):
    """One node of the single subject tree. Every content item has one home subject.

    The slugs from the root down to a node form its URL segment (``slug_path``).
    Depth is unlimited; the hub only shows two levels. Siblings are ordered by
    ``order`` then ``title`` (see ``children_ordered``); the tree ``path`` only
    records creation order and is not a display order.
    """

    title = models.CharField(max_length=120)
    slug = models.CharField(max_length=60, help_text="One URL segment, e.g. strings.")
    description = models.TextField(blank=True)
    icon = models.CharField(
        max_length=50,
        blank=True,
        help_text='Lucide icon name, e.g. "code".',
    )
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["path"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if not SUBJECT_SLUG.fullmatch(self.slug or ""):
            raise ValidationError(
                {"slug": "Use lowercase letters, digits and hyphens."},
            )
        if self.slug in RESERVED_SUBJECT_SLUGS:
            raise ValidationError({"slug": f"'{self.slug}' is reserved for URLs."})
        # Sibling uniqueness can only be checked once the node has a place in the
        # tree; ``upsert_subject`` checks it before adding a new node.
        if (
            self.pk
            and self.get_siblings().filter(slug=self.slug).exclude(pk=self.pk).exists()
        ):
            raise ValidationError({"slug": "A sibling subject already uses this slug."})

    @property
    def slug_path(self) -> str:
        """``area/subject``: the URL segment. Costs one query for the ancestors."""
        slugs = [*self.get_ancestors().values_list("slug", flat=True), self.slug]
        return "/".join(slugs)

    def children_ordered(self):
        return self.get_children().order_by("order", "title")

    @classmethod
    def get_by_slug_path(cls, slug_path: str) -> Subject | None:
        node = None
        for slug in slug_path.strip("/").split("/"):
            level = node.get_children() if node else cls.get_root_nodes()
            node = level.filter(slug=slug).first()
            if node is None:
                return None
        return node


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


class ItemSource(models.TextChoices):
    REPO = "repo", "Repository files"
    ADMIN = "admin", "Created in the admin"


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
    source = models.CharField(
        max_length=10,
        choices=ItemSource.choices,
        default=ItemSource.ADMIN,
        editable=False,
        help_text="repo: owned by content/ files and seeds. admin: never overwritten.",
    )
    subject = models.ForeignKey(
        "catalog.Subject",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_items",
        help_text="Home subject. Set by apply_subject_mapping.",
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


class ContentItem(models.Model):
    """One row per listable item: the index every directory and count reads.

    Rebuilt by ``manage.py rebuild_content_index`` (upsert by ``uid``, never
    deletes). ``updated_at`` is copied from the source row, not ``auto_now``, so
    a rebuild with unchanged sources changes nothing. The generic reference
    (``content_type`` + ``object_id``) is internal only: it never appears in a
    URL, a DOM id or a storage key.
    """

    uid = models.CharField(max_length=200, unique=True)
    kind = models.CharField(max_length=20, choices=ItemKind.choices, db_index=True)
    subject = models.ForeignKey(
        Subject,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="content_items",
    )
    difficulty = models.CharField(max_length=10, blank=True)
    title = models.CharField(max_length=255)
    url_path = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ItemStatus.choices,
        default=ItemStatus.PUBLISHED,
    )
    updated_at = models.DateTimeField(null=True, blank=True)
    position = models.PositiveIntegerField(
        default=0,
        help_text="1-based rank inside (subject, tab). 0 for retired items.",
    )
    meta = models.JSONField(default=dict, blank=True)
    content_type = models.ForeignKey(
        "contenttypes.ContentType",
        on_delete=models.CASCADE,
        related_name="+",
    )
    object_id = models.PositiveIntegerField()

    class Meta:
        ordering = ["subject_id", "position", "uid"]
        indexes = [
            models.Index(fields=["subject", "status", "kind", "position"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "object_id"],
                name="catalog_contentitem_one_row_per_source",
            ),
        ]

    def __str__(self):
        return self.uid
