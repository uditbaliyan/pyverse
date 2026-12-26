from http import HTTPStatus

import pytest

from pyverse.playground import collections


@pytest.mark.parametrize("kind", list(collections.KINDS))
def test_every_page_renders(kind, client, db):
    assert client.get(f"/practice/{kind}/").status_code == HTTPStatus.OK
    for slug in collections.items(kind):
        response = client.get(f"/practice/{kind}/{slug}/")
        assert response.status_code == HTTPStatus.OK, slug
    assert client.get(f"/practice/{kind}/nope/").status_code == HTTPStatus.NOT_FOUND
