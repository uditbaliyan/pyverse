"""The sheets shipped in ``catalog/sheets/`` must exist and name real problems.

``test_problems.test_committed_sheets_are_valid`` only checks the schema against
whatever uids the sheet itself mentions, so it passes on an empty directory or a
sheet full of typos. These tests check against the problem files in
``content/items/problems`` instead, with no database needed.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from pyverse.catalog import sheets as sheets_mod

PROBLEMS_DIR = Path(__file__).resolve().parents[3] / "content" / "items" / "problems"


def _problem_uids() -> set[str]:
    return {
        tomllib.loads(path.read_text(encoding="utf-8"))["uid"]
        for path in PROBLEMS_DIR.glob("*.toml")
    }


def test_sheets_directory_is_not_empty():
    assert list(sheets_mod.SHEETS_DIR.glob("*.toml")), "no sheets are committed"


def test_every_committed_sheet_names_real_problems():
    loaded = sheets_mod.load_sheets(_problem_uids())
    assert loaded
    for sheet in loaded:
        assert sheet.description, f"{sheet.slug}: description is empty"
