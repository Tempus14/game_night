"""The saved progress of running games, one file per game mode.

A file belongs to one browser window. Another window can take it over by
continuing the game. The first window then no longer changes the file.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from threading import RLock

from game_night.snapshots import (
    RUNNING_MODES,
    RunningGame,
    SnapshotError,
    game_from_snapshot,
    game_to_snapshot,
)
from game_night.storage import BACKUP_TIME_FORMAT, DATA_DIR, write_json


RUNNING_DIR = DATA_DIR / "running"
VERSION = 1

_LOCK = RLock()
_LOGGER = logging.getLogger(__name__)


class DamagedGameError(Exception):
    """The file cannot be used."""


@dataclass(frozen=True)
class SavedGame:
    game: RunningGame
    # The browser window that saves the game.
    window: str
    saved_at: datetime


def load_running_game(mode: str) -> SavedGame | None:
    """The saved game of this mode, if there is one that can be continued.
    Raises OSError if the file exists but cannot be read at the moment."""
    try:
        return _read(mode)
    except DamagedGameError:
        return None


def _read(mode: str) -> SavedGame | None:
    path = _path(mode)

    with _LOCK:
        try:
            content = path.read_bytes()
        except FileNotFoundError:
            return None

        try:
            data = json.loads(content.decode("utf-8"))

            if data["version"] != VERSION:
                raise ValueError("unknown version")

            return SavedGame(
                game=game_from_snapshot(mode, data["game"]),
                window=str(data["window"]),
                saved_at=datetime.fromisoformat(data["saved_at"]),
            )
        except (KeyError, SnapshotError, TypeError, ValueError) as error:
            raise DamagedGameError(mode) from error


def save_running_game(mode: str, game: RunningGame, window: str) -> None:
    """Save the game for this window, in place of any other."""
    data = {
        "version": VERSION,
        "window": window,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "game": game_to_snapshot(game),
    }

    with _LOCK:
        try:
            _read(mode)
        except DamagedGameError:
            # Only here, not when reading: the window that plays the game must
            # still find out that its file has to be written again.
            _LOGGER.warning("Replacing a damaged file", exc_info=True)
            _put_aside(_path(mode))

        write_json(data, _path(mode))


def update_running_game(mode: str, game: RunningGame, window: str) -> bool:
    """Save the progress. Returns False if the file no longer belongs to this
    game and window, because the game was continued or ended elsewhere."""
    with _LOCK:
        try:
            saved = _read(mode)
        except DamagedGameError:
            save_running_game(mode, game, window)
            return True

        if saved is None or saved.game.id != game.id or saved.window != window:
            return False

        if saved.game != game:
            save_running_game(mode, game, window)

        return True


def take_over_running_game(mode: str, game_id: str, window: str) -> RunningGame | None:
    """Continue the game in this window. None if it no longer exists."""
    with _LOCK:
        saved = load_running_game(mode)

        if saved is None or saved.game.id != game_id:
            return None

        save_running_game(mode, saved.game, window)
        return saved.game


def delete_running_game(mode: str, game_id: str, window: str | None = None) -> None:
    """Delete this game, but no other one that took its place. With `window`,
    only if the game still belongs to that window."""
    with _LOCK:
        saved = load_running_game(mode)

        if saved is None or saved.game.id != game_id:
            return

        if window is None or saved.window == window:
            _path(mode).unlink(missing_ok=True)


def delete_all_running_games() -> None:
    with _LOCK:
        for mode in RUNNING_MODES:
            try:
                _path(mode).unlink(missing_ok=True)
            except OSError:
                # The other games are deleted all the same.
                _LOGGER.warning("Could not delete %s", _path(mode), exc_info=True)


def _path(mode: str) -> Path:
    return RUNNING_DIR / f"{mode}.json"


def _put_aside(path: Path) -> None:
    timestamp = datetime.now().strftime(BACKUP_TIME_FORMAT)

    try:
        path.replace(path.with_name(f"damaged_{path.stem}_{timestamp}.json"))
    except OSError:
        _LOGGER.warning("Could not put %s aside", path, exc_info=True)
