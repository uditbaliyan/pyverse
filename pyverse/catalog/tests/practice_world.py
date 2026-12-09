"""A small content world shared by the Practice tests (helpers, views, export).

Shape (counts are what the tests assert):

* ``basics/strings``      25 problems (pages of 12, 12, 1), 9 questions, 1 puzzle
* ``basics/lists``         1 problem with NO difficulty
* ``basics/formatting``    deeper (depth 3) under strings: 2 problems, rolled up
* ``basics/quizzes-only``  6 questions, no problems
* ``basics/puzzles-only``  1 puzzle, nothing else -> never listed
* ``basics/empty``         nothing -> never listed
* ``algo/search``          3 problems, 2 questions
"""

from __future__ import annotations

import json

from django.core.management import call_command

from pyverse.catalog.models import Subject
from pyverse.coding.models import CodingProblem
from pyverse.drills.models import ParsonsProblem
from pyverse.quiz.models import Choice
from pyverse.quiz.models import Question
from pyverse.quiz.models import Quiz


def make_problems(subject, n, prefix, difficulty="easy"):
    for i in range(n):
        CodingProblem.objects.create(
            title=f"{prefix.title()} {i:02d}",
            slug=f"{prefix}-{i:02d}",
            difficulty=difficulty,
            subject=subject,
        )


def make_questions(quiz, subject, n, start=0):
    for i in range(start, start + n):
        q = Question(quiz=quiz, text=f"Question number {i}?", explanation=f"why {i}")
        q.subject = subject
        q.save()
        Choice.objects.create(question=q, text="right", is_correct=True)
        Choice.objects.create(question=q, text="wrong", is_correct=False)


def make_puzzle(subject, slug):
    line = {
        "type": "line",
        "value": {
            "text": "print(1)",
            "indent": 0,
            "is_distractor": False,
            "feedback": "",
        },
    }
    return ParsonsProblem.objects.create(
        title=f"Puzzle {slug}",
        slug=slug,
        description="d",
        lines=json.dumps([line]),
        subject=subject,
    )


def build_world():
    basics = Subject.add_root(title="Basics", slug="basics", order=1)
    algo = Subject.add_root(title="Algorithms", slug="algo", order=2)
    strings = basics.add_child(title="Strings", slug="strings", order=1)
    lists = basics.add_child(title="Lists", slug="lists", order=2)
    formatting = strings.add_child(title="Formatting", slug="formatting")
    only_q = basics.add_child(title="Quizzes only", slug="quizzes-only", order=3)
    only_p = basics.add_child(title="Puzzles only", slug="puzzles-only", order=4)
    empty = basics.add_child(title="Empty", slug="empty", order=5)
    search = algo.add_child(title="Search", slug="search", order=1)

    q_strings = Quiz.objects.create(title="String Basics", slug="string-basics")
    q_more = Quiz.objects.create(title="More Strings", slug="more-strings")
    q_only = Quiz.objects.create(title="Only Quiz", slug="only-quiz")
    q_search = Quiz.objects.create(title="Search Quiz", slug="search-quiz")

    make_problems(strings, 25, "str")
    make_problems(formatting, 2, "fmt", difficulty="medium")
    make_problems(lists, 1, "lst", difficulty="")
    make_problems(search, 3, "srch", difficulty="hard")
    make_questions(q_strings, strings, 5)
    make_questions(q_more, strings, 4, start=50)
    make_questions(q_only, only_q, 6, start=100)
    make_questions(q_search, search, 2, start=200)
    make_puzzle(strings, "pz-strings")
    make_puzzle(only_p, "pz-only")
    call_command("rebuild_content_index")
    return {
        "basics": basics,
        "algo": algo,
        "strings": strings,
        "lists": lists,
        "formatting": formatting,
        "only_q": only_q,
        "only_p": only_p,
        "empty": empty,
        "search": search,
    }
