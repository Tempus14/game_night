from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest

from game_night.models import AppState, Team
from game_night.storage import load_state, save_state, update_state


@pytest.fixture(autouse=True)
def _run_in_temp_dir(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)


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
