"""utility/check_redirects.py on a tiny fake export."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location(
    "check_redirects",
    ROOT / "utility/check_redirects.py",
)
cr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cr)


def write(site, rel, text="<html></html>"):
    path = site / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def stub(to):
    return f'<meta http-equiv="refresh" content="0; url={to}" />'


def fake_export(tmp_path, monkeypatch, *, target_exists=True, stub_to="/problems/a/"):
    monkeypatch.setattr(cr.redirects, "table", lambda: {"/old/a/": "/problems/a/"})
    write(tmp_path, "old/a/index.html", stub(stub_to))
    if target_exists:
        write(tmp_path, "problems/a/index.html")
    write(tmp_path, "_redirects", "/old/a/ /problems/a/ 301\n")
    write(tmp_path, "keep/index.html")
    return tmp_path


def baseline(tmp_path, *urls):
    path = tmp_path / "urls.txt"
    path.write_text("\n".join(urls))
    return path


def test_clean_export_passes(tmp_path, monkeypatch):
    site = fake_export(tmp_path, monkeypatch)
    assert cr.check(site, baseline(tmp_path, "/old/a/", "/keep/")) == []


def test_relative_stub_target_is_resolved(tmp_path, monkeypatch):
    site = fake_export(tmp_path, monkeypatch, stub_to="../../problems/a/index.html")
    assert cr.check(site, None) == []


def test_missing_target_wrong_stub_and_lost_baseline_url_fail(tmp_path, monkeypatch):
    site = fake_export(
        tmp_path,
        monkeypatch,
        target_exists=False,
        stub_to="/elsewhere/",
    )
    errors = "\n".join(cr.check(site, baseline(tmp_path, "/gone/")))
    assert "target is not an exported page" in errors
    assert "stub points at /elsewhere/" in errors
    assert "baseline URL /gone/ is neither" in errors


def test_missing_redirects_line_fails(tmp_path, monkeypatch):
    site = fake_export(tmp_path, monkeypatch)
    (site / "_redirects").write_text("")
    assert any("missing from _redirects" in e for e in cr.check(site, None))
