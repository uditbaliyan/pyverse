import pytest


@pytest.mark.django_db
def test_links_every_puzzle(client):
    html = client.get("/practice/advent-of-code/").content.decode()
    assert html.count("https://adventofcode.com/") == 10 * 25 + 2 * 12
