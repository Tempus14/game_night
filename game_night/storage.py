from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from threading import RLock

from game_night.models import AppState


STATE_PATH = Path("data/state.json")
BACKUP_DIR = Path("data/backups")

# All browser sessions share one Streamlit process and one state file.
_STATE_LOCK = RLock()


def load_state(path: Path = STATE_PATH) -> AppState:
    with _STATE_LOCK:
        if not path.exists():
            return AppState()

        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)

    return AppState.from_dict(data)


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
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(".json.tmp")

        with temp_path.open("w", encoding="utf-8") as file:
            json.dump(state.to_dict(), file, indent=2)
            file.write("\n")

        temp_path.replace(path)
        write_backup(path)


def write_backup(path: Path = STATE_PATH) -> Path | None:
    if not path.exists():
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = BACKUP_DIR / f"state_{timestamp}.json"
    shutil.copy2(path, backup_path)
    return backup_path
