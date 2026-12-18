"""One frozen dataclass per item kind, and strict parsing of TOML into them.

Rules (all violations are collected, never raised one at a time):
* unknown fields fail; so do wrong types and values outside a closed choice;
* ``uid`` and ``subject`` are required and explicit: a file never derives them;
* the uid must match the kind (``problem:<slug>`` for a file whose slug is
  ``<slug>``);
* a field equal to its default is omitted when writing and filled when reading,
  so a file only says what is not obvious.
"""

from __future__ import annotations

import dataclasses
import re
from dataclasses import dataclass
from dataclasses import field
from typing import Any

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
UID_PREFIX = {"problem": "problem", "puzzle": "puzzle", "quiz": "quiz"}
DIFFICULTIES = ("easy", "medium", "hard")
COMPARATORS = ("exact", "sorted_list", "float_tolerance", "custom")
HINT_TIERS = ("nudge", "approach", "solution")
QUESTION_TYPES = ("mcq", "true_false")


def _f(default: Any = "", **meta: Any):
    if isinstance(default, tuple):
        return field(default=default, metadata=meta)
    return field(default=default, metadata=meta)


# ----------------------------------------------------------------- parts
@dataclass(frozen=True)
class Example:
    input: str = ""
    output: str = ""
    note: str = ""


@dataclass(frozen=True)
class Hint:
    tier: str = _f("nudge", choices=HINT_TIERS)
    text: str = ""


@dataclass(frozen=True)
class Approach:
    name: str = _f(required=True)
    description: str = ""
    time_complexity: str = ""
    space_complexity: str = ""
    is_optimal: bool = False
    #: Python for this approach alone, shown highlighted on the editorial page.
    code: str = ""
    #: The same approach written the idiomatic way, shown beside ``code``. Only
    #: set when ``code`` is deliberately plain (beginner-readable) and a
    #: materially more Pythonic form exists. It must pass the problem's tests.
    pythonic_code: str = ""
    #: HTML: which Python idioms this approach's ``code`` leans on and why they
    #: are the idiomatic choice. Every ``<code>`` name here should appear in
    #: ``code`` (``test_editorial_content`` enforces it).
    pythonic: str = ""


@dataclass(frozen=True)
class TraceNote:
    line: int = _f(0, required=True)
    note: str = _f(required=True)
    every_visit: bool = False


@dataclass(frozen=True)
class TracePrediction:
    line: int = _f(0, required=True)
    question: str = _f(required=True)
    answer: str = _f(required=True)


@dataclass(frozen=True)
class TestCase:
    __test__ = False  # not a pytest class
    input: str = _f(required=True)
    expected_output: str = _f(required=True)
    is_hidden: bool = False


@dataclass(frozen=True)
class Line:
    text: str = _f(required=True)
    indent: int = 0
    is_distractor: bool = False
    feedback: str = ""


@dataclass(frozen=True)
class Choice:
    text: str = _f(required=True)
    is_correct: bool = False


@dataclass(frozen=True)
class Question:
    uid: str = _f(required=True)
    type: str = _f("mcq", choices=QUESTION_TYPES)
    text: str = _f(required=True)
    code_snippet: str = ""
    explanation: str = ""
    points: int = 1
    correct_bool: bool | None = None
    subject: str = ""  # only when it differs from the quiz's subject
    choices: tuple[Choice, ...] = _f((), item=Choice)


# ----------------------------------------------------------------- kinds
@dataclass(frozen=True)
class Problem:
    uid: str = _f(required=True)
    slug: str = _f(required=True)
    subject: str = _f(required=True)
    topic: str = _f(required=True)  # PracticeTopicPage page key, e.g. practice/stack
    title: str = _f(required=True)
    difficulty: str = _f("easy", choices=DIFFICULTIES)
    function_name: str = _f(required=True)
    function_signature: str = ""
    comparator: str = _f("exact", choices=COMPARATORS)
    custom_comparator_code: str = ""
    trace_case: int | None = None
    companies: tuple[str, ...] = _f((), vocab="company")
    patterns: tuple[str, ...] = _f((), vocab="pattern")
    techniques: tuple[str, ...] = _f((), vocab="technique")
    constraints: tuple[str, ...] = ()
    description: str = ""
    starter_code: str = ""
    solution_code: str = ""
    solution_explanation: str = ""
    examples: tuple[Example, ...] = _f((), item=Example)
    hints: tuple[Hint, ...] = _f((), item=Hint)
    approaches: tuple[Approach, ...] = _f((), item=Approach)
    trace_notes: tuple[TraceNote, ...] = _f((), item=TraceNote)
    trace_predictions: tuple[TracePrediction, ...] = _f((), item=TracePrediction)
    test_cases: tuple[TestCase, ...] = _f((), item=TestCase)


@dataclass(frozen=True)
class Puzzle:
    uid: str = _f(required=True)
    slug: str = _f(required=True)
    subject: str = _f(required=True)
    # DrillTopicPage page key, e.g. practice/parsons/loops
    topic: str = _f(required=True)
    title: str = _f(required=True)
    difficulty: str = _f("easy", choices=DIFFICULTIES)
    position: int = 0
    concept: str = ""
    description: str = ""
    expected_output: str = ""
    lines: tuple[Line, ...] = _f((), item=Line)


@dataclass(frozen=True)
class Quiz:
    uid: str = _f(required=True)
    slug: str = _f(required=True)
    subject: str = _f(required=True)
    title: str = _f(required=True)
    topic: str = ""  # PracticeTopicPage page key
    drill_topic: str = ""  # DrillTopicPage page key
    difficulty: str = _f("easy", choices=DIFFICULTIES)
    quiz_type: str = _f("true_false", choices=QUESTION_TYPES)
    pass_percentage: int = 70
    randomize_questions: bool = False
    instructions: str = ""
    techniques: tuple[str, ...] = _f((), vocab="technique")
    questions: tuple[Question, ...] = _f((), item=Question)


KINDS: dict[str, type] = {"problem": Problem, "puzzle": Puzzle, "quiz": Quiz}
#: Directory under ``content/items/`` for each kind.
DIRECTORIES = {"problem": "problems", "puzzle": "puzzles", "quiz": "quizzes"}
#: TOML key of a nested list differs from the dataclass field only for hints
#: (``hints`` in files, ``hint_tiers`` on the model); loaders map explicitly.


# --------------------------------------------------------------- reading
def _default(f: dataclasses.Field):
    return f.default


def _check_scalar(f: dataclasses.Field, value: Any, where: str, errors: list[str]):
    ann = str(f.type)
    ok = True
    if "bool" in ann and "None" not in ann:
        ok = isinstance(value, bool)
    elif ann.startswith("int"):
        ok = isinstance(value, int) and not isinstance(value, bool)
    elif "None" in ann:
        want = bool if "bool" in ann else int
        ok = isinstance(value, want) and (want is bool or not isinstance(value, bool))
    elif ann == "str":
        ok = isinstance(value, str)
    if not ok:
        errors.append(f"{where}: {f.name} has the wrong type ({type(value).__name__})")
        return
    choices = f.metadata.get("choices")
    if choices and value not in choices:
        errors.append(f"{where}: {f.name} {value!r} is not one of {list(choices)}")


def build(cls: type, data: Any, where: str, errors: list[str]):
    """Parse ``data`` into ``cls``; append every problem to ``errors``."""
    if not isinstance(data, dict):
        errors.append(f"{where}: expected a table")
        return None
    fields = {f.name: f for f in dataclasses.fields(cls)}
    errors.extend(
        f"{where}: unknown field {extra!r}" for extra in sorted(set(data) - set(fields))
    )
    values: dict[str, Any] = {}
    for name, f in fields.items():
        item_cls = f.metadata.get("item")
        if name not in data:
            if f.metadata.get("required"):
                errors.append(f"{where}: missing required field {name!r}")
            continue
        raw = data[name]
        if item_cls is not None:
            if not isinstance(raw, list):
                errors.append(f"{where}: {name} must be an array of tables")
                continue
            built = [
                build(item_cls, r, f"{where}.{name}[{i}]", errors)
                for i, r in enumerate(raw)
            ]
            values[name] = tuple(b for b in built if b is not None)
        elif str(f.type).startswith("tuple[str"):
            if not isinstance(raw, list) or not all(isinstance(v, str) for v in raw):
                errors.append(f"{where}: {name} must be an array of strings")
            else:
                values[name] = tuple(raw)
        else:
            _check_scalar(f, raw, where, errors)
            values[name] = raw
    try:
        return cls(**values)
    except TypeError:
        return None  # a required field is missing; already reported


# --------------------------------------------------------------- writing
def to_dict(obj: Any) -> dict[str, Any]:
    """Fields that differ from their default, in declaration order."""
    out: dict[str, Any] = {}
    for f in dataclasses.fields(obj):
        value = getattr(obj, f.name)
        if f.metadata.get("item") is not None:
            if value:
                out[f.name] = [to_dict(v) for v in value]
        elif isinstance(value, tuple):
            if value:
                out[f.name] = list(value)
        elif value is None:
            continue
        elif f.metadata.get("required") or value != f.default:
            out[f.name] = value
    return out


def uid_errors(kind: str, obj: Any, where: str) -> list[str]:
    errors = []
    slug = obj.slug
    if not SLUG.match(slug):
        errors.append(f"{where}: slug {slug!r} is not a usable slug")
    if obj.uid != f"{UID_PREFIX[kind]}:{slug}":
        errors.append(f"{where}: uid {obj.uid!r} must be '{kind}:{slug}'")
    return errors
