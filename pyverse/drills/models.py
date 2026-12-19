"""Drills: topic-grouped question sets, IndiaBIX style.

    /drills/                       DrillsHubPage
      /drills/parsons/             DrillTypePage   (one per question type)
        /drills/parsons/<topic>/   DrillTopicPage  (paginated: .../page/2/)

Items (``ParsonsProblem``) are snippets that live *inside* a topic page; they
have no URL of their own, so thousands of items never mean thousands of pages.
A topic page is the unit other parts of the site link to (LMS, home).
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.paginator import EmptyPage
from django.core.paginator import Paginator
from django.db import models
from django.http import Http404
from django.template.response import TemplateResponse
from wagtail import blocks
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.routable_page.models import RoutablePageMixin
from wagtail.contrib.routable_page.models import route
from wagtail.fields import StreamField
from wagtail.models import Page

from pyverse.catalog.models import ItemIdentity
from pyverse.drills import parsons
from pyverse.drills import problemparsons
from pyverse.drills import problemquiz
from pyverse.home.models import SEOFields
from pyverse.taxonomy import DIFFICULTY_RANK
from pyverse.taxonomy import Difficulty

STORES = {
    "parsons": "pv:parsons:solved",
    "quiz": "pv:drillquiz:solved",
    # Derived from coding problems; same click-an-option mechanics as the quiz,
    # so they share its progress store (their uids are kind-prefixed).
    "blackbox": "pv:drillquiz:solved",
    "predict": "pv:drillquiz:solved",
}


class DrillsHubPage(SEOFields, Page):
    """`/drills/` — the question types. One per site."""

    max_count = 1
    intro = models.TextField(blank=True)

    content_panels = [*Page.content_panels, FieldPanel("intro")]
    parent_page_types = ["home.HomePage"]
    subpage_types = ["drills.DrillTypePage"]

    class Meta:
        verbose_name = "Drills Hub Page"

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["types"] = self.get_children().live().public().specific()
        return context


class DrillTypePage(SEOFields, Page):
    """`/drills/<type>/` or `/practice/<type>/` — the topic groups of one question type."""

    class Kind(models.TextChoices):
        PARSONS = "parsons", "Parsons (arrange the lines)"
        QUIZ = "quiz", "Quiz (multiple choice, true / false)"
        BLACKBOX = "blackbox", "Black Box (name the function from its input/output)"
        PREDICT = "predict", "Predict the output (read the code, pick the result)"

    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.PARSONS)
    intro = models.TextField(blank=True)

    content_panels = [*Page.content_panels, FieldPanel("kind"), FieldPanel("intro")]
    # Parsons, Black Box and Predict sit directly under Practice
    # (/practice/parsons/...), beside problems and quizzes; the Quiz drills stay
    # under /drills/.
    parent_page_types = ["drills.DrillsHubPage", "topics.PracticeHubPage"]
    subpage_types = ["drills.DrillTopicPage"]

    class Meta:
        verbose_name = "Drill Type Page"

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        from pyverse.catalog.models import Subject  # noqa: PLC0415

        topics = list(self.get_children().live().public().specific())
        context["item_noun"] = (
            "puzzle" if self.kind == self.Kind.PARSONS else "question"
        )
        # Group under the topic's area (Python Basics / Data Structures &
        # Algorithms ...) like /problems/ does. One group, or topics with no
        # subject, render without a heading.
        step = Subject.steplen
        roots = {s.path: s for s in Subject.get_root_nodes()}
        subjects = {s.pk: s for s in Subject.objects.all()}
        groups: dict[str, dict] = {}
        for t in topics:
            subject = subjects.get(t.subject_id)
            root = roots.get(subject.path[:step]) if subject else None
            group = groups.setdefault(
                root.path if root else "~",
                {
                    "title": root.title if root else "",
                    "order": root.order if root else 10**6,
                    "topics": [],
                },
            )
            group["topics"].append(
                {
                    "page": t,
                    "count": t.item_count(),
                    "slugs": ",".join(t.item_slugs()),
                    "store": t.progress_store,
                },
            )
        ordered = sorted(groups.values(), key=lambda g: (g["order"], g["title"]))
        context["areas"] = ordered
        context["topics"] = [t for g in ordered for t in g["topics"]]
        context["topic_total"] = len(topics)
        context["item_total"] = sum(t["count"] for t in context["topics"])
        context["meta"] = (
            f"{len(topics)} topics · {context['item_total']} {context['item_noun']}"
            f"{'' if context['item_total'] == 1 else 's'}"
        )
        context["show_filter"] = len(topics) > 12  # noqa: PLR2004
        return context


class DrillTopicPage(RoutablePageMixin, SEOFields, Page):
    """`/drills/<type>/<topic>/` — one group, paginated at ``page/<n>/``."""

    PER_PAGE = 10

    subject = models.ForeignKey(
        "catalog.Subject",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="drill_topics",
        help_text="Subject this topic maps to. Set by apply_subject_mapping.",
    )
    intro = models.TextField(blank=True)

    content_panels = [*Page.content_panels, FieldPanel("intro")]
    parent_page_types = ["drills.DrillTypePage"]
    subpage_types: list[str] = []

    class Meta:
        verbose_name = "Drill Topic Page"

    @property
    def kind(self) -> str:
        return self.get_parent().specific.kind

    @property
    def is_choice_kind(self) -> bool:
        """True when items are answered by clicking an option (everything but
        Parsons), so the page loads ``drill-quiz.js`` and the quiz markup."""
        return self.kind != DrillTypePage.Kind.PARSONS

    @property
    def progress_store(self) -> str:
        """localStorage key the browser records solved items under."""
        return STORES[self.kind]

    def subject_problems(self) -> list:
        """The published coding problems of this topic's subject, easiest first."""
        if self.subject_id is None:
            return []
        from pyverse.coding.models import CodingProblem  # noqa: PLC0415

        return list(
            CodingProblem.objects.filter(
                subject_id=self.subject_id,
                status="published",
            ).order_by(DIFFICULTY_RANK, "id"),
        )

    def problem_items(self) -> list[problemquiz.DrillQuestion]:
        """Black Box / Predict questions built from this topic's coding problems.

        The topic's ``subject`` picks the problems, so no problem is assigned
        by hand and no content is duplicated; ``problemquiz`` does the rest.
        """
        problems = self.subject_problems()
        if len(problems) < problemquiz.MIN_POOL:
            return []
        return problemquiz.build(self.kind, problems)

    def items(self):
        """Every item of this topic in display order: Parsons puzzles (authored
        ones, then one derived from each coding problem of the topic's subject),
        the questions of the quizzes assigned to it, or (Black Box / Predict)
        questions derived from its subject's problems. Items have no pages of
        their own."""
        if self.kind in problemquiz.KINDS:
            return self.problem_items()
        if self.kind == DrillTypePage.Kind.QUIZ:
            from pyverse.quiz.models import Question  # noqa: PLC0415

            return (
                Question.objects.filter(quiz__drill_topic=self, status="published")
                .select_related("quiz")
                .prefetch_related("choices")
                .order_by("quiz__id", "sort_order", "id")
            )
        authored = self.parsons_problems.filter(status="published").order_by(
            "position",
            DIFFICULTY_RANK,
            "id",
        )
        return [*authored, *problemparsons.build(self.subject_problems())]

    def item_count(self) -> int:
        return len(self.items())

    def item_slugs(self) -> list[str]:
        """Stable per-item ids in display order; the browser matches them against
        saved progress (puzzles' slugs, questions' uids)."""
        if self.is_choice_kind:  # quiz questions and derived questions both have a uid
            return [q.uid for q in self.items()]
        return [p.slug for p in self.items()]

    def num_pages(self) -> int:
        return max(1, Paginator(self.items(), self.PER_PAGE).num_pages)

    def page_url_for(self, number: int) -> str:
        return self.url if number == 1 else f"{self.url}page/{number}/"

    def paged_urls(self) -> list[str]:
        """Every URL of this topic, page 1 first — the static export's file list."""
        return [self.page_url_for(n) for n in range(1, self.num_pages() + 1)]

    def get_context(self, request, *args, number: int = 1, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        paginator = Paginator(self.items(), self.PER_PAGE)
        try:
            current = paginator.page(number)
        except EmptyPage as exc:
            raise Http404 from exc
        context["items"] = list(current.object_list)
        context["kind"] = self.kind
        context["is_choice_kind"] = self.is_choice_kind
        context["store"] = self.progress_store
        context["total"] = paginator.count
        context["current"] = number
        context["offset"] = (number - 1) * self.PER_PAGE
        context["page_links"] = [
            {"number": n, "url": self.page_url_for(n), "current": n == number}
            for n in range(1, paginator.num_pages + 1)
        ]
        context["prev_url"] = self.page_url_for(number - 1) if number > 1 else ""
        context["next_url"] = (
            self.page_url_for(number + 1) if number < paginator.num_pages else ""
        )
        return context

    def _render(self, request, number: int):
        return TemplateResponse(
            request,
            self.get_template(request),
            self.get_context(request, number=number),
        )

    @route(r"^$")
    def first_page(self, request):
        return self._render(request, 1)

    @route(r"^page/(?P<number>[0-9]+)/$")
    def numbered_page(self, request, number):
        number = int(number)
        if number < 2:  # noqa: PLR2004 - page 1 lives at the topic URL itself
            raise Http404
        return self._render(request, number)


class LineBlock(blocks.StructBlock):
    text = blocks.CharBlock(
        max_length=200,
        help_text="One line of code, no leading spaces.",
    )
    indent = blocks.IntegerBlock(
        min_value=0,
        max_value=6,
        default=0,
        help_text="Indent level in the correct program (0 = top level). Ignored for distractors.",
    )
    is_distractor = blocks.BooleanBlock(
        required=False,
        help_text="A line that does NOT belong in the solution.",
    )
    feedback = blocks.CharBlock(
        required=False,
        max_length=300,
        help_text="Shown after Check. Required in spirit for distractors: say why it is wrong.",
    )

    class Meta:
        icon = "code"
        label = "Line"


class ParsonsProblem(ItemIdentity, models.Model):
    """One arrange-the-lines puzzle. The correct program is the non-distractor
    lines, in the order they are listed here."""

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=120, unique=True)
    topic = models.ForeignKey(
        DrillTopicPage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="parsons_problems",
    )
    position = models.PositiveIntegerField(
        default=0,
        help_text="Order inside the topic (lower first); ties fall back to difficulty.",
    )
    concept = models.CharField(max_length=120, blank=True)
    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
    )
    description = models.TextField(help_text="What the program must do.")
    expected_output = models.TextField(
        blank=True,
        help_text="What the correct program prints. `check_parsons` runs it and compares.",
    )
    lines = StreamField([("line", LineBlock())], use_json_field=True)

    panels = [
        FieldPanel("title"),
        FieldPanel("slug"),
        FieldPanel("topic"),
        FieldPanel("position"),
        FieldPanel("concept"),
        FieldPanel("difficulty"),
        FieldPanel("description"),
        FieldPanel("expected_output"),
        FieldPanel("lines"),
    ]

    item_kind = "puzzle"

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return f"{self.topic.url}#{self.slug}" if self.topic_id else ""

    def build_uid(self) -> str:
        return f"puzzle:{self.slug}"

    def clean(self):
        super().clean()
        if self.lines:
            report = parsons.verify(
                self.lines,
                "",
            )  # parse only; running is check_parsons's job
            if report.errors:
                raise ValidationError({"lines": report.errors})

    def payload(self) -> dict:
        """What the browser needs. The correct order is the list order."""
        return {
            "id": self.slug,
            "lines": [
                {
                    "id": f"{self.slug}-{i}",
                    "text": block.value["text"],
                    "indent": int(block.value["indent"]),
                    "distractor": bool(block.value["is_distractor"]),
                    "feedback": block.value["feedback"],
                }
                for i, block in enumerate(self.lines)
            ],
        }
