from __future__ import annotations

import json
import logging
import os
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import NamedTuple

from game_night.models import AppState


# Not relative to the working directory: starting the app from another folder
# would otherwise show an empty game night.
DATA_DIR = Path(
    os.environ.get("GAME_NIGHT_DATA_DIR")
    or Path(__file__).resolve().parent.parent / "data"
)
STATE_PATH = DATA_DIR / "state.json"
BACKUP_DIR = DATA_DIR / "backups"

BACKUP_TIME_FORMAT = "%Y%m%d_%H%M%S_%f"

# All browser sessions share one Streamlit process and one state file.
_STATE_LOCK = RLock()

_LOGGER = logging.getLogger(__name__)


class StateFileError(Exception):
    """The state file exists but does not contain a valid state."""


class Backup(NamedTuple):
    saved_at: datetime
    state: AppState


def load_state(path: Path = STATE_PATH) -> AppState:
    with _STATE_LOCK:
        if not path.exists():
            return AppState()

        content = path.read_bytes()

    try:
        return AppState.from_dict(json.loads(content.decode("utf-8")))
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise StateFileError(str(path)) from error


def update_state(
    change: Callable[[AppState], AppState],
    path: Path = STATE_PATH,
) -> AppState:
    """Apply a change to the latest saved state and save the result.

    Changes must never be based on a state that a browser session loaded
    earlier, because another session may have saved in the meantime. Nothing is
    saved if `change` raises.
    """
    with _STATE_LOCK:
        state = change(load_state(path))
        save_state(state, path)

    return state


def save_state(state: AppState, path: Path = STATE_PATH) -> None:
    with _STATE_LOCK:
        write_json(state.to_dict(), path)

        try:
            write_backup(path)
        except OSError:
            # The state is already saved. Raising would look like a failed save
            # and invite the user to save the same game twice.
            _LOGGER.warning("Could not write a backup", exc_info=True)


def write_json(data: object, path: Path) -> None:
    """Write a file in one go, so that it is never left half written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".json.tmp")

    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.write("\n")

    temp_path.replace(path)


def write_backup(path: Path = STATE_PATH) -> Path | None:
    if not path.exists():
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime(BACKUP_TIME_FORMAT)
    backup_path = BACKUP_DIR / f"state_{timestamp}.json"
    shutil.copy2(path, backup_path)
    return backup_path


def latest_backup() -> Backup | None:
    """Return the newest backup that can still be read."""
    for path in sorted(BACKUP_DIR.glob("state_*.json"), reverse=True):
        timestamp = path.stem.removeprefix("state_")

        try:
            saved_at = datetime.strptime(timestamp, BACKUP_TIME_FORMAT)
            return Backup(saved_at, load_state(path))
        except (StateFileError, ValueError):
            continue

    return None


def replace_damaged_state(state: AppState, path: Path = STATE_PATH) -> None:
    """Save a state in place of an unreadable file, which is kept aside."""
    with _STATE_LOCK:
        try:
            load_state(path)
        except StateFileError:
            timestamp = datetime.now().strftime(BACKUP_TIME_FORMAT)
            path.replace(path.with_name(f"damaged_{timestamp}.json"))
        else:
            # Another window has already repaired the file.
            return

        save_state(state, path)
