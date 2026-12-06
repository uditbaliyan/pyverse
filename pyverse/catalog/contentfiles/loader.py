"""Files -> database. Upsert by uid; never delete; never touch ``admin`` items.

* A row that does not exist is created with ``source = repo``.
* A ``repo`` row is updated only when its exported form differs from the file
  (so a second run saves nothing and changes no ``updated_at``).
* An ``admin`` row is left alone and reported, unless ``adopt`` is true, which
  hands it to the files (``source`` becomes ``repo``). Adoption is a one-off
  step for the existing database; it is never implicit.
* ``repo`` rows whose uid is no longer in the files become ``retired`` (only for
  a kind that has at least one file, so an empty tree retires nothing).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING

from django.db import transaction

from pyverse.catalog.contentfiles import export
from pyverse.catalog.models import ItemSource
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject

if TYPE_CHECKING:
    from pyverse.catalog.contentfiles.files import Tree


class LoadError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass
class Report:
    created: Counter = field(default_factory=Counter)
    updated: Counter = field(default_factory=Counter)
    unchanged: Counter = field(default_factory=Counter)
    retired: Counter = field(default_factory=Counter)
    skipped_admin: list[str] = field(default_factory=list)

    def changed(self) -> int:
        return (
            sum(self.created.values())
            + sum(self.updated.values())
            + sum(self.retired.values())
        )


def _wrap(kind: str, values: list[dict]) -> list[dict]:
    return [{"type": kind, "value": v} for v in values]


class _Context:
    def __init__(self, errors: list[str]):
        self.errors = errors
        self.subjects = {s.slug_path: s for s in Subject.objects.all()}
        self._pages: dict = {}

    def subject(self, path: str, where: str):
        found = self.subjects.get(path)
        if found is None:
            self.errors.append(
                f"{where}: subject {path!r} is not in the database; "
                f"run apply_subject_mapping",
            )
        return found

    def page(self, model, key: str, where: str):
        """A topic page by its ``page_key`` (``practice/stack``): unique by design."""
        if not key:
            return None
        if model not in self._pages:
            from pyverse.catalog.subject_mapping import page_key  # noqa: PLC0415

            self._pages[model] = {page_key(p): p for p in model.objects.all()}
        found = self._pages[model].get(key)
        if found is None:
            self.errors.append(f"{where}: no {model.__name__} at {key!r}")
        return found


def _decide(row, obj, current, report: Report, *, adopt: bool) -> str:
    """'create' | 'update' | 'same' | 'skip'."""
    if row is None:
        return "create"
    if row.source == ItemSource.ADMIN and not adopt:
        report.skipped_admin.append(obj.uid)
        return "skip"
    if (
        current == obj
        and row.source == ItemSource.REPO
        and row.status == ItemStatus.PUBLISHED
    ):
        report.unchanged[obj.uid.split(":", 1)[0]] += 1
        return "same"
    return "update"


def load_tree(tree: Tree, *, adopt: bool = False, dry_run: bool = False) -> Report:
    if tree.errors:
        raise LoadError(tree.errors)
    report = Report()
    errors: list[str] = []
    ctx = _Context(errors)
    with transaction.atomic():
        _load_problems(tree, ctx, report, adopt)
        _load_puzzles(tree, ctx, report, adopt)
        _load_quizzes(tree, ctx, report, adopt)
        if errors:
            raise LoadError(errors)
        _retire(tree, report)
        if dry_run:
            transaction.set_rollback(True)
    return report


def _tags(manager, names) -> None:
    manager.set(list(names))


def _load_problems(tree, ctx, report, adopt) -> None:
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    for obj in tree.of_kind("problem"):
        row = (
            CodingProblem.objects.filter(uid=obj.uid)
            .select_related("subject", "topic")
            .first()
        )
        current = export.problem_to_schema(row, []) if row else None
        action = _decide(row, obj, current, report, adopt=adopt)
        if action in ("same", "skip"):
            continue
        where = obj.uid
        subject = ctx.subject(obj.subject, where)
        topic = ctx.page(PracticeTopicPage, obj.topic, where)
        if row is not None and row.slug != obj.slug:
            ctx.errors.append(
                f"{where}: row has slug {row.slug!r}; slugs are never renamed here",
            )
            continue
        row = row or CodingProblem(slug=obj.slug)
        row.source, row.status = ItemSource.REPO, ItemStatus.PUBLISHED
        row.subject, row.topic = subject, topic
        row.title, row.difficulty = obj.title, obj.difficulty
        row.description = obj.description
        row.function_name, row.function_signature = (
            obj.function_name,
            obj.function_signature,
        )
        row.comparator, row.custom_comparator_code = (
            obj.comparator,
            obj.custom_comparator_code,
        )
        row.starter_code, row.solution_code = obj.starter_code, obj.solution_code
        row.solution_explanation, row.trace_case = (
            obj.solution_explanation,
            obj.trace_case,
        )
        row.examples = _wrap("example", [vars(e) for e in obj.examples])
        row.constraints = _wrap("item", list(obj.constraints))
        row.hint_tiers = _wrap("hint", [vars(h) for h in obj.hints])
        row.editorial_approaches = _wrap("approach", [vars(a) for a in obj.approaches])
        row.trace_notes = _wrap("note", [vars(n) for n in obj.trace_notes])
        row.trace_predictions = _wrap(
            "prediction",
            [vars(p) for p in obj.trace_predictions],
        )
        row.test_cases = _wrap("test_case", [vars(t) for t in obj.test_cases])
        _save_checked(row, ctx.errors, where)
        if row.pk:
            _tags(row.companies, obj.companies)
            _tags(row.patterns, obj.patterns)
            _tags(row.techniques, obj.techniques)
            row.save()
        (report.created if action == "create" else report.updated)["problem"] += 1


def _save_checked(row, errors: list[str], where: str) -> None:
    from django.core.exceptions import ValidationError  # noqa: PLC0415

    if errors:
        return
    try:
        row.full_clean()
    except ValidationError as exc:
        errors.append(f"{where}: {exc.messages}")
        return
    row.save()


def _load_puzzles(tree, ctx, report, adopt) -> None:
    from pyverse.drills.models import DrillTopicPage  # noqa: PLC0415
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415

    for obj in tree.of_kind("puzzle"):
        row = (
            ParsonsProblem.objects.filter(uid=obj.uid)
            .select_related("subject", "topic")
            .first()
        )
        current = export.puzzle_to_schema(row, []) if row else None
        action = _decide(row, obj, current, report, adopt=adopt)
        if action in ("same", "skip"):
            continue
        where = obj.uid
        subject = ctx.subject(obj.subject, where)
        topic = ctx.page(DrillTopicPage, obj.topic, where)
        if row is not None and row.slug != obj.slug:
            ctx.errors.append(
                f"{where}: row has slug {row.slug!r}; slugs are never renamed here",
            )
            continue
        row = row or ParsonsProblem(slug=obj.slug)
        row.source, row.status = ItemSource.REPO, ItemStatus.PUBLISHED
        row.subject, row.topic = subject, topic
        row.title, row.difficulty, row.position = (
            obj.title,
            obj.difficulty,
            obj.position,
        )
        row.concept, row.description = obj.concept, obj.description
        row.expected_output = obj.expected_output
        row.lines = _wrap("line", [vars(line) for line in obj.lines])
        _save_checked(row, ctx.errors, where)
        (report.created if action == "create" else report.updated)["puzzle"] += 1


def _load_quizzes(tree, ctx, report, adopt) -> None:
    from pyverse.drills.models import DrillTopicPage  # noqa: PLC0415
    from pyverse.quiz.models import Quiz  # noqa: PLC0415
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    for obj in tree.of_kind("quiz"):
        row = (
            Quiz.objects.filter(uid=obj.uid)
            .select_related("subject", "topic", "drill_topic")
            .first()
        )
        current = export.quiz_to_schema(row, []) if row else None
        action = _decide(row, obj, current, report, adopt=adopt)
        if action in ("same", "skip"):
            continue
        where = obj.uid
        subject = ctx.subject(obj.subject, where)
        if row is not None and row.slug != obj.slug:
            ctx.errors.append(
                f"{where}: row has slug {row.slug!r}; slugs are never renamed here",
            )
            continue
        row = row or Quiz(slug=obj.slug)
        row.source, row.status = ItemSource.REPO, ItemStatus.PUBLISHED
        row.subject = subject
        row.topic = ctx.page(PracticeTopicPage, obj.topic, where)
        row.drill_topic = ctx.page(DrillTopicPage, obj.drill_topic, where)
        row.title, row.difficulty, row.quiz_type = (
            obj.title,
            obj.difficulty,
            obj.quiz_type,
        )
        row.pass_percentage, row.randomize_questions = (
            obj.pass_percentage,
            obj.randomize_questions,
        )
        row.instructions = obj.instructions
        _save_checked(row, ctx.errors, where)
        if not row.pk:
            continue
        _tags(row.techniques, obj.techniques)
        _load_questions(row, obj, ctx)
        (report.created if action == "create" else report.updated)["quiz"] += 1


def _load_questions(quiz, obj, ctx) -> None:
    from pyverse.quiz.models import Choice  # noqa: PLC0415
    from pyverse.quiz.models import Question  # noqa: PLC0415

    seen = set()
    for order, q in enumerate(obj.questions):
        row = Question.objects.filter(uid=q.uid).first()
        if row is not None and row.quiz_id != quiz.pk:
            ctx.errors.append(f"{q.uid}: belongs to another quiz")
            continue
        if row is not None and row.source == ItemSource.ADMIN:
            row.source = ItemSource.REPO  # the quiz was adopted or created from files
        row = row or Question(uid=q.uid, quiz=quiz)
        row.quiz, row.sort_order = quiz, order
        row.kind = "tf" if q.type == "true_false" else "mcq"
        row.question_type, row.text = q.type, q.text
        row.code_snippet, row.explanation, row.points = (
            q.code_snippet,
            q.explanation,
            q.points,
        )
        row.correct_bool = q.correct_bool if q.type == "true_false" else None
        row.subject = ctx.subject(q.subject, q.uid) if q.subject else quiz.subject
        row.source, row.status = ItemSource.REPO, ItemStatus.PUBLISHED
        row.save()
        seen.add(row.pk)
        existing = list(row.choices.order_by("sort_order", "pk"))
        for position, choice in enumerate(q.choices):
            target = (
                existing[position] if position < len(existing) else Choice(question=row)
            )
            target.sort_order, target.text, target.is_correct = (
                position,
                choice.text,
                choice.is_correct,
            )
            target.save()
        for extra in existing[len(q.choices) :]:
            extra.delete()  # choices are not items and carry no progress
    quiz.questions.filter(source=ItemSource.REPO).exclude(pk__in=seen).update(
        status=ItemStatus.RETIRED,
    )


def _retire(tree, report) -> None:
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415
    from pyverse.quiz.models import Quiz  # noqa: PLC0415

    for kind, model in (
        ("problem", CodingProblem),
        ("puzzle", ParsonsProblem),
        ("quiz", Quiz),
    ):
        uids = {o.uid for o in tree.of_kind(kind)}
        if not uids:
            continue
        stale = model.objects.filter(
            source=ItemSource.REPO,
            status=ItemStatus.PUBLISHED,
        ).exclude(
            uid__in=uids,
        )
        report.retired[kind] += stale.update(status=ItemStatus.RETIRED)
