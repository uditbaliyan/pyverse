"""Practice in sitemap.xml and the static export crawl (patch 2/3)."""

import re
from http import HTTPStatus

import pytest
from wagtail.models import Site

from pyverse.catalog.tests.practice_world import build_world
from pyverse.crawl import crawl
from pyverse.topics.models import PracticeHubPage

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    # problem_detail needs a live PracticeHubPage (kept in the CMS: only its URL
    # is taken over by the new Practice home).
    root = Site.objects.get(is_default_site=True).root_page
    root.add_child(instance=PracticeHubPage(title="Practice", slug="practice"))
    return build_world()


def locs(client):
    response = client.get("/sitemap.xml")
    assert response.status_code == HTTPStatus.OK
    return [
        re.sub(r"^https?://[^/]+", "", m)
        for m in re.findall(r"<loc>(.*?)</loc>", response.content.decode())
    ]


def test_sitemap_contains_every_new_page_exactly_once(world, client):
    found = locs(client)
    expected = {
        "/practice/",
        "/problems/",
        "/quiz/",
        "/problems/basics/strings/",
        "/problems/basics/strings/page/2/",
        "/problems/basics/strings/page/3/",
        "/problems/basics/lists/",
        "/problems/algo/search/",
        "/quiz/basics/strings/",
        "/quiz/basics/strings/page/3/",
        "/quiz/basics/quizzes-only/",
        "/quiz/algo/search/",
    }
    assert expected <= set(found)
    for url in expected:
        assert found.count(url) == 1, url


def test_sitemap_has_no_duplicate_locations(world, client):
    found = locs(client)
    assert len(found) == len(set(found))


def test_sitemap_lists_no_empty_or_missing_page(world, client):
    found = locs(client)
    # (the retired /question-bank/ tree is still listed until the redirects patch)
    new = [u for u in found if not u.startswith("/question-bank/")]
    assert not [u for u in new if "/empty/" in u or "puzzles-only" in u]
    assert "/problems/basics/strings/page/4/" not in found
    assert "/problems/basics/strings/page/1/" not in found


def test_every_sitemap_url_of_the_practice_trees_renders(world, client):
    for url in locs(client):
        if (
            url.startswith(("/practice/", "/problems/", "/quiz/"))
            and "index.json" not in url
        ):
            assert client.get(url).status_code == HTTPStatus.OK, url


def test_crawl_from_practice_alone_reaches_every_topic_page_with_no_404(
    world,
    settings,
):
    settings.SHOW_ACCOUNT_LINKS = False  # as under config.settings.distill
    result = crawl(["practice/"])
    assert result.errors == [], result.errors
    for key in (
        "problems/",
        "quiz/",
        "problems/basics/strings/",
        "problems/basics/strings/page/3/",
        "quiz/basics/strings/",
        "quiz/basics/strings/page/3/",
        "quiz/basics/quizzes-only/",
        "problems/algo/search/",
    ):
        assert key in result.pages, key


def test_crawl_reaches_a_problem_in_three_clicks_and_a_quiz_in_two(world, settings):
    settings.SHOW_ACCOUNT_LINKS = False
    result = crawl(["practice/"])
    depth = {"practice/": 0}
    pending = ["practice/"]
    while pending:  # breadth-first over who-was-found-from-whom
        parent = pending.pop(0)
        for key, origin in result.found_from.items():
            if origin == parent and key not in depth:
                depth[key] = depth[parent] + 1
                pending.append(key)
    assert depth["problems/basics/strings/"] <= 2  # noqa: PLR2004
    assert depth["quiz/basics/strings/"] <= 2  # noqa: PLR2004
    assert depth["problems/str-00/"] <= 3  # noqa: PLR2004
