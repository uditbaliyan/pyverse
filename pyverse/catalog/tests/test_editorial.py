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


def _set_approaches(problem, *approaches):
    problem.editorial_approaches = json.dumps(
        [{"type": "approach", "value": value} for value in approaches],
    )
    problem.save()


def _approach(**overrides):
    return {
        "name": "Approach",
        "description": "<p>Idea.</p>",
        "time_complexity": "O(n)",
        "space_complexity": "O(1)",
        "is_optimal": False,
        **overrides,
    }


def test_pythonic_version_and_notes_are_rendered(problem, client):
    _set_approaches(
        problem,
        _approach(
            code="def two_sum(a, b):\n    return [i for i in range(len(a))]\n",
            pythonic_code="def two_sum(a, b):\n    return list(enumerate(a))\n",
            pythonic="<p><code>enumerate</code> hands back the index too.</p>",
        ),
    )
    html = client.get("/problems/str-00/editorial/").content.decode()
    assert "Plain Python" in html
    assert "Pythonic version" in html
    assert "Pythonic notes" in html
    assert "hands back the index too" in html


def test_no_pythonic_panels_without_pythonic_fields(problem, client):
    html = client.get("/problems/str-00/editorial/").content.decode()
    assert "Pythonic version" not in html
    assert "Pythonic notes" not in html
    assert "Plain Python" not in html  # a lone code block needs no label


def test_optimal_approach_without_code_shows_the_reference_once(problem, client):
    _set_approaches(problem, _approach(is_optimal=True))
    html = client.get("/problems/str-00/editorial/").content.decode()
    assert "Reference solution &middot; traced below" in html
    assert html.count("seen[n]") == 1  # shown in the approach, not repeated below
    assert 'id="ed-solution"' not in html


def test_reference_is_labelled_on_the_approach_that_matches_it(problem, client):
    _set_approaches(
        problem,
        _approach(name="Simple", code=SOLUTION),
        _approach(
            name="Fast",
            is_optimal=True,
            code="def two_sum(a, b):\n    return []\n",
        ),
    )
    html = client.get("/problems/str-00/editorial/").content.decode()
    assert html.count("Reference solution &middot; traced below") == 1
    assert html.count("seen[n]") == 1
