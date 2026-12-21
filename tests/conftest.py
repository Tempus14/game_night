import os
import shutil
import tempfile

import pytest


# Must be set before game_night.storage is imported, so that the tests never
# touch the saved game night of the user.
os.environ["GAME_NIGHT_DATA_DIR"] = os.path.join(
    tempfile.mkdtemp(prefix="game_night_tests_"),
    "data",
)

from game_night import geo  # noqa: E402
from game_night.storage import DATA_DIR  # noqa: E402


@pytest.fixture(autouse=True)
def _empty_data_dir():
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    yield
    shutil.rmtree(DATA_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """The tests never go online. A test that needs a map service replaces
    `geo._fetch` itself."""

    def fetch(url: str, *, timeout: float) -> bytes:
        raise geo.GeoServiceError("offline in tests")

    monkeypatch.setattr(geo, "_fetch", fetch)
    monkeypatch.setattr(geo, "SECONDS_BETWEEN_SEARCHES", 0)
    geo.forget_checks()
    yield
    geo.forget_checks()


def pytest_unconfigure() -> None:
    shutil.rmtree(DATA_DIR.parent, ignore_errors=True)
