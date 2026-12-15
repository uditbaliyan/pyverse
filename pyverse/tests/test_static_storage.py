"""Production static storage: JupyterLite as built, everything else hashed."""

import pytest

from pyverse.common.storage import PyverseStaticStorage


@pytest.fixture
def storage(tmp_path):
    return PyverseStaticStorage(location=str(tmp_path), base_url="/static/")


def test_jupyterlite_urls_need_no_manifest_entry(storage):
    assert (
        storage.url("jupyterlite/lab/index.html")
        == "/static/jupyterlite/lab/index.html"
    )


def test_other_files_still_require_a_manifest_entry(storage):
    with pytest.raises(ValueError, match="manifest"):
        storage.url("css/site.css")


def test_post_process_skips_jupyterlite(storage, tmp_path, monkeypatch):
    seen = {}

    def fake(self, paths, dry_run=False, **options):  # noqa: FBT002
        seen.update(paths)
        return iter(())

    monkeypatch.setattr(
        "whitenoise.storage.CompressedManifestStaticFilesStorage.post_process",
        fake,
    )
    paths = {"jupyterlite/a.js": (storage, "a"), "css/site.css": (storage, "b")}
    assert list(storage.post_process(paths)) == []
    assert list(seen) == ["css/site.css"]
