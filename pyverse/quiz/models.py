# quiz/models.py
from django.db import models
from django.utils.functional import cached_property
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from taggit.managers import TaggableManager
from taggit.models import TaggedItemBase
from wagtail.admin.panels import FieldPanel
from wagtail.admin.panels import InlinePanel
from wagtail.models import Orderable

from pyverse.catalog.models import ItemIdentity
from pyverse.common.highlight import highlight_block
from pyverse.taxonomy import Difficulty


class QuizTechnique(TaggedItemBase):
    """Technique tags for quizzes (spec §5: Technique covers quiz items)."""

    content_object = ParentalKey(
        "quiz.Quiz",
        related_name="tagged_techniques",
        on_delete=models.CASCADE,
    )


class QuestionType(models.TextChoices):
    TRUE_FALSE = "true_false", "True / False"
    MCQ = "mcq", "Multiple Choice"


class Quiz(ItemIdentity, ClusterableModel):
    title = models.CharField(max_length=255)
    # 100, not the SlugField default of 50: slugs are <area>-<sub-topic> from the
    # question-bank import and run to ~70 characters.
    slug = models.SlugField(max_length=100, unique=True)
    instructions = models.TextField(blank=True)
    pass_percentage = models.PositiveSmallIntegerField(default=70)
    randomize_questions = models.BooleanField(default=False)
    quiz_type = models.CharField(
        max_length=20,
        choices=QuestionType,
        default=QuestionType.TRUE_FALSE,
    )
    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
        help_text="Easy / Medium / Hard — the same axis challenges use.",
    )

    topic = models.ForeignKey(
        "topics.PracticeTopicPage",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quizzes",  # different related_name than coding_problems
        help_text=(
            "The practice topic this quiz belongs to. Without one it is "
            "unreachable from any Track."
        ),
    )

    drill_topic = models.ForeignKey(
        "drills.DrillTopicPage",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quizzes",
        help_text=(
            "Show this quiz's questions in a Drills topic (/drills/quiz/...). "
            "Independent of the Practice topic above; a quiz can be in both."
        ),
    )

    techniques = TaggableManager(
        through=QuizTechnique,
        related_name="quiz_techniques",
        blank=True,
        verbose_name="Techniques",
        help_text=(
            "Python idioms this quiz drills (spec §5: Technique applies to quiz "
            "items and challenges)."
        ),
    )

    panels = [
        FieldPanel("title"),
        FieldPanel("slug"),
        FieldPanel("topic"),
        FieldPanel("drill_topic"),
        FieldPanel("difficulty"),
        FieldPanel("instructions"),
        FieldPanel("pass_percentage"),
        FieldPanel("randomize_questions"),
        FieldPanel("techniques"),
        InlinePanel("questions", label="Questions"),
    ]

    item_kind = "quiz"

    class Meta:
        verbose_name_plural = "quizzes"

    def build_uid(self):
        return f"quiz:{self.slug}"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        """Flat, like challenge pages: /practice/quiz/<slug>/."""
        return f"/practice/quiz/{self.slug}/"

    @cached_property
    def question_count(self):
        """Question count, preferring the `_question_count` annotation the
        Practice listing querysets add (`topics.models`) so a grid of quiz cards
        costs no per-card COUNT."""
        annotated = getattr(self, "_question_count", None)
        if annotated is not None:
            return annotated
        return self.questions.filter(status="published").count()

    @property
    def total_points(self):
        return sum(
            question.points
            for question in self.questions.all()
            if question.status == "published"
        )

    def to_json_dict(self):
        return {
            "slug": self.slug,
            "title": self.title,
            "instructions": self.instructions,
            "pass_percentage": self.pass_percentage,
            "randomize_questions": self.randomize_questions,
            "questions": [
                q.to_json_dict()
                for q in self.questions.all()
                if q.status == "published"
            ],
        }


class Question(Orderable, ItemIdentity, ClusterableModel):
    quiz = ParentalKey(Quiz, related_name="questions", on_delete=models.CASCADE)
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType,
        default=QuestionType.MCQ,
    )
    text = models.TextField()
    code_snippet = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    points = models.PositiveSmallIntegerField(default=1)
    correct_bool = models.BooleanField(null=True, blank=True)

    @property
    def item_kind(self):
        return "tf" if self.question_type == QuestionType.TRUE_FALSE else "mcq"

    def build_uid(self):
        from pyverse.catalog.uids import question_uid  # noqa: PLC0415

        taken = set(
            Question.objects.filter(quiz=self.quiz_id, uid__isnull=False)
            .exclude(pk=self.pk)
            .values_list("uid", flat=True),
        )
        return question_uid(self.quiz.slug, self.text, taken)

    panels = [
        FieldPanel("question_type"),
        FieldPanel("text"),
        FieldPanel("code_snippet"),
        FieldPanel("correct_bool"),
        FieldPanel("points"),
        FieldPanel("explanation"),
        InlinePanel("choices", label="Choices (MCQ only)"),
    ]

    @property
    def code_html(self):
        """The snippet as escaped, syntax-highlighted HTML (Python), or ``""``.

        Highlighted on the server (pygments, ``tok-*`` classes from
        ``code-highlight.css``), so no highlighter ships to the browser. The
        markup is escaped by pygments and safe to inject as HTML.
        """
        if not self.code_snippet:
            return ""
        return highlight_block(self.code_snippet, "python")

    def to_json_dict(self):
        return {
            "id": self.uid,
            "type": self.question_type,
            "text": self.text,
            "code_snippet": self.code_snippet,
            "code_html": str(self.code_html),
            "explanation": self.explanation,
            "points": self.points,
            "correct_bool": self.correct_bool
            if self.question_type == QuestionType.TRUE_FALSE
            else None,
            "choices": [c.to_json_dict() for c in self.choices.all()],
        }


class Choice(Orderable):
    question = ParentalKey(Question, related_name="choices", on_delete=models.CASCADE)
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    panels = [FieldPanel("text"), FieldPanel("is_correct")]

    def to_json_dict(self):
        return {"id": self.id, "text": self.text, "is_correct": self.is_correct}
