"""Pointer-only questions: the patterns, the validator and the importer."""
# ruff: noqa: E501 (test data: whole question stems)

import json

import pytest

from pyverse.catalog import indiabix
from pyverse.catalog.contentfiles import files
from pyverse.catalog.contentfiles import pointers

POSITIVES = [
    "(solve as per the direction given above)",
    "  (Solve as per the   direction given above) ",
    "Find the number of triangles in the given figure.",
    "Identify the figure that completes the pattern. (X) (1) (2) (3) (4)",
    "Find out the alternative figure which contains figure (X) as its part. (X) (1) (2) (3) (4)",
    "Choose a figure which would most closely resemble the unfolded form of Figure (Z).",
    "Choose the box that is similar to the box formed from the given sheet of paper (X).",
    "Select a suitable figure from the four alternatives that would complete the figure matrix.",
    "Choose the alternative which is closely resembles the mirror image of the given combination.",
    "Choose the set of figures which follows the given rule. Rule: Closed figures become open.",
    "Which one will replace the question mark ?",
    "Find the ...... that accompany these cartoons.",
    "Referring to the given circuit, find Z TH if R is 15 k and R L is 38 k .",
    "Referring to the give circuit, the output will",
    "Referring to Problem 23, the reactive power is",
    "The voltages in Problem 5 are measured at a certain frequency.",
    "Find the current through R 2 of the given circuit.",
    "Find R N for the circuit given.",
    "For the circuit shown, determine Z TH for the portion external to R L .",
    "For the system in the given figure the characteristic equation is",
    "The wall shown in the below figure has failed.",
    "Find the node voltage V A .",
    "What is the current through R 2 ?",
    "Determine V TH when R 1 is 180 and X L is 90 .",
    "In figure v 1 = 8 V and v 2 = 4 V. Which diode will conduct?",
    "The rms value of wave in figure is",
    "Figure shows an RC potentiometer to measure ac voltage.",
    "A two span beam with an internal hinge is shown below.",
    "Two positions of dice are shown below. How many points are opposite 3?",
    "Which number is on the face opposite to 6?",
    "Here 4 positions of a cube are shown. Which sign will be opposite to '+' ?",
    "In the following non planar graph number of independent loop equations are",
]

NEGATIVES = [
    "Which of the following is not true about XML schemas:",
    "Find the noise factor for an antenna at 27 C with a noise figure of 3 dB",
    "A radar receiver has a noise figure of 10 dB at 300 K having a bandwidth of 2.5 MHz.",
    'Find the part of the sentence that has an error. If there is no error, choose "No error."',
    "Find the correctly spelt word.",
    "Which of the following is the correct figure of merit for a receiver?",
    "A 12 V source has an internal resistance of 90 . What is the load current?",
    "Which one of the following statements is true for current flowing in a series circuit?",
    "The total impedance of a parallel RLC circuit:",
    "A series circuit consists of three resistors. Two resistors are 1.2 k each.",
    "In a series RC circuit, when the frequency and the resistance are halved, the impedance",
    "What is the number of triangles that can be formed whose vertices are the vertices of an octagon?",
    "Find the number of triangles that can be formed from 8 points on a plane.",
    "Which diagram of the Otto cycle has a larger area?",
    "What is the current through the resistor if V = 10 V and R = 5 ohm?",
    "What does this print?",
    "For the code snippet shown below, which of the following statements are valid?",
    "A woman says, the figures represent my husband's age.",
    "Which face of a die is opposite to the one with six dots on a standard die?",
    "",
]


@pytest.mark.parametrize("text", POSITIVES)
def test_pointer_patterns_match_pointer_only_stems(text):
    assert pointers.is_pointer_only(text), text


@pytest.mark.parametrize("text", NEGATIVES)
def test_pointer_patterns_leave_real_stems_alone(text):
    assert not pointers.is_pointer_only(text), text


def test_the_list_is_compiled_and_shared():
    assert pointers.POINTER_PATTERNS
    assert all(hasattr(p, "fullmatch") for p in pointers.POINTER_PATTERNS)
    assert files.pointers is pointers
    assert indiabix.pointers is pointers


# --------------------------------------------------------------- validator
QUIZ = """\
uid = "quiz:demo-quiz"
slug = "demo-quiz"
subject = "demo/quiz"
title = "Demo"
quiz_type = "mcq"
instructions = "Demo: 2 multiple-choice questions."

[[questions]]
uid = "mcq:demo-quiz-aaaaaaaa"
text = "{text}"

[[questions.choices]]
text = "a"
is_correct = true

[[questions.choices]]
text = "b"

[[questions]]
uid = "mcq:demo-quiz-bbbbbbbb"
text = "Which of the following is not true about XML schemas:"

[[questions.choices]]
text = "a"
is_correct = true

[[questions.choices]]
text = "b"
"""


def tree_with(tmp_path, text):
    folder = tmp_path / "items" / "quizzes"
    folder.mkdir(parents=True)
    (folder / "demo-quiz.toml").write_text(QUIZ.format(text=text), encoding="utf-8")
    (tmp_path / "vocab").mkdir()
    return files.load_tree(tmp_path, {"demo/quiz"})


def test_validator_rejects_a_pointer_only_question(tmp_path):
    errors = tree_with(
        tmp_path,
        "Find the number of triangles in the given figure.",
    ).errors
    assert [e for e in errors if pointers.MESSAGE in e] == [
        f"quizzes/demo-quiz.toml question mcq:demo-quiz-aaaaaaaa: {pointers.MESSAGE}",
    ]


def test_validator_rejects_a_blank_choice(tmp_path):
    folder = tmp_path / "items" / "quizzes"
    folder.mkdir(parents=True)
    body = QUIZ.format(text="What is 2 + 2?").replace('text = "b"', 'text = ""', 1)
    (folder / "demo-quiz.toml").write_text(body, encoding="utf-8")
    (tmp_path / "vocab").mkdir()
    errors = files.load_tree(tmp_path, {"demo/quiz"}).errors
    assert any(pointers.BLANK_MESSAGE in e for e in errors)


def test_validator_accepts_a_real_stem(tmp_path):
    assert tree_with(tmp_path, "What is 2 + 2?").errors == []


def rec(n, text, **extra):
    base = {
        "main_category": "Verbal Ability",
        "sub_topic": "Spotting Errors",
        "question_number": n,
        "question_text": text,
        "options": {"A": "x", "B": "y", "C": "z", "D": "No error."},
        "correct_answer": "A",
        "explanation": "Because.",
    }
    return base | extra


def test_importer_rejects_pointer_only_records_and_lists_them(tmp_path):
    src = tmp_path / "Verbal Ability"
    src.mkdir()
    rows = [
        rec(1, "(solve as per the direction given above)"),
        rec(2, "Choose the best word to fill the blank in this sentence."),
    ]
    (src / "Spotting Errors.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows) + "\n",
        encoding="utf-8",
    )
    report = indiabix.Report()
    built = indiabix.build(tmp_path, report)
    assert report.imported == 1
    assert [q.text for q in built[0].quiz.questions] == [
        "Choose the best word to fill the blank in this sentence.",
    ]
    assert report.invalid == [f"Spotting Errors.jsonl:1: {pointers.MESSAGE}"]
    again = indiabix.Report()  # a re-import can never bring it back
    indiabix.build(tmp_path, again)
    assert again.invalid == report.invalid


def test_problem_reason_for_a_pointer_record():
    assert indiabix._problem(rec(1, "Which one will replace the question mark ?")) == (  # noqa: SLF001
        pointers.MESSAGE
    )
    assert indiabix._problem(rec(1, "What is 2 + 2?")) == ""  # noqa: SLF001
