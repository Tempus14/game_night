import json

import pytest

from game_night.running_games import (
    RUNNING_DIR,
    delete_all_running_games,
    delete_running_game,
    load_running_game,
    save_running_game,
    take_over_running_game,
    update_running_game,
)
from game_night.sudden_death import RoundSpec, start_game


MODE = "name_one_more"


def _game():
    return start_game("", ["a", "b"], [RoundSpec("Rivers")], shuffle_teams=False)


def _started(game):
    return game.with_current_round(game.current_round.with_start())


def test_progress_is_saved_and_loaded() -> None:
    game = _game()
    assert load_running_game(MODE) is None

    save_running_game(MODE, game, "one")
    assert update_running_game(MODE, _started(game), "one")

    saved = load_running_game(MODE)
    assert (saved.game, saved.window) == (_started(game), "one")


def test_a_window_does_not_change_a_game_that_was_taken_over() -> None:
    game = _game()
    save_running_game(MODE, game, "one")

    assert take_over_running_game(MODE, game.id, "two") == game
    assert not update_running_game(MODE, _started(game), "one")
    delete_running_game(MODE, game.id, "one")

    assert load_running_game(MODE).game == game


def test_an_ended_game_does_not_come_back() -> None:
    game = _game()
    save_running_game(MODE, game, "one")
    delete_running_game(MODE, game.id)

    assert not update_running_game(MODE, _started(game), "one")
    assert take_over_running_game(MODE, game.id, "two") is None
    assert load_running_game(MODE) is None


def test_only_the_same_game_is_deleted() -> None:
    game = _game()
    save_running_game(MODE, game, "one")

    delete_running_game(MODE, "other")
    assert load_running_game(MODE).game == game

    delete_all_running_games()
    assert load_running_game(MODE) is None


@pytest.mark.parametrize("content", ["", "{", "[]", "{}", '{"version": 99}'])
def test_a_damaged_file_is_put_aside(content) -> None:
    RUNNING_DIR.mkdir(parents=True)
    (RUNNING_DIR / f"{MODE}.json").write_text(content, encoding="utf-8")

    assert load_running_game(MODE) is None
    assert [path.read_text(encoding="utf-8") for path in RUNNING_DIR.iterdir()] == [
        content
    ]


def test_a_damaged_time_is_put_aside() -> None:
    save_running_game(MODE, _game(), "one")
    path = RUNNING_DIR / f"{MODE}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "saved_at": "soon"}), encoding="utf-8")

    assert load_running_game(MODE) is None
