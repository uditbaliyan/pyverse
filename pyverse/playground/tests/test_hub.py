"""``/playground/``: the card hub, plus the embedded-tool pages (JupyterLite)."""

import re
from http import HTTPStatus

import pytest

from pyverse.playground.libraries import EMBEDDED_TOOLS
from pyverse.playground.libraries import load_libraries
from pyverse.playground.libraries import sitemap_entries

pytestmark = pytest.mark.django_db


def test_hub_has_a_card_for_every_library_and_tool(client):
    response = client.get("/playground/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    hrefs = re.findall(r'<a class="card[^"]*" href="([^"]+)"', html)
    libs = sorted(load_libraries(), key=lambda x: (x.slug != "python", x.title.lower()))
    expected = [lib.path for lib in libs] + [t.path for t in EMBEDDED_TOOLS]
    assert hrefs == expected
    assert hrefs[0] == "/playground/python/"
    for title in ("Python", "NumPy", "pandas", "JupyterLite"):
        assert f">{title}</h2>" in html
    assert re.search(r'rel="canonical" href="[^"]*/playground/"', html)
    assert "BreadcrumbList" in html


def test_hub_needs_no_script_of_its_own(client):
    html = client.get("/playground/").content.decode()
    assert not re.findall(r'<script[^>]*\bsrc="[^"]*(playground|pyodide)', html)


def test_jupyterlite_page_embeds_the_tool_with_an_escape_hatch(client):
    response = client.get("/playground/jupyterlite/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    tool = EMBEDDED_TOOLS[0]
    assert re.search(rf'<iframe[^>]+src="{re.escape(tool.src)}"', html)
    assert f'href="{tool.src}" target="_blank" rel="noopener"' in html
    assert 'class="pgh-frame"' in html


def test_library_pages_still_work_and_link_back_to_the_hub(client):
    html = client.get("/playground/numpy/").content.decode()
    assert 'href="/playground/"' in html
    assert 'href="/playground/jupyterlite/"' in html


def test_unknown_slug_is_still_404(client):
    assert client.get("/playground/rust/").status_code == HTTPStatus.NOT_FOUND


def test_sitemap_and_freeze_seeds_cover_hub_libraries_and_tools():
    paths = [p for p, _ in sitemap_entries()]
    assert paths[0] == "/playground/"
    assert "/playground/jupyterlite/" in paths
    assert {lib.path for lib in load_libraries()} <= set(paths)


def test_tool_slugs_never_collide_with_library_slugs():
    assert not {t.slug for t in EMBEDDED_TOOLS} & {lib.slug for lib in load_libraries()}
