# ruff: noqa: PLR2004
"""The retired Question Bank URL space: every old URL 301s to its new home."""

import re
from http import HTTPStatus
from pathlib import Path

import pytest
from django.core.management import call_command

from pyverse.catalog import legacy_urls
from pyverse.catalog import redirects as rd

ROOT = Path(__file__).parents[3]
OLD_URLS = (
    (ROOT / "docs/restructure/baseline/legacy-practice-urls.txt").read_text().split()
)
ITEMS = ROOT / "content" / "items"


def target(url):
    return rd.table().get(url)


def test_the_fixture_is_the_old_export_set():
    assert len(OLD_URLS) == 54
    assert all(
        u.startswith(("/question-bank/", "/problems/subject/")) for u in OLD_URLS
    )


@pytest.mark.parametrize("url", OLD_URLS)
def test_every_old_url_is_in_the_table(url):
    assert target(url), f"{url} would 404"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("/question-bank/", "/practice/"),
        ("/question-bank/dsa/", "/practice/"),
        (
            "/question-bank/dsa/arrays-and-hashing/problems/",
            "/problems/dsa/arrays-and-hashing/",
        ),
        (
            "/question-bank/dsa/arrays-and-hashing/problems/page/2/",
            "/problems/dsa/arrays-and-hashing/",
        ),
        # has quiz items -> Quiz; no quiz items -> Problems; puzzles only -> Drills
        ("/question-bank/dsa/arrays-and-hashing/", "/quiz/dsa/arrays-and-hashing/"),
        ("/question-bank/python-basics/warm-up/", "/quiz/python-basics/warm-up/"),
        ("/question-bank/dsa/stack/", "/problems/dsa/stack/"),
        ("/question-bank/python-basics/control-flow/", "/drills/"),
        ("/question-bank/python-basics/control-flow/puzzles/", "/drills/"),
        (
            "/question-bank/python-basics/language-basics/",
            "/quiz/python-basics/language-basics/",
        ),
        ("/problems/subject/dsa/", "/problems/"),
        ("/problems/subject/dsa/stack/", "/problems/dsa/stack/"),
        (
            "/problems/subject/python-basics/strings/",
            "/problems/python-basics/strings/",
        ),
    ],
)
def test_expected_301_targets(old, new):
    assert target(old) == new


@pytest.mark.django_db
def test_old_urls_answer_301_with_a_location(client):
    for url in (
        "/question-bank/",
        "/question-bank/dsa/stack/problems/",
        "/problems/subject/dsa/stack/",
    ):
        response = client.get(url)
        assert response.status_code == HTTPStatus.MOVED_PERMANENTLY
        assert response["Location"] == target(url)


def test_no_target_is_a_dead_end_or_a_chain():
    counts = legacy_urls.read_counts(ITEMS)
    topics = {
        (kind, path)
        for path, c in counts.items()
        if "/" in path
        for kind, key in (("problems", "problems"), ("quiz", "questions"))
        if c[key]
    }
    sources = set(rd.table())
    for old, new in legacy_urls.legacy_rules(counts):
        assert new not in sources, f"{old} -> {new} is a chain"
        match = re.fullmatch(r"/(problems|quiz)/([^/]+/[^/]+)/", new)
        if match:
            assert (match.group(1), match.group(2)) in topics, (
                f"{old} -> {new} is empty"
            )
        else:
            assert new in {"/practice/", "/problems/", "/drills/"}, new


def test_generated_table_is_current():
    call_command("generate_redirects", "--check")


@pytest.mark.django_db
def test_retired_urls_are_not_exported_as_pages():
    from pyverse.catalog import problems as pb  # noqa: PLC0415

    assert not any(p.startswith("/problems/subject/") for p in pb.landing_paths())
