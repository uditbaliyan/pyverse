"""``/practice/sql/`` and the SQL grader."""

from pathlib import Path

import pytest

from pyverse.playground.libraries import get_library

ENGINE = Path(__file__).parents[1] / "engines" / "sql.py"


@pytest.mark.django_db
def test_practice_page_links_every_challenge(client):
    html = client.get("/practice/sql/").content.decode()
    for challenge in get_library("sqlite").challenges:
        assert challenge["title"] in html
    assert "/playground/sqlite/#code=" in html
    assert 'href="/practice/sql/"' in client.get("/practice/").content.decode()


@pytest.mark.parametrize("code", ["SELECT 'abc"])
def test_unfinished_sql_is_not_silently_ignored(code, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("schema.sql").write_text("")
    space = {"_CHALLENGES_JSON": "[]"}
    exec(ENGINE.read_text(), space)  # noqa: S102
    ok = space["_pg_engine"](code)
    out = capsys.readouterr().out
    assert ok is False or "SQL error" in out, out
