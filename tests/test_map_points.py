import random

import pytest

from game_night.map_points import (
    NAME_ANY,
    POINT_AND_NAME,
    MapRoundSpec,
    Miss,
    PointListError,
    distance_km,
    find_point,
    near_point,
    number_points,
    parse_point_list,
    points_to_text,
    start_game,
    view_for,
)


POINTS = number_points(
    [
        ("Hamburg", 53.55, 9.99),
        ("Berlin", 52.52, 13.40),
        ("Köln", 50.94, 6.96),
        ("München", 48.14, 11.58),
    ]
)


def _round(mode: str = POINT_AND_NAME, teams: str = "abc"):
    game = start_game(
        "Map",
        list(teams),
        [MapRoundSpec("Germany", mode, POINTS)],
        shuffle_teams=False,
    )
    return game.current_round.with_start()


def _id(name: str) -> str:
    return next(point.id for point in POINTS if point.name == name)


# Point lists


def test_points_are_numbered_from_north_to_south() -> None:
    assert [(point.id, point.name) for point in POINTS] == [
        ("1", "Hamburg"),
        ("2", "Berlin"),
        ("3", "Köln"),
        ("4", "München"),
    ]


def test_point_list_reads_names_with_and_without_positions() -> None:
    points = parse_point_list(
        "Cities;Latitude;Longitude\n"
        "Berlin;52,52;13.4\n"
        "\n"
        "Paris;;\n"
        "Rom\n"
    )

    assert points.title == "Cities"
    assert [(row.name, row.lat, row.lon) for row in points.rows] == [
        ("Berlin", 52.52, 13.4),
        ("Paris", None, None),
        ("Rom", None, None),
    ]
    assert [row.line_number for row in points.rows] == [2, 4, 5]


def test_point_list_uses_tabs_if_the_file_has_them() -> None:
    points = parse_point_list("Berlin\t52.5\t13.4\nKöln; Bonn\t50.9\t7.0\n")

    assert [row.name for row in points.rows] == ["Berlin", "Köln; Bonn"]


@pytest.mark.parametrize(
    ("text", "key", "line"),
    [
        ("Berlin;52.5\n", "map.error_columns", 1),
        ("Berlin;52.5;13.4\nParis;north;2.3\n", "map.error_number", 2),
        ("Berlin;52.5;13.4\nParis;48.8;200\n", "map.error_range", 2),
        ("Berlin;52.5;13.4\n;48.8;2.3\n", "map.error_name", 2),
        ("Köln\nBerlin\nKoeln\n", "map.error_duplicate", 3),
    ],
)
def test_point_list_errors_name_the_line(text, key, line) -> None:
    with pytest.raises(PointListError) as error:
        parse_point_list(text)

    assert error.value.message_key == key
    assert error.value.line_number == line


def test_point_list_with_positions_can_be_read_again() -> None:
    text = points_to_text(POINTS, ("Name", "Latitude", "Longitude"))
    rows = parse_point_list(text).rows

    assert [(row.name, row.lat, row.lon) for row in rows] == [
        (point.name, point.lat, point.lon) for point in POINTS
    ]


# Answers


@pytest.mark.parametrize("answer", ["köln", "Koeln", "KOLN", " Köln! "])
def test_answers_match_however_they_are_written(answer) -> None:
    assert find_point(list(POINTS), answer).name == "Köln"


def test_an_unknown_or_empty_answer_matches_nothing() -> None:
    assert find_point(list(POINTS), "Bremen") is None
    assert find_point(list(POINTS), " - ") is None


def test_a_place_close_to_a_point_may_be_meant_for_it() -> None:
    # Cologne Cathedral, as a search might find "Cologne".
    assert near_point(list(POINTS), 50.94, 6.958, all_points=POINTS).name == "Köln"
    # Bonn is 25 km from Köln: too far on a map of Germany.
    assert near_point(list(POINTS), 50.73, 7.10, all_points=POINTS) is None


def test_distance() -> None:
    assert distance_km(52.52, 13.40, 48.14, 11.58) == pytest.approx(504, abs=5)


def test_view_shows_all_points() -> None:
    lat, lon, zoom = view_for(POINTS)

    assert 48 < lat < 54
    assert 6 < lon < 14
    assert 4 < zoom < 7


# Point and name


def test_a_picked_point_is_shown_until_the_host_decides() -> None:
    map_round = _round().with_pending(_id("Berlin"))

    assert map_round.pending == _id("Berlin")
    assert map_round.current_team_id() == "a"
    assert _id("Berlin") not in [point.id for point in map_round.hidden_points()]

    map_round = map_round.with_decision(True)

    assert map_round.pending == ""
    assert map_round.named_point_ids() == {_id("Berlin"): "a"}
    assert map_round.current_team_id() == "b"


def test_a_wrong_name_reveals_the_point_and_puts_the_team_out() -> None:
    map_round = _round().with_pending(_id("Köln")).with_decision(False)

    assert map_round.active_team_ids() == ["b", "c"]
    assert map_round.missed_point_ids() == {_id("Köln")}
    assert map_round.named_point_ids() == {}
    assert len(map_round.hidden_points()) == 3


def test_only_one_point_can_be_picked_per_turn() -> None:
    map_round = _round().with_pending("1")

    assert map_round.with_pending("2").pending == "1"
    assert map_round.with_elimination() is map_round


def test_a_revealed_point_cannot_be_picked_again() -> None:
    map_round = _round().with_pending("1").with_decision(True)

    assert map_round.with_pending("1") is map_round


def test_a_picked_point_can_be_taken_back() -> None:
    map_round = _round().with_pending("1").with_decision(True).with_pending("2")

    map_round = map_round.without_last_turn()

    assert map_round.pending == ""
    assert map_round.named_point_ids() == {"1": "a"}

    map_round = map_round.without_last_turn()

    assert map_round.named_point_ids() == {}
    assert map_round.current_team_id() == "a"


def test_a_team_can_be_out_without_picking_a_point() -> None:
    map_round = _round().with_elimination()

    assert map_round.active_team_ids() == ["b", "c"]
    assert map_round.reveals == ()


# Name any place


def test_a_named_place_reveals_its_point() -> None:
    map_round = _round(NAME_ANY).with_named_point(_id("München"))

    assert map_round.named_point_ids() == {_id("München"): "a"}
    assert map_round.current_team_id() == "b"


def test_a_wrong_place_is_drawn_and_puts_the_team_out() -> None:
    paris = Miss("Paris", 48.86, 2.35)
    map_round = _round(NAME_ANY).with_elimination(paris)

    assert map_round.active_team_ids() == ["b", "c"]
    assert map_round.misses() == [paris]

    map_round = map_round.without_last_turn()

    assert map_round.misses() == []
    assert map_round.active_team_ids() == ["a", "b", "c"]


def test_points_cannot_be_picked_when_any_place_is_named() -> None:
    map_round = _round(NAME_ANY)

    assert map_round.with_pending("1") is map_round


# End of a round


def test_the_round_ends_when_all_points_are_revealed() -> None:
    map_round = _round(NAME_ANY)

    for point in POINTS:
        map_round = map_round.with_named_point(point.id)

    assert map_round.is_finished()
    assert map_round.current_team_id() is None
    assert map_round.ranking() == {"a": 1, "b": 1, "c": 1}


def test_the_round_does_not_end_while_the_last_point_is_picked() -> None:
    map_round = _round()

    for point in POINTS[:-1]:
        map_round = map_round.with_pending(point.id).with_decision(True)

    map_round = map_round.with_pending(POINTS[-1].id)

    assert not map_round.is_finished()
    assert map_round.with_decision(False).is_finished()


def test_the_last_team_in_wins() -> None:
    map_round = _round().with_elimination().with_elimination()

    assert map_round.is_finished()
    assert map_round.ranking() == {"c": 1, "b": 2, "a": 3}


def test_ending_the_round_hides_a_picked_point_again() -> None:
    map_round = _round().with_pending("1").with_end()

    assert map_round.is_finished()
    assert map_round.pending == ""
    assert len(map_round.hidden_points()) == len(POINTS)


def test_round_is_saved_with_its_points_and_turns() -> None:
    map_round = (
        _round(NAME_ANY)
        .with_named_point("1")
        .with_elimination(Miss("Paris", 48.86, 2.35))
    )

    saved = map_round.to_dict()

    assert saved["mode"] == NAME_ANY
    assert saved["points"][0] == {
        "id": "1",
        "name": "Hamburg",
        "lat": 53.55,
        "lon": 9.99,
    }
    assert saved["turns"] == [
        {"team_id": "a", "valid": True, "point": "1"},
        {
            "team_id": "b",
            "valid": False,
            "miss": {"name": "Paris", "lat": 48.86, "lon": 2.35},
        },
    ]


def test_random_team_orders_differ_per_round() -> None:
    game = start_game(
        "Map",
        list("abcdef"),
        [MapRoundSpec(str(number), POINT_AND_NAME, POINTS) for number in range(3)],
        shuffle_teams=True,
        rng=random.Random(4),
    )

    assert len({map_round.team_order for map_round in game.rounds}) > 1
    assert game.order_mode == "random"
