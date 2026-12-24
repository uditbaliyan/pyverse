"""``/practice/sql/`` and the SQL grader."""

import json
import sqlite3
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


def _run(code, tmp_path, monkeypatch, capsys):
    library = get_library("sqlite")
    monkeypatch.chdir(tmp_path)
    for dataset in library.datasets:
        Path(dataset.path).write_text(dataset.content)
    space = {"_CHALLENGES_JSON": json.dumps(library.challenges)}
    exec(ENGINE.read_text(), space)  # noqa: S102
    space["_pg_engine"](code)
    return capsys.readouterr().out


@pytest.mark.parametrize(
    "challenge",
    get_library("sqlite").challenges,
    ids=lambda c: c["id"],
)
def test_hard_coding_the_sample_answer_fails(challenge, tmp_path, monkeypatch, capsys):
    library = get_library("sqlite")
    db = sqlite3.connect(":memory:")
    db.executescript(library.datasets[0].content)
    rows = db.execute(challenge["solution"]).fetchall()
    fake = " UNION ALL ".join(
        "SELECT "
        + ", ".join(db.execute("SELECT quote(?)", [v]).fetchone()[0] for v in r)
        for r in rows
    )
    code = f"-- challenge: {challenge['id']}\n{fake};"
    assert "hidden test" in _run(code, tmp_path, monkeypatch, capsys)
