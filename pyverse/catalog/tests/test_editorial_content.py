"""The committed editorials (``content/items/problems``): runnable, idiomatic, honest.

Every approach shown on an editorial page is code a learner will copy. These
tests hold all of it to one standard:

* each approach has code, and the code passes the problem's own test cases;
* the code is free of the habits ``pythonic.smells_in`` flags;
* a reference solution that is deliberately plain gets an idiomatic
  ``pythonic_code`` beside it;
* every ``<code>`` name in a Pythonic note really occurs in the code it
  describes, so the note cannot drift away from what is on the page.
"""

from __future__ import annotations

import tomllib
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

import pytest

from pyverse.ai_content.verify import verify
from pyverse.catalog.contentfiles.files import CONTENT_ROOT
from pyverse.catalog.contentfiles.pythonic import smells_in
from pyverse.catalog.contentfiles.pythonic import unknown_names_in_notes

MIN_PROBLEMS = 250
MIN_SNIPPETS = 400
PROBLEM_FILES = sorted((CONTENT_ROOT / "items" / "problems").glob("*.toml"))
ALLOWED_TAGS = {"p", "code", "strong", "em", "ul", "ol", "li"}


def _problems() -> list[dict]:
    return [tomllib.loads(path.read_text(encoding="utf-8")) for path in PROBLEM_FILES]


PROBLEMS = [p for p in _problems() if p.get("approaches")]


def _norm(code: str) -> str:
    return code.strip("\n")


def _shown_code(problem: dict, approach: dict) -> str:
    """What the page shows for ``approach`` (the reference when it has no code)."""
    code = _norm(approach.get("code", ""))
    if not code and approach.get("is_optimal"):
        return _norm(problem["solution_code"])
    return code


def _is_reference(problem: dict, approach: dict) -> bool:
    return _shown_code(problem, approach) == _norm(problem["solution_code"])


def test_the_content_is_there():
    assert len(PROBLEMS) > MIN_PROBLEMS


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_every_approach_has_code(problem):
    for approach in problem["approaches"]:
        assert _shown_code(problem, approach), (
            f"{problem['slug']}: approach {approach['name']!r} shows no code"
        )


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_exactly_one_approach_is_optimal(problem):
    optimal = [a for a in problem["approaches"] if a.get("is_optimal")]
    assert len(optimal) == 1


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_editorial_code_is_idiomatic(problem):
    for approach in problem["approaches"]:
        for key in ("code", "pythonic_code"):
            code = approach.get(key, "")
            if not code or _is_reference(problem, {"code": code}):
                continue  # the reference solution is plain on purpose; see below
            smells = smells_in(code)
            assert not smells, f"{problem['slug']} {approach['name']} {key}: {smells}"


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_a_plain_reference_has_an_idiomatic_twin(problem):
    """A reference with a smell must show its Pythonic rewrite on the same page."""
    if not smells_in(problem["solution_code"]):
        return
    twins = [
        a
        for a in problem["approaches"]
        if _is_reference(problem, a) and a.get("pythonic_code")
    ]
    assert twins, f"{problem['slug']}: reference has smells and no pythonic_code"


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_every_problem_teaches_something_pythonic(problem):
    assert any(a.get("pythonic") for a in problem["approaches"])


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_pythonic_notes_name_only_what_the_code_contains(problem):
    for approach in problem["approaches"]:
        notes = approach.get("pythonic", "")
        if not notes:
            continue
        shown = _shown_code(problem, approach)
        missing = unknown_names_in_notes(
            notes,
            shown,
            approach.get("pythonic_code", ""),
        )
        assert not missing, f"{problem['slug']} {approach['name']}: {missing}"


class _Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack: list[str] = []
        self.problems: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.problems.append(f"unexpected <{tag}>")
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            self.problems.append(f"unbalanced </{tag}>")


@pytest.mark.parametrize("problem", PROBLEMS, ids=lambda p: p["slug"])
def test_editorial_html_is_well_formed(problem):
    for approach in problem["approaches"]:
        assert approach["description"].startswith("<p>")
        for key in ("description", "pythonic"):
            text = approach.get(key, "")
            parser = _Tags()
            parser.feed(text)
            where = f"{problem['slug']} {approach['name']} {key}"
            assert not parser.problems, f"{where}: {parser.problems}"
            assert not parser.stack, f"{where}: unclosed {parser.stack}"


def _check_snippet(args) -> str | None:
    problem, label, code, cases = args
    result = verify(
        function_name=problem["function_name"],
        solution_code=code,
        comparator=problem.get("comparator", "exact"),
        custom_comparator_code=problem.get("custom_comparator_code", ""),
        cases=[{"input": c["input"], "expected": c["expected_output"]} for c in cases],
    )
    if result.ok:
        return None
    return f"{problem['slug']} {label}: {result.passed_count}/{result.total} pass"


def test_every_snippet_passes_the_problems_own_tests():
    """Run the code the page shows against the real cases.

    Non-optimal ``code`` is checked on the visible cases only: it is allowed to
    be too slow for the large hidden ones (that is why the better method exists).
    """
    jobs = []
    for problem in PROBLEMS:
        visible = [c for c in problem["test_cases"] if not c.get("is_hidden")]
        for approach in problem["approaches"]:
            label = approach["name"]
            code = _norm(approach.get("code", ""))
            if code and not _is_reference(problem, approach):
                cases = problem["test_cases"] if approach.get("is_optimal") else visible
                jobs.append((problem, f"{label} (code)", code + "\n", cases))
            twin = _norm(approach.get("pythonic_code", ""))
            if twin:
                jobs.append(
                    (
                        problem,
                        f"{label} (pythonic_code)",
                        twin + "\n",
                        problem["test_cases"],
                    ),
                )
    assert len(jobs) > MIN_SNIPPETS
    with ThreadPoolExecutor(max_workers=8) as pool:
        failures = [r for r in pool.map(_check_snippet, jobs) if r]
    assert failures == []
