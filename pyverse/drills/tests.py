"""Drills: the Parsons check, topic pagination and the static-export URL set."""

from __future__ import annotations

import json
import re

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils.html import escape

from pyverse.drills import parsons
from pyverse.drills import problemparsons
from pyverse.drills import problemquiz
from pyverse.drills import quizitems
from pyverse.drills.models import DrillsHubPage
from pyverse.drills.models import DrillTopicPage
from pyverse.drills.models import DrillTypePage
from pyverse.drills.models import ParsonsProblem
from pyverse.drills.seed_data import PROBLEM_DRILL_SUBJECTS
from pyverse.lms.models import DrillTopicBlock
from pyverse.quiz.models import Question
from pyverse.quiz.models import QuestionType
from pyverse.seo import live_drill_pages


def line(text, indent=0, distractor=False, feedback=""):
    return (
        "line",
        {
            "text": text,
            "indent": indent,
            "is_distractor": distractor,
            "feedback": feedback,
        },
    )


def values(lines):
    return [value for _, value in lines]


GOOD = [
    line("for n in range(3):"),
    line("print(n)", 1),
    line("print(n)", 1, True, "wrong"),
]


# ── verify() ────────────────────────────────────────────────────────────


def test_solution_source_drops_distractors_and_indents():
    assert parsons.solution_source(values(GOOD)) == "for n in range(3):\n    print(n)\n"


def test_verify_passes_and_compares_output():
    ok = parsons.verify(values(GOOD), "0\n1\n2")
    assert ok.ok, ok.errors
    bad = parsons.verify(values(GOOD), "9")
    assert any("output mismatch" in e for e in bad.errors)


def test_verify_rejects_invalid_python():
    report = parsons.verify(values([line("def f(:"), line("pass", 1)]))
    assert any("not valid Python" in e for e in report.errors)


def test_verify_needs_two_lines():
    assert not parsons.verify(values([line("x = 1")])).ok


def test_verify_scrubs_the_environment(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    lines = [
        line("import os"),
        line("print(os.environ.get('OPENAI_API_KEY', 'absent'))"),
    ]
    assert parsons.verify(values(lines), "absent").ok


def test_verify_warns_on_unexplained_distractor():
    report = parsons.verify(
        values([line("a = 1"), line("print(a)"), line("a = 2", 0, True)]),
    )
    assert report.ok
    assert any("no feedback" in w for w in report.warnings)


# ── pages, pagination, export ───────────────────────────────────────────


@pytest.fixture
def seeded(db):
    call_command("seed_drills", verbosity=0)
    topic = DrillTopicPage.objects.get(slug="control-flow-and-loops")
    for i in range(12):  # 2 seeded + 12 = 14 -> two pages of 10
        ParsonsProblem.objects.create(
            slug=f"extra-{i}",
            title=f"Extra {i}",
            topic=topic,
            position=100 + i,
            description="d",
            lines=GOOD[:2],
        )
    return topic


def test_seed_is_idempotent(seeded):
    before = ParsonsProblem.objects.count()
    call_command("seed_drills", verbosity=0)
    assert ParsonsProblem.objects.count() == before


def test_topic_paginates_at_ten(seeded):
    assert seeded.num_pages() == 2
    assert seeded.paged_urls() == [seeded.url, f"{seeded.url}page/2/"]


def test_pages_render(seeded, client):
    first = client.get(seeded.url)
    second = client.get(f"{seeded.url}page/2/")
    assert first.status_code == second.status_code == 200
    assert len(first.context["items"]) == 10
    assert len(second.context["items"]) == 4
    body = first.content.decode()
    assert 'rel="next"' in body
    assert "parsons.js" in body
    assert body.count("pv-parsons__mount") == 10


@pytest.mark.parametrize("suffix", ["page/1/", "page/3/", "page/0/"])
def test_out_of_range_pages_404(seeded, client, suffix):
    assert client.get(f"{seeded.url}{suffix}").status_code == 404


def test_export_urls_include_every_later_page(seeded):
    assert f"{seeded.url}page/2/" in set(live_drill_pages())
    assert seeded.url not in set(live_drill_pages())  # page 1 comes from live_pages


def test_payload_keeps_authored_order_and_flags_distractors(seeded):
    payload = ParsonsProblem.objects.get(slug="extra-0").payload()
    assert [item["text"] for item in payload["lines"]] == [
        "for n in range(3):",
        "print(n)",
    ]
    assert all(not item["distractor"] for item in payload["lines"])


def test_check_parsons_command(seeded):
    call_command("check_parsons", verbosity=0)
    ParsonsProblem.objects.create(
        slug="broken",
        title="Broken",
        topic=seeded,
        description="d",
        lines=[line("def f(:"), line("pass", 1)],
    )
    with pytest.raises(CommandError):
        call_command("check_parsons", verbosity=0)


# ── LMS reference block ─────────────────────────────────────────────────


def test_drill_set_block_renders_a_card_with_slugs(seeded):
    block = DrillTopicBlock()
    html = block.render(block.to_python({"topic": seeded.pk, "prompt": "Warm up"}))
    assert escape(seeded.title) in html
    assert "Warm up" in html
    assert 'data-drill-slugs="' in html
    assert "grade-classifier" in html
    assert f'href="{seeded.url}"' in html


def test_drill_set_block_renders_nothing_for_a_missing_or_unpublished_topic(seeded):
    block = DrillTopicBlock()
    assert block.render(block.to_python({"topic": 999999, "prompt": ""})).strip() == ""
    seeded.unpublish()
    assert (
        block.render(block.to_python({"topic": seeded.pk, "prompt": ""})).strip() == ""
    )


def test_type_page_cards_carry_slugs_for_progress(seeded, client):
    type_page = seeded.get_parent()
    response = client.get(type_page.url)
    assert response.status_code == 200
    assert "data-drill-slugs=" in response.content.decode()
    assert "drill-progress.js" in response.content.decode()


def test_type_page_groups_topics_by_area_like_problems(seeded, client):
    from pyverse.catalog.models import Subject  # noqa: PLC0415

    a = Subject.add_root(title="Alpha Area", slug="alpha-area", order=1)
    b = Subject.add_root(title="Beta Area", slug="beta-area", order=2)
    type_page = seeded.get_parent()
    seeded.subject = a.add_child(title="One", slug="one")
    seeded.save()
    other = type_page.add_child(
        instance=DrillTopicPage(
            title="Zed topic",
            slug="zed-topic",
            subject=b.add_child(title="Two", slug="two"),
        ),
    )
    other.save_revision().publish()
    html = client.get(type_page.url).content.decode()
    assert html.index("Alpha Area") < html.index("Beta Area")
    assert html.count("data-topic-item") >= 2
    assert 'class="mb-10" data-area' in html
    assert "practice-nav.js" in html
    assert 'aria-label="Breadcrumb"' in html


# ── quiz type ───────────────────────────────────────────────────────────


@pytest.fixture
def quiz_topic(db):
    call_command("seed_drills", verbosity=0)
    return DrillTopicPage.objects.get(slug="python-basics")


def test_quiz_topic_lists_the_questions_of_its_quizzes(quiz_topic, client):
    assert quiz_topic.kind == "quiz"
    assert quiz_topic.item_count() == 5
    response = client.get(quiz_topic.url)
    body = response.content.decode()
    assert response.status_code == 200
    assert body.count("data-qitem") == 5
    assert "drill-quiz.js" in body
    assert "parsons.js" not in body
    assert body.count('data-correct="1"') == 5  # one right answer per question
    assert 'data-slugs="mcq:' in body  # uids, never q<pk>
    assert not re.search(r'data-slug="q\\d+"', body)


def test_quiz_questions_paginate_like_puzzles(quiz_topic, client):
    quiz = quiz_topic.quizzes.get()
    for i in range(8):
        Question.objects.create(
            quiz=quiz,
            sort_order=100 + i,
            question_type=QuestionType.TRUE_FALSE,
            text=f"Extra {i}",
            correct_bool=True,
        )
    assert quiz_topic.num_pages() == 2
    assert f"{quiz_topic.url}page/2/" in set(live_drill_pages())
    assert len(client.get(f"{quiz_topic.url}page/2/").context["items"]) == 3


def test_quiz_options_cover_true_false_and_mcq(quiz_topic):
    first = quiz_topic.items()[0]
    assert [o["text"] for o in quizitems.options(first)] == [
        "int",
        "float",
        "str",
        "Fraction",
    ]
    tf = quiz_topic.items().filter(question_type=QuestionType.TRUE_FALSE).first()
    assert [o["text"] for o in quizitems.options(tf)] == ["True", "False"]
    assert sum(o["correct"] for o in quizitems.options(tf)) == 1


def test_check_drill_quizzes_passes_then_fails_on_a_broken_question(quiz_topic):
    call_command("check_drill_quizzes", verbosity=0)
    broken = quiz_topic.items().filter(question_type=QuestionType.MCQ).first()
    broken.choices.update(is_correct=False)
    with pytest.raises(CommandError):
        call_command("check_drill_quizzes", verbosity=0)


def test_type_pages_label_their_items(quiz_topic, client):
    html = client.get(quiz_topic.get_parent().url).content.decode()
    assert "5 questions" in html
    assert 'data-drill-store="pv:drillquiz:solved"' in html


# ── problem-derived quiz types: Black Box and Predict ───────────────────


def fake_problem(n, cases, *, code="def f(x):\n    return x\n", subject_pool=None):
    """A stand-in for CodingProblem: only what ``problemquiz`` reads."""
    from types import SimpleNamespace  # noqa: PLC0415

    return SimpleNamespace(
        pk=n,
        uid=f"problem:p{n}",
        slug=f"p{n}",
        title=f"Problem {n}",
        function_name=f"fn{n}",
        function_signature="(x) -> int",
        difficulty="easy",
        get_difficulty_display=lambda: "Easy",
        description="<p>First.</p><p>Second.</p>",
        solution_code=code,
        get_absolute_url=lambda: f"/problems/p{n}/",
        test_case_payload=lambda: [
            {"input": i, "expected": o, "hidden": h} for i, o, h in cases
        ],
    )


def pool(count=5):
    return [
        fake_problem(
            n,
            [(f"{n}", f"{n * 10}", False), (f"{n + 1}", f"{n * 10 + 1}", False)],
        )
        for n in range(1, count + 1)
    ]


def test_blackbox_has_one_correct_title_and_never_shows_it():
    problems = pool()
    q = problemquiz.blackbox_question(problems[0], problems)
    assert len(q.options) == problemquiz.OPTION_COUNT
    assert [o["text"] for o in q.options if o["correct"]] == ["Problem 1"]
    assert "Problem 1" not in q.title + q.text + q.snippet
    assert "fn1" not in q.snippet  # the function name would give it away
    assert q.snippet.splitlines()[0] == "f(1)  →  10"
    assert "First. Second." in q.explanation  # paragraphs are not glued together


def test_blackbox_never_shows_hidden_cases_and_needs_two_pairs():
    problems = pool()
    problems[0] = fake_problem(
        1,
        [("1", "10", False), ("2", "11", False), ("99", "SECRET", True)],
    )
    q = problemquiz.blackbox_question(problems[0], problems)
    assert "SECRET" not in q.snippet
    assert "99" not in q.snippet
    one_visible = fake_problem(1, [("1", "10", False), ("99", "SECRET", True)])
    assert problemquiz.blackbox_question(one_visible, [one_visible, *pool()]) is None


def test_blackbox_needs_enough_other_titles():
    small = pool(3)  # 2 other titles, 3 distractors wanted
    assert problemquiz.blackbox_question(small[0], small) is None


def test_questions_are_deterministic_and_options_do_not_move():
    problems = pool()
    for kind in problemquiz.KINDS:
        first = problemquiz.build(kind, problems)
        again = problemquiz.build(kind, pool())
        assert first == again
        assert first, kind


def test_predict_correct_option_is_the_expected_output_of_a_visible_case():
    problems = pool()
    q = problemquiz.predict_question(problems[1], problems)
    assert q.text == "What does fn2(2) return?"
    assert [o["text"] for o in q.options if o["correct"]] == ["20"]
    texts = [o["text"] for o in q.options]
    assert len(texts) == len(set(texts)) == problemquiz.OPTION_COUNT
    assert q.snippet.startswith("def f(x)")


def test_predict_skips_hidden_inputs_long_code_and_missing_solutions():
    hidden_only = fake_problem(1, [("1", "10", True)])
    assert problemquiz.predict_question(hidden_only, [hidden_only, *pool()]) is None
    long_code = fake_problem(1, [("1", "10", False)], code="x = 1\n" * 40)
    assert problemquiz.predict_question(long_code, [long_code, *pool()]) is None
    no_code = fake_problem(1, [("1", "10", False)], code="  \n")
    assert problemquiz.predict_question(no_code, [no_code, *pool()]) is None


def test_predict_prefers_distractors_shaped_like_the_answer():
    target = fake_problem(1, [("1", "10", False)])
    ints = [fake_problem(n, [("1", f"{n}0", False)]) for n in (2, 3, 4)]
    strs = [fake_problem(n, [("1", f"'s{n}'", False)]) for n in (5, 6, 7, 8)]
    q = problemquiz.predict_question(target, [target, *ints, *strs])
    wrong = {o["text"] for o in q.options if not o["correct"]}
    assert wrong == {"20", "30", "40"}  # three ints beat any of the four strings


def test_predict_pads_with_other_shapes_when_it_must():
    target = fake_problem(1, [("1", "True", False), ("2", "False", False)])
    others = [fake_problem(n, [("1", f"'s{n}'", False)]) for n in range(2, 6)]
    q = problemquiz.predict_question(target, [target, *others])
    texts = {o["text"] for o in q.options}
    assert {"True", "False"} <= texts  # the same-shape sibling still comes first
    assert len(texts) == problemquiz.OPTION_COUNT


@pytest.fixture
def problem_world(db):
    """Four problems in one subject, wired to the Black Box / Predict topics."""
    from pyverse.catalog.models import Subject  # noqa: PLC0415
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415

    call_command("seed_drills", verbosity=0)
    subject = Subject.add_root(title="Numbers", slug="numbers-x", order=1)
    for n in range(4):
        CodingProblem.objects.create(
            title=f"Square {n}",
            slug=f"square-{n}",
            subject=subject,
            function_name="square",
            function_signature="(n: int) -> int",
            solution_code="def square(n):\n    result = n * n\n    return result\n",
            test_cases=json.dumps(
                [
                    {
                        "type": "test_case",
                        "value": {
                            "input": str(n + k),
                            "expected_output": str((n + k) ** 2),
                            "is_hidden": False,
                        },
                    }
                    for k in range(1, 4)
                ],
            ),
        )
    topics = {}
    for kind in problemquiz.KINDS:
        topic = next(
            t
            for t in DrillTopicPage.objects.filter(slug="python-basics-numbers")
            if t.kind == kind
        )
        topic.subject = subject
        topic.save()
        topics[kind] = topic
    return topics


def test_seed_creates_blackbox_and_predict_type_pages(db):
    call_command("seed_drills", verbosity=0)
    for kind in problemquiz.KINDS:
        page = DrillTypePage.objects.get(slug=kind)
        assert page.kind == kind
        assert page.get_children().count() == len(PROBLEM_DRILL_SUBJECTS)
    before = DrillTopicPage.objects.count()
    call_command("seed_drills", verbosity=0)
    assert DrillTopicPage.objects.count() == before


@pytest.mark.parametrize("kind", problemquiz.KINDS)
def test_problem_topic_renders_as_a_quiz_page(problem_world, client, kind):
    topic = problem_world[kind]
    assert topic.item_count() == 4
    assert topic.item_slugs() == [f"{kind}:square-{n}" for n in range(4)]
    response = client.get(topic.url)
    body = response.content.decode()
    assert response.status_code == 200
    assert body.count("data-qitem") == 4
    assert body.count('data-correct="1"') == 4
    assert "drill-quiz.js" in body
    assert "parsons.js" not in body
    assert f'data-slugs="{kind}:square-0,' in body
    assert "4 questions" in body


def test_problem_topic_without_a_subject_or_enough_problems_is_empty(problem_world):
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415

    topic = problem_world["blackbox"]
    CodingProblem.objects.filter(slug="square-0").update(status="retired")
    assert topic.items() == []  # 3 published problems < MIN_POOL
    topic.subject = None
    topic.save()
    assert topic.items() == []


def test_problem_type_page_counts_questions_and_shares_the_quiz_store(
    problem_world,
    client,
):
    html = client.get(problem_world["predict"].get_parent().url).content.decode()
    assert "4 questions" in html
    assert 'data-drill-store="pv:drillquiz:solved"' in html


def test_black_box_and_predict_live_under_practice_not_drills(db):
    call_command("seed_drills", verbosity=0)
    topic = next(
        t
        for t in DrillTopicPage.objects.filter(slug="dsa-stack")
        if t.kind == "blackbox"
    )
    assert topic.url_path.endswith("/practice/blackbox/dsa-stack/")
    assert DrillTypePage.objects.get(slug="predict").url_path.endswith(
        "/practice/predict/",
    )
    drills = DrillsHubPage.objects.get()
    assert sorted(c.slug for c in drills.get_children()) == ["quiz"]  # only Quiz stays


def test_seed_moves_pages_an_earlier_run_left_under_the_drills_hub(db):
    from pyverse.topics.models import PracticeHubPage  # noqa: PLC0415

    call_command("seed_drills", verbosity=0)
    drills = DrillsHubPage.objects.get()
    practice = PracticeHubPage.objects.get()
    for kind in ("blackbox", "parsons"):
        page = DrillTypePage.objects.get(slug=kind)
        topic_ids = set(page.get_children().values_list("pk", flat=True))
        page.move(drills, pos="last-child")  # where earlier versions put it
        assert DrillTypePage.objects.get(slug=kind).get_parent().pk == drills.pk

        call_command("seed_drills", verbosity=0)

        assert DrillTypePage.objects.filter(slug=kind).count() == 1
        moved = DrillTypePage.objects.get(slug=kind)
        assert moved.pk == page.pk  # moved, not recreated
        assert moved.get_parent().pk == practice.pk
        assert set(moved.get_children().values_list("pk", flat=True)) == topic_ids


def test_practice_home_links_to_black_box_and_predict(db, client):
    call_command("seed_drills", verbosity=0)
    response = client.get("/practice/")
    body = response.content.decode()
    assert response.status_code == 200
    assert 'href="/practice/blackbox/"' in body
    assert 'href="/practice/predict/"' in body
    assert 'href="/practice/parsons/"' in body
    assert 'href="/drills/quiz/"' not in body  # Quiz drills are not a Practice strip
    assert body.count("door-") >= 2  # the two doors are still there


# ── Parsons puzzles derived from coding problems ─────────────────────────

SOLUTION = (
    "def f(n):\n    # a comment\n\n    if n:\n        return 1  # one\n    return 0\n"
)


def test_logical_lines_drops_blank_and_comment_lines_and_keeps_indent():
    assert problemparsons.logical_lines(SOLUTION) == [
        ("def f(n):", 0),
        ("if n:", 1),
        ("return 1  # one", 2),
        ("return 0", 1),
    ]


@pytest.mark.parametrize(
    "source",
    [
        "def f(n):\n    return (1 +\n        2)\n",  # wrapped statement
        'def f(n):\n    """doc\n    more"""\n    return 1\n',  # multi-line string
        "def f(n):\n  return 1\n",  # two-space indent
        "def f(n):\n\treturn 1\n",  # tab indent
        "def f(:\n",  # syntax error
    ],
)
def test_logical_lines_refuses_what_it_cannot_cut_into_single_lines(source):
    assert problemparsons.logical_lines(source) is None


def test_puzzle_for_builds_a_payload_the_browser_can_grade():
    problem = fake_problem(1, [("2", "4", False)], code=SOLUTION)
    puzzle = problemparsons.puzzle_for(problem)
    assert puzzle.slug == "arrange-p1"
    assert puzzle.expected_output == "fn1(2)  →  4"
    assert "Second." in puzzle.description
    assert "Arrange the lines into `fn1(x) -> int`." in puzzle.description
    payload = puzzle.payload
    assert payload["id"] == "arrange-p1"
    assert [(ln["text"], ln["indent"]) for ln in payload["lines"]] == [
        ("def f(n):", 0),
        ("if n:", 1),
        ("return 1  # one", 2),
        ("return 0", 1),
    ]
    assert [ln["id"] for ln in payload["lines"]][:2] == ["arrange-p1-0", "arrange-p1-1"]
    assert not any(ln["distractor"] for ln in payload["lines"])


def test_puzzle_for_skips_too_short_too_long_and_unsplittable_solutions():
    short = fake_problem(1, [("1", "1", False)], code="def f(x):\n    return x\n")
    long_ = fake_problem(1, [("1", "1", False)], code="x = 1\n" * 21)
    wrapped = fake_problem(
        1,
        [("1", "1", False)],
        code="def f(x):\n    y = (x +\n         1)\n    return y\n",
    )
    indented = fake_problem(
        1,
        [("1", "1", False)],
        code="    x = 1\n    y = 2\n    z = 3\n",
    )
    for problem in (short, long_, wrapped, indented):
        assert problemparsons.puzzle_for(problem) is None


def parsons_topic(subject, slug="python-basics-numbers"):
    topic = next(
        t for t in DrillTopicPage.objects.filter(slug=slug) if t.kind == "parsons"
    )
    topic.subject = subject
    topic.save()
    return topic


def test_parsons_topic_derives_one_puzzle_per_problem_of_its_subject(
    problem_world,
    client,
):
    topic = parsons_topic(problem_world["blackbox"].subject)
    assert topic.url.startswith("/practice/parsons/")
    assert [p.slug for p in topic.items()] == [f"arrange-square-{n}" for n in range(4)]
    assert topic.item_slugs() == [f"arrange-square-{n}" for n in range(4)]
    body = client.get(topic.url).content.decode()
    assert body.count("data-parsons") >= 4
    assert '"id": "arrange-square-0"' in body
    assert "parsons.js" in body
    assert "drill-quiz.js" not in body
    assert "4 puzzles" in body


def test_authored_puzzles_come_first_then_the_derived_ones(problem_world):
    topic = parsons_topic(
        problem_world["blackbox"].subject,
        slug="control-flow-and-loops",
    )
    items = topic.items()
    authored = [i for i in items if isinstance(i, ParsonsProblem)]
    derived = [i for i in items if isinstance(i, problemparsons.DerivedPuzzle)]
    assert authored  # the seeded puzzles are still there
    assert len(derived) == 4
    assert items == [*authored, *derived]  # authored first, in order
