"""The JupyterLite build script: its pure helpers and its agreement with the content."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "utility"))
import build_jupyterlite as bj  # noqa: E402

NBFORMAT = 4

LOCK = {
    "info": {"version": "0.27.7"},
    "packages": {
        "micropip": {"depends": ["packaging"], "file_name": "micropip.whl"},
        "packaging": {"depends": [], "file_name": "packaging.whl"},
        "matplotlib-inline": {"depends": ["traitlets"], "file_name": "mi.whl"},
        "traitlets": {"depends": [], "file_name": "traitlets.whl"},
        "numpy": {"depends": [], "file_name": "numpy.whl"},
    },
}


def test_closure_follows_dependencies_and_ignores_the_rest():
    assert bj.pyodide_closure(LOCK["packages"], ("micropip",)) == [
        "micropip",
        "packaging",
    ]


def test_closure_matches_names_loosely():
    got = bj.pyodide_closure(LOCK["packages"], ("matplotlib_inline",))
    assert got == ["matplotlib-inline", "traitlets"]


def test_trim_lock_keeps_only_what_is_needed():
    trimmed, wheels = bj.trim_lock(LOCK, ("micropip",))
    assert sorted(trimmed["packages"]) == ["micropip", "packaging"]
    assert trimmed["info"] == LOCK["info"]
    assert wheels == ["micropip.whl", "packaging.whl"]


def test_every_chapter_in_the_content_is_built_and_none_is_skipped():
    rows = bj.notebook_rows()
    assert len(rows) >= 1
    for row in rows:
        chapter, folder = row["source"]["path"].split("/")
        assert chapter in bj.ICC_CHAPTERS, row["source"]
        assert folder not in bj.ICC_SKIP, row["source"]


def _fake_upstream(root: Path, rows: list[dict]) -> None:
    for row in rows:
        folder = root / row["source"]["path"]
        folder.mkdir(parents=True)
        stem = folder.name
        (folder / f"{stem}_challenge.ipynb").write_text("{}")
        (folder / f"{stem}_solution.ipynb").write_text("{}")


def test_start_here_links_every_challenge_and_solution(tmp_path):
    rows = [
        {
            "chapter_title": "Linked Lists",
            "order": 2,
            "name": "B",
            "title": "second",
            "source": {"path": "linked_lists/b"},
        },
        {
            "chapter_title": "Linked Lists",
            "order": 1,
            "name": "A",
            "title": "first",
            "source": {"path": "linked_lists/a"},
        },
        {
            "chapter_title": "Arrays and Strings",
            "order": 1,
            "name": "C",
            "title": "third",
            "source": {"path": "arrays_strings/c"},
        },
    ]
    _fake_upstream(tmp_path, rows)
    nb = bj.start_here_notebook(tmp_path, rows)
    assert nb["nbformat"] == NBFORMAT
    text = "".join("".join(c["source"]) for c in nb["cells"])
    for row in rows:
        path = row["source"]["path"]
        stem = path.split("/")[1]
        assert f"]({path}/{stem}_challenge.ipynb)" in text
        assert f"]({path}/{stem}_solution.ipynb)" in text
    # chapters follow the course order, challenges follow their own order
    assert text.index("Arrays and Strings") < text.index("Linked Lists")
    assert text.index("**A**") < text.index("**B**")
    json.dumps(nb)


def test_check_reports_a_missing_build(monkeypatch, tmp_path):
    monkeypatch.setattr(bj, "OUT", tmp_path / "nope")
    problems = bj.check()
    assert problems
    assert all(p.startswith("missing or empty") for p in problems)


def test_the_expected_files_live_under_the_static_dir():
    static = ROOT / "static"
    assert all(static in p.parents for p in bj.expected_files())
