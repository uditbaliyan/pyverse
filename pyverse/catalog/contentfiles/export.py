"""Database rows -> schema objects -> TOML files (mechanical, no text edits)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from dataclasses import field
from typing import TYPE_CHECKING

from pyverse.catalog.contentfiles import schema
from pyverse.catalog.contentfiles import toml_io
from pyverse.catalog.contentfiles import vocab
from pyverse.catalog.models import ItemSource
from pyverse.catalog.models import ItemStatus

if TYPE_CHECKING:
    from pathlib import Path


class ExportError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def _blocks(raw: list, kind: str, allowed: set[str], where: str, errors: list[str]):
    """Stream ``raw_data`` -> list of value dicts; unknown keys are an error."""
    out = []
    for block in raw:
        if block.get("type") != kind:
            errors.append(f"{where}: unexpected block type {block.get('type')!r}")
            continue
        value = block["value"]
        if isinstance(value, dict):
            extra = set(value) - allowed
            if extra:
                errors.append(f"{where}: unknown block keys {sorted(extra)}")
        out.append(value)
    return out


def _subject(row, where: str, errors: list[str], *, what: str = "subject") -> str:
    if row.subject_id is None:
        errors.append(f"{where}: has no {what}; run apply_subject_mapping")
        return ""
    return row.subject.slug_path


def _topic(
    row,
    attr: str,
    where: str,
    errors: list[str],
    *,
    required: bool = True,
) -> str:
    page = getattr(row, attr)
    if page is None:
        if required:
            errors.append(f"{where}: has no {attr}")
        return ""
    from pyverse.catalog.subject_mapping import page_key  # noqa: PLC0415

    return page_key(page)


def problem_to_schema(row, errors: list[str]) -> schema.Problem:
    where = row.uid
    ex = _blocks(
        row.examples.raw_data,
        "example",
        {"input", "output", "note"},
        where,
        errors,
    )
    hints = _blocks(row.hint_tiers.raw_data, "hint", {"tier", "text"}, where, errors)
    appr = _blocks(
        row.editorial_approaches.raw_data,
        "approach",
        {
            "name",
            "description",
            "time_complexity",
            "space_complexity",
            "is_optimal",
            "code",
            "pythonic_code",
            "pythonic",
        },
        where,
        errors,
    )
    notes = _blocks(
        row.trace_notes.raw_data,
        "note",
        {"line", "note", "every_visit"},
        where,
        errors,
    )
    preds = _blocks(
        row.trace_predictions.raw_data,
        "prediction",
        {"line", "question", "answer"},
        where,
        errors,
    )
    cases = _blocks(
        row.test_cases.raw_data,
        "test_case",
        {"input", "expected_output", "is_hidden"},
        where,
        errors,
    )
    cons = [b for b in row.constraints.raw_data if b.get("type") == "item"]
    return schema.Problem(
        uid=row.uid,
        slug=row.slug,
        subject=_subject(row, where, errors),
        topic=_topic(row, "topic", where, errors),
        title=row.title,
        difficulty=row.difficulty,
        function_name=row.function_name,
        function_signature=row.function_signature,
        comparator=row.comparator,
        custom_comparator_code=row.custom_comparator_code,
        trace_case=row.trace_case,
        companies=tuple(sorted(row.companies.names())),
        patterns=tuple(sorted(row.patterns.names())),
        techniques=tuple(sorted(row.techniques.names())),
        constraints=tuple(b["value"] for b in cons),
        description=row.description,
        starter_code=row.starter_code,
        solution_code=row.solution_code,
        solution_explanation=row.solution_explanation,
        examples=tuple(schema.Example(**e) for e in ex),
        hints=tuple(schema.Hint(**h) for h in hints),
        approaches=tuple(schema.Approach(**a) for a in appr),
        trace_notes=tuple(schema.TraceNote(**n) for n in notes),
        trace_predictions=tuple(schema.TracePrediction(**p) for p in preds),
        test_cases=tuple(schema.TestCase(**c) for c in cases),
    )


def puzzle_to_schema(row, errors: list[str]) -> schema.Puzzle:
    where = row.uid
    lines = _blocks(
        row.lines.raw_data,
        "line",
        {"text", "indent", "is_distractor", "feedback"},
        where,
        errors,
    )
    return schema.Puzzle(
        uid=row.uid,
        slug=row.slug,
        subject=_subject(row, where, errors),
        topic=_topic(row, "topic", where, errors),
        title=row.title,
        difficulty=row.difficulty,
        position=row.position,
        concept=row.concept,
        description=row.description,
        expected_output=row.expected_output,
        lines=tuple(schema.Line(**line) for line in lines),
    )


def quiz_to_schema(row, errors: list[str]) -> schema.Quiz:
    where = row.uid
    subject = _subject(row, where, errors)
    questions = []
    for q in row.questions.filter(status=ItemStatus.PUBLISHED).order_by(
        "sort_order",
        "pk",
    ):
        own = _subject(q, q.uid, errors) if q.subject_id else ""
        questions.append(
            schema.Question(
                uid=q.uid,
                type=q.question_type,
                text=q.text,
                code_snippet=q.code_snippet,
                explanation=q.explanation,
                points=q.points,
                correct_bool=q.correct_bool
                if q.question_type == "true_false"
                else None,
                subject=own if own and own != subject else "",
                choices=tuple(
                    schema.Choice(text=c.text, is_correct=c.is_correct)
                    for c in q.choices.order_by("sort_order", "pk")
                ),
            ),
        )
    return schema.Quiz(
        uid=row.uid,
        slug=row.slug,
        subject=subject,
        title=row.title,
        topic=_topic(row, "topic", where, errors, required=False),
        drill_topic=_topic(row, "drill_topic", where, errors, required=False),
        difficulty=row.difficulty,
        quiz_type=row.quiz_type,
        pass_percentage=row.pass_percentage,
        randomize_questions=row.randomize_questions,
        instructions=row.instructions,
        techniques=tuple(sorted(row.techniques.names())),
        questions=tuple(questions),
    )


def render(obj) -> str:
    return toml_io.dumps(schema.to_dict(obj))


def _rows(*, include_admin: bool):
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415
    from pyverse.quiz.models import Quiz  # noqa: PLC0415

    def qs(model, *related):
        q = model.objects.filter(status=ItemStatus.PUBLISHED).select_related(
            "subject",
            *related,
        )
        return q if include_admin else q.filter(source=ItemSource.REPO)

    return {
        "problem": (qs(CodingProblem, "topic").order_by("slug"), problem_to_schema),
        "puzzle": (qs(ParsonsProblem, "topic").order_by("slug"), puzzle_to_schema),
        "quiz": (qs(Quiz, "topic", "drill_topic").order_by("slug"), quiz_to_schema),
    }


def collect(*, include_admin: bool = False) -> tuple[list, list[str]]:
    """``([(kind, obj)], errors)`` for every published item."""
    errors: list[str] = []
    objects = []
    for kind, (queryset, convert) in _rows(include_admin=include_admin).items():
        objects += [(kind, convert(row, errors)) for row in queryset]
    return objects, errors


@dataclass
class ExportResult:
    written: Counter = field(default_factory=Counter)
    unchanged: int = 0
    objects: list = field(default_factory=list)  # [(kind, obj)]


def export_items(dest: Path, *, include_admin: bool = False) -> ExportResult:
    """Write ``dest/items/<kind>/<slug>.toml`` for every published item.

    Raises ``ExportError`` (writing nothing) when any item cannot be exported.
    Existing files with identical bytes are left alone; extra files are never
    deleted.
    """
    errors: list[str] = []
    result = ExportResult()
    pending: list[tuple[Path, str]] = []
    for kind, (queryset, convert) in _rows(include_admin=include_admin).items():
        for row in queryset:
            obj = convert(row, errors)
            result.objects.append((kind, obj))
            path = dest / "items" / schema.DIRECTORIES[kind] / f"{obj.slug}.toml"
            pending.append((path, render(obj)))
            result.written[kind] += 1
    if errors:
        raise ExportError(errors)
    for path, text in pending:
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            result.unchanged += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return result


def build_vocab(objects: list) -> dict[str, list[vocab.Term]]:
    """Terms from the tags the exported items use. Spellings that share a slug
    become ``variant_of`` the most used one (ties: the title-cased one, then
    alphabetical); nothing is merged in the items."""
    from django.utils.text import slugify  # noqa: PLC0415

    fields = {"company": "companies", "pattern": "patterns", "technique": "techniques"}
    out: dict[str, list[vocab.Term]] = {}
    for axis, attr in fields.items():
        counts: Counter = Counter()
        for _, obj in objects:
            counts.update(getattr(obj, attr, ()))
        groups: dict[str, list[str]] = {}
        for name in counts:
            groups.setdefault(slugify(name), []).append(name)
        terms = []
        for names in groups.values():
            names.sort(key=lambda n: (-counts[n], n != n.title(), n))
            terms.append(vocab.Term(names[0]))
            terms.extend(vocab.Term(n, variant_of=names[0]) for n in names[1:])
        out[axis] = sorted(terms, key=lambda t: (t.slug, bool(t.variant_of), t.name))
    return out


def export_vocab(dest: Path, objects: list) -> list[Path]:
    paths = []
    for axis, terms in build_vocab(objects).items():
        path = dest / "vocab" / f"{vocab.AXES[axis]}.toml"
        text = vocab.render(terms)
        if not text:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        paths.append(path)
    return paths
