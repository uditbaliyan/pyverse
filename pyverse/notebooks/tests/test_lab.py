"""`/notebooks/lab/`: the page that frames the JupyterLite build."""

import re
from http import HTTPStatus

import pytest


@pytest.mark.django_db
def test_lab_page_frames_the_lab_on_its_start_notebook(client):
    response = client.get("/notebooks/lab/")
    assert response.status_code == HTTPStatus.OK
    html = response.content.decode()
    assert "notebooks/lab.html" in [t.name for t in response.templates]
    assert "<iframe" in html
    assert "jupyterlite/lab/index.html?path=Start%20here.ipynb" in html
    assert "Open full screen" in html


@pytest.mark.django_db
def test_lab_page_keeps_a_way_out_without_javascript(client):
    html = client.get("/notebooks/lab/").content.decode()
    assert "<noscript>" in html
    assert 'href="/notebooks/"' in html


@pytest.mark.django_db
def test_every_internal_link_on_the_page_resolves(client):
    """A dead link here aborts the whole static export (the crawler checks them)."""
    html = client.get("/notebooks/lab/").content.decode()
    hrefs = set(re.findall(r'href="(/[^"#?]*)', html))
    local = {h for h in hrefs if not h.startswith(("/static/", "/media/"))}
    assert {"/notebooks/", "/sheets/"} <= local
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
    assert "make jupyterlite" in client.get("/notebooks/lab/").content.decode()
    monkeypatch.setattr("pyverse.notebooks.views.finders.find", lambda _p: "/x")
    assert "make jupyterlite" not in client.get("/notebooks/lab/").content.decode()
    settings.DEBUG = False
    monkeypatch.setattr("pyverse.notebooks.views.finders.find", lambda _p: None)
    assert "make jupyterlite" not in client.get("/notebooks/lab/").content.decode()


@pytest.mark.django_db
def test_index_offers_the_real_jupyter(client):
    html = client.get("/notebooks/").content.decode()
    assert 'href="/notebooks/lab/"' in html
    assert "jupyterlite/lab/index.html?path=Start%20here.ipynb" in html


@pytest.mark.django_db
def test_every_challenge_page_deep_links_its_real_notebook_files(client):
    from pyverse.notebooks import data  # noqa: PLC0415

    for item in data.load_all():
        html = client.get(item.path).content.decode()
        for key in ("challenge", "solution"):
            path = f"{item.source['path']}/{item.source[key]}"
            assert f"jupyterlite/lab/index.html?path={path}" in html, (item.key, key)
