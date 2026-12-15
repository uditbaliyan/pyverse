"""Create the Drills and Practice drill pages and starter Parsons puzzles (idempotent).

    manage.py seed_drills

Puts /drills/ -> /drills/parsons/ -> topic pages under the site's home page and
upserts the puzzles from ``seed_data``. Black Box and Predict go under /practice/. Existing pages and edits to puzzles'
positions are left alone; puzzle content is refreshed from the seed.
"""

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.utils.text import slugify
from wagtail.models import Site

from pyverse.catalog.models import ItemSource
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.uids import question_uid
from pyverse.drills.models import DrillsHubPage
from pyverse.drills.models import DrillTopicPage
from pyverse.drills.models import DrillTypePage
from pyverse.drills.models import ParsonsProblem
from pyverse.drills.seed_data import PROBLEM_DRILL_SUBJECTS
from pyverse.drills.seed_data import PROBLEM_DRILL_TYPES
from pyverse.drills.seed_data import PUZZLES
from pyverse.drills.seed_data import QUIZ_TOPICS
from pyverse.drills.seed_data import QUIZZES
from pyverse.drills.seed_data import TOPICS
from pyverse.quiz.models import Choice
from pyverse.quiz.models import Question
from pyverse.quiz.models import QuestionType
from pyverse.quiz.models import Quiz
from pyverse.topics.models import PracticeHubPage


def _child(parent, model, slug, **fields):
    page = parent.get_children().filter(slug=slug).first()
    if page:
        return page.specific
    page = model(slug=slug, **fields)
    parent.add_child(instance=page)
    page.save_revision().publish()
    return page


def _type_page(practice, drills_hub, kind, title, intro):
    """The ``/practice/<kind>/`` type page. One an earlier run left under the
    Drills hub is moved, not recreated, so its topics and puzzles keep their ids
    and the mapping keys (url paths) never see two copies."""
    old = drills_hub.get_children().filter(slug=kind).first()
    if old is not None:
        old.move(practice, pos="last-child")
    return _child(
        practice,
        DrillTypePage,
        kind,
        title=title,
        kind=kind,
        intro=intro,
    )


class Command(BaseCommand):
    help = "Create /drills/ pages and the starter Parsons puzzles."

    def handle(self, *args, **options):
        site = Site.objects.filter(is_default_site=True).first()
        if site is None:
            msg = "no default Wagtail site; run load_content or create one first"
            raise CommandError(msg)
        home = site.root_page.specific
        hub = _child(
            home,
            DrillsHubPage,
            "drills",
            title="Drills",
            intro="Short, focused question sets grouped by topic. Pick a type, then a topic.",
        )
        practice = _child(home, PracticeHubPage, "practice", title="Practice")
        title, intro = PROBLEM_DRILL_TYPES["parsons"]
        parsons = _type_page(practice, hub, "parsons", title, intro)
        topics = {
            key: _child(parsons, DrillTopicPage, key, title=title)
            for key, title in TOPICS.items()
        }
        for position, item in enumerate(PUZZLES):
            problem, _ = ParsonsProblem.objects.get_or_create(
                slug=item["slug"] or slugify(item["title"]),
                defaults={"title": item["title"], "position": position},
            )
            problem.title = item["title"]
            problem.topic = topics[item["topic"]]
            problem.concept = item["concept"]
            problem.difficulty = item["difficulty"]
            problem.description = item["description"]
            problem.expected_output = item["expected_output"]
            problem.lines = [
                (
                    "line",
                    {
                        "text": text,
                        "indent": indent,
                        "is_distractor": distractor,
                        "feedback": feedback,
                    },
                )
                for text, indent, distractor, feedback in item["lines"]
            ]
            problem.status = ItemStatus.PUBLISHED
            problem.source = ItemSource.REPO
            problem.save()
        seeded = {item["slug"] or slugify(item["title"]) for item in PUZZLES}
        ParsonsProblem.objects.filter(
            topic__in=topics.values(),
            source=ItemSource.REPO,
        ).exclude(
            slug__in=seeded,
        ).update(status=ItemStatus.RETIRED)
        self._seed_quizzes(hub)
        self._seed_problem_drills(practice, hub)
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(PUZZLES)} puzzles in {len(topics)} topics; "
                f"{len(QUIZZES)} quiz sets",
            ),
        )

    def _seed_problem_drills(self, practice, drills_hub):
        """Subject topics for the problem-derived types under Practice.

        No rows to write: Black Box, Predict and the derived Parsons puzzles are
        built from coding problems at render time, and apply_subject_mapping links
        each topic page to the subject whose problems it shows.
        """
        for kind, (title, intro) in PROBLEM_DRILL_TYPES.items():
            type_page = _type_page(practice, drills_hub, kind, title, intro)
            for path, subject_title in PROBLEM_DRILL_SUBJECTS.items():
                _child(
                    type_page,
                    DrillTopicPage,
                    path.replace("/", "-"),
                    title=subject_title,
                )

    def _seed_quizzes(self, hub):
        quiz_type = _child(
            hub,
            DrillTypePage,
            "quiz",
            title="Quiz",
            kind=DrillTypePage.Kind.QUIZ,
            intro="Short questions with instant answers and explanations.",
        )
        topics = {
            key: _child(quiz_type, DrillTopicPage, key, title=title)
            for key, title in QUIZ_TOPICS.items()
        }
        for item in QUIZZES:
            quiz, _ = Quiz.objects.get_or_create(
                slug=item["slug"],
                defaults={"title": item["title"]},
            )
            quiz.title = item["title"]
            quiz.drill_topic = topics[item["topic"]]
            quiz.source = ItemSource.REPO
            quiz.save()
            self._upsert_questions(quiz, item["questions"])

    def _upsert_questions(self, quiz, questions):
        """Upsert by uid; never delete. Questions the seed no longer lists are
        retired, so primary keys (and learners' progress) survive a reseed."""
        taken: set[str] = set()
        seen: set[int] = set()
        for order, (kind, text, code, why, answer) in enumerate(questions):
            is_tf = kind == "tf"
            uid = question_uid(quiz.slug, text, taken)
            question = Question.objects.filter(uid=uid).first() or Question(uid=uid)
            question.quiz = quiz
            question.sort_order = order
            question.question_type = (
                QuestionType.TRUE_FALSE if is_tf else QuestionType.MCQ
            )
            question.kind = "tf" if is_tf else "mcq"
            question.text = text
            question.code_snippet = code
            question.explanation = why
            question.correct_bool = answer if is_tf else None
            question.status = ItemStatus.PUBLISHED
            question.source = ItemSource.REPO
            question.save()
            seen.add(question.pk)
            if not is_tf:
                self._upsert_choices(question, answer)
        quiz.questions.filter(source=ItemSource.REPO).exclude(pk__in=seen).update(
            status=ItemStatus.RETIRED,
        )

    @staticmethod
    def _upsert_choices(question, answer):
        existing = list(question.choices.order_by("sort_order", "pk"))
        for position, (text, correct) in enumerate(answer):
            if position < len(existing):
                choice = existing[position]
            else:
                choice = Choice(question=question)
            choice.sort_order = position
            choice.text = text
            choice.is_correct = correct
            choice.save()
        # Choices are not items and carry no progress; drop any surplus.
        for extra in existing[len(answer) :]:
            extra.delete()
