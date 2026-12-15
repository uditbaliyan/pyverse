"""`/practice/sheets/`: the page that frames the JupyterLite build."""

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
