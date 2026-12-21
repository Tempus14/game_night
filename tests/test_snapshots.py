import json

import pytest

from game_night import higher_lower, map_points, sudden_death
from game_night.snapshots import (
    RUNNING_MODES,
    SnapshotError,
    game_from_snapshot,
    game_to_snapshot,
)


def _play(game, *changes):
    for change in changes:
        game = game.with_current_round(change(game.current_round))

    return game


def _higher_lower():
    items = tuple(higher_lower.Item(f"Wört {n}", n + 0.5 * (n % 2)) for n in range(6))
    game = higher_lower.start_game(
        "Game",
        ["a", "b", "c"],
        [higher_lower.SetSpec("One", "m", items), higher_lower.SetSpec("", "", items)],
        shuffle_teams=True,
    )
    return _play(
        game,
        lambda r: r.with_guess("higher").with_result_seen(),
        lambda r: r.with_guess("lower"),
    )


def _name_one_more():
    game = sudden_death.start_game(
        "",
        ["a", "b", "c"],
        [sudden_death.RoundSpec("Rivers", 10, True), sudden_death.RoundSpec("")],
        shuffle_teams=False,
    )
    return _play(
        game,
        lambda r: r.with_start("Lakes"),
        lambda r: r.with_answer("Ä"),
        lambda r: r.with_elimination(),
    )


def _map_points():
    points = map_points.number_points(
        [("Köln", 50.9, 6.9), ("Berlin", 52.5, 13.4), ("Rom", 41.9, 12.5)]
    )
    game = map_points.start_game(
        "Map",
        ["a", "b", "c"],
        [map_points.MapRoundSpec("Cities", map_points.NAME_ANY, points, 15)],
        shuffle_teams=False,
    )
    return _play(
        game,
        lambda r: r.with_start(),
        lambda r: r.with_named_point("1"),
        lambda r: r.with_elimination(map_points.Miss("Paris", 48.8, 2.3)),
        lambda r: r.with_pending("2", shown=True),
    )


GAMES = {
    "higher_lower": _higher_lower,
    "name_one_more": _name_one_more,
    "map_points": _map_points,
}


def test_every_running_mode_is_tested() -> None:
    assert set(GAMES) == set(RUNNING_MODES)


@pytest.mark.parametrize("mode", RUNNING_MODES)
def test_a_running_game_is_the_same_after_loading(mode) -> None:
    game = GAMES[mode]()
    data = json.loads(json.dumps(game_to_snapshot(game)))

    assert game_from_snapshot(mode, data) == game


@pytest.mark.parametrize("mode", RUNNING_MODES)
@pytest.mark.parametrize(
    "change",
    [
        {"rounds": []},
        {"rounds": None},
        {"current": 9},
        {"team_ids": ["a", "x"]},
        {"id": ""},
        {"unknown": 1},
        {"name": 5},
        {"current": 0.0},
    ],
)
def test_a_snapshot_that_does_not_fit_is_refused(mode, change) -> None:
    data = json.loads(json.dumps(game_to_snapshot(GAMES[mode]())))

    with pytest.raises(SnapshotError):
        game_from_snapshot(mode, {**data, **change})


def test_a_word_without_a_number_is_refused() -> None:
    data = json.loads(json.dumps(game_to_snapshot(_higher_lower())))
    data["rounds"][0]["items"][0]["value"] = "8849"

    with pytest.raises(SnapshotError):
        game_from_snapshot("higher_lower", data)


def test_a_snapshot_with_an_unknown_point_is_refused() -> None:
    data = json.loads(json.dumps(game_to_snapshot(_map_points())))
    data["rounds"][0]["pending"] = "99"

    with pytest.raises(SnapshotError):
        game_from_snapshot("map_points", data)


@pytest.mark.parametrize("data", [None, [], "x", {}])
def test_something_else_is_refused(data) -> None:
    with pytest.raises(SnapshotError):
        game_from_snapshot("higher_lower", data)
