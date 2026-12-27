import pytest

from pyverse.playground import collections
from pyverse.playground import games
from pyverse.playground import visualizers

LISTS = ["visualizers", "bug-hunt", "big-o", "pythonic-swap", *collections.KINDS]


@pytest.mark.parametrize("name", LISTS)
def test_list_page_has_the_filter(name, client, db):
    page = client.get(f"/practice/{name}/").content.decode()
    assert "data-lf-item" in page
    assert "js/list-filter.js" in page


def test_problem_sections_keep_every_row():
    for slugs in (games.bugs(), games.quizzable(), games.swaps()):
        ctx = games.listing(slugs)
        assert sum(len(s["rows"]) for s in ctx["sections"]) == len(slugs)


@pytest.mark.parametrize("kind", collections.GROUP_LABELS)
def test_grouped_collections_have_a_group_on_every_row(kind):
    assert all(row.get("group") for row in collections.items(kind).values())


def test_complexity_drops_the_qualifier():
    assert visualizers.complexity("O(n log n) average") == "O(n log n)"
    assert visualizers.complexity("depends on the gaps") == "Other"
