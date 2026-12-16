"""Practice in the primary nav: one tone, one active section (patch 4)."""

import pytest
from django.core.management import call_command
from django.test import RequestFactory
from wagtail.models import Site

from pyverse.home.context_processors import _SECTION_TONES
from pyverse.home.context_processors import section_tone
from pyverse.home.context_processors import site_nav
from pyverse.home.models import NavItem
from pyverse.home.models import SiteSettings


@pytest.mark.parametrize(
    "url",
    ["/practice/", "/problems/", "/quiz/", "/practice/sheets/", "/sheets/"],
)
def test_practice_problems_and_quiz_share_tone_two(url):
    assert section_tone(url) == 2  # noqa: PLR2004


def test_tone_table_has_one_entry_per_prefix():
    prefixes = [p for p, _ in _SECTION_TONES]
    assert len(prefixes) == len(set(prefixes))
    assert dict(_SECTION_TONES)["/quiz"] == dict(_SECTION_TONES)["/practice"]


@pytest.fixture
def nav_rows(db):
    call_command("apply_navigation")
    return SiteSettings.for_site(Site.objects.get(is_default_site=True))


def active(path):
    request = RequestFactory().get(path)
    items = site_nav(request)["site_nav"]["items"]
    return [i["label"] for i in items if i["active"]]


@pytest.mark.parametrize(
    "path",
    [
        "/practice/",
        "/problems/",
        "/problems/basics/strings/",
        "/problems/basics/strings/page/2/",
        "/problems/two-sum/",
        "/quiz/",
        "/quiz/basics/strings/",
    ],
)
def test_practice_is_the_active_section_for_all_three_trees(nav_rows, path):
    assert active(path) == ["Practice"]


@pytest.mark.parametrize(
    "path",
    ["/sheets/", "/problems/list/blind-75/"],
)
def test_sheets_is_its_own_section_not_part_of_practice(nav_rows, path):
    assert active(path) == ["Sheets"]


def test_notebooks_and_their_lab_stay_in_practice(nav_rows):
    assert active("/notebooks/") == ["Practice"]
    assert active("/notebooks/lab/") == ["Practice"]
    assert active("/notebooks/arrays-strings/fizz-buzz/") == ["Practice"]


def test_other_sections_do_not_mark_practice_active(nav_rows):
    assert active("/learn/") == ["Courses"]
    assert active("/python/") == ["Blog"]
    assert "Practice" not in active("/playground/python/")


def test_nav_has_no_question_bank_or_problems_item(nav_rows):
    labels = [r.label for r in NavItem.objects.filter(settings=nav_rows)]
    assert labels == ["Courses", "Practice", "Sheets", "Playground", "Blog"]
