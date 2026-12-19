# ruff: noqa: PLR2004
"""The /problems/ and /quiz/ trees (patch 2): grids, topic pages, paging, 404s."""

import json
import re
from http import HTTPStatus

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from pyverse.catalog import practice
from pyverse.catalog.tests.practice_world import build_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    return build_world()


def get(client, url):
    return client.get(url)


def html(client, url):
    response = client.get(url)
    assert response.status_code == HTTPStatus.OK, url
    return response.content.decode()


def canonical(page):
    return re.search(r'rel="canonical" href="https?://[^/"]+([^"]*)"', page).group(1)


def title(page):
    return re.search(r"<title>(.*?)</title>", page).group(1)


# ── grids ─────────────────────────────────────────────────────────────────


def test_problems_grid_lists_non_empty_topics_by_area_with_counts_only(world, client):
    page = html(client, "/problems/")
    assert "data-topic-filter" in page
    assert "Find a topic" in page
    assert "Strings" in page
    assert "Basics" in page
    for gone in ("Empty", "Puzzles only", "Formatting"):
        assert gone not in page
    assert page.count("data-topic-item") == 3


def test_quiz_grid_lists_subjects_only_never_topics(world, client):
    page = html(client, "/quiz/")
    assert page.count("data-topic-item") == 2  # Basics, Algorithms
    assert "/quiz/basics/" in page
    assert "/quiz/algo/" in page
    assert "/quiz/basics/strings/" not in page  # one click down, not here
    assert "data-topic-filter" not in page  # two subjects need no filter
    assert "2 subjects · 3 topics" in page


def test_quiz_subject_page_lists_its_topics_with_counts(world, client):
    page = html(client, "/quiz/basics/")
    assert page.count("data-topic-item") == 2  # Strings, Quizzes only
    assert "/quiz/basics/strings/" in page
    assert "/quiz/basics/quizzes-only/" in page
    assert "/quiz/algo/search/" not in page
    assert "data-topic-filter" in page
    assert canonical(page) == "/quiz/basics/"
    ld = json.loads(re.search(r'ld\+json">(.*?)</script>', page, re.S).group(1))
    assert [i["name"] for i in ld["itemListElement"]] == ["Practice", "Quiz", "Basics"]


def test_quiz_topic_page_breadcrumb_goes_through_its_subject(world, client):
    page = html(client, "/quiz/basics/strings/")
    ld = json.loads(re.search(r'ld\+json">(.*?)</script>', page, re.S).group(1))
    assert [i["name"] for i in ld["itemListElement"]] == [
        "Practice", "Quiz", "Basics", "Strings",
    ]  # fmt: skip


@pytest.mark.parametrize("url", ["/quiz/nope/", "/quiz/page/"])
def test_unknown_quiz_subject_is_a_404(world, client, url):
    assert get(client, url).status_code == HTTPStatus.NOT_FOUND


def test_problems_have_no_subject_page(world, client):
    # /problems/<slug>/ is a problem, so /problems/basics/ must not be a subject.
    assert get(client, "/problems/basics/").status_code == HTTPStatus.NOT_FOUND


def test_practice_home_quiz_door_shows_subjects(world, client):
    page = html(client, "/practice/")
    assert "All 2 subjects →" in page
    assert "All 3 topics →" in page  # Problems keep topics
    assert 'href="/quiz/basics/"' in page


def test_kind_grids_never_list_the_other_kinds_topics(world, client):
    problems = html(client, "/problems/")
    quiz = html(client, "/quiz/")
    quiz = html(client, "/quiz/basics/")
    assert "/problems/basics/lists/" in problems
    assert "/quiz/basics/lists/" not in quiz  # lists has a problem, no questions
    assert "/quiz/basics/quizzes-only/" in quiz
    assert "/problems/basics/quizzes-only/" not in problems


def test_grid_with_no_topics_is_an_empty_state_not_a_404(db, client):
    page = html(client, "/quiz/")
    assert "Nothing here yet" in page
    assert "data-topic-item" not in page


def test_grid_seo_and_breadcrumbs(world, client):
    page = html(client, "/problems/")
    assert canonical(page) == "/problems/"
    assert "Problems" in title(page)
    ld = json.loads(re.search(r'ld\+json">(.*?)</script>', page, re.S).group(1))
    names = [i["name"] for i in ld["itemListElement"]]
    assert names == ["Practice", "Problems"]
    assert 'aria-label="Breadcrumb"' in page


# ── problems topic pages ──────────────────────────────────────────────────


def test_problem_topic_is_one_page_and_old_page_urls_redirect(world, client):
    page = html(client, "/problems/basics/strings/")
    assert page.count("data-row") == 27
    assert 'aria-label="Pages"' not in page
    assert "data-problem-filter" in page
    for old in ("page/2", "page/3"):
        r = get(client, f"/problems/basics/strings/{old}/")
        assert r.status_code == HTTPStatus.MOVED_PERMANENTLY
        assert r["Location"] == "/problems/basics/strings/"
    for bad in ("page/1", "page/0"):
        assert get(client, f"/problems/basics/strings/{bad}/").status_code == 404


def test_rows_link_to_the_existing_detail_page(world, client):
    page = html(client, "/problems/basics/strings/")
    hrefs = re.findall(r'<a href="(/problems/[^"]+)"\s+class="pv-row', page)
    assert len(hrefs) == 27
    assert all(re.fullmatch(r"/problems/[a-z0-9-]+/", h) for h in hrefs)
    assert not any(h.count("/") > 3 for h in hrefs)


def test_row_has_number_dot_title_and_difficulty_pill(world, client):
    page = html(client, "/problems/basics/strings/")
    assert "data-dot" in page
    assert 'aria-label="Not solved yet"' in page
    assert "badge badge-ok" in page  # easy
    assert ">Easy</span>" in page
    assert "Next unsolved →" in page


def test_empty_difficulty_is_a_dashed_dash_with_a_label(world, client):
    page = html(client, "/problems/basics/lists/")
    assert "pv-badge-none" in page
    assert 'aria-label="No difficulty set"' in page
    assert "badge-ok" not in page
    assert "badge-warn" not in page


def test_next_unsolved_knows_every_problem_of_the_topic(world, client):
    page = html(client, "/problems/basics/strings/")
    assert page.count("data-problem-href") == 27


def test_single_page_topic_has_no_pager(world, client):
    page = html(client, "/problems/algo/search/")
    assert 'aria-label="Pages"' not in page
    assert 'rel="next"' not in page


# ── quiz topic pages ──────────────────────────────────────────────────────


def test_quiz_pages_play_four_questions_in_place(world, client, monkeypatch):
    monkeypatch.setitem(practice.PAGE_SIZE, "quiz", 4)
    p1 = html(client, "/quiz/basics/strings/")
    assert p1.count("data-qitem") == 4
    assert "drill-quiz.js" in p1
    assert 'data-correct="1"' in p1
    p3 = html(client, "/quiz/basics/strings/page/3/")
    assert p3.count("data-qitem") == 1
    assert get(client, "/quiz/basics/strings/page/4/").status_code == 404


def test_quiz_questions_are_grouped_under_their_quiz_title(world, client, monkeypatch):
    monkeypatch.setitem(practice.PAGE_SIZE, "quiz", 4)
    p1 = html(client, "/quiz/basics/strings/")
    p2 = html(client, "/quiz/basics/strings/page/2/")
    assert re.findall(r"<h2[^>]*>(.*?)</h2>", p1) == ["More Strings"]
    assert re.findall(r"<h2[^>]*>(.*?)</h2>", p2) == ["String Basics"]


def test_a_question_has_no_url_of_its_own(world, client):
    page = html(client, "/quiz/basics/strings/")
    assert "/question-bank/" not in page
    assert not re.search(r'href="[^"]*#(mcq|tf)-', page)


# ── never mixed ───────────────────────────────────────────────────────────


def test_no_screen_shows_more_than_one_kind(world, client):
    problems = html(client, "/problems/basics/strings/")
    quiz = html(client, "/quiz/basics/strings/")
    assert "data-qitem" not in problems
    assert "data-row" not in quiz
    for page in (problems, quiz):
        assert 'aria-label="Sections"' not in page  # the old cross-kind tab bar


# ── 404s ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "url",
    [
        "/quiz/basics/lists/",  # subject has a problem but no question
        "/problems/basics/quizzes-only/",  # ... and the other way round
        "/problems/basics/empty/",
        "/quiz/basics/empty/",
        "/problems/basics/puzzles-only/",
        "/quiz/basics/formatting/",  # depth 3: rolled up, no page of its own
        "/problems/nope/strings/",
        "/problems/basics/nope/",
        "/quiz/basics/strings/page/1/",
    ],
)
def test_empty_kind_or_unknown_subject_is_404(world, client, url):
    assert get(client, url).status_code == HTTPStatus.NOT_FOUND


# ── legacy routes keep working, ahead of the topic routes ─────────────────


@pytest.mark.parametrize(
    "url",
    [
        "/problems/difficulty/easy/",
        "/problems/subject/basics/strings/",
        "/problems/index.json",
    ],
)
def test_legacy_problem_landing_routes_still_resolve(world, client, url):
    assert get(client, url).status_code == HTTPStatus.OK


# ── cost ──────────────────────────────────────────────────────────────────


def test_topic_page_query_count_is_flat(world, client):
    client.get("/quiz/basics/strings/")  # warm caches
    with CaptureQueriesContext(connection) as small:
        client.get("/problems/algo/search/")
    with CaptureQueriesContext(connection) as big:
        client.get("/problems/basics/strings/")
    assert len(big) <= len(small) + 1


# ── /practice/ home ───────────────────────────────────────────────────────


def test_home_has_exactly_two_doors_with_at_most_five_chips(world, client):
    page = html(client, "/practice/")
    assert page.count('aria-labelledby="door-') == 2
    assert 'id="door-problems"' in page
    assert 'id="door-quiz"' in page
    chips = re.findall(r'class="badge min-h-11[^"]*">', page)
    assert 0 < len(chips) <= 10
    for door in ("problems", "quiz"):
        block = page.split(f'id="door-{door}"')[1].split("</section>")[0]
        assert len(re.findall(r'class="badge min-h-11', block)) <= 5
        assert f'href="/{door}/"' in block
    assert "All 3 topics →" in page


def test_home_door_chips_link_straight_to_topics(world, client):
    page = html(client, "/practice/")
    assert 'href="/problems/basics/strings/"' in page
    assert 'href="/quiz/basics/quizzes-only/"' in page


def test_home_continue_strip_is_hidden_until_the_browser_fills_it(world, client):
    page = html(client, "/practice/")
    strip = re.search(r"<section[^>]*data-continue[^>]*>", page).group(0)
    assert " hidden" in strip
    assert "data-continue-list" in page
    assert page.count("data-topic-href") == 6  # 3 problem + 3 quiz topics
    assert "practice-nav.js" in page


def test_home_works_with_no_content_at_all(db, client):
    page = html(client, "/practice/")
    assert page.count('aria-labelledby="door-') == 2
    assert "All 0 topics →" in page


def test_home_is_a_django_route_not_the_wagtail_hub(world, client):
    page = html(client, "/practice/")
    assert "Pick one way to practise" in page
    assert canonical(page) == "/practice/"


def test_legacy_problem_index_json_survives_an_empty_difficulty(world, client):
    data = json.loads(client.get("/problems/index.json").content)
    assert data["v"] == 1


def test_quiz_pager_links_are_named_by_aria_label_not_a_bare_page_word(
    world,
    client,
    monkeypatch,
):
    monkeypatch.setitem(practice.PAGE_SIZE, "quiz", 4)
    page = html(client, "/quiz/basics/strings/")
    assert 'aria-label="Page 2"' in page
    assert 'aria-current="page"' in page
    # utility/check_export.py rejects a link whose whole text is "Page"
    assert not re.search(r">\s*page\s*<", page, re.I)
