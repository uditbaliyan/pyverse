"""Course packs: the Markdown compiler, the shipped courses, and ``seed_courses``.

The most important test here runs every code sample in every shipped lesson.
A lesson with a broken example, an exercise nobody can solve, or a notebook that
quietly depends on another notebook fails the build instead of reaching learners.
"""

import json
import re
import subprocess
import sys
from http import HTTPStatus
from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from pyverse.lms import coursepacks
from pyverse.lms.coursepacks import PackError
from pyverse.lms.coursepacks import load_pack
from pyverse.lms.coursepacks import load_packs
from pyverse.lms.coursepacks import parse_blocks
from pyverse.lms.coursepacks import rich
from pyverse.lms.coursepacks import runnable_checks
from pyverse.lms.coursepacks import to_stream
from pyverse.lms.models import CoursePage
from pyverse.lms.models import LessonPage
from pyverse.lms.models import NotebookBlock
from pyverse.lms.models import TopicPage
from pyverse.playground import hashcodec

SHIPPED = load_packs()
SHIPPED_LESSONS = [
    pytest.param(pack, lesson, id=f"{pack.slug}/{lesson.slug}")
    for pack in SHIPPED
    for lesson in pack.lessons
]
EXECUTION_TIMEOUT = 60  # seconds per lesson; the slowest runs a few of these
MIN_LESSONS = 5
MIN_LESSON_MINUTES = 5
MIN_OBJECTIVES = 4
MAX_SUMMARY_CHARS = 400
TWO = 2  # the tiny test pack has two lessons and two learning objectives


# ── Markdown → rich text ─────────────────────────────────────────────────
def test_rich_text_handles_the_inline_subset():
    html = rich("A **bold** and *italic* word with `code` and [a link](https://x.io).")

    assert html == (
        "<p>A <b>bold</b> and <i>italic</i> word with <code>code</code> "
        'and <a href="https://x.io">a link</a>.</p>'
    )


def test_rich_text_escapes_html_but_leaves_code_spans_literal():
    html = rich("1 < 2 and `a < b` & <script>")

    assert "&lt;script&gt;" in html
    assert "<code>a &lt; b</code>" in html
    assert "<script>" not in html


def test_stars_inside_code_are_not_treated_as_emphasis():
    assert rich("`a * b * c`") == "<p><code>a * b * c</code></p>"


def test_rich_text_builds_headings_and_lists():
    html = rich("## Title\n\n- one\n- two\n\n1. first\n2. second")

    assert html == (
        "<h2>Title</h2><ul><li>one</li><li>two</li></ul>"
        "<ol><li>first</li><li>second</li></ol>"
    )


def test_non_http_links_are_not_made_clickable():
    assert "<a " not in rich("[x](javascript:alert(1))")


# ── Block parsing ────────────────────────────────────────────────────────
def test_adjacent_prose_merges_into_one_text_block():
    blocks = parse_blocks("One.\n\nTwo.\n\n- three")

    assert [b.kind for b in blocks] == ["text"]


def test_code_callout_and_mermaid_blocks_are_recognised():
    md = (
        "Intro\n\n```python\nx = 1\n```\n\n"
        "::: tip A title\nBody **here**.\n:::\n\n"
        "```mermaid\ngraph TD\n  A --> B\n```\n"
    )

    blocks = parse_blocks(md)

    assert [b.kind for b in blocks] == ["text", "code", "callout", "mermaid"]
    callout = blocks[2]
    assert (callout.style, callout.title) == ("tip", "A title")
    assert callout.text == "<p>Body <b>here</b>.</p>"


def test_stream_data_has_the_shape_lesson_pages_expect():
    stream = to_stream(parse_blocks("Hi\n\n```python file=a.py\nx = 1\n```"))

    assert stream[0] == {"type": "text", "value": "<p>Hi</p>"}
    assert stream[1] == {
        "type": "code_example",
        "value": {
            "language": "python",
            "code": "x = 1",
            "filename": "a.py",
            "show_line_numbers": True,
        },
    }


def test_adjacent_run_blocks_become_one_notebook_with_many_cells():
    md = (
        "```python run\na = 1\n```\n\n"
        "```python run\nprint(a)\n```\n\n"
        "text\n\n"
        "```python run\nb = 2\n```"
    )

    stream = to_stream(parse_blocks(md))

    assert [item["type"] for item in stream] == ["notebook", "text", "notebook"]
    assert len(stream[0]["value"]["cells"]) == TWO
    assert len(stream[2]["value"]["cells"]) == 1


def test_an_exercise_becomes_starter_plus_tests_and_reveals_its_solution_after():
    md = (
        "```python exercise\ndef f():\n    pass\n\n# tests\nassert f() == 1\n```\n\n"
        "```python solution\ndef f():\n    return 1\n```"
    )

    stream = to_stream(parse_blocks(md))

    assert [item["type"] for item in stream] == ["notebook", "callout", "code_example"]
    source = stream[0]["value"]["cells"][0]["value"]["source"]
    assert "pass" in source
    assert "assert f() == 1" in source
    assert "# tests" not in source
    assert stream[1]["value"]["title"] == "Solution"
    assert stream[2]["value"]["filename"] == coursepacks.SOLUTION_FILENAME


def test_skip_blocks_are_shown_but_not_executed():
    lesson = _lesson_from(
        "```python\nx = 1\n```\n\n```python skip\nraise RuntimeError\n```\n",
    )

    sources = [source for _, source in runnable_checks(lesson)]

    assert sources == ["x = 1"]


def test_every_notebook_is_checked_in_a_clean_namespace(tmp_path):
    """A cell that uses a name from an earlier notebook must fail the checks."""
    lesson = _lesson_from(
        "```python run\nx = 1\n```\n\ntext\n\n```python run\nprint(x)\n```\n",
    )

    failures = _failures(lesson)

    assert any(
        "notebook" in label and "NameError" in error for label, error in failures
    )


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("```python\nx = 1\n", "never closed"),
        ("::: tip\nbody\n", "never closed"),
        ("::: shout\nbody\n:::", "unknown callout style"),
        ("::: tip\n:::", "callout is empty"),
        ("```\nx\n```", "needs a language"),
        ("```cobol\nx\n```", "unsupported language"),
        ("```python bogus\nx = 1\n```", "unknown fence flag"),
        ("```sql run\nselect 1\n```", "only python blocks"),
        ("```python exercise\nx = 1\n```\n\n```python solution\nx = 1\n```", "# tests"),
        ("```python exercise\n# tests\nassert 1\n```", "followed by a solution"),
        ("```python solution\nx = 1\n```", "directly follow an exercise"),
        ("```python\n\n```", "empty code block"),
    ],
)
def test_authoring_mistakes_are_reported_with_a_useful_message(body, message):
    with pytest.raises(PackError, match=message):
        parse_blocks(body, "lesson.md")


def test_errors_name_the_file_and_line():
    with pytest.raises(PackError, match=r"lesson\.md:3: "):
        parse_blocks("one\n\n::: shout\nx\n:::", "lesson.md")


def test_a_pack_must_have_valid_front_matter_and_file_names(tmp_path):
    pack = _write_pack(
        tmp_path,
        lessons={"intro.md": "---\ntitle: T\nminutes: 5\n---\nHi"},
    )

    with pytest.raises(PackError, match="file name must look like"):
        load_pack(pack)


def test_a_lesson_needs_a_title_and_whole_number_of_minutes(tmp_path):
    pack = _write_pack(
        tmp_path,
        lessons={"01-a.md": "---\ntitle: T\nminutes: soon\n---\nHi"},
    )

    with pytest.raises(PackError, match="minutes"):
        load_pack(pack)


def test_course_toml_is_validated(tmp_path):
    pack = _write_pack(tmp_path, toml_extra='difficulty = "expert"')

    with pytest.raises(PackError, match="difficulty"):
        load_pack(pack)


# ── The shipped courses ──────────────────────────────────────────────────
def test_the_expected_courses_ship():
    slugs = {pack.slug for pack in SHIPPED}

    assert {
        "pythonic-python",
        "dsa-python",
        "oop-python",
        "python-under-the-hood",
    } <= slugs


@pytest.mark.parametrize("pack", SHIPPED, ids=lambda pack: pack.slug)
def test_each_shipped_course_is_well_formed(pack):
    assert len(pack.lessons) >= MIN_LESSONS
    assert len(pack.summary) <= MAX_SUMMARY_CHARS
    assert len(pack.learn) >= MIN_OBJECTIVES
    assert all(lesson.minutes >= MIN_LESSON_MINUTES for lesson in pack.lessons)
    assert pack.hours >= 1


@pytest.mark.parametrize("pack", SHIPPED, ids=lambda pack: pack.slug)
def test_each_lesson_has_prose_code_and_something_to_practise(pack):
    for lesson in pack.lessons:
        kinds = {block.kind for block in lesson.blocks}
        assert "text" in kinds, lesson.source
        assert kinds & {"code", "run"}, lesson.source
        assert "exercise" in kinds or lesson.slug in LESSONS_WITHOUT_EXERCISES, (
            f"{lesson.source}: add an exercise, or list it in LESSONS_WITHOUT_EXERCISES"
        )


# Threads, processes and asyncio cannot run in the learner's browser.
LESSONS_WITHOUT_EXERCISES = {
    "threads-processes-and-asyncio",
    # SQL and AQL are practised in their playgrounds (graded challenges).
    "aggregates",
    "collect",
    "distinct",
    "for-filter-return",
    "joins-and-groups",
    "let",
    "select-and-filter",
    "sort-and-limit",
    "subqueries",
    "window-functions",
}


@pytest.mark.parametrize(("pack", "lesson"), SHIPPED_LESSONS)
def test_every_code_sample_and_exercise_runs(pack, lesson):
    failures = _failures(lesson)

    assert not failures, "\n\n".join(f"{label}:\n{error}" for label, error in failures)


# ── seed_courses ─────────────────────────────────────────────────────────
@pytest.fixture
def one_pack(tmp_path, monkeypatch):
    """Point the command at a tiny pack instead of the shipped ones."""
    root = tmp_path / "courses"
    _write_pack(
        root,
        slug="mini",
        lessons={
            "01-first.md": _LESSON.format(title="First"),
            "02-second.md": _LESSON.format(title="Second"),
        },
    )
    monkeypatch.setattr(
        "pyverse.lms.management.commands.seed_courses.load_packs",
        lambda: load_packs(root),
    )
    return root


def _seed(*args):
    out = StringIO()
    call_command("seed_courses", *args, stdout=out)
    return out.getvalue()


def test_seeding_builds_index_topic_course_and_lessons(db, one_pack):
    _seed()

    course = CoursePage.objects.get(slug="mini")
    assert course.live
    assert course.difficulty == "intermediate"
    assert course.estimated_hours == TWO
    assert [item.value for item in course.what_you_learn] == ["Learn A", "Learn B"]
    assert course.topic.slug == "python"
    assert course.topic.title == "Python"
    lessons = list(course.ordered_lessons())
    assert [lesson.title for lesson in lessons] == ["First", "Second"]
    assert [lesson.estimated_minutes for lesson in lessons] == [10, 10]


def test_seeded_lessons_store_the_expected_blocks(db, one_pack):
    _seed()

    body = LessonPage.objects.get(slug="first").body
    assert [block.block_type for block in body] == ["text", "code_example", "notebook"]
    assert body[1].value["code"] == "print('hi')"
    assert len(body[2].value["cells"]) == 1
    assert body[2].value["cells"][0]["source"] == "print('run me')"


def test_seeded_pages_render(db, client, one_pack):
    _seed()

    for page in (
        *TopicPage.objects.all(),
        *CoursePage.objects.all(),
        *LessonPage.objects.all(),
    ):
        assert client.get(page.url).status_code == HTTPStatus.OK, page.url


def test_seeding_twice_changes_nothing(db, one_pack):
    _seed()
    before = LessonPage.objects.count()

    output = _seed()

    assert LessonPage.objects.count() == before
    assert "0 created" in output
    assert "skip" in output


def test_hand_edits_survive_a_reseed_without_update(db, one_pack):
    _seed()
    lesson = LessonPage.objects.get(slug="first")
    lesson.title = "My own title"
    lesson.save()

    _seed()

    assert LessonPage.objects.get(slug="first").title == "My own title"


def test_update_overwrites_existing_content(db, one_pack):
    _seed()
    lesson = LessonPage.objects.get(slug="first")
    lesson.title = "My own title"
    lesson.save()

    _seed("--update")

    assert LessonPage.objects.get(slug="first").title == "First"


def test_update_keeps_lessons_in_file_order_when_one_is_inserted(db, one_pack):
    _seed()
    (one_pack / "mini" / "02-middle.md").write_text(_LESSON.format(title="Middle"))
    # "second" is now file 03
    (one_pack / "mini" / "02-second.md").rename(one_pack / "mini" / "03-second.md")

    _seed("--update")

    course = CoursePage.objects.get(slug="mini")
    assert [lesson.slug for lesson in course.ordered_lessons()] == [
        "first",
        "middle",
        "second",
    ]


def test_dry_run_rolls_everything_back(db, one_pack):
    output = _seed("--dry-run")

    assert "dry run" in output
    assert not CoursePage.objects.filter(slug="mini").exists()


def test_draft_creates_unpublished_pages(db, one_pack):
    _seed("--draft")

    assert not CoursePage.objects.get(slug="mini").live
    assert not LessonPage.objects.get(slug="first").live


def test_an_existing_topic_is_reused(db, one_pack):
    _seed()
    topic_id = TopicPage.objects.get(slug="python").pk

    _seed("--update")

    assert TopicPage.objects.filter(slug="python").count() == 1
    assert TopicPage.objects.get(slug="python").pk == topic_id


def test_unknown_course_is_a_clear_error(db, one_pack):
    with pytest.raises(CommandError, match=r"unknown course.*nope.*mini"):
        _seed("--course", "nope")


def test_list_prints_the_packs_without_touching_the_database(db, one_pack):
    output = _seed("--list")

    assert "mini" in output
    assert "2 lessons" in output
    assert not CoursePage.objects.exists()


def test_a_broken_pack_stops_the_command_with_its_location(db, monkeypatch, tmp_path):
    root = tmp_path / "courses"
    _write_pack(
        root,
        slug="broken",
        lessons={"01-a.md": "---\ntitle: T\nminutes: 5\n---\n```python\n"},
    )
    monkeypatch.setattr(
        "pyverse.lms.management.commands.seed_courses.load_packs",
        lambda: load_packs(root),
    )

    with pytest.raises(CommandError, match=r"01-a\.md"):
        _seed()


def test_every_shipped_course_seeds_and_renders(db, client):
    """The real thing: all shipped packs, every page, through the template layer."""
    _seed()

    assert CoursePage.objects.count() == len(SHIPPED)
    expected = sum(len(pack.lessons) for pack in SHIPPED)
    assert LessonPage.objects.count() == expected
    for lesson in LessonPage.objects.all():
        assert client.get(lesson.url).status_code == HTTPStatus.OK, lesson.url


# ── helpers ──────────────────────────────────────────────────────────────
_LESSON = """---
title: {title}
minutes: 10
---

Some prose.

```python
print('hi')
```

```python run
print('run me')
```
"""


def _write_pack(root: Path, slug="pack", lessons=None, toml_extra=""):
    directory = root / slug
    directory.mkdir(parents=True)
    fields = {
        "title": '"Mini course"',
        "summary": '"A tiny course."',
        "difficulty": '"intermediate"',
        "hours": "2",
        "topic": '{ slug = "python", title = "Python" }',
        "learn": '["Learn A", "Learn B"]',
    }
    lines = [f"{key} = {value}" for key, value in fields.items()]
    if toml_extra:
        key = toml_extra.split("=")[0].strip()
        lines = [line for line in lines if not line.startswith(f"{key} =")]
        lines.append(toml_extra)
    (directory / "course.toml").write_text("\n".join(lines))
    for name, text in (lessons or {"01-a.md": _LESSON.format(title="A")}).items():
        (directory / name).write_text(text)
    return directory


def _lesson_from(body: str):
    return coursepacks.Lesson(
        slug="demo",
        title="Demo",
        minutes=5,
        blocks=parse_blocks(body),
        source=Path("demo.md"),
    )


def _failures(lesson) -> list[tuple[str, str]]:
    failures = []
    for label, source in runnable_checks(lesson):
        result = subprocess.run(  # noqa: S603 - runs our own lesson code
            [sys.executable, "-c", source],
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT,
            check=False,
        )
        if result.returncode:
            failures.append((label, result.stderr.strip()[-600:]))
    return failures


def test_json_round_trips_for_every_shipped_lesson():
    for pack in SHIPPED:
        for lesson in pack.lessons:
            assert json.loads(json.dumps(lesson.stream())) == lesson.stream()


def test_a_notebook_links_to_the_playground_with_the_same_code():
    block = NotebookBlock()
    value = block.to_python(
        {
            "cells": [
                {
                    "type": "item",
                    "id": str(n),
                    "value": {"cell_type": "code", "source": source},
                }
                for n, source in enumerate(("a = 1", "print(a)"))
            ],
        },
    )

    page = block.render(value)

    match = re.search(r'href="/playground/python/#code=([^"]+)"', page)
    assert match
    assert hashcodec.decode(match[1]) == "a = 1\n\nprint(a)"
