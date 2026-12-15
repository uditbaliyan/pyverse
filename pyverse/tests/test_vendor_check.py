"""The system check that tells a fresh clone its Python assets are missing."""

from pathlib import Path

from pyverse.home import checks


def test_no_warning_when_every_vendored_file_exists(monkeypatch, tmp_path):
    present = tmp_path / "a.js"
    present.write_text("x")
    monkeypatch.setattr(checks, "_expected_files", lambda: [present])
    assert checks.vendored_assets_present(None) == []


def test_warns_with_the_fix_when_files_are_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(checks, "_expected_files", lambda: [tmp_path / "pyodide.js"])
    (warning,) = checks.vendored_assets_present(None)
    assert warning.id == "pyverse.W001"
    assert "pyodide.js" in warning.msg
    assert "vendor_assets.py" in warning.hint


def test_an_empty_file_counts_as_missing(monkeypatch, tmp_path):
    empty = Path(tmp_path / "e.js")
    empty.write_text("")
    monkeypatch.setattr(checks, "_expected_files", lambda: [empty])
    assert len(checks.vendored_assets_present(None)) == 1


def test_jupyterlite_check_stays_quiet_when_the_build_exists(monkeypatch, tmp_path):
    present = tmp_path / "index.html"
    present.write_text("x")
    monkeypatch.setattr(checks, "_jupyterlite_files", lambda: [present])
    assert checks.jupyterlite_present(None) == []


def test_jupyterlite_check_warns_with_the_fix(monkeypatch, tmp_path):
    monkeypatch.setattr(checks, "_jupyterlite_files", lambda: [tmp_path / "index.html"])
    (warning,) = checks.jupyterlite_present(None)
    assert warning.id == "pyverse.W002"
    assert "build_jupyterlite.py" in warning.hint
