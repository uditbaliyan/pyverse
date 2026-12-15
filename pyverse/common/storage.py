"""Production static storage: hashed names, except for the JupyterLite build."""

from __future__ import annotations

from django.contrib.staticfiles.storage import StaticFilesStorage
from whitenoise.storage import CompressedManifestStaticFilesStorage

# JupyterLite loads ~1000 files by names it builds at runtime (webpack chunks,
# kernel wheels, `api/contents`), so hashing the names and rewriting the URLs
# inside its JS/CSS would break it. It is built from pinned inputs and served as is.
UNHASHED_PREFIXES = ("jupyterlite/",)


class PyverseStaticStorage(CompressedManifestStaticFilesStorage):
    def post_process(self, paths, dry_run=False, **options):  # noqa: FBT002
        hashed = {k: v for k, v in paths.items() if not k.startswith(UNHASHED_PREFIXES)}
        yield from super().post_process(hashed, dry_run, **options)

    def url(self, name, force=False):  # noqa: FBT002
        if name and name.startswith(UNHASHED_PREFIXES):
            return StaticFilesStorage.url(self, name)
        return super().url(name, force)
