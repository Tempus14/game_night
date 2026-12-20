import random

from game_night.sudden_death import (
    LETTERS,
    EliminationRound,
    RoundSpec,
    start_game,
)


def _round(teams: str = "abc", *, letters: bool = False) -> EliminationRound:
    return EliminationRound(
        "Category",
        tuple(teams),
        letters=LETTERS if letters else (),
    ).with_start()


def _play(elimination_round: EliminationRound, moves: str) -> EliminationRound:
    """`+` is a valid answer, `x` an elimination."""
    for move in moves:
        if move == "+":
            elimination_round = elimination_round.with_answer()
        else:
            elimination_round = elimination_round.with_elimination()

    return elimination_round


def test_teams_take_turns_in_order() -> None:
    elimination_round = _round()
    teams = []

    for _ in range(4):
        teams.append(elimination_round.current_team_id())
        elimination_round = elimination_round.with_answer()

    assert teams == ["a", "b", "c", "a"]


def test_an_eliminated_team_is_skipped() -> None:
    elimination_round = _play(_round(), "+x")

    assert elimination_round.active_team_ids() == ["a", "c"]
    assert elimination_round.current_team_id() == "c"
    assert _play(elimination_round, "+").current_team_id() == "a"


def test_the_last_team_in_wins_at_once() -> None:
    elimination_round = _play(_round(), "x+x")

    assert elimination_round.is_finished()
    assert elimination_round.current_team_id() is None
    assert elimination_round.ranking() == {"b": 1, "c": 2, "a": 3}


def test_nothing_happens_after_the_round_is_finished() -> None:
    elimination_round = _play(_round("ab"), "x")

    assert elimination_round.with_answer() == elimination_round
    assert elimination_round.with_elimination() == elimination_round


def test_no_turn_before_the_round_starts() -> None:
    elimination_round = EliminationRound("", ("a", "b"))

    assert elimination_round.current_team_id() is None
    assert elimination_round.with_answer() == elimination_round
    assert elimination_round.with_start("Rivers").name == "Rivers"
    assert elimination_round.with_start().current_team_id() == "a"


def test_teams_still_in_share_first_place_when_the_host_ends_the_round() -> None:
    elimination_round = _play(_round("abcd"), "+x").with_end()

    assert elimination_round.is_finished()
    assert elimination_round.ranking() == {"a": 1, "c": 1, "d": 1, "b": 4}


def test_undo_takes_back_the_last_click() -> None:
    elimination_round = _play(_round(), "+x").with_end()

    elimination_round = elimination_round.without_last_turn()
    assert not elimination_round.is_finished()
    assert len(elimination_round.turns) == 2

    elimination_round = elimination_round.without_last_turn()
    assert elimination_round.active_team_ids() == ["a", "b", "c"]
    assert elimination_round.current_team_id() == "b"


def test_a_letter_can_only_be_used_once() -> None:
    elimination_round = _round(letters=True).with_answer("A")

    assert elimination_round.used_letters() == ["A"]
    assert "A" not in elimination_round.free_letters()
    assert elimination_round.with_answer("A") == elimination_round
    assert elimination_round.with_answer("Ä").used_letters() == ["A", "Ä"]


def test_a_round_with_letters_needs_a_letter() -> None:
    with_letters = _round(letters=True)
    without_letters = _round()

    assert with_letters.with_answer() == with_letters
    assert without_letters.with_answer("A") == without_letters


def test_undo_frees_the_letter_again() -> None:
    elimination_round = _round(letters=True).with_answer("B")

    assert "B" in elimination_round.without_last_turn().free_letters()


def test_letters_include_umlauts() -> None:
    assert len(LETTERS) == 29
    assert LETTERS[-3:] == ("Ä", "Ö", "Ü")


def test_random_team_orders_differ_per_round() -> None:
    specs = [RoundSpec(f"Round {number}") for number in range(5)]

    game = start_game(
        "",
        list("abcdef"),
        specs,
        shuffle_teams=True,
        rng=random.Random(1),
    )

    orders = {elimination_round.team_order for elimination_round in game.rounds}
    assert len(orders) > 1
    assert game.team_ids == tuple("abcdef")
    assert game.order_mode == "random"


def test_rounds_keep_their_settings() -> None:
    game = start_game(
        "Game",
        ["a", "b"],
        [RoundSpec("Rivers", 10, True), RoundSpec("", 0, False)],
        shuffle_teams=False,
    )

    first, second = game.rounds
    assert (first.name, first.turn_seconds, first.letters) == (
        "Rivers",
        10,
        LETTERS,
    )
    assert (second.turn_seconds, second.letters) == (0, ())
    assert first.team_order == ("a", "b")


def test_next_round_only_after_the_round_is_finished() -> None:
    game = start_game(
        "",
        ["a", "b"],
        [RoundSpec("1"), RoundSpec("2")],
        shuffle_teams=False,
    )

    assert game.with_next_round() == game

    game = game.with_current_round(
        _play(game.current_round.with_start(), "x")
    )
    game = game.with_next_round()

    assert game.current == 1
    assert [index for index, _ in game.finished_rounds()] == [0]


def test_saved_round_lists_every_turn() -> None:
    elimination_round = _round("ab", letters=True).with_answer("Z")
    elimination_round = elimination_round.with_elimination()

    assert elimination_round.to_dict() == {
        "name": "Category",
        "team_order": ["a", "b"],
        "turn_seconds": 0,
        "letters": "".join(LETTERS),
        "turns": [
            {"team_id": "a", "valid": True, "letter": "Z"},
            {"team_id": "b", "valid": False},
        ],
        "ended": False,
        "ranking": {"a": 1, "b": 2},
    }


def test_every_game_has_its_own_id() -> None:
    first, second = (
        start_game("", ["a", "b"], [RoundSpec("")], shuffle_teams=False)
        for _ in range(2)
    )

    assert first.id and second.id
    assert first.id != second.id
