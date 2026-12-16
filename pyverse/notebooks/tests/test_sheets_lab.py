"""`/practice/sheets/`: the page that frames the JupyterLite build."""

import re
from http import HTTPStatus

import pytest


@pytest.mark.django_db
def test_sheets_page_frames_the_lab_on_its_start_notebook(client):
    response = client.get("/practice/sheets/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert "notebooks/sheets.html" in [t.name for t in response.templates]
    assert "<iframe" in html
    assert "jupyterlite/lab/index.html?path=Start%20here.ipynb" in html
    assert "Open full screen" in html


@pytest.mark.django_db
def test_sheets_page_keeps_a_way_out_without_javascript(client):
    html = client.get("/practice/sheets/").content.decode()
    assert "<noscript>" in html
    assert 'href="/notebooks/"' in html


@pytest.mark.django_db
def test_every_internal_link_on_the_page_resolves(client):
    """A dead link here aborts the whole static export (the crawler checks them)."""
    html = client.get("/practice/sheets/").content.decode()
    hrefs = set(re.findall(r'href="(/[^"#?]*)', html))
    local = {h for h in hrefs if not h.startswith(("/static/", "/media/"))}
    assert {"/notebooks/", "/problems/"} <= local
    for href in sorted(local):
        assert client.get(href).status_code == HTTPStatus.OK, href


@pytest.mark.django_db
def test_hint_appears_in_development_only_when_the_build_is_missing(
    client,
    settings,
    monkeypatch,
):
    settings.DEBUG = True
    monkeypatch.setattr("pyverse.notebooks.views.finders.find", lambda _p: None)
    assert "make jupyterlite" in client.get("/practice/sheets/").content.decode()
    monkeypatch.setattr("pyverse.notebooks.views.finders.find", lambda _p: "/x")
    assert "make jupyterlite" not in client.get("/practice/sheets/").content.decode()
    settings.DEBUG = False
    monkeypatch.setattr("pyverse.notebooks.views.finders.find", lambda _p: None)
    assert "make jupyterlite" not in client.get("/practice/sheets/").content.decode()
