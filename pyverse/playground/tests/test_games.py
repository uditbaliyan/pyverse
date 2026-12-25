from http import HTTPStatus

import pytest

from pyverse.playground import games


def test_most_problems_have_a_current_bug():
    bugs = games.bugs()
    assert len(bugs) > len(games.problems()) * 0.7
    assert all(b["broken"] != b["fixed"] for b in bugs.values())


@pytest.mark.parametrize("game", list(games.GAMES))
def test_game_pages_render(game, client, db):
    slugs = games.GAMES[game][2]()
    assert client.get(f"/practice/{game}/").status_code == HTTPStatus.OK
    for slug in slugs:
        response = client.get(f"/practice/{game}/{slug}/")
        assert response.status_code == HTTPStatus.OK, slug
        assert b"game-answer" in response.content
    assert client.get(f"/practice/{game}/nope/").status_code == HTTPStatus.NOT_FOUND


def test_choices_contain_the_answer_once():
    for slug in games.quizzable():
        answer = games.plain(games.optimal(games.problems()[slug])["time_complexity"])
        picked = games.options(slug, answer)
        assert picked.count(answer) == 1
        assert len(set(picked)) == len(picked)


def test_pythonic_swap(client, db):
    assert len(games.swaps()) > len(games.problems()) * 0.7
    for slug, steps in games.swaps().items():
        assert steps[-1]["best"], slug
        response = client.get(f"/practice/pythonic-swap/{slug}/")
        assert response.status_code == HTTPStatus.OK, slug
    assert client.get("/practice/pythonic-swap/").status_code == HTTPStatus.OK
