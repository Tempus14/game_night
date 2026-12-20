import random

import pytest

from game_night.higher_lower import (
    HIGHER,
    LOWER,
    Item,
    ItemListError,
    SetRound,
    SetSpec,
    decode_file,
    format_number,
    parse_word_list,
    parse_number,
    start_game,
)


def _round(values: list[int], teams: str = "abc") -> SetRound:
    items = tuple(Item(f"w{index}", value) for index, value in enumerate(values))
    return SetRound("Set", "", items, tuple(teams))


def _play(set_round: SetRound, *guesses: str) -> SetRound:
    for guess in guesses:
        set_round = set_round.with_guess(guess).with_result_seen()

    return set_round


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("8849", 8849),
        (" -12 ", -12),
        ("1234.5", 1234.5),
        ("1234,5", 1234.5),
        ("1,234", 1.234),
        ("2.0", 2.0),
    ],
)
def test_a_point_or_a_comma_is_the_decimal_separator(raw, expected) -> None:
    value = parse_number(raw)

    assert value == expected
    assert type(value) is type(expected)


@pytest.mark.parametrize(
    "raw",
    ["1.234.567", "1,234.5", "1 234", "1.", ".5", "12 m", "abc", ""],
)
def test_thousands_separators_and_other_text_are_rejected(raw) -> None:
    with pytest.raises(ValueError):
        parse_number(raw)


@pytest.mark.parametrize(
    "text",
    [
        "Mountain;Height\nMount Everest;8849\nK2;8611,5\n",
        "Mountain\tHeight\nMount Everest\t8849\nK2\t8611,5\n",
        "\nMount Everest; 8849;;\n\nK2; 8611.5\n",
    ],
)
def test_word_lists_are_read_as_spreadsheets_save_them(text) -> None:
    assert parse_word_list(text).items == [
        Item("Mount Everest", 8849),
        Item("K2", 8611.5),
    ]


def test_the_value_header_is_the_title_of_a_word_list() -> None:
    assert parse_word_list("City;Area in km²\nBerlin;891,1").title == (
        "Area in km²"
    )
    assert parse_word_list("Berlin;891,1\nKöln;405").title == ""


@pytest.mark.parametrize(
    ("text", "message_key", "line_number", "params"),
    [
        ("A;1\nB;2;3", "hl.error_columns", 2, {"count": 3}),
        ("A;1\nB,2", "hl.error_separator", 2, {}),
        ("Mountain,Height\nK2,8611", "hl.error_separator", 1, {}),
        ("A;1\n;2", "hl.error_word", 2, {}),
        ("A;1\n\nB;two", "hl.error_number", 3, {"value": "two"}),
        ("A;1\nB;1.234,5", "hl.error_number", 2, {"value": "1.234,5"}),
    ],
)
def test_unreadable_lines_are_reported(
    text, message_key, line_number, params
) -> None:
    with pytest.raises(ItemListError) as error:
        parse_word_list(text)

    assert error.value.message_key == message_key
    assert error.value.line_number == line_number
    assert error.value.message_params == params


def test_a_header_below_empty_rows_is_found() -> None:
    word_list = parse_word_list(";\n;;\nMountain;Height\nK2;8611\nEverest;8849")

    assert (word_list.word_title, word_list.title) == ("Mountain", "Height")
    assert len(word_list.items) == 2


def test_a_header_may_contain_digits() -> None:
    word_list = parse_word_list("City;Population (2024)\nBerlin;3878100")

    assert word_list.title == "Population (2024)"


def test_a_typo_in_the_first_row_is_not_taken_for_a_header() -> None:
    with pytest.raises(ItemListError) as error:
        parse_word_list("Everest;8.849m\nK2;8611")

    assert error.value.message_key == "hl.error_number"
    assert error.value.line_number == 1


def test_unicode_text_from_excel_is_decoded() -> None:
    data = "Köln\t405\r\nBerlin\t891,1\r\n".encode("utf-16")

    assert parse_word_list(decode_file(data)).items == [
        Item("Köln", 405),
        Item("Berlin", 891.1),
    ]


def test_files_from_excel_on_windows_are_decoded() -> None:
    assert decode_file("Köln;405\n".encode("cp1252")) == "Köln;405\n"
    assert decode_file("\ufeffKöln;405\n".encode("utf-8")) == "Köln;405\n"


def test_numbers_are_formatted_for_the_language() -> None:
    assert format_number(1234567, "en") == "1,234,567"
    assert format_number(1234567, "de") == "1.234.567"
    assert format_number(1234.5, "de") == "1.234,5"


def test_each_word_is_compared_with_the_previous_one() -> None:
    set_round = _round([10, 20, 5, 7])

    turn = set_round.current_turn()
    assert (turn.team_id, turn.known.value, turn.new.value) == ("a", 10, 20)

    # The guess is wrong, but the next team compares with the revealed word.
    set_round = _play(set_round, LOWER)
    turn = set_round.current_turn()
    assert (turn.team_id, turn.known.value, turn.new.value) == ("b", 20, 5)


def test_equal_values_are_correct_for_both_guesses() -> None:
    for guess in (HIGHER, LOWER):
        set_round = _play(_round([10, 10, 3]), guess)

        assert set_round.guesses[0].correct


def test_eliminated_teams_are_skipped() -> None:
    set_round = _play(_round([1, 2, 3, 4, 5, 6]), HIGHER, LOWER, HIGHER)

    assert set_round.active_team_ids() == ["a", "c"]
    assert set_round.current_turn().team_id == "a"


def test_the_last_team_still_in_wins_and_the_rest_rank_by_elimination() -> None:
    # c is out first, then a. b is the last team still in.
    set_round = _play(_round([1, 2, 3, 4, 5, 6]), HIGHER, HIGHER, LOWER, LOWER)

    assert set_round.is_finished()
    assert set_round.current_turn() is None
    assert set_round.ranking() == {"b": 1, "a": 2, "c": 3}


def test_teams_still_in_share_first_place_when_the_words_run_out() -> None:
    set_round = _play(_round([1, 2, 3, 4]), LOWER, HIGHER, HIGHER)

    assert set_round.is_finished()
    assert set_round.words_left() == 0
    assert set_round.ranking() == {"b": 1, "c": 1, "a": 3}


def test_no_second_guess_while_the_result_is_shown() -> None:
    set_round = _round([1, 2, 3]).with_guess(LOWER)

    assert set_round.with_guess(HIGHER) == set_round


def test_the_last_guess_can_be_undone() -> None:
    before = _play(_round([1, 2, 3]), HIGHER)

    after = before.with_guess(LOWER).without_last_guess()

    assert after == before


def test_games_keep_the_leaderboard_order_in_every_set() -> None:
    spec = SetSpec("Set", "", tuple(Item(str(n), n) for n in range(8)))

    game = start_game(
        "Game",
        ["c", "a", "b"],
        [spec, spec],
        shuffle_teams=False,
        rng=random.Random(1),
    )

    assert [r.team_order for r in game.rounds] == [("c", "a", "b")] * 2
    assert sorted(game.rounds[0].items, key=lambda i: i.value) == list(spec.items)
    assert game.rounds[0].items != spec.items


def test_random_team_orders_are_shuffled_per_set() -> None:
    spec = SetSpec("Set", "", (Item("x", 1), Item("y", 2)))
    teams = list("abcdefgh")

    game = start_game(
        "Game",
        teams,
        [spec, spec],
        shuffle_teams=True,
        rng=random.Random(1),
    )

    orders = [r.team_order for r in game.rounds]
    assert all(sorted(order) == teams for order in orders)
    assert orders[0] != orders[1]


def test_only_finished_sets_count() -> None:
    # With two words, a set is over after the first guess.
    spec = SetSpec("Set", "", (Item("x", 1), Item("y", 2)))
    game = start_game("Game", ["a", "b"], [spec, spec], shuffle_teams=False)
    finished = _play(game.current_round, LOWER)

    game = game.with_current_round(finished).with_next_round()

    assert game.current == 1
    assert game.finished_rounds() == [(0, finished)]
    assert game.with_next_round() == game
