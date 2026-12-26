"""``/playground/<library>/``: page, sitemap, freeze seed, links in (phase 5)."""

import re
from http import HTTPStatus
from pathlib import Path

import pytest
from django.template.loader import render_to_string

from pyverse.playground import collections
from pyverse.playground import games
from pyverse.playground import hashcodec
from pyverse.playground import visualizers
from pyverse.playground.libraries import get_library
from pyverse.playground.views import size_label

pytestmark = pytest.mark.django_db
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"


def test_python_page_renders(client):
    response = client.get("/playground/python/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert "Python Playground" in html
    assert re.search(r'rel="canonical" href="[^"]*/playground/python/"', html)
    assert "BreadcrumbList" in html
    assert 'id="pg-config"' in html
    assert 'id="pyverse-payload"' in html
    assert 'id="pg-app"' in html


def test_unknown_library_is_404(client):
    assert client.get("/playground/rust/").status_code == HTTPStatus.NOT_FOUND


def test_runtime_is_not_loaded_by_the_page_itself(client):
    """The runtime script is added on the first Run, never by the markup."""
    html = client.get("/playground/python/").content.decode()
    scripts = re.findall(r"<script[^>]*\bsrc=\"([^\"]+)\"", html)
    assert not [s for s in scripts if "pyodide" in s or "pyverse-runtime" in s]
    assert "playground.js" in " ".join(scripts)
    assert "size_label" not in html  # the notice carries a real size or none


def test_size_label_is_rounded_megabytes_or_empty():
    assert size_label(13_600_000) == "14 MB"
    assert size_label(None) == ""


def test_playground_scripts_are_only_referenced_by_the_editor_templates():
    users = {
        p.relative_to(TEMPLATES).as_posix()
        for p in TEMPLATES.rglob("*.html")
        if re.search(r"playground(-worker|-hash)?\.js", p.read_text(encoding="utf-8"))
    }
    assert users == {"playground/library.html", "playground/workspace.html"}


def test_other_pages_do_not_load_playground_scripts(client):
    for url in ("/problems/", "/question-bank/"):
        assert "playground" not in re.sub(
            r'href="[^"]*/playground/[^"]*"',
            "",
            client.get(url).content.decode(),
        ).replace("Playground", "")


def test_sitemap_lists_the_page():
    from pyverse.seo import SITEMAPS  # noqa: PLC0415

    sitemap = SITEMAPS["playground"]()
    assert [sitemap.location(item) for item in sitemap.items()] == [
        "/playground/",
        "/playground/aql/",
        "/playground/numpy/",
        "/playground/pandas/",
        "/playground/puzzle-solver/",
        "/playground/python/",
        "/playground/sqlite/",
        "/practice/sql/",
        *visualizers.paths(),
        *games.paths(),
        *collections.paths(),
        *[f"/practice/sql/{c['id']}/" for c in get_library("sqlite").challenges],
        "/playground/jupyterlite/",
    ]


def test_freeze_seeds_the_page():
    from pyverse.freeze import seed_paths  # noqa: PLC0415

    assert "playground/python" in {p.strip("/") for p in seed_paths()}


def test_open_in_playground_link_carries_decodable_code():
    code = "total = 0\nfor n in range(3):\n    total += n\nprint(total)\n"
    html = render_to_string("playground/open_in_playground.html", {"code": code})
    href = re.search(r'href="([^"]+)"', html).group(1)
    assert href.startswith("/playground/python/#code=")
    assert hashcodec.decode(href.split("#code=")[1]) == code


def test_open_in_playground_is_empty_without_code():
    assert (
        render_to_string("playground/open_in_playground.html", {"code": ""}).strip()
        == ""
    )


def test_package_libraries_load_pyodide_from_the_pinned_cdn_and_python_stays_vendored(
    client,
):
    py = client.get("/playground/python/").content.decode()
    assert "cdn.jsdelivr.net/pyodide" not in py
    assert "vendor/pyodide/0.27.7/pyodide.js" in py
    pd = client.get("/playground/pandas/").content.decode()
    assert (
        'data-pyodide-src="https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js"'
        in pd
    )


def test_every_gym_page_has_a_tab_bar_and_a_trace_button(client):
    for slug in ("python", "numpy", "pandas"):
        html = client.get(f"/playground/{slug}/").content.decode()
        assert 'aria-label="Gym libraries"' in html
        assert 'id="pg-trace"' in html
        assert "data-gym" in html
        assert "js/tutor-view.js" in html
