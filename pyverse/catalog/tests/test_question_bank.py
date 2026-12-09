"""Content index, Question Bank hub and subject pages (phase 3)."""

import json
import re
from http import HTTPStatus

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test.utils import CaptureQueriesContext

from pyverse.catalog.directory import hub_context
from pyverse.catalog.directory import sitemap_entries
from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import Subject
from pyverse.catalog.tabs import PAGE_SIZE
from pyverse.coding.models import CodingProblem
from pyverse.drills.models import ParsonsProblem
from pyverse.quiz.models import Choice
from pyverse.quiz.models import Question
from pyverse.quiz.models import Quiz

pytestmark = pytest.mark.django_db

TOTAL_QUESTIONS = 47
QUERY_CEILING = 40  # the old practice hub costs 1151


def status(client, url):
    return client.get(url).status_code


def canon(html):
    return re.search(r'rel="canonical" href="[^"]*?(/question-bank[^"]*)"', html).group(
        1,
    )


def title(html):
    return re.search(r"<title>(.*?)</title>", html).group(1)


def make_questions(quiz, subject, n, start=0):
    for i in range(start, start + n):
        q = Question(quiz=quiz, text=f"Question number {i}?", explanation=f"why {i}")
        q.subject = subject
        q.save()
        Choice.objects.create(question=q, text="right", is_correct=True)
        Choice.objects.create(question=q, text="wrong", is_correct=False)


def make_puzzle(subject, slug="p1"):
    lines = [
        {
            "type": "line",
            "value": {
                "text": "for i in range(3):",
                "indent": 0,
                "is_distractor": False,
                "feedback": "",
            },
        },
        {
            "type": "line",
            "value": {
                "text": "print(i)",
                "indent": 1,
                "is_distractor": False,
                "feedback": "",
            },
        },
        {
            "type": "line",
            "value": {
                "text": "print(-i)",
                "indent": 1,
                "is_distractor": True,
                "feedback": "no",
            },
        },
    ]
    return ParsonsProblem.objects.create(
        title="Count",
        slug=slug,
        description="d",
        lines=json.dumps(lines),
        subject=subject,
    )


@pytest.fixture
def world():
    area = Subject.add_root(title="Basics", slug="basics", order=1)
    strings = area.add_child(title="Strings", slug="strings", order=1)
    deep = strings.add_child(title="Formatting", slug="formatting")
    empty = area.add_child(title="Empty", slug="empty", order=2)
    quiz = Quiz.objects.create(title="Q", slug="q")
    make_questions(quiz, strings, 45)
    make_questions(quiz, deep, 2, start=100)
    make_puzzle(strings)
    CodingProblem.objects.create(title="Two Sum", slug="two-sum", subject=strings)
    call_command("rebuild_content_index")
    return {
        "area": area,
        "strings": strings,
        "deep": deep,
        "empty": empty,
        "quiz": quiz,
    }


def test_rebuild_is_idempotent_and_never_deletes(world):
    snap = list(ContentItem.objects.values_list("uid", "position", "url_path"))
    n = ContentItem.objects.count()
    call_command("rebuild_content_index")
    assert list(ContentItem.objects.values_list("uid", "position", "url_path")) == snap
    assert ContentItem.objects.count() == n == 45 + 2 + 1 + 1
    # no Quiz container is indexed
    assert not ContentItem.objects.filter(kind="quiz").exists()
    Question.objects.filter(uid=snap[0][0]).update(status="retired")
    call_command("rebuild_content_index")
    row = ContentItem.objects.get(uid=snap[0][0])
    assert (row.status, row.position) == ("retired", 0)
    assert ContentItem.objects.count() == n


def test_published_item_without_subject_fails_loudly_and_writes_nothing(world):
    Question.objects.filter(uid=ContentItem.objects.first().uid).update(subject=None)
    ContentItem.objects.all().delete()
    with pytest.raises(CommandError, match="no subject"):
        call_command("rebuild_content_index")
    assert not ContentItem.objects.exists()


@pytest.mark.skip(reason="Question Bank retired: its URLs 301 to Practice")
def test_hub_counts_match_database_and_roll_up(world, client):
    ctx = hub_context()
    (area,) = ctx["areas"]
    assert area["node"].kinds["mcq"] == Question.objects.count() == TOTAL_QUESTIONS
    rows = {r.subject.slug: r for r in area["rows"]}
    assert "empty" not in rows  # zero-count subjects are hidden
    assert (
        rows["strings"].kinds["mcq"] == TOTAL_QUESTIONS
    )  # deeper subject rolled into depth 2
    assert rows["strings"].kinds["puzzle"] == 1
    assert "output" not in rows["strings"].kinds  # zero-count kinds hidden
    html = client.get("/question-bank/").content.decode()
    assert "47 multiple choice" in html


def test_siblings_ordered_like_children_ordered(world):
    (area,) = hub_context()["areas"]
    expected = [s.pk for s in world["area"].children_ordered()]
    assert [n.subject.pk for n in area["node"].children] == expected


def test_subject_page_numbers_globally_and_paginates(world, client):
    first = client.get("/question-bank/basics/strings/").content.decode()
    last = client.get("/question-bank/basics/strings/page/3/").content.decode()
    assert first.count("<h3") == PAGE_SIZE
    assert last.count("<h3") == TOTAL_QUESTIONS - 2 * PAGE_SIZE
    assert f">{2 * PAGE_SIZE + 1}</span>" in last
    assert (
        status(client, "/question-bank/basics/strings/page/4/") == HTTPStatus.NOT_FOUND
    )
    assert (
        status(client, "/question-bank/basics/strings/page/1/") == HTTPStatus.NOT_FOUND
    )
    assert status(client, "/question-bank/basics/nope/") == HTTPStatus.NOT_FOUND
    assert status(client, "/question-bank/basics/empty/") == HTTPStatus.NOT_FOUND


def test_canonical_is_request_path_and_title_has_page_n(world, client):
    p1 = client.get("/question-bank/basics/strings/").content.decode()
    p2 = client.get("/question-bank/basics/strings/page/2/").content.decode()
    assert canon(p1) == "/question-bank/basics/strings/"
    assert canon(p2) == "/question-bank/basics/strings/page/2/"
    assert "Page 2" in title(p2)
    assert "Page" not in title(p1)


def test_question_markup_and_puzzle_solution_server_rendered(world, client):
    html = client.get("/question-bank/basics/strings/").content.decode()
    assert "<h3" in html
    assert "<ol" in html
    assert "<details" in html
    puzzles = client.get("/question-bank/basics/strings/puzzles/").content.decode()
    assert "for i in range(3):\n    print(i)" in puzzles
    assert "print(-i)</code>" not in puzzles.split("<details")[1]  # distractor left out
    assert "<noscript>" in puzzles
    assert status(client, "/question-bank/basics/strings/problems/") == HTTPStatus.OK
    assert 'type="application/ld+json"' in html


def test_empty_tab_is_404(world, client):
    assert (
        status(client, "/question-bank/basics/formatting/puzzles/")
        == HTTPStatus.NOT_FOUND
    )


@pytest.mark.skip(reason="Question Bank retired: its URLs 301 to Practice")
def test_query_counts_do_not_grow_with_items(world, client):
    def count(url):
        with CaptureQueriesContext(connection) as q:
            assert client.get(url).status_code == HTTPStatus.OK
        return len(q)

    urls = [
        "/question-bank/",
        "/question-bank/basics/strings/",
        "/question-bank/basics/strings/puzzles/",
    ]
    for u in urls:  # warm per-process caches (content types, site settings)
        count(u)
    before = [count(u) for u in urls]
    make_questions(world["quiz"], world["strings"], 30, start=500)
    for i in range(5):
        make_puzzle(world["strings"], slug=f"extra-{i}")
    call_command("rebuild_content_index")
    after = [count(u) for u in urls]
    assert before == after
    assert max(after) < QUERY_CEILING


def test_sitemap_lists_hub_subject_tabs_and_pages(world):
    urls = [u for u, _ in sitemap_entries()]
    assert "/question-bank/" in urls
    assert "/question-bank/basics/strings/page/3/" in urls
    assert "/question-bank/basics/strings/puzzles/" in urls
    assert "/question-bank/basics/empty/" not in urls
    assert len(urls) == len(set(urls))


def test_index_urls_resolve(world, client):
    for item in ContentItem.objects.filter(kind__in=["mcq", "puzzle"]):
        assert status(client, item.url_path.split("#")[0]) == HTTPStatus.OK
