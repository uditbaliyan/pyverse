import pytest

from pyverse.playground import visualizers


@pytest.mark.django_db
def test_every_visualizer_page_renders(client):
    for path in visualizers.paths():
        assert client.get(path).status_code == 200, path  # noqa: PLR2004
    assert 'href="/practice/visualizers/"' in client.get("/practice/").content.decode()
    assert client.get("/practice/visualizers/nope/").status_code == 404  # noqa: PLR2004
