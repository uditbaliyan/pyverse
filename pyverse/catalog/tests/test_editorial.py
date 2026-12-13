"""``/problems/<slug>/editorial/``: the separate editorial page with its own tracer."""

from __future__ import annotations

import json
from http import HTTPStatus

import pytest

from wagtail.models import Site

from pyverse.catalog.tests.practice_world import build_world
from pyverse.coding.models import CodingProblem
from pyverse.topics.models import PracticeHubPage

SOLUTION = (
    "def two_sum(nums, target):\n"
    "    seen = {}\n"
    "    for i, n in enumerate(nums):\n"
    "        if target - n in seen:\n"
    "            return [seen[target - n], i]\n"
    "        seen[n] = i\n"
)


def _cases():
    return json.dumps(
        [
            {
                "type": "test_case",
                "value": {
                    "input": "[2, 7, 11, 15], 9",
                    "expected_output": "[0, 1]",
                    "is_hidden": False,
                },
            },
            {
                "type": "test_case",
                "value": {
                    "input": "[SECRET], 6",
                    "expected_output": "[0, 1]",
                    "is_hidden": True,
                },
            },
        ],
    )


def _world():
    build_world()
    root = Site.objects.get(is_default_site=True).root_page
    root.add_child(instance=PracticeHubPage(title="Practice", slug="practice-hub"))


@pytest.fixture
def problem(db):
    _world()
    p = CodingProblem.objects.get(slug="str-00")
    p.function_name = "two_sum"
    p.function_signature = "(nums, target)"
    p.solution_code = SOLUTION
    p.test_cases = _cases()
    p.editorial_approaches = json.dumps(
        [
            {
                "type": "approach",
                "value": {
                    "name": "Hash map, one pass",
                    "description": "<p>Remember what you have seen.</p>",
                    "time_complexity": "O(n)",
                    "space_complexity": "O(n)",
                    "is_optimal": True,
                    "code": "def solve(a):\n    return sorted(a)\n",
                },
            },
        ],
    )
    p.save()
    return p


def test_editorial_page_shows_approach_code_and_complexity(problem, client):
    response = client.get("/problems/str-00/editorial/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert "Hash map, one pass" in html
    assert "OPTIMAL" in html
    assert "time O(n)" in html
    assert "tok-" in html  # the code is syntax highlighted at build time
    assert 'rel="canonical" href="' in html
    assert "/problems/str-00/editorial/" in html.split('rel="canonical"')[1][:200]


def test_editorial_has_the_tracer_in_ref_only_mode(problem, client):
    html = client.get("/problems/str-00/editorial/").content.decode()
    assert "data-ref-only" in html
    assert 'id="trace-case-select"' in html
    assert 'id="pyverse-trace-reference"' in html
    assert "js/problem-trace.js" in html
    assert 'id="trace-src-mine"' not in html  # no learner code here


def test_editorial_never_offers_a_hidden_case_to_trace(problem, client):
    html = client.get("/problems/str-00/editorial/").content.decode()
    options = html.split('id="trace-case-select"')[1].split("</select>")[0]
    assert "[2, 7, 11, 15], 9" in options
    assert "SECRET" not in options


def test_problem_page_links_to_editorial_and_highlights_the_solution(problem, client):
    html = client.get("/problems/str-00/").content.decode()
    assert "/problems/str-00/editorial/" in html
    assert '<pre class="sol-block code-block">' in html
    assert "tok-" in html


def test_problem_without_an_editorial_or_solution_has_no_page(db, client):
    _world()
    assert client.get("/problems/str-01/editorial/").status_code == HTTPStatus.NOT_FOUND


def test_editorial_is_in_the_sitemap_only_when_there_is_one(problem, client):
    xml = client.get("/sitemap.xml").content.decode()
    assert "/problems/str-00/editorial/" in xml
    assert "/problems/str-01/editorial/" not in xml
