"""Quiz types derived from coding problems: no new content is authored.

Two question types are built *at render time* from ``CodingProblem`` rows
(their visible test cases and ``solution_code``). Both reuse the multiple-choice
mechanics of ``static/js/drill-quiz.js``: every option is a button carrying
``data-correct``.

``blackbox``  Black Box. A few ``f(input) -> output`` pairs are shown; the
              learner names the function (problem title) that produced them.
``predict``   Predict the output. The reference solution is shown with one
              input; the learner picks what it returns.

Everything here is pure (no queries, no clock, no global RNG): distractors are
chosen by a RNG seeded from the item's uid, so a static export is byte-stable
and an option never moves between two builds of the same page.
"""

from __future__ import annotations

import html
import random
import re
from dataclasses import dataclass
from dataclasses import field

from django.utils.html import strip_tags

BLACKBOX = "blackbox"
PREDICT = "predict"
KINDS = (BLACKBOX, PREDICT)

#: A topic needs at least this many eligible problems to be worth a page.
MIN_POOL = 4
#: Options per question when enough distractors exist.
OPTION_COUNT = 4
#: Black Box shows up to this many example pairs (and needs at least two).
MAX_PAIRS = 3
MIN_PAIRS = 2
#: Longest reference solution shown in a Predict question, in lines.
MAX_CODE_LINES = 30
MAX_EXPLAIN_CHARS = 220


@dataclass(frozen=True)
class DrillQuestion:
    """One multiple-choice item, ready for ``drills/_problem_item.html``."""

    uid: str
    title: str
    text: str
    snippet: str = ""
    options: list[dict] = field(default_factory=list)
    explanation: str = ""
    source_url: str = ""


def _rng(kind: str, problem) -> random.Random:
    # str seeds go through sha512, so this does not depend on PYTHONHASHSEED.
    return random.Random(f"{kind}:{problem.uid}")  # noqa: S311 - not cryptographic


def _cases(problem, *, visible_only: bool) -> list[dict]:
    return [
        c
        for c in problem.test_case_payload()
        if c["input"].strip()
        and c["expected"].strip()
        and not (visible_only and c["hidden"])
    ]


def distinct_pairs(cases: list[dict]) -> list[dict]:
    """Cases with distinct inputs, in authored order (duplicates teach nothing)."""
    seen: set[str] = set()
    out = []
    for c in cases:
        if c["input"] not in seen:
            seen.add(c["input"])
            out.append(c)
    return out


def visible_pairs(problem) -> list[dict]:
    """The problem's visible test cases with distinct inputs, in authored order."""
    return distinct_pairs(_cases(problem, visible_only=True))


def gist(problem, limit: int = MAX_EXPLAIN_CHARS) -> str:
    # Tags become spaces first, or "</p><p>" glues two sentences together.
    spaced = re.sub(r"<[^>]+>", " ", problem.description or "")
    text = re.sub(r"\s+", " ", html.unescape(strip_tags(spaced))).strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


# (pattern, shape, whole): ``whole`` patterns must match the entire value, the
# others only its first character (a list repr starts with "[" and ends anywhere).
_SHAPES = (
    (re.compile(r"True|False"), "bool", True),
    (re.compile(r"None"), "none", True),
    (re.compile(r"[\[(]"), "seq", False),
    (re.compile(r"\{"), "map", False),
    (re.compile(r"['\"]"), "str", False),
    (re.compile(r"-?\d+"), "int", True),
    (re.compile(r"-?\d*\.\d+(e-?\d+)?"), "float", True),
)


def _shape(value: str) -> str:
    """Coarse type of a repr'd value, so distractors look like the answer."""
    v = value.strip()
    for pattern, name, whole in _SHAPES:
        if pattern.fullmatch(v) if whole else pattern.match(v):
            return name
    return "other"


def _shuffled(options: list[dict], rng: random.Random) -> list[dict]:
    options = list(options)
    rng.shuffle(options)
    return options


def blackbox_question(problem, pool: list) -> DrillQuestion | None:
    """Name the function from its input/output pairs, or ``None`` if the
    problem has too few visible examples or the pool too few other titles."""
    pairs = visible_pairs(problem)[:MAX_PAIRS]
    if len(pairs) < MIN_PAIRS:
        return None
    rng = _rng(BLACKBOX, problem)
    titles = sorted({p.title for p in pool if p.pk != problem.pk} - {problem.title})
    if len(titles) < OPTION_COUNT - 1:
        return None
    wrong = rng.sample(titles, OPTION_COUNT - 1)
    options = [{"text": problem.title, "correct": True}]
    options += [{"text": t, "correct": False} for t in wrong]
    signature = problem.function_signature or ""
    why = f"{problem.title}{f' {signature}' if signature else ''}. {gist(problem)}"
    return DrillQuestion(
        uid=f"{BLACKBOX}:{problem.slug}",
        title="Black Box",  # the problem title is the answer, so never show it
        text="Which function produced these input → output pairs?",
        snippet="\n".join(f"f({c['input']})  →  {c['expected']}" for c in pairs),
        options=_shuffled(options, rng),
        explanation=why.strip(),
        source_url=problem.get_absolute_url(),
    )


def predict_question(problem, pool: list) -> DrillQuestion | None:
    """Pick what the reference solution returns for one visible input."""
    code = (problem.solution_code or "").strip("\n")
    if not code.strip() or len(code.splitlines()) > MAX_CODE_LINES:
        return None
    visible = visible_pairs(problem)
    if not visible:
        return None
    case = visible[0]
    answer = case["expected"].strip()
    rng = _rng(PREDICT, problem)

    # Distractors: this problem's other outputs first (they are plausible
    # answers to a near-identical call), then other problems' outputs of the
    # same shape, then of any shape.
    own = [c["expected"].strip() for c in _cases(problem, visible_only=False)]
    others = sorted(
        {
            c["expected"].strip()
            for p in pool
            if p.pk != problem.pk
            for c in _cases(p, visible_only=True)
        },
    )
    chosen: list[str] = []

    def take(candidates, *, same_shape):
        unique = sorted({c for c in candidates if c != answer and c not in chosen})
        if same_shape:
            unique = [c for c in unique if _shape(c) == _shape(answer)]
        rng.shuffle(unique)
        for c in unique:
            if len(chosen) >= OPTION_COUNT - 1:
                return
            chosen.append(c)

    take(own, same_shape=False)
    take(others, same_shape=True)
    take(others, same_shape=False)
    if not chosen:
        return None
    options = [{"text": answer, "correct": True}]
    options += [{"text": c, "correct": False} for c in chosen]
    return DrillQuestion(
        uid=f"{PREDICT}:{problem.slug}",
        title=problem.title,
        text=f"What does {problem.function_name}({case['input']}) return?",
        snippet=code,
        options=_shuffled(options, rng),
        explanation=f"Running the solution on {case['input']} returns {answer}.",
        source_url=problem.get_absolute_url(),
    )


BUILDERS = {BLACKBOX: blackbox_question, PREDICT: predict_question}


def build(kind: str, problems: list) -> list[DrillQuestion]:
    """Every question of ``kind`` the given problems can support, in order."""
    builder = BUILDERS[kind]
    questions = (builder(p, problems) for p in problems)
    return [q for q in questions if q is not None]
