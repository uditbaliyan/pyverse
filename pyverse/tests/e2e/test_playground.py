"""Browser tests for every playground page. Run like ``test_browser_smoke``:

    PYVERSE_E2E_URL=http://127.0.0.1:8000 uv run pytest -m e2e

Libraries with packages (SQLite, NumPy, pandas) load Pyodide from jsDelivr, so
those need internet unless ``PYVERSE_E2E_PYODIDE_DIR`` points at an unpacked
Pyodide 0.27.7 release.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pyverse.playground.libraries import PYODIDE_CDN_URL
from pyverse.playground.libraries import load_libraries

pytestmark = pytest.mark.e2e

BASE = os.environ.get("PYVERSE_E2E_URL", "").rstrip("/")
LOCAL_PYODIDE = os.environ.get("PYVERSE_E2E_PYODIDE_DIR", "")
BOOT_MS = 120_000

if not BASE:
    pytest.skip("set PYVERSE_E2E_URL to run the browser tests", allow_module_level=True)
sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        exe = os.environ.get("PYVERSE_E2E_CHROMIUM") or None
        launched = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"])
        yield launched
        launched.close()


def _serve_local(route):
    name = route.request.url.rsplit("/", 1)[-1]
    kind = "application/javascript" if name.endswith(".js") else None
    route.fulfill(
        path=Path(LOCAL_PYODIDE) / name,
        content_type=kind,
        headers={"access-control-allow-origin": "*"},
    )


@pytest.fixture
def page(browser):
    context = browser.new_context()
    if LOCAL_PYODIDE:
        context.route(PYODIDE_CDN_URL.rsplit("/", 1)[0] + "/*", _serve_local)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    yield page
    context.close()
    assert not errors, errors


def _open(page, slug):
    page.goto(f"{BASE}/playground/{slug}/")
    page.wait_for_selector("#pg-app[data-state='idle']")


def _run(page, code=None):
    if code is not None:
        page.evaluate(
            "(c) => document.querySelector('.pg-editor .CodeMirror')"
            ".CodeMirror.setValue(c)",
            code,
        )
    page.evaluate("document.getElementById('pg-run').click()")
    page.wait_for_selector("#pg-out[data-status]", timeout=BOOT_MS)
    return page.inner_text("#pg-out")


@pytest.mark.parametrize("slug", [x.slug for x in load_libraries()])
def test_first_example_runs(page, slug):
    _open(page, slug)
    out = _run(page)
    assert page.get_attribute("#pg-out", "data-status") == "OK", out


def test_sql_highlights_grades_and_shows_tables(page):
    _open(page, "sqlite")
    head = "-- challenge: duplicate-emails\n"
    good = head + "SELECT email FROM person GROUP BY email HAVING COUNT(*) > 1;"  # noqa: S608
    assert "Accepted" in _run(page, good)
    assert page.locator(".pg-editor .cm-keyword").count() > 0
    assert "hidden test" in _run(page, head + "SELECT 'a@x.com';")
    assert page.locator("details", has_text="person (id, email)").count() == 1


def test_line_numbers_do_not_cover_the_code(page):
    _open(page, "sqlite")
    number = page.locator(".pg-editor .CodeMirror-linenumber").first.bounding_box()
    line = page.locator(".pg-editor .CodeMirror-line").first.bounding_box()
    assert number["x"] + number["width"] <= line["x"] + 1


def test_sql_problem_runs_and_submits(page):
    page.goto(f"{BASE}/practice/sql/duplicate-emails/")
    page.wait_for_selector("#pg-app[data-state='idle']")
    code = "SELECT email FROM person GROUP BY email HAVING COUNT(*) > 1;"
    assert "Accepted" not in _run(page, code)
    page.evaluate("delete document.getElementById('pg-out').dataset.status")
    page.evaluate("document.getElementById('pg-submit').click()")
    page.wait_for_selector("#pg-out[data-status]", timeout=BOOT_MS)
    assert "Accepted" in page.inner_text("#pg-out")


def test_advent_day_passes_the_input_to_the_code(page):
    page.goto(f"{BASE}/practice/advent-of-code/2024/1/")
    page.wait_for_selector("#pg-app[data-state='idle']")
    page.fill("#pg-input", "3\n4")
    assert "7" in _run(page, "print(sum(map(int, puzzle_input.split())))")
