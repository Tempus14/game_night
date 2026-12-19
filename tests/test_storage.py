import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import pytest

from game_night import storage
from game_night.models import AppState, Team
from game_night.storage import (
    BACKUP_DIR,
    STATE_PATH,
    StateFileError,
    latest_backup,
    load_state,
    replace_damaged_state,
    save_state,
    update_state,
)


def _add_team(name: str):
    return lambda state: replace(
        state,
        teams=[*state.teams, Team.create(name)],
    )


def test_save_and_load_round_trip() -> None:
    state = AppState(teams=[Team(id="a", name="Älpha")])

    save_state(state)

    assert load_state() == state


def test_update_state_applies_change_to_latest_saved_state() -> None:
    update_state(_add_team("Alpha"))
    update_state(_add_team("Beta"))

    assert [team.name for team in load_state().teams] == ["Alpha", "Beta"]


def test_update_state_keeps_every_parallel_change() -> None:
    names = [f"Team {number}" for number in range(20)]

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda name: update_state(_add_team(name)), names))

    assert sorted(team.name for team in load_state().teams) == sorted(names)


def test_update_state_saves_nothing_if_the_change_fails() -> None:
    update_state(_add_team("Alpha"))

    def fail(state: AppState) -> AppState:
        raise ValueError

    with pytest.raises(ValueError):
        update_state(fail)

    assert [team.name for team in load_state().teams] == ["Alpha"]


def test_a_failed_backup_is_not_a_failed_save(monkeypatch) -> None:
    def fail(*args) -> None:
        raise PermissionError

    monkeypatch.setattr(storage.shutil, "copy2", fail)

    update_state(_add_team("Alpha"))

    assert [team.name for team in load_state().teams] == ["Alpha"]


def test_data_folder_does_not_depend_on_the_working_directory(tmp_path) -> None:
    project = Path(__file__).resolve().parent.parent
    env = {**os.environ, "PYTHONPATH": str(project)}
    del env["GAME_NIGHT_DATA_DIR"]

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from game_night.storage import STATE_PATH; print(STATE_PATH)",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )

    assert Path(result.stdout.strip()) == project / "data" / "state.json"


@pytest.mark.parametrize(
    "content",
    [b"", b"{", b"[]", b'{"teams": [{}]}', b'{"teams": null}', b"\xff"],
)
def test_load_state_reports_a_damaged_file(content: bytes) -> None:
    STATE_PATH.parent.mkdir()
    STATE_PATH.write_bytes(content)

    with pytest.raises(StateFileError):
        load_state()


def test_latest_backup_skips_damaged_backups() -> None:
    assert latest_backup() is None

    save_state(AppState(teams=[Team(id="a", name="Alpha")]))
    newest = BACKUP_DIR / "state_29990101_000000_000000.json"
    newest.write_text("{", encoding="utf-8")

    assert [team.name for team in latest_backup().state.teams] == ["Alpha"]


def test_replace_damaged_state_keeps_a_readable_state() -> None:
    state = AppState(teams=[Team(id="a", name="Alpha")])
    save_state(state)

    replace_damaged_state(AppState())

    assert load_state() == state
