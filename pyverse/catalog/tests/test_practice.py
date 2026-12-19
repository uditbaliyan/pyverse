"""Practice helpers: counts, topics, doors, pages, guard (patch 1)."""

import pytest
from django.core.management import call_command
from django.db import connection
from django.http import Http404
from django.test.utils import CaptureQueriesContext

from pyverse.catalog import practice
from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import Subject
from pyverse.catalog.tests.practice_world import build_world
from pyverse.catalog.tests.practice_world import make_problems
from pyverse.coding.models import CodingProblem

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    return build_world()


def by_path(found):
    return {t.slug_path: t.count for t in found}


# ── counts ────────────────────────────────────────────────────────────────


def test_counts_per_kind_and_subject_roll_up_to_depth_two(world):
    assert by_path(practice.topics(practice.PROBLEMS)) == {
        "basics/strings": 25 + 2,  # formatting (depth 3) rolled into strings
        "basics/lists": 1,
        "algo/search": 3,
    }
    assert by_path(practice.topics(practice.QUIZ)) == {
        "basics/strings": 9,
        "basics/quizzes-only": 6,
        "algo/search": 2,
    }


def test_counts_are_one_grouped_query_on_the_index(world):
    with CaptureQueriesContext(connection) as ctx:
        practice.counts()
    index_queries = [
        q for q in ctx.captured_queries if "catalog_contentitem" in q["sql"]
    ]
    assert len(index_queries) == 1
    assert "GROUP BY" in index_queries[0]["sql"]


def test_retired_items_and_puzzles_are_not_counted(world):
    ContentItem.objects.filter(uid__startswith="problem:lst").update(status="retired")
    assert "basics/lists" not in by_path(practice.topics(practice.PROBLEMS))
    everything = sum(t.count for k in practice.KINDS for t in practice.topics(k))
    assert (
        everything
        == ContentItem.objects.filter(
            status="published",
            kind__in=["problem", "mcq", "tf"],
        ).count()
    )


def test_quiz_kind_map_includes_every_question_kind(world):
    row = ContentItem.objects.filter(kind="mcq", subject=world["search"]).first()
    ContentItem.objects.filter(pk=row.pk).update(kind="trace")
    assert by_path(practice.topics(practice.QUIZ))["algo/search"] == 2  # noqa: PLR2004
    assert set(practice.ITEM_KINDS[practice.QUIZ]) == {
        "mcq",
        "tf",
        "output",
        "trace",
        "quiz",
    }
    assert practice.ITEM_KINDS[practice.PROBLEMS] == ("problem",)


# ── topics / grid ─────────────────────────────────────────────────────────


def test_empty_subjects_are_never_listed(world):
    listed = {t.slug_path for k in practice.KINDS for t in practice.topics(k)}
    assert not listed & {"basics/empty", "basics/puzzles-only", "basics/formatting"}


def test_areas_group_topics_in_authored_order(world):
    grouped = practice.areas(practice.PROBLEMS)
    assert [a.title for a in grouped] == ["Basics", "Algorithms"]
    assert [t.title for t in grouped[0].topics] == ["Strings", "Lists"]
    assert grouped[0].count == 28  # noqa: PLR2004


def test_an_area_with_no_items_of_the_kind_is_not_listed(world):
    Subject.add_root(title="Ghost", slug="ghost", order=9)
    assert "Ghost" not in [a.title for a in practice.areas(practice.QUIZ)]


# ── doors ─────────────────────────────────────────────────────────────────


def test_home_has_exactly_two_doors_even_with_no_content(db):
    doors = practice.doors()
    assert [d["kind"] for d in doors] == ["problems", "quiz"]
    assert all(d["count"] == 0 and d["chips"] == [] for d in doors)


def test_doors_carry_at_most_five_chips_biggest_first(world):
    basics = Subject.objects.get(slug="basics")
    for i in range(7):
        sub = basics.add_child(title=f"Extra {i}", slug=f"extra-{i}")
        practice_world_problem(sub, i)
    problems, quiz = practice.doors()
    assert len(problems["chips"]) == practice.CHIP_LIMIT
    assert problems["chips"][0].slug_path == "basics/strings"
    counts = [c.count for c in problems["chips"]]
    assert counts == sorted(counts, reverse=True)
    assert problems["topic_count"] == 3 + 7
    # Quiz chips are subjects (areas), never topics: 317 topics do not fit a card.
    assert [c.slug for c in quiz["chips"]] == ["basics", "algo"]
    assert [c.url() for c in quiz["chips"]] == ["/quiz/basics/", "/quiz/algo/"]
    assert (quiz["index_count"], quiz["index_noun"]) == (2, "subject")
    assert (problems["index_count"], problems["index_noun"]) == (10, "topic")
    assert problems["unit"] == "38 problems"


def test_find_area_and_quiz_trail(world):
    area = practice.find_area("quiz", "basics")
    assert [t.title for t in area.topics] == ["Strings", "Quizzes only"]
    assert area.url() == "/quiz/basics/"
    with pytest.raises(Http404):
        practice.find_area("quiz", "nope")
    topic = practice.find_topic("quiz", "basics", "strings")
    assert [label for label, _ in practice.trail("quiz", topic)] == [
        "Practice", "Quiz", "Basics", "Strings",
    ]  # fmt: skip
    # Problems stay Practice / Problems / Topic: no area page to link to.
    topic = practice.find_topic("problems", "basics", "strings")
    assert [label for label, _ in practice.trail("problems", topic)] == [
        "Practice", "Problems", "Strings",
    ]  # fmt: skip


def test_sitemap_lists_quiz_subject_pages_but_not_problem_areas(world):
    paths = [p for p, _ in practice.sitemap_entries()]
    assert "/quiz/basics/" in paths
    assert "/quiz/algo/" in paths
    assert "/problems/basics/" not in paths


def practice_world_problem(subject, i):
    make_problems(subject, 1, f"extra{i}")
    call_command("rebuild_content_index")


# ── pages ─────────────────────────────────────────────────────────────────


def test_problem_topic_is_one_unpaged_page_with_every_row(world):
    p1 = practice.page_of("problems", "basics", "strings", 1)
    assert (p1.pages, p1.total) == (1, 27)
    assert len(p1.rows) == 27  # noqa: PLR2004
    assert [r["number"] for r in p1.rows] == list(range(1, 28))
    assert p1.prev_url == ""
    assert p1.next_url == ""
    assert len(p1.slugs) == 27  # noqa: PLR2004
    with pytest.raises(Http404):
        practice.page_of("problems", "basics", "strings", 2)


def test_problem_rows_link_to_the_existing_detail_page(world):
    row = practice.page_of("problems", "basics", "strings", 1).rows[0]
    assert row["url"] == f"/problems/{row['slug']}/"


def test_missing_difficulty_is_empty_not_invented(world):
    (row,) = practice.page_of("problems", "basics", "lists", 1).rows
    assert row["difficulty"] == ""
    assert row["difficulty_label"] == ""


def test_quiz_pages_default_to_a_dozen_questions(world):
    size = practice.PAGE_SIZE["quiz"]
    assert 10 <= size <= 15  # noqa: PLR2004
    assert practice.page_of("quiz", "basics", "strings", 1).pages == 1


def test_quiz_pages_are_grouped_by_quiz_title(world, monkeypatch):
    monkeypatch.setitem(practice.PAGE_SIZE, "quiz", 4)
    p1 = practice.page_of("quiz", "basics", "strings", 1)
    assert (p1.pages, p1.total) == (3, 9)
    assert len(p1.rows) == practice.PAGE_SIZE["quiz"] == 4  # noqa: PLR2004
    assert [r["number"] for r in p1.rows] == [1, 2, 3, 4]
    assert all(r["question"] is not None for r in p1.rows)
    # Questions are ranked by quiz slug: "more-strings" (4) then "string-basics" (5).
    assert [g["title"] for g in p1.groups] == ["More Strings"]
    p2 = practice.page_of("quiz", "basics", "strings", 2)
    assert [g["title"] for g in p2.groups] == ["String Basics"]
    p3 = practice.page_of("quiz", "basics", "strings", 3)
    assert len(p3.rows) == 1


def test_a_page_never_mixes_kinds(world):
    problems = practice.page_of("problems", "basics", "strings", 1)
    quiz = practice.page_of("quiz", "basics", "strings", 1)
    assert not problems.groups
    assert all(r["question"].pk for r in quiz.rows)
    assert not any("slug" in r for r in quiz.rows)


@pytest.mark.parametrize(
    ("kind", "area", "subject", "number"),
    [
        ("problems", "basics", "strings", 4),  # past the end
        ("problems", "basics", "strings", 0),
        ("quiz", "basics", "strings", 4),
        ("quiz", "basics", "lists", 1),  # subject has no quiz items
        ("problems", "basics", "quizzes-only", 1),  # ... and no problems
        ("problems", "basics", "empty", 1),
        ("problems", "basics", "puzzles-only", 1),
        ("quiz", "basics", "formatting", 1),  # depth 3 has no page of its own
        ("problems", "nope", "strings", 1),
    ],
)
def test_empty_or_unknown_topics_and_pages_are_404(world, kind, area, subject, number):
    with pytest.raises(Http404):
        practice.page_of(kind, area, subject, number)


def test_page_of_does_a_constant_number_of_queries(world):
    practice.page_of("quiz", "basics", "strings", 1)  # warm the content-type cache
    with CaptureQueriesContext(connection) as ctx:
        practice.page_of("quiz", "basics", "strings", 1)
    assert len(ctx.captured_queries) <= 7  # noqa: PLR2004


# ── breadcrumbs, seo, sitemap ─────────────────────────────────────────────


def test_trail_is_practice_kind_topic(world):
    topic = practice.find_topic("problems", "basics", "strings")
    assert practice.trail("problems", topic) == [
        ("Practice", "/practice/"),
        ("Problems", "/problems/"),
        ("Strings", "/problems/basics/strings/"),
    ]


def test_seo_titles_carry_the_page_number(world):
    topic = practice.find_topic("quiz", "basics", "strings")
    assert "Page" not in practice.seo_for("quiz", topic, 1)[0]
    assert practice.seo_for("quiz", topic, 2)[0].endswith("(Page 2)")


def test_sitemap_lists_every_page_once_and_no_empty_topic(world, monkeypatch):
    monkeypatch.setitem(practice.PAGE_SIZE, "quiz", 4)
    paths = [p for p, _ in practice.sitemap_entries()]
    assert len(paths) == len(set(paths))
    assert {"/practice/", "/problems/", "/quiz/"} <= set(paths)
    assert not [p for p in paths if p.startswith("/problems/") and "/page/" in p]
    assert "/quiz/basics/strings/page/3/" in paths
    assert not [p for p in paths if "empty" in p or "puzzles-only" in p]
    assert "/problems/basics/strings/page/1/" not in paths


# ── guard ─────────────────────────────────────────────────────────────────


def test_clean_world_has_no_slug_errors(world):
    assert practice.check_slugs() == []


def test_problem_slug_equal_to_an_area_slug_is_reported(world):

    CodingProblem.objects.create(title="Clash", slug="algo", subject=world["search"])
    call_command("rebuild_content_index")
    assert any("equals area slug 'algo'" in e for e in practice.check_slugs())


@pytest.mark.parametrize("slug", ["page", "difficulty", "pattern", "list", "subject"])
def test_reserved_area_slugs_are_reported(db, slug):
    Subject.add_root(title="X", slug=slug)
    assert any(f"{slug!r} is reserved" in e for e in practice.check_slugs())


def test_item_filed_on_an_area_is_reported_and_not_counted(world):

    CodingProblem.objects.create(title="Loose", slug="loose", subject=world["basics"])
    call_command("rebuild_content_index")
    assert any("filed on an area" in e for e in practice.check_slugs())
    assert sum(t.count for t in practice.topics("problems")) == 31  # noqa: PLR2004
