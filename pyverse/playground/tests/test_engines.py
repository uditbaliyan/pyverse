from pathlib import Path

import pytest

from pyverse.playground.libraries import get_library

ENGINES = Path(__file__).parents[1] / "engines"


@pytest.mark.parametrize("slug", ["sqlite", "aql"])
def test_every_challenge_accepts_its_solution(slug, tmp_path, monkeypatch, capsys):
    library = get_library(slug)
    monkeypatch.chdir(tmp_path)
    for dataset in library.datasets:
        Path(dataset.path).write_text(dataset.content)
    space = {"_CHALLENGES_JSON": __import__("json").dumps(library.challenges)}
    exec((ENGINES / f"{library.language}.py").read_text(), space)  # noqa: S102
    for c in library.challenges:
        mark = "--" if slug == "sqlite" else "//"
        assert space["_pg_engine"](f"{mark} challenge: {c['id']}\n{c['solution']}")
        assert "Accepted" in capsys.readouterr().out
