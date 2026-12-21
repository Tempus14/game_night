import random

import pytest

from game_night.map_points import (
    DEFAULT_MAP_SIZE,
    NAME_ANY,
    POINT_AND_NAME,
    WORLD_PIXELS,
    MapPoint,
    MapRoundSpec,
    Miss,
    PointListError,
    distance_km,
    find_point,
    near_point,
    number_points,
    parse_point_list,
    points_to_text,
    layout,
    mercator_y,
    search_bounds,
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
        ("Berlin;52.5;13.4\nParis;48.8;200\n", "map.error_lon_range", 2),
        ("Berlin;52.5;13.4\nParis;98.8;20\n", "map.error_lat_range", 2),
        ("Berlin;52.5;13.4\n;48.8;2.3\n", "map.error_name", 2),
        ("Köln\nBerlin\nKoeln\n", "map.error_duplicate", 3),
    ],
)
def test_point_list_errors_name_the_line(text, key, line) -> None:
    with pytest.raises(PointListError) as error:
        parse_point_list(text)

    assert error.value.message_key == key
    assert error.value.line_number == line


def test_point_list_reads_commas_with_decimal_points() -> None:
    points = parse_point_list("Name,Lat,Lon\nBerlin,52.52,13.4\nRom,41.9,12.5\n")

    assert points.title == "Name"
    assert [(row.name, row.lat) for row in points.rows] == [
        ("Berlin", 52.52),
        ("Rom", 41.9),
    ]


def test_comma_files_may_quote_names_and_leave_positions_empty() -> None:
    points = parse_point_list(
        'Name,Latitude,Longitude\n"Washington, D.C.",38.9,-77.0\nBerlin,,\n'
    )

    assert points.title == "Name"
    assert [(row.name, row.lat) for row in points.rows] == [
        ("Washington, D.C.", 38.9),
        ("Berlin", None),
    ]


def test_names_with_commas_are_kept_without_positions() -> None:
    points = parse_point_list("Frankfurt, Oder\nHalle, Saale\n")

    assert [row.name for row in points.rows] == ["Frankfurt, Oder", "Halle, Saale"]


def test_point_list_reads_minus_signs_from_wikipedia() -> None:
    points = parse_point_list("Buenos Aires;\u221234.6;\u221258.4\n")

    assert (points.title, points.rows[0].lat, points.rows[0].lon) == ("", -34.6, -58.4)


def test_a_single_word_header_is_the_title() -> None:
    points = parse_point_list("Hauptstädte\nBerlin\nParis\n")

    assert points.title == "Hauptstädte"
    assert [row.name for row in points.rows] == ["Berlin", "Paris"]


def test_a_name_needs_a_letter() -> None:
    with pytest.raises(PointListError) as error:
        parse_point_list("Berlin\n???\n")

    assert error.value.message_key == "map.error_name"


def test_a_world_map_is_not_centred_on_the_pacific() -> None:
    world = number_points(
        [
            ("London", 51.5, -0.1),
            ("Tokyo", 35.7, 139.7),
            ("Washington", 38.9, -77.0),
            ("Lima", -12.0, -77.0),
            ("Canberra", -35.3, 149.1),
        ]
    )
    lat, lon, zoom = view_for(world)

    assert -60 < lon < 60


def test_view_keeps_points_across_the_180th_meridian_together() -> None:
    islands = number_points([("Fiji", -17.7, 178.0), ("Samoa", -13.8, -172.1)])
    lat, lon, zoom = view_for(islands)

    assert -180 <= lon <= 180 and (lon > 170 or lon < -170)
    assert zoom > 3
    assert search_bounds(islands) is None


@pytest.mark.parametrize(
    ("places", "wrong"),
    [
        (
            [("Tokyo", 35.7, 139.7), ("Honolulu", 21.3, -157.9), ("Guam", 13.4, 144.8)],
            Miss("London", 51.5, -0.1),
        ),
        ([("Suva", -18.1, 178.4), ("Apia", -13.8, -171.8)], Miss("Berlin", 52.5, 13.4)),
        ([("Tokyo", 35.7, 139.7), ("Osaka", 34.7, 135.5)], Miss("San Francisco", 37.8, -122.4)),
    ],
)
def test_layout_keeps_points_and_wrong_place_in_view(places, wrong) -> None:
    points = number_points(places)

    drawn = layout(points, [], wrong)
    lat, lon, zoom = drawn.view

    assert -180 <= lon <= 180
    for value in [*drawn.point_lons.values(), *drawn.miss_lons]:
        assert abs(value - lon) / 360 * WORLD_PIXELS * 2**zoom <= DEFAULT_MAP_SIZE[0] / 2


@pytest.mark.parametrize("size", [(400, 360), (840, 780), (1400, 950), (500, 900)])
def test_points_fill_the_map_whatever_its_size(size) -> None:
    lat, lon, zoom = view_for(POINTS, size)
    pixels = WORLD_PIXELS * 2**zoom
    across = [2 * abs(point.lon - lon) / 360 * pixels for point in POINTS]
    down = [2 * abs(mercator_y(point.lat) - mercator_y(lat)) * pixels for point in POINTS]
    share = max(max(across) / size[0], max(down) / size[1])

    assert max(across) < size[0] and max(down) < size[1]
    assert share > 0.6


def test_layout_without_wrong_place_fits_the_points() -> None:
    drawn = layout(POINTS, [Miss("Sydney", -33.9, 151.2)], None)

    assert drawn.view == view_for(POINTS)


def test_point_list_with_positions_can_be_read_again() -> None:
    text = points_to_text(POINTS, ("Name", "Latitude", "Longitude"))
    rows = parse_point_list(text).rows

    assert [(row.name, row.lat, row.lon) for row in rows] == [
        (point.name, point.lat, point.lon) for point in POINTS
    ]


def test_a_tab_does_not_break_the_downloaded_list() -> None:
    points = (MapPoint("1", "New\tYork", 40.7, -74.0),)
    point_list = parse_point_list(points_to_text(points, ("Big\tcities", "Lat", "Lon")))

    assert point_list.title == "Big cities"
    assert [row.name for row in point_list.rows] == ["New York"]


def test_point_list_keeps_its_category_and_special_names() -> None:
    names = ["Foo; Bar", '"Quoted" place', "Washington, D.C."]
    points = tuple(
        MapPoint(str(number), name, number, number)
        for number, name in enumerate(names, start=1)
    )
    text = points_to_text(points, ("Capitals; big", "Latitude", "Longitude"))
    point_list = parse_point_list(text)

    assert point_list.title == "Capitals; big"
    assert [row.name for row in point_list.rows] == names


# Answers


@pytest.mark.parametrize("answer", ["köln", "Koeln", "KOLN", " Köln! "])
def test_answers_match_however_they_are_written(answer) -> None:
    assert find_point(list(POINTS), answer).name == "Köln"


@pytest.mark.parametrize(
    ("name", "answer"),
    [
        ("Łódź", "Lodz"),
        ("Tromsø", "Tromso"),
        ("Tromsø", "Tromsoe"),
        ("Đà Nẵng", "Da Nang"),
        ("Ærøskøbing", "Aeroskobing"),
        ("Þingvellir", "Thingvellir"),
        ("Diyarbakır", "Diyarbakir"),
        ("Gießen", "Giessen"),
        ("Västerås", "Vasteras"),
        ("Västerås", "Vaesteras"),
        ("Västerås", "Vaesteraas"),
        ("Håkøya", "Hakoeya"),
        ("Nuku\u02bbalofa", "Nuku'alofa"),
        ("Mu\u0308nchen", "Muenchen"),
        ("München", "Mu\u0308nchen"),
    ],
)
def test_special_letters_can_be_typed_without_them(name, answer) -> None:
    assert find_point([MapPoint("1", name, 0, 0)], answer) is not None


def test_an_unknown_or_empty_answer_matches_nothing() -> None:
    assert find_point(list(POINTS), "Bremen") is None
    assert find_point(list(POINTS), " - ") is None


def test_a_place_close_to_a_point_may_be_meant_for_it() -> None:
    # Cologne Cathedral, as a search might find "Cologne".
    assert near_point(POINTS, 50.94, 6.958).name == "Köln"
    # Bonn is 25 km from Köln: too far on a map of Germany.
    assert near_point(POINTS, 50.73, 7.10) is None


def test_a_neighbouring_town_is_not_close_on_a_large_map() -> None:
    world = number_points(
        [("Ottawa", 45.42, -75.70), ("Sydney", -33.87, 151.21), ("Rome", 41.9, 12.5)]
    )

    # Montreal is 165 km from Ottawa.
    assert near_point(world, 45.50, -73.57) is None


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
    # Not decided before the name is shown.
    assert map_round.with_decision(True) is map_round

    map_round = map_round.with_shown().with_decision(True)

    assert map_round.pending == ""
    assert map_round.named_point_ids() == {_id("Berlin"): "a"}
    assert map_round.current_team_id() == "b"


def test_a_wrong_name_reveals_the_point_and_puts_the_team_out() -> None:
    map_round = _round().with_pending(_id("Köln")).with_shown().with_decision(False)

    assert map_round.active_team_ids() == ["b", "c"]
    assert map_round.missed_point_ids() == {_id("Köln")}
    assert map_round.named_point_ids() == {}
    assert len(map_round.hidden_points()) == 3


def test_another_point_can_be_picked_until_the_name_is_shown() -> None:
    map_round = _round().with_pending("1").with_pending("2")

    assert map_round.pending == "2"

    map_round = map_round.with_shown()

    assert map_round.with_pending("3").pending == "2"
    assert map_round.with_elimination() is map_round


def test_out_after_picking_keeps_the_point_hidden() -> None:
    map_round = _round().with_pending("1").with_elimination()

    assert map_round.active_team_ids() == ["b", "c"]
    assert map_round.pending == ""
    assert len(map_round.hidden_points()) == len(POINTS)


def test_a_revealed_point_cannot_be_picked_again() -> None:
    map_round = _round().with_pending("1").with_shown().with_decision(True)

    assert map_round.with_pending("1") is map_round


def test_a_shown_name_cannot_be_taken_back() -> None:
    map_round = _round().with_pending("1").with_shown()

    assert map_round.without_last_turn() is map_round
    assert map_round.with_end() is map_round


def test_a_picked_point_can_be_taken_back() -> None:
    map_round = _round().with_pending("1").with_shown().with_decision(True).with_pending("2")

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


def test_a_place_close_to_a_point_is_decided_like_a_picked_one() -> None:
    map_round = _round(NAME_ANY).with_pending("3", shown=True)

    assert map_round.shown
    assert map_round.with_decision(False).missed_point_ids() == {"3"}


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
        map_round = map_round.with_pending(point.id).with_shown().with_decision(True)

    map_round = map_round.with_pending(POINTS[-1].id)

    assert not map_round.is_finished()
    assert map_round.with_shown().with_decision(False).is_finished()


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
