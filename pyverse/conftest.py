from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from pyverse.catalog import sheets as sheets_mod
from pyverse.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from pyverse.users.models import User


@pytest.fixture(autouse=True)
def _media_storage(settings, tmpdir) -> None:
    settings.MEDIA_ROOT = tmpdir.strpath


@pytest.fixture(autouse=True)
def _no_committed_sheets(tmp_path_factory, monkeypatch) -> None:
    """Tests build their own problems; the committed sheets name the real ones.

    Sheets are validated against the published problems, so with a test database the
    committed ones would fail every page that loads the problem directory. The tests
    of the committed sheets themselves read ``catalog/sheets/`` directly.
    """
    monkeypatch.setattr(sheets_mod, "SHEETS_DIR", tmp_path_factory.mktemp("no-sheets"))


@pytest.fixture
def user(db) -> User:
    return UserFactory.create()
