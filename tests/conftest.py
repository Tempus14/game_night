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

from game_night.storage import DATA_DIR  # noqa: E402


@pytest.fixture(autouse=True)
def _empty_data_dir():
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    yield
    shutil.rmtree(DATA_DIR, ignore_errors=True)


def pytest_unconfigure() -> None:
    shutil.rmtree(DATA_DIR.parent, ignore_errors=True)
