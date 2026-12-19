"""Notebook challenges: pages, sitemap, export seed, and every challenge's content."""

import contextlib
import io
import re
from http import HTTPStatus

import pytest

from pyverse.home.context_processors import _is_active
from pyverse.home.context_processors import section_tone
from pyverse.notebooks import data
from pyverse.seo import SITEMAPS

CHALLENGES = data.load_all()


def run_cells(cells):
    """Same semantics as `run_notebook` in pyscript_runtime.html: one namespace."""
    namespace, log = {}, io.StringIO()
    with contextlib.redirect_stdout(log):
        for cell in cells:
            exec(compile(cell, "<cell>", "exec"), namespace)  # noqa: S102
    return log.getvalue()


SHIM = '__name__ = "__main__"'


def test_there_is_content():
    assert len(CHALLENGES) >= 1


@pytest.mark.parametrize("item", CHALLENGES, ids=lambda c: c.key)
def test_reference_solution_passes_its_unit_test(item):
    assert "Success" in run_cells([SHIM, item.prelude, item.solution, item.test])


@pytest.mark.parametrize("item", CHALLENGES, ids=lambda c: c.key)
def test_starter_code_fails_the_unit_test(item):
    with pytest.raises(Exception):  # noqa: B017, PT011  (assertion, TypeError, … all count)
        run_cells([SHIM, item.prelude, item.starter, item.test])


@pytest.mark.parametrize("item", CHALLENGES, ids=lambda c: c.key)
def test_imported_html_carries_no_images_scripts_or_anchor_links(item):
    for html in (item.constraints_html, item.cases_html, item.algorithm_html):
        assert not re.search(r"<(img|script)\b|href=\"#", html)


def test_sitemap_lists_the_index_every_chapter_and_every_challenge():
    paths = [path for path, _lastmod in data.sitemap_entries()]
    assert paths[0] == "/notebooks/"
    chapter_pages = {data.chapter_path(c["key"]) for c in data.chapters()}
    assert set(paths[1:]) == chapter_pages | {c.path for c in CHALLENGES}
    assert "notebooks" in SITEMAPS
    assert [
        SITEMAPS["notebooks"]().location(e) for e in SITEMAPS["notebooks"]().items()
    ] == paths


@pytest.mark.django_db
def test_index_lists_chapters_only(client):
    response = client.get("/notebooks/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert "BreadcrumbList" in html
    assert re.search(r'rel="canonical" href="[^"]*/notebooks/"', html)
    for chapter in data.chapters():
        assert f'href="{data.chapter_path(chapter["key"])}"' in html
    assert "Open all" in html  # the Jupyter callout stays
    for item in CHALLENGES:
        assert f'href="{item.path}"' not in html


@pytest.mark.django_db
@pytest.mark.parametrize("chapter", data.chapters(), ids=lambda c: c["key"])
def test_chapter_page_links_every_challenge_of_the_chapter(client, chapter):
    url = data.chapter_path(chapter["key"])
    response = client.get(url)
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert re.search(rf'rel="canonical" href="[^"]*{url}"', html)
    for item in chapter["challenges"]:
        assert f'href="{item.path}"' in html
    others = [c for c in CHALLENGES if c.chapter != chapter["key"]]
    assert all(f'href="{c.path}"' not in html for c in others)


@pytest.mark.django_db
def test_unknown_chapter_is_a_404(client):
    assert client.get("/notebooks/nope/").status_code == HTTPStatus.NOT_FOUND


@pytest.mark.django_db
def test_challenge_breadcrumb_links_to_its_chapter_page(client):
    item = CHALLENGES[0]
    html = client.get(item.path).content.decode()
    assert f'href="{data.chapter_path(item.chapter)}"' in html


@pytest.mark.django_db
@pytest.mark.parametrize("item", CHALLENGES[:3], ids=lambda c: c.key)
def test_challenge_page_renders(client, item):
    response = client.get(item.path)
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert item.name in html
    assert 'id="nb-config"' in html
    assert re.search(r'rel="canonical" href="[^"]*' + re.escape(item.path) + '"', html)
    scripts = " ".join(re.findall(r'<script[^>]*\bsrc="([^"]+)"', html))
    assert "pyverse-runtime.js" in scripts
    assert "notebook-challenge.js" in scripts
    assert (
        'type="py"' in html
    )  # the grader/notebook Python, handed to the worker as text


@pytest.mark.django_db
def test_unknown_challenge_is_404(client):
    assert (
        client.get("/notebooks/linked-lists/nope/").status_code == HTTPStatus.NOT_FOUND
    )
    assert client.get("/notebooks/nope/stack/").status_code == HTTPStatus.NOT_FOUND


def test_notebooks_belong_to_the_practice_section():
    assert section_tone("/notebooks/linked-lists/stack/") == section_tone("/practice/")
    assert _is_active("/notebooks/", "/practice/")
    assert _is_active("/notebooks/stacks-queues/stack-min/", "/practice/")
    assert not _is_active("/playground/", "/practice/")


@pytest.mark.django_db
def test_practice_home_links_to_the_notebooks(client):
    assert 'href="/notebooks/"' in client.get("/practice/").content.decode()
