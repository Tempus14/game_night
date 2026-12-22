import shutil
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from game_night import geo, running_games, storage, views
from game_night.models import AppState, GameResult, Team
from game_night.running_games import load_running_game, save_running_game
from game_night.storage import BACKUP_DIR, STATE_PATH, load_state, save_state
from game_night.views import map_points_game, running, saving


APP_PATH = Path(__file__).parent.parent / "app.py"
TEAMS = [
    Team(id="a", name="Alpha"),
    Team(id="b", name="Beta"),
    Team(id="c", name="Gamma"),
]


@pytest.fixture(autouse=True)
def _saved_teams(_empty_data_dir) -> None:
    save_state(AppState(teams=TEAMS))


def _open(view: str) -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    return _switch(app, view)


def _switch(app: AppTest, view: str) -> AppTest:
    # AppTest.switch_page only knows pages from files. A page from a function
    # is found by the hash of its URL path, which is the view id.
    app._page_hash = calc_hash(view)
    app.run()
    assert not app.exception
    assert _view(app) == view

    if view.endswith("_game"):
        # Streamlit warns if a widget has both a default and a kept value.
        assert not app.warning

    return app


def _view(app: AppTest) -> str:
    return app.session_state["_rendered_view"][0]


def _click(app: AppTest, label: str) -> AppTest:
    next(button for button in app.button if button.label == label).click()
    app.run()
    assert not app.exception
    return app


def _errors(app: AppTest) -> list[str]:
    return [error.value for error in app.error]


def _save_simple_game(app: AppTest, name: str) -> None:
    app.text_input(key="simple_game_name").set_value(name)

    for points, team in enumerate(TEAMS):
        app.number_input(key=f"simple_points_{team.id}").set_value(points)

    _click(app, "Save result")


def _enter_cut(app: AppTest, team_id: str, part_a: float, part_b: float) -> None:
    app.number_input(key=f"cutting_1_{team_id}_a").set_value(part_a)
    app.number_input(key=f"cutting_1_{team_id}_b").set_value(part_b)


@pytest.mark.parametrize(
    ("view", "name_key", "input_key", "value"),
    [
        ("simple_game", "simple_game_name", "simple_points_a", 7),
        (
            "multi_round_game",
            "multi_round_game_name",
            "multi_round_points_2_a",
            7,
        ),
        ("cutting_game", "cutting_game_name", "cutting_2_a_a", 48.5),
        (
            "name_one_more_game",
            "name_one_more_name",
            "name_one_more_round_2_seconds",
            25,
        ),
        (
            "map_points_game",
            "map_points_name",
            "map_points_round_2_seconds",
            25,
        ),
    ],
)
def test_inputs_survive_switching_views(view, name_key, input_key, value) -> None:
    app = _open(view)
    app.text_input(key=name_key).set_value("Quiz")
    app.number_input(key=input_key).set_value(value)
    app.run()

    _switch(app, "scoreboard")
    _switch(app, "history")
    _switch(app, view)
    app.run()

    assert app.text_input(key=name_key).value == "Quiz"
    assert app.number_input(key=input_key).value == value


def test_inputs_survive_switching_language() -> None:
    app = _open("multi_round_game")
    app.number_input(key="multi_round_round_count").set_value(5).run()
    app.number_input(key="multi_round_points_5_a").set_value(7).run()

    app.segmented_control(key="locale").set_value("de").run()

    assert _view(app) == "multi_round_game"
    assert app.number_input(key="multi_round_round_count").value == 5
    assert app.number_input(key="multi_round_points_5_a").value == 7


def test_input_mode_survives_switching_language() -> None:
    app = _open("multi_round_game")
    app.radio(key="multi_round_input_mode").set_value("rank").run()
    app.number_input(key="multi_round_rank_a").set_value(3).run()

    app.segmented_control(key="locale").set_value("de").run()

    assert app.radio(key="multi_round_input_mode").value == "rank"
    assert app.number_input(key="multi_round_rank_a").value == 3


def test_language_survives_going_to_the_scoreboard_after_saving() -> None:
    app = _open("history")
    app.segmented_control(key="locale").set_value("de").run()

    # Set by saving a game. Simulated here, because AppTest fails on game
    # views in German: their radios translate their options.
    app.session_state["_target_view"] = "scoreboard"
    app.run()

    assert not app.exception
    assert _view(app) == "scoreboard"
    assert app.session_state["locale"] == "de"


def test_inputs_are_cleared_after_saving() -> None:
    app = _open("simple_game")
    _save_simple_game(app, "Darts")
    assert _view(app) == "scoreboard"

    # Checked directly: reopening the view after a rerun fails in AppTest on
    # older Streamlit versions, although it works in the app.
    assert "simple_game_name" not in app.session_state
    assert "simple_points_c" not in app.session_state


def test_reducing_rounds_keeps_a_valid_active_round() -> None:
    app = _open("multi_round_game")
    app.radio(key="multi_round_active_round").set_value(3).run()
    app.number_input(key="multi_round_round_count").set_value(2).run()

    assert not app.exception
    assert app.radio(key="multi_round_active_round").value == 2


@pytest.mark.parametrize(
    ("view", "input_key"),
    [
        ("multi_round_game", "multi_round_points_3_a"),
        ("cutting_game", "cutting_3_a_a"),
    ],
)
def test_inputs_survive_lowering_the_round_count(view, input_key) -> None:
    mode = view.removesuffix("_game")
    app = _open(view)
    app.number_input(key=input_key).set_value(7).run()

    app.number_input(key=f"{mode}_round_count").set_value(2).run()
    app.run()
    app.number_input(key=f"{mode}_round_count").set_value(3).run()

    assert app.number_input(key=input_key).value == 7


def test_hidden_inputs_survive_switching_views() -> None:
    app = _open("multi_round_game")
    app.number_input(key="multi_round_points_3_a").set_value(7).run()
    app.number_input(key="multi_round_round_count").set_value(2).run()

    _switch(app, "scoreboard")
    _switch(app, "multi_round_game")
    app.number_input(key="multi_round_round_count").set_value(3).run()

    assert app.number_input(key="multi_round_points_3_a").value == 7


def test_points_survive_switching_the_input_mode() -> None:
    app = _open("simple_game")
    app.radio(key="simple_point_direction").set_value("penalty").run()
    app.number_input(key="simple_points_a").set_value(7).run()

    app.radio(key="simple_input_mode").set_value("rank").run()
    app.radio(key="simple_input_mode").set_value("points").run()

    assert app.number_input(key="simple_points_a").value == 7
    assert app.radio(key="simple_point_direction").value == "penalty"


def test_hidden_inputs_are_cleared_after_saving() -> None:
    app = _open("simple_game")
    app.radio(key="simple_input_mode").set_value("rank").run()
    app.number_input(key="simple_rank_a").set_value(3).run()
    app.radio(key="simple_input_mode").set_value("points").run()

    _save_simple_game(app, "Darts")

    assert "simple_rank_a" not in app.session_state


def test_inputs_hidden_while_saving_are_cleared() -> None:
    app = _open("multi_round_game")
    app.text_input(key="multi_round_game_name").set_value("Quiz")

    for number in (1, 3):
        for points, team in enumerate(TEAMS):
            key = f"multi_round_points_{number}_{team.id}"
            app.number_input(key=key).set_value(points)

    app.run()

    # Streamlit can handle the new round count and the click in one run.
    app.number_input(key="multi_round_round_count").set_value(2)
    _click(app, "End Game and Save Result")

    assert [game.name for game in load_state().games] == ["Quiz"]
    assert "multi_round_points_3_a" not in app.session_state


def test_kept_rank_is_reported_after_a_team_was_removed() -> None:
    app = _open("simple_game")
    app.text_input(key="simple_game_name").set_value("Darts")
    app.radio(key="simple_input_mode").set_value("rank").run()
    app.number_input(key="simple_rank_a").set_value(3).run()
    _switch(app, "teams")
    app.button(key="remove_c").click().run()

    _switch(app, "simple_game")
    app.number_input(key="simple_rank_b").set_value(1)
    _click(app, "Save result")

    assert _errors(app) == ["Alpha: Ranks must be between 1 and 2."]


@pytest.mark.parametrize("view", ["simple", "multi_round"])
def test_a_forgotten_rank_is_not_taken_for_a_tie(view) -> None:
    app = _open(f"{view}_game")
    app.text_input(key=f"{view}_game_name").set_value("Darts")
    app.radio(key=f"{view}_input_mode").set_value("rank").run()
    app.number_input(key=f"{view}_rank_a").set_value(1)
    app.number_input(key=f"{view}_rank_b").set_value(2)
    save = "Save result" if view == "simple" else "End Game and Save Result"

    _click(app, save)

    assert _errors(app) == ["Gamma: The rank is missing."]
    assert load_state().games == []

    app.number_input(key=f"{view}_rank_c").set_value(3)
    _click(app, save)

    assert load_state().games[0].ranking == {"a": 1, "b": 2, "c": 3}


@pytest.mark.parametrize("direction", ["score", "penalty"])
def test_forgotten_points_are_not_taken_for_zero(direction) -> None:
    app = _open("simple_game")
    app.text_input(key="simple_game_name").set_value("Darts")
    app.radio(key="simple_point_direction").set_value(direction)
    app.number_input(key="simple_points_a").set_value(5)
    app.number_input(key="simple_points_b").set_value(8)

    _click(app, "Save result")

    assert _errors(app) == [
        "Points are missing for: Gamma. Enter 0 for a team without points."
    ]
    assert load_state().games == []

    app.number_input(key="simple_points_c").set_value(0)
    _click(app, "Save result")

    expected = {
        "score": {"a": 2, "b": 1, "c": 3},
        "penalty": {"a": 2, "b": 3, "c": 1},
    }
    assert load_state().games[0].ranking == expected[direction]


def test_forgotten_points_in_a_round_are_reported() -> None:
    app = _open("multi_round_game")
    app.text_input(key="multi_round_game_name").set_value("Quiz")
    app.radio(key="multi_round_point_direction").set_value("penalty")

    _click(app, "End Game and Save Result")

    assert _errors(app) == [
        "Enter the points of at least one round before saving."
    ]

    for team_id, points in {"a": 5, "b": 8, "c": 9}.items():
        app.number_input(key=f"multi_round_points_1_{team_id}").set_value(points)

    app.number_input(key="multi_round_points_2_a").set_value(1)
    app.number_input(key="multi_round_points_2_b").set_value(0)
    _click(app, "End Game and Save Result")

    assert _errors(app) == [
        "Points are missing in round 2 for: Gamma. Enter 0 for a team "
        "without points."
    ]
    assert load_state().games == []

    app.number_input(key="multi_round_points_2_c").set_value(2)
    _click(app, "End Game and Save Result")

    # The third round was not played.
    game = load_state().games[0]
    assert game.rounds == [{"a": 5, "b": 8, "c": 9}, {"a": 1, "b": 0, "c": 2}]
    assert game.game_points == {"a": 6, "b": 8, "c": 11}
    assert game.ranking == {"a": 1, "b": 2, "c": 3}


def test_negative_points_can_be_saved() -> None:
    app = _open("simple_game")
    app.text_input(key="simple_game_name").set_value("Quiz")
    app.number_input(key="simple_points_a").set_value(-5)
    app.number_input(key="simple_points_b").set_value(3)
    app.number_input(key="simple_points_c").set_value(0)

    _click(app, "Save result")

    game = load_state().games[0]
    assert game.game_points == {"a": -5, "b": 3, "c": 0}
    assert game.ranking == {"b": 1, "c": 2, "a": 3}


def _block_state_file(monkeypatch) -> None:
    def fail(*args) -> None:
        raise PermissionError

    monkeypatch.setattr(storage.Path, "replace", fail)


def _block_backups(monkeypatch) -> None:
    def fail(*args) -> None:
        raise PermissionError

    monkeypatch.setattr(storage.shutil, "copy2", fail)


def test_a_blocked_state_file_is_explained(monkeypatch) -> None:
    app = _open("simple_game")

    with monkeypatch.context() as blocked:
        _block_state_file(blocked)
        _save_simple_game(app, "Darts")

    assert len(app.error) == 1
    assert app.error[0].value.startswith("Nothing was saved or changed")
    assert load_state().games == []
    assert app.text_input(key="simple_game_name").value == "Darts"

    _click(app, "Save result")

    assert [game.name for game in load_state().games] == ["Darts"]


def test_a_blocked_state_file_is_explained_when_removing_a_team(
    monkeypatch,
) -> None:
    app = _open("teams")
    _block_state_file(monkeypatch)

    app.button(key="remove_c").click().run()

    assert not app.exception
    assert len(app.error) == 1
    assert load_state().teams == TEAMS


def test_a_failed_backup_does_not_save_a_game_twice(monkeypatch) -> None:
    app = _open("simple_game")
    _block_backups(monkeypatch)

    _save_simple_game(app, "Darts")

    assert _view(app) == "scoreboard"
    assert [game.name for game in load_state().games] == ["Darts"]


def _save_button() -> None:
    import streamlit as st

    from game_night.models import GameResult
    from game_night.views.saving import _commit_game_result

    name = st.session_state.get("name", "Darts")

    if st.button("Save"):
        ranking = {"a": 1, "b": 2, "c": 3}
        points = {"a": 2, "b": 1, "c": 0}
        _commit_game_result(GameResult.create(name, "simple", ranking, points))


def test_a_double_click_saves_a_game_once() -> None:
    # AppTest cannot reopen a game view after saving, so these tests click a
    # button that saves the same inputs again.
    app = AppTest.from_function(_save_button).run()

    _click(app, "Save")
    _click(app, "Save")

    assert [game.name for game in load_state().games] == ["Darts"]
    assert not app.error


def test_a_different_game_can_be_saved_right_away() -> None:
    app = AppTest.from_function(_save_button).run()
    _click(app, "Save")
    app.session_state["name"] = "Quiz"

    _click(app, "Save")

    assert [game.name for game in load_state().games] == ["Darts", "Quiz"]


def test_the_same_result_can_be_saved_again_later(monkeypatch) -> None:
    monkeypatch.setattr(saving, "DOUBLE_CLICK_SECONDS", 0)
    app = AppTest.from_function(_save_button).run()

    _click(app, "Save")
    _click(app, "Save")

    assert [game.name for game in load_state().games] == ["Darts", "Darts"]


def test_two_windows_do_not_overwrite_each_other() -> None:
    first = _open("simple_game")
    second = _open("simple_game")

    _save_simple_game(first, "Darts")
    _save_simple_game(second, "Quiz")

    assert [game.name for game in load_state().games] == ["Darts", "Quiz"]


def test_scoreboard_shows_results_from_another_window() -> None:
    screen = _open("scoreboard")
    _save_simple_game(_open("simple_game"), "Darts")

    screen.run()

    assert any("2 points" in item.value for item in screen.markdown)


def test_team_is_not_removed_after_another_window_saved_a_game() -> None:
    app = _open("teams")
    ranking = {"a": 1, "b": 2, "c": 3}
    game = GameResult.create("Darts", "simple", ranking, {"a": 2, "b": 1, "c": 0})
    save_state(AppState(teams=TEAMS, games=[game]))

    app.button(key="remove_c").click().run()

    assert load_state().teams == TEAMS


def test_cutting_game_is_not_saved_while_weights_are_missing() -> None:
    app = _open("cutting_game")
    app.number_input(key="cutting_round_count").set_value(1).run()
    _enter_cut(app, "a", 48, 52)
    _enter_cut(app, "b", 45, 55)

    _click(app, "End Game and Save Result")

    assert _errors(app) == [
        "Round 1 is incomplete for: Gamma. Enter both part weights, each "
        "greater than 0."
    ]
    assert load_state().games == []

    _enter_cut(app, "c", 30, 70)
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.name == "Cutting Challenge"
    assert game.ranking == {"a": 1, "b": 2, "c": 3}
    assert game.details["cutting_rounds"][0]["object"] == "Object 1"


def test_cutting_rounds_without_weights_are_not_saved() -> None:
    app = _open("cutting_game")

    _click(app, "End Game and Save Result")

    assert _errors(app) == [
        "Enter the weights of at least one round before saving."
    ]

    _enter_cut(app, "a", 48, 52)
    _enter_cut(app, "b", 45, 55)
    _enter_cut(app, "c", 30, 70)
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert len(game.rounds) == 1
    assert len(game.details["cutting_rounds"]) == 1


def test_cutting_weight_of_zero_is_explained() -> None:
    app = _open("cutting_game")
    _enter_cut(app, "a", 48, 52)
    _enter_cut(app, "b", 0, 55)
    _enter_cut(app, "c", 30, -70)

    _click(app, "End Game and Save Result")

    assert _errors(app) == [
        "Round 1 is incomplete for: Beta, Gamma. Enter both part weights, "
        "each greater than 0."
    ]


def _leader_box(app: AppTest) -> str:
    return "".join(
        item.value for item in app.markdown if 'class="leader"' in item.value
    )


def test_leader_is_only_shown_after_the_first_game() -> None:
    assert _leader_box(_open("scoreboard")) == ""


def test_all_tied_leaders_are_shown() -> None:
    ranking = {"a": 1, "b": 1, "c": 3}
    points = {"a": 2, "b": 2, "c": 0}
    game = GameResult.create("Darts", "simple", ranking, points)
    save_state(AppState(teams=TEAMS, games=[game]))

    leaders = _leader_box(_open("scoreboard"))

    assert "Current leaders" in leaders
    assert "Alpha" in leaders
    assert "Beta" in leaders
    assert "Gamma" not in leaders


def test_saving_a_tie_asks_first() -> None:
    app = _open("simple_game")
    app.text_input(key="simple_game_name").set_value("Darts")

    for team in TEAMS:
        app.number_input(key=f"simple_points_{team.id}").set_value(0)

    _click(app, "Save result")

    assert "Tie handling" in [item.label for item in app.radio]
    assert load_state().games == []


def _tie_dialog_content() -> None:
    from game_night.models import GameResult
    from game_night.storage import load_state
    from game_night.views.saving import _tie_resolution_dialog

    ranking = {"a": 1, "b": 1, "c": 3}
    points = {"a": 2, "b": 2, "c": 0}
    game = GameResult("game_1", "Darts", "simple", ranking, points)

    if not load_state().games:
        _tie_resolution_dialog(load_state(), game)


def test_tie_can_be_resolved() -> None:
    # Older Streamlit versions cannot keep a dialog open in AppTest, so this
    # renders the content of the dialog directly.
    app = AppTest.from_function(_tie_dialog_content).run()
    app.radio[0].set_value("resolve").run()
    app.selectbox[0].set_value(2)
    app.selectbox[1].set_value(1)

    _click(app, "Save resolved order")

    game = load_state().games[0]
    assert game.ranking == {"a": 2, "b": 1, "c": 3}
    assert game.awarded_points == {"a": 1, "b": 2, "c": 0}


def _save_two_games() -> AppState:
    ranking = {"a": 1, "b": 2, "c": 3}
    points = {"a": 2, "b": 1, "c": 0}
    games = [
        GameResult("game_1", "Darts", "simple", ranking, points),
        GameResult("game_2", "Quiz", "simple", ranking, points),
    ]
    state = AppState(teams=TEAMS, games=games)
    save_state(state)
    return state


def _forget_backups() -> None:
    """Remove the backups that saving the test data has written."""
    shutil.rmtree(BACKUP_DIR)


def _backup_states() -> list[AppState]:
    return [load_state(path) for path in BACKUP_DIR.glob("state_*.json")]


# Like the tie dialog, the next two dialogs are rendered directly.


def _delete_dialog_content() -> None:
    from game_night.storage import load_state
    from game_night.views.history import _delete_game_dialog

    _delete_game_dialog(load_state(), "game_1")


def _reset_dialog_content() -> None:
    from game_night.views.drafts import discard_finished_drafts
    from game_night.views.teams import _reset_session_dialog

    discard_finished_drafts()
    _reset_session_dialog()


def _open_reset_dialog(choice: str) -> AppTest:
    app = AppTest.from_function(_reset_dialog_content)
    app.session_state["simple_game_name"] = "Unsaved"
    app.run()
    return app.radio[0].set_value(choice).run()


def test_deleting_a_game_asks_first() -> None:
    saved = _save_two_games()
    app = _open("history")

    app.button(key="delete_game_game_1").click().run()

    assert not app.exception
    assert "Remove `Darts` from the game history?" in [
        item.value for item in app.markdown
    ]
    assert load_state() == saved


def test_only_the_confirmed_game_is_deleted() -> None:
    saved = _save_two_games()
    _forget_backups()
    app = AppTest.from_function(_delete_dialog_content).run()

    _click(app, "Remove entry")

    assert load_state() == AppState(teams=TEAMS, games=saved.games[1:])
    assert saved in _backup_states()


def test_deleting_a_game_can_be_cancelled() -> None:
    saved = _save_two_games()
    app = AppTest.from_function(_delete_dialog_content).run()

    _click(app, "Cancel")

    assert load_state() == saved


def test_deleting_keeps_a_game_that_another_window_saved() -> None:
    saved = _save_two_games()
    app = AppTest.from_function(_delete_dialog_content).run()
    ranking = {"a": 1, "b": 2, "c": 3}
    new_game = GameResult("game_3", "Chess", "simple", ranking, {"a": 2})
    save_state(AppState(teams=TEAMS, games=[*saved.games, new_game]))

    _click(app, "Remove entry")

    assert [game.name for game in load_state().games] == ["Quiz", "Chess"]


def test_deleting_a_game_that_is_already_gone_is_explained() -> None:
    app = AppTest.from_function(_delete_dialog_content).run()

    assert not app.exception
    assert _errors(app) == ["This game entry no longer exists."]


def test_nothing_is_deleted_without_a_backup(monkeypatch) -> None:
    saved = _save_two_games()
    app = AppTest.from_function(_delete_dialog_content).run()
    _block_backups(monkeypatch)

    _click(app, "Remove entry")

    assert load_state() == saved
    assert len(app.error) == 1
    assert app.error[0].value.startswith("Nothing was saved or changed")


def test_resetting_asks_first() -> None:
    saved = _save_two_games()

    app = _click(_open("teams"), "Reset Game Night Session")

    assert "Choose what to reset." in [item.label for item in app.radio]
    assert load_state() == saved


@pytest.mark.parametrize(
    ("choice", "expected"),
    [
        ("results", AppState(teams=TEAMS)),
        ("all", AppState()),
    ],
)
def test_reset_removes_what_was_chosen(choice, expected) -> None:
    saved = _save_two_games()
    _forget_backups()
    app = _open_reset_dialog(choice)

    _click(app, "Apply selection")

    assert load_state() == expected
    assert saved in _backup_states()
    assert "simple_game_name" not in app.session_state


@pytest.mark.parametrize(
    ("choice", "button"),
    [
        ("continue", "Apply selection"),
        ("results", "Cancel"),
        ("all", "Cancel"),
    ],
)
def test_reset_can_be_cancelled(choice, button) -> None:
    saved = _save_two_games()
    app = _open_reset_dialog(choice)

    _click(app, button)

    assert load_state() == saved
    assert app.session_state["simple_game_name"] == "Unsaved"


def test_reset_changes_nothing_by_default() -> None:
    saved = _save_two_games()
    app = AppTest.from_function(_reset_dialog_content).run()

    _click(app, "Apply selection")

    assert load_state() == saved


@pytest.mark.parametrize("choice", ["results", "all"])
def test_nothing_is_reset_without_a_backup(monkeypatch, choice) -> None:
    saved = _save_two_games()
    app = _open_reset_dialog(choice)
    _block_backups(monkeypatch)

    _click(app, "Apply selection")

    assert load_state() == saved
    assert len(app.error) == 1
    assert app.error[0].value.startswith("Nothing was saved or changed")
    assert app.session_state["simple_game_name"] == "Unsaved"


def test_history_shows_large_points_exactly() -> None:
    game = GameResult.create(
        "Pinball",
        "simple",
        ranking={"a": 1, "b": 2, "c": 3},
        awarded_points={"a": 2, "b": 1, "c": 0},
        game_points={"a": 1234567, "b": 1234566, "c": 0},
    )
    save_state(AppState(teams=TEAMS, games=[game]))

    app = _open("history")

    lines = [item.value for item in app.markdown]
    assert "#1 - Alpha - 2 evening points - game points: 1234567" in lines
    assert "#2 - Beta - 1 evening points - game points: 1234566" in lines


def test_every_view_handles_markdown_in_names() -> None:
    teams = [Team(id="a", name="*A* [x](y)"), Team(id="b", name="B $1$ :+1:")]
    game = GameResult.create("# _Quiz_", "simple", {"a": 1, "b": 2}, {"a": 1})
    save_state(AppState(teams=teams, games=[game]))

    app = _open("simple_game")
    assert app.number_input(key="simple_points_a").label == (
        r"\*A\* \[x\]\(y\)"
    )

    for view in (
        "multi_round_game",
        "cutting_game",
        "name_one_more_game",
        "map_points_game",
        "teams",
        "history",
    ):
        _switch(app, view)


def test_damaged_state_can_be_restored_from_the_latest_backup() -> None:
    STATE_PATH.write_text("{damaged", encoding="utf-8")
    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "Saved game night cannot be read"

    _click(app, "Restore backup")

    assert app.title[0].value == "Scoreboard"
    assert load_state().teams == TEAMS
    kept = list(STATE_PATH.parent.glob("damaged_*.json"))
    assert [path.read_text(encoding="utf-8") for path in kept] == ["{damaged"]


def test_damaged_state_can_be_replaced_by_a_new_game_night() -> None:
    STATE_PATH.write_text("[]", encoding="utf-8")
    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()

    _click(app, "Start a new game night")

    assert load_state() == AppState()
    assert len(list(STATE_PATH.parent.glob("damaged_*.json"))) == 1


HL_WORDS = "Everest; 8849\nK2; 8611\nMont Blanc; 4806\nZugspitze; 2962\n"


def _load_word_list(app: AppTest, number: int, words: str) -> AppTest:
    # AppTest cannot upload files. This is what the upload stores.
    app.session_state[f"higher_lower_set_{number}_file"] = {
        "name": "Mountains.csv",
        "text": words,
    }
    return app.run()


def _start_higher_lower(words: str = HL_WORDS, rounds: int = 1) -> AppTest:
    app = _open("higher_lower_game")
    app.number_input(key="higher_lower_round_count").set_value(rounds).run()

    for number in range(1, rounds + 1):
        _load_word_list(app, number, words)

    return _click(app, "Start game")


def _hl_round(app: AppTest):
    return app.session_state["higher_lower_game"].current_round


def _guess(app: AppTest, correct: bool) -> AppTest:
    turn = _hl_round(app).current_turn()
    higher = turn.new.value >= turn.known.value
    _click(app, "Higher" if higher == correct else "Lower")
    return app


def test_higher_lower_lines_that_cannot_be_read_are_explained() -> None:
    app = _open("higher_lower_game")
    _load_word_list(app, 1, "Everest; 8849\nK2; 8.611,5\n")

    # File names are escaped for Markdown.
    assert [error.replace("\\", "") for error in _errors(app)] == [
        "Mountains: Mountains.csv, line 2: \"8.611,5\" is not a number. "
        "Write digits with at most one decimal point or comma, for example "
        "1234.5 or 1234,5."
    ]
    start = next(button for button in app.button if button.label == "Start game")
    assert start.disabled


def test_higher_lower_word_list_values_are_not_shown() -> None:
    app = _open("higher_lower_game")
    _load_word_list(app, 1, HL_WORDS)

    shown = " ".join(
        [item.value for item in app.markdown]
        + [item.value for item in app.success]
        + [item.value for item in app.caption]
    )
    assert "Mountains.csv: 4 words loaded." in shown.replace("\\", "")
    assert "8849" not in shown


def test_a_word_list_can_be_removed() -> None:
    app = _open("higher_lower_game")
    _load_word_list(app, 1, HL_WORDS)

    _click(app, "Remove word list")

    assert app.session_state["higher_lower_set_1_file"] is None
    assert not app.success


def test_higher_lower_game_is_played_and_saved() -> None:
    app = _start_higher_lower()
    # Without saved games, the leaderboard order is alphabetical.
    assert _hl_round(app).team_order == ("a", "b", "c")

    _guess(app, correct=False)
    assert "Wrong! Alpha is out." in _errors(app)
    _click(app, "Next team")
    _guess(app, correct=True)
    _click(app, "Next team")
    _guess(app, correct=False)

    assert _hl_round(app).is_finished()
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.mode == "higher_lower"
    assert game.name == "Higher / Lower"
    assert game.ranking == {"b": 1, "c": 2, "a": 3}
    assert game.awarded_points == {"b": 2, "c": 1, "a": 0}
    assert game.details["higher_lower_sets"][0]["ranking"] == game.ranking
    assert "higher_lower_game" not in app.session_state


def test_higher_lower_value_is_hidden_until_revealed() -> None:
    app = _start_higher_lower()
    new = _hl_round(app).current_turn().new
    shown = f"{new.value:,}"

    cards = "".join(item.value for item in app.markdown)
    assert new.word in cards
    assert shown not in cards

    _guess(app, correct=True)

    cards = "".join(item.value for item in app.markdown)
    assert shown in cards


def test_higher_lower_game_survives_switching_views() -> None:
    app = _start_higher_lower()
    _guess(app, correct=True)
    _click(app, "Next team")

    _switch(app, "scoreboard")
    _switch(app, "higher_lower_game")

    assert len(_hl_round(app).guesses) == 1


def test_higher_lower_guess_can_be_undone() -> None:
    app = _start_higher_lower()
    _guess(app, correct=False)

    _click(app, "Take back last guess")

    assert _hl_round(app).guesses == ()
    assert _hl_round(app).active_team_ids() == ["a", "b", "c"]


def test_abandoning_higher_lower_keeps_the_word_sets() -> None:
    app = _start_higher_lower()

    _abandon(app, "higher_lower_game")

    assert app.session_state["higher_lower_game"] is None
    assert app.session_state["higher_lower_set_1_file"]["text"] == HL_WORDS
    assert load_state().games == []


def test_higher_lower_rounds_add_up() -> None:
    app = _start_higher_lower(rounds=2)

    # Alpha and Beta are out, Gamma wins the first round.
    _guess(app, correct=False)
    _click(app, "Next team")
    _guess(app, correct=False)
    _click(app, "Next round")
    # Alpha wins the second round, Gamma is out last.
    _guess(app, correct=True)
    _click(app, "Next team")
    _guess(app, correct=False)
    _click(app, "Next team")
    _guess(app, correct=False)
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.rounds == [{"c": 2, "b": 1, "a": 0}, {"a": 2, "c": 1, "b": 0}]
    assert game.game_points == {"a": 2, "b": 1, "c": 3}
    assert game.ranking == {"c": 1, "a": 2, "b": 3}


def test_higher_lower_rounds_are_named_after_their_file() -> None:
    app = _start_higher_lower()

    game = app.session_state["higher_lower_game"]
    assert (game.name, game.rounds[0].name) == ("", "Mountains")
    assert "Round 1 of 1: Mountains" in [item.value for item in app.subheader]


def test_higher_lower_header_gives_the_round_name_and_unit() -> None:
    app = _start_higher_lower("Mountains;m\n" + HL_WORDS)

    assert _hl_round(app).name == "Mountains"
    assert _hl_round(app).unit == "m"
    assert len(_hl_round(app).items) == 4


def test_higher_lower_bad_values_are_escaped() -> None:
    app = _open("higher_lower_game")
    _load_word_list(app, 1, "Everest; 8849\nK2; *8611*\n")

    assert r"\*8611\*" in _errors(app)[0]


def test_higher_lower_teams_still_in_tie_when_the_words_run_out() -> None:
    app = _start_higher_lower("Everest; 8849\nK2; 8611\n")
    _guess(app, correct=True)

    assert "No words are left. The teams still in share first place." in [
        item.value for item in app.info
    ]
    assert _hl_round(app).ranking() == {"a": 1, "b": 1, "c": 1}


def test_higher_lower_default_game_name_follows_the_language() -> None:
    # AppTest cannot click after switching the language, so this checks that
    # no default name is stored when the game starts.
    app = _start_higher_lower()

    assert app.session_state["higher_lower_game"].name == ""


def test_higher_lower_skipped_header_is_named() -> None:
    app = _open("higher_lower_game")
    _load_word_list(app, 1, "Mountain;Height in m\n" + HL_WORDS)

    assert "Skipped header: Mountain; Height in m" in app.success[0].value


@pytest.mark.parametrize(
    ("teams", "expected"),
    [
        # Delta was added during the game and is ranked last.
        ([*TEAMS, Team(id="d", name="Delta")], {"b": 1, "c": 2, "a": 3, "d": 4}),
        # Alpha was removed during the game.
        (TEAMS[1:], {"b": 1, "c": 2}),
    ],
)
def test_higher_lower_can_be_saved_after_the_teams_changed(
    teams, expected
) -> None:
    app = _start_higher_lower()
    save_state(AppState(teams=teams))
    app.run()

    assert app.warning[0].value.startswith("The teams were changed")

    _guess(app, correct=False)
    _click(app, "Next team")
    _guess(app, correct=True)
    _click(app, "Next team")
    _guess(app, correct=False)
    _click(app, "End Game and Save Result")

    assert load_state().games[0].ranking == expected


# Name One More


def _start_name_one_more(
    rounds: int = 1,
    *,
    letters: bool = False,
    category: str = "Rivers",
) -> AppTest:
    app = _open("name_one_more_game")
    app.number_input(key="name_one_more_round_count").set_value(rounds).run()

    for number in range(1, rounds + 1):
        app.text_input(key=f"name_one_more_round_{number}_category").set_value(
            category
        )
        app.toggle(key=f"name_one_more_round_{number}_letters").set_value(
            letters
        )

    app.run()
    _click(app, "Start game")
    return _click(app, "Start round")


def _nom_round(app: AppTest):
    return app.session_state["name_one_more_game"].current_round


def _play_nom(app: AppTest, moves: str) -> AppTest:
    """`+` is a valid answer, `x` an elimination."""
    for move in moves:
        _click(app, "✓ Valid" if move == "+" else "✗ Out")

    return app


def test_name_one_more_is_played_and_saved() -> None:
    app = _start_name_one_more()
    # Without saved games, the last place is shared and sorted by name.
    assert _nom_round(app).team_order == ("a", "b", "c")
    assert "Round 1 of 1: Rivers" in [item.value for item in app.subheader]

    _play_nom(app, "x+x")

    assert "Beta wins this round!" in [item.value for item in app.success]
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.mode == "name_one_more"
    assert game.name == "Name One More"
    assert game.ranking == {"b": 1, "c": 2, "a": 3}
    assert game.awarded_points == {"b": 2, "c": 1, "a": 0}
    assert game.details["name_one_more_rounds"][0]["name"] == "Rivers"
    assert "name_one_more_game" not in app.session_state


def test_name_one_more_needs_one_click_per_turn() -> None:
    app = _start_name_one_more()

    for team_id in ("a", "b", "c", "a"):
        assert _nom_round(app).current_team_id() == team_id
        _play_nom(app, "+")


def test_name_one_more_last_place_goes_first() -> None:
    game = GameResult.create(
        "Darts",
        "simple",
        {"a": 1, "b": 2, "c": 3},
        {"a": 2, "b": 1, "c": 0},
    )
    save_state(AppState(teams=TEAMS, games=[game]))

    app = _start_name_one_more()

    assert _nom_round(app).team_order == ("c", "b", "a")


def test_name_one_more_category_can_be_entered_when_the_round_starts() -> None:
    app = _open("name_one_more_game")
    _click(app, "Start game")

    assert _nom_round(app).current_team_id() is None
    game_id = app.session_state["name_one_more_game"].id
    app.text_input(key=f"name_one_more_category_{game_id}_0").set_value(
        "Car brands"
    ).run()
    _click(app, "Start round")

    assert _nom_round(app).name == "Car brands"
    assert _nom_round(app).current_team_id() == "a"


def test_name_one_more_click_can_be_undone() -> None:
    app = _start_name_one_more()
    _play_nom(app, "+x")

    _click(app, "Take back last click")

    assert _nom_round(app).active_team_ids() == ["a", "b", "c"]
    assert _nom_round(app).current_team_id() == "b"


def test_name_one_more_round_can_be_ended_early() -> None:
    app = _start_name_one_more()
    _play_nom(app, "x")

    _click(app, "End round now")

    assert _nom_round(app).ranking() == {"b": 1, "c": 1, "a": 3}
    assert app.info[0].value.startswith("The round was ended.")


def test_name_one_more_letters_can_only_be_used_once() -> None:
    app = _start_name_one_more(letters=True)
    assert not [button for button in app.button if button.label == "✓ Valid"]

    _click(app, "A")

    assert _nom_round(app).used_letters() == ["A"]
    letter_a = next(button for button in app.button if button.label == "A")
    assert letter_a.disabled
    assert _nom_round(app).current_team_id() == "b"


def _clock(app: AppTest) -> dict | None:
    return app.session_state["name_one_more_turn_clock"]


def test_name_one_more_shows_a_timer() -> None:
    app = _start_name_one_more()
    game_id = app.session_state["name_one_more_game"].id

    assert tuple(_clock(app)["turn"]) == (game_id, 0, 0)
    _play_nom(app, "+")
    assert tuple(_clock(app)["turn"]) == (game_id, 0, 1)


def test_name_one_more_timer_starts_again_after_ending_is_taken_back() -> None:
    app = _start_name_one_more()
    # The turn started long ago.
    app.session_state["name_one_more_turn_clock"] = {
        **_clock(app),
        "since": 0,
    }

    _click(app, "End round now")
    _click(app, "Take back last click")

    assert _nom_round(app).current_team_id() == "a"
    assert _clock(app)["since"] > 0


def test_a_new_game_does_not_take_over_the_abandoned_one() -> None:
    app = _start_name_one_more(category="Rivers")
    _abandon(app, "name_one_more_game")

    app.text_input(key="name_one_more_round_1_category").set_value(
        "Car brands"
    ).run()
    _click(app, "Start game")

    game_id = app.session_state["name_one_more_game"].id
    category = app.text_input(key=f"name_one_more_category_{game_id}_0")
    assert category.value == "Car brands"
    assert _clock(app) is None

    _click(app, "Start round")

    assert _nom_round(app).name == "Car brands"
    assert tuple(_clock(app)["turn"]) == (game_id, 0, 0)


def test_name_one_more_game_survives_switching_views() -> None:
    app = _start_name_one_more()
    _play_nom(app, "+")
    since = _clock(app)["since"]

    _switch(app, "scoreboard")
    _switch(app, "name_one_more_game")

    assert len(_nom_round(app).turns) == 1
    # The timer of the running turn does not start again.
    assert _clock(app)["since"] == since


def test_name_one_more_rounds_add_up() -> None:
    app = _start_name_one_more(rounds=2)

    # Gamma wins the first round.
    _play_nom(app, "xx")
    _click(app, "Next round")
    _click(app, "Start round")
    # Alpha wins the second round, Gamma is out last.
    _play_nom(app, "+x++x")
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.rounds == [{"c": 2, "b": 1, "a": 0}, {"a": 2, "c": 1, "b": 0}]
    assert game.game_points == {"a": 2, "b": 1, "c": 3}
    assert game.ranking == {"c": 1, "a": 2, "b": 3}


def test_name_one_more_negative_seconds_are_explained() -> None:
    app = _open("name_one_more_game")
    app.number_input(key="name_one_more_round_1_seconds").set_value(-5).run()

    assert _errors(app) == [
        "Round 1: The seconds per turn cannot be negative."
    ]
    start = next(button for button in app.button if button.label == "Start game")
    assert start.disabled


@pytest.mark.parametrize(
    ("teams", "expected"),
    [
        # Delta was added during the game and is ranked last.
        ([*TEAMS, Team(id="d", name="Delta")], {"b": 1, "c": 2, "a": 3, "d": 4}),
        # Alpha was removed during the game, after it was out.
        (TEAMS[1:], {"b": 1, "c": 2}),
    ],
)
def test_name_one_more_can_be_saved_after_the_teams_changed(
    teams, expected
) -> None:
    app = _start_name_one_more()
    _play_nom(app, "x")
    save_state(AppState(teams=teams))
    app.run()

    assert app.warning[0].value.startswith("The teams were changed")

    _play_nom(app, "+x")
    _click(app, "End Game and Save Result")

    assert load_state().games[0].ranking == expected


def test_name_one_more_running_round_escapes_names() -> None:
    teams = [Team(id="a", name="<b>A</b>"), Team(id="b", name="*B*")]
    save_state(AppState(teams=teams))

    app = _start_name_one_more(category="# _Rivers_")

    assert "Round 1 of 1: \\# \\_Rivers\\_" in [
        item.value for item in app.subheader
    ]
    html = "".join(item.value for item in app.markdown)
    assert "&lt;b&gt;A&lt;/b&gt;" in html
    assert "<b>A</b>" not in html


# Name the Map Point


MAP_PLACES = (
    "Cities;Latitude;Longitude\n"
    "Hamburg;53.55;9.99\n"
    "Berlin;52.52;13.40\n"
    "Köln;50.94;6.96\n"
)


def _load_places(app: AppTest, number: int, places: str = MAP_PLACES) -> AppTest:
    # AppTest cannot upload files. This is what the upload stores.
    app.session_state[f"map_points_round_{number}_file"] = {
        "name": "Germany.csv",
        "text": places,
    }
    return app.run()


def _start_map_points(mode: str = "point", places: str = MAP_PLACES) -> AppTest:
    app = _open("map_points_game")
    app.number_input(key="map_points_round_count").set_value(1).run()
    _load_places(app, 1, places)
    app.radio(key="map_points_round_1_mode").set_value(mode).run()
    _click(app, "Start game")
    return _click(app, "Start round")


def _map_round(app: AppTest):
    return app.session_state["map_points_game"].current_round


def _pick(app: AppTest, name: str, *, reveal: bool = True) -> AppTest:
    """Click a point on the map, and reveal its name. AppTest cannot click on
    a map, so this does what the click does."""
    game = app.session_state["map_points_game"]
    point = next(point for point in game.current_round.points if point.name == name)
    app.session_state["map_points_game"] = game.with_current_round(
        game.current_round.with_pending(point.id)
    )
    app.run()
    return _click(app, "Reveal name") if reveal else app


def _answer(app: AppTest, answer: str) -> AppTest:
    app.text_input(key="mp_answer").set_value(answer)
    return _click(app, "Check")


def _online(monkeypatch, places: dict[str, tuple[str, float, float]]) -> None:
    """Pretend to be online, with these places to be found."""
    import json
    import urllib.parse

    def fetch(url: str, *, timeout: float) -> bytes:
        if url == geo.BASEMAP_STYLE:
            return b"{}"

        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["q"][0]

        if query not in places:
            return b"[]"

        name, lat, lon = places[query]
        return json.dumps([{"name": name, "lat": lat, "lon": lon}]).encode()

    monkeypatch.setattr(geo, "_fetch", fetch)
    geo.forget_checks()


def test_map_points_is_played_and_saved() -> None:
    app = _start_map_points()
    assert _map_round(app).team_order == ("a", "b", "c")
    assert "Round 1 of 1: Cities" in [item.value for item in app.subheader]

    _pick(app, "Berlin")
    assert "Berlin" in "".join(item.value for item in app.markdown)
    _click(app, "✓ Right")
    _click(app, "✗ Out")
    _click(app, "✗ Out")

    assert "Alpha wins this round!" in [item.value for item in app.success]
    _click(app, "End Game and Save Result")

    game = load_state().games[0]
    assert game.mode == "map_points"
    assert game.name == "Name the Map Point"
    assert game.ranking == {"a": 1, "c": 2, "b": 3}
    saved_round = game.details["map_points_rounds"][0]
    assert saved_round["name"] == "Cities"
    assert saved_round["turns"][0] == {"team_id": "a", "valid": True, "point": "2"}
    assert "map_points_game" not in app.session_state


def test_map_points_hidden_names_are_not_shown() -> None:
    app = _start_map_points()

    page = "".join(item.value for item in app.markdown)
    assert "Berlin" not in page and "Hamburg" not in page


def test_map_points_wrong_name_puts_the_team_out() -> None:
    app = _start_map_points()
    _pick(app, "Köln")
    _click(app, "✗ Wrong, out")

    assert _map_round(app).active_team_ids() == ["b", "c"]
    assert _map_round(app).missed_point_ids() == {"3"}


def test_map_points_revealed_name_cannot_be_taken_back() -> None:
    app = _start_map_points()
    _pick(app, "Köln")

    assert next(b for b in app.button if b.label == "Take back last step").disabled


def test_map_points_picked_point_can_be_taken_back() -> None:
    app = _start_map_points()
    _pick(app, "Köln", reveal=False)

    _click(app, "Take back last step")

    assert _map_round(app).pending == ""
    assert _map_round(app).current_team_id() == "a"


def test_map_points_named_place_is_revealed() -> None:
    app = _start_map_points("name")

    _answer(app, "koeln")

    assert _map_round(app).named_point_ids() == {"3": "a"}
    assert _map_round(app).current_team_id() == "b"


def test_map_points_named_place_that_is_revealed_is_explained() -> None:
    app = _start_map_points("name")
    _answer(app, "Köln")

    _answer(app, "Koln")

    assert app.error[0].value.startswith("Koln is already revealed")
    _click(app, "✗ Out")
    assert _map_round(app).active_team_ids() == ["a", "c"]


def test_map_points_wrong_place_is_drawn(monkeypatch) -> None:
    _online(monkeypatch, {"Paris": ("Paris", 48.86, 2.35)})
    app = _start_map_points("name")

    _answer(app, "Paris")

    assert app.error[0].value.startswith("Paris is not one of the points.")
    _click(app, "✗ Out")
    assert _map_round(app).active_team_ids() == ["b", "c"]
    assert [miss.name for miss in _map_round(app).misses()] == ["Paris"]


def test_map_points_place_close_to_a_point_can_count(monkeypatch) -> None:
    _online(monkeypatch, {"Cologne": ("Köln", 50.94, 6.958)})
    app = _start_map_points("name")

    _answer(app, "Cologne")

    # Revealed and decided as a picked point.
    assert _map_round(app).pending == "3" and _map_round(app).shown
    assert any("close to point 3" in item.value for item in app.info)
    _click(app, "✓ Right")
    assert _map_round(app).named_point_ids() == {"3": "a"}


def test_map_points_wrong_place_close_to_a_revealed_point_is_drawn(
    monkeypatch,
) -> None:
    _online(monkeypatch, {"Potsdam": ("Potsdam", 52.40, 13.06)})
    app = _start_map_points("name")
    _answer(app, "Berlin")

    _answer(app, "Potsdam")

    assert app.error[0].value.startswith("Potsdam is not one of the points.")
    _click(app, "✗ Out")
    assert [miss.name for miss in _map_round(app).misses()] == ["Potsdam"]


def test_map_points_named_place_close_to_a_revealed_point_is_revealed(
    monkeypatch,
) -> None:
    _online(monkeypatch, {"Cologne": ("Köln", 50.94, 6.958)})
    app = _start_map_points("name")
    _answer(app, "Köln")

    _answer(app, "Cologne")

    assert app.error[0].value.startswith("Cologne is already revealed")
    assert _map_round(app).pending == ""


def test_map_points_two_previews_can_be_shown() -> None:
    app = _open("map_points_game")
    app.number_input(key="map_points_round_count").set_value(2).run()
    _load_places(app, 1)
    _load_places(app, 2)

    for toggle in app.toggle:
        toggle.set_value(True)
    app.run()

    assert not app.exception


def test_map_points_works_offline() -> None:
    app = _start_map_points("name")

    assert any("No internet connection" in item.value for item in app.warning)

    _answer(app, "Paris")

    assert any("cannot be looked up" in item.value for item in app.warning)
    _click(app, "✗ Out")
    assert _map_round(app).misses() == []
    assert _map_round(app).active_team_ids() == ["b", "c"]


def test_map_points_offline_warning_stays_in_its_view() -> None:
    app = _start_map_points()
    _switch(app, "scoreboard")

    assert not app.warning


def test_map_points_places_without_position_need_a_connection() -> None:
    app = _open("map_points_game")
    _load_places(app, 1, "Hamburg;53.55;9.99\nBerlin\nRom\n")

    assert any(error.endswith("Lines: 2, 3") for error in _errors(app))
    assert next(b for b in app.button if b.label == "Start game").disabled


def test_map_points_places_without_position_are_looked_up(monkeypatch) -> None:
    _online(monkeypatch, {"Berlin": ("Berlin", 52.52, 13.40)})
    app = _open("map_points_game")
    _load_places(app, 1, "Hamburg;53.55;9.99\nBerlin\nAtlantis\n")

    assert any(
        "not found online" in error and error.endswith("Lines: 3")
        for error in _errors(app)
    )

    _load_places(app, 1, "Hamburg;53.55;9.99\nBerlin\n")

    assert not _errors(app)
    assert r"Germany\.csv: 2 places loaded." in [item.value for item in app.success]


def _abandon(app: AppTest, game_key: str) -> AppTest:
    # AppTest cannot click in an open dialog, so this makes the same changes
    # as confirming it.
    app.session_state[game_key] = None
    del app.session_state["_rendered_view"]
    return app.run()


@pytest.mark.parametrize(
    ("start", "prefix", "game_key"),
    [
        (_start_higher_lower, "hl", "higher_lower_game"),
        (_start_name_one_more, "nom", "name_one_more_game"),
        (_start_map_points, "map", "map_points_game"),
    ],
)
def test_abandoning_a_game_asks_first(start, prefix, game_key) -> None:
    app = start()
    game = app.session_state[game_key]

    app.button(key=f"{prefix}_abandon").click().run()

    assert not app.exception
    assert "Keep playing" in [button.label for button in app.button]
    assert app.session_state[game_key] == game


def test_inputs_are_sent_to_the_browser_after_abandoning() -> None:
    app = _start_name_one_more(category="Rivers")
    _abandon(app, "name_one_more_game")

    # Otherwise the browser shows the default of the widget.
    seconds = app.number_input(key="name_one_more_round_1_seconds")
    assert seconds.proto.set_value
    assert seconds.proto.value == seconds.value


def _abandon_dialog_content(module_name: str) -> None:
    from importlib import import_module

    from game_night.views.confirming import _confirm_dialog

    module = import_module(f"game_night.views.{module_name}")
    _confirm_dialog("abandon", module._abandon)


@pytest.mark.parametrize(
    ("button", "is_kept"),
    [("Abandon game", False), ("Keep playing", True)],
)
@pytest.mark.parametrize(
    "game_key",
    ["higher_lower_game", "name_one_more_game", "map_points_game"],
)
def test_a_game_is_only_abandoned_when_confirmed(game_key, button, is_kept) -> None:
    app = AppTest.from_function(_abandon_dialog_content, args=(game_key,))
    app.session_state[game_key] = "running"
    app.session_state["_rendered_view"] = (game_key, "en")
    app.run()

    _click(app, button)

    assert app.session_state[game_key] == ("running" if is_kept else None)
    assert ("_rendered_view" in app.session_state) == is_kept


def test_map_points_download_is_named_after_the_round() -> None:
    assert map_points_game._file_header("Capitals")[0] == "Capitals"
    assert map_points_game._file_header("")[0] == "Name"


def test_map_points_lines_that_cannot_be_read_are_explained() -> None:
    app = _open("map_points_game")
    _load_places(app, 1, "Hamburg;53.55;9.99\nBerlin;52.52\n")

    # Without a header, the round is named after the file.
    assert _errors(app) == [
        r"Germany: Germany\.csv, line 2: Found 2 columns. Write the name, "
        "latitude and longitude, or only the name."
    ]


# Continuing interrupted games


LIVE_GAMES = [
    (_start_higher_lower, "higher_lower"),
    (_start_name_one_more, "name_one_more"),
    (_start_map_points, "map_points"),
]


@pytest.mark.parametrize(("start", "mode"), LIVE_GAMES)
def test_a_running_game_can_be_continued_after_a_reload(start, mode) -> None:
    game = start().session_state[f"{mode}_game"]

    # A reloaded page starts without any session state.
    app = _open(f"{mode}_game")
    assert f"{mode}_game" not in app.session_state

    _click(app, "Continue")

    assert app.session_state[f"{mode}_game"] == game
    # The map warns that the tests are offline.
    assert not [item for item in app.warning if "internet" not in item.value]


def test_a_continued_game_goes_on_and_is_saved_once() -> None:
    first = _play_nom(_start_name_one_more(), "+x")
    second = _open("name_one_more_game")
    _click(second, "Continue")
    assert len(_nom_round(second).turns) == 2

    # The first window no longer changes the saved game.
    _click(first, "✓ Valid")
    assert any("another window" in item.value for item in first.warning)

    _play_nom(second, "x")
    _click(second, "End Game and Save Result")
    assert len(load_state().games) == 1

    _play_nom(first, "x")
    _click(first, "End Game and Save Result")
    assert any("already been saved" in error for error in _errors(first))
    assert len(load_state().games) == 1
    assert load_running_game("name_one_more") is None


def test_hidden_values_are_not_shown_before_continuing() -> None:
    _start_higher_lower()
    app = _open("higher_lower_game")

    shown = " ".join(
        str(item.value) for item in [*app.markdown, *app.caption, *app.subheader]
    )
    assert "round 1 of 1" in shown
    assert not any(word in shown for word in ("Everest", "K2", "8849", "8611"))


def test_an_abandoned_game_cannot_be_continued() -> None:
    app = _start_name_one_more()
    assert load_running_game("name_one_more") is not None

    _abandon(app, "name_one_more_game")

    assert load_running_game("name_one_more") is None


def test_starting_a_new_game_asks_before_replacing_an_interrupted_one() -> None:
    game = _start_name_one_more().session_state["name_one_more_game"]
    app = _open("name_one_more_game")

    _click(app, "Start game")

    assert "Start new game" in [button.label for button in app.button]
    assert "name_one_more_game" not in app.session_state
    assert load_running_game("name_one_more").game == game


def test_discarding_an_interrupted_game_asks_first() -> None:
    game = _start_name_one_more().session_state["name_one_more_game"]
    app = _open("name_one_more_game")

    _click(app, "Discard")

    assert "Discard game" in [button.label for button in app.button]
    assert load_running_game("name_one_more").game == game


def test_a_game_that_was_saved_is_not_offered_again() -> None:
    app = _play_nom(_start_name_one_more(), "xx")
    game = app.session_state["name_one_more_game"]
    _click(app, "End Game and Save Result")
    # As if the app had stopped before the file was deleted.
    save_running_game("name_one_more", game, "window")

    app = _open("name_one_more_game")

    assert "Continue" not in [button.label for button in app.button]


def test_a_reset_removes_interrupted_games() -> None:
    _start_name_one_more()

    _click(_open_reset_dialog("results"), "Apply selection")

    assert load_running_game("name_one_more") is None


def test_the_game_goes_on_if_its_progress_cannot_be_saved(monkeypatch) -> None:
    app = _start_name_one_more()

    def fail(*args) -> None:
        raise PermissionError

    monkeypatch.setattr(running_games, "write_json", fail)
    _click(app, "✓ Valid")

    assert len(_nom_round(app).turns) == 1
    assert any("cannot be saved" in item.value for item in app.warning)

    monkeypatch.undo()
    _click(app, "✓ Valid")

    assert not app.warning
    assert len(load_running_game("name_one_more").game.current_round.turns) == 2


def test_an_outdated_window_cannot_save_the_result() -> None:
    first = _play_nom(_start_name_one_more(), "x")
    second = _open("name_one_more_game")
    _click(second, "Continue")

    _play_nom(first, "x")
    _click(first, "End Game and Save Result")

    assert any("continued in another window" in item for item in _errors(first))
    assert load_state().games == []

    _play_nom(second, "x")
    _click(second, "End Game and Save Result")

    assert len(load_state().games) == 1


def test_an_outdated_setup_does_not_replace_a_running_game() -> None:
    outdated = _open("name_one_more_game")
    game = _start_name_one_more().session_state["name_one_more_game"]

    _click(outdated, "Start game")

    assert "name_one_more_game" not in outdated.session_state
    assert "Continue" in [button.label for button in outdated.button]
    assert load_running_game("name_one_more").game == game


def test_a_game_from_before_a_code_change_can_still_be_continued() -> None:
    app = _start_name_one_more()
    # Streamlit loads changed modules again. Older objects then belong to a
    # class that no longer exists.
    app.session_state["name_one_more_game"] = object()
    app.run()

    assert "Continue" in [button.label for button in app.button]


def test_the_menu_marks_an_interrupted_game(monkeypatch) -> None:
    titles = []
    page = st.Page

    def record(*args, **kwargs):
        titles.append(kwargs["title"])
        return page(*args, **kwargs)

    monkeypatch.setattr(st, "Page", record)
    app = _start_name_one_more()
    assert "Name One More" in titles
    assert "Name One More (running)" not in titles

    _open("scoreboard")
    assert "Name One More (running)" in titles

    titles.clear()
    _abandon(app, "name_one_more_game")
    assert "Name One More (running)" not in titles


def _fail(*args, **kwargs) -> None:
    raise PermissionError


def test_a_result_is_saved_although_the_progress_never_was(monkeypatch) -> None:
    _start_name_one_more()
    app = _open("name_one_more_game")
    monkeypatch.setattr(running_games, "write_json", _fail)
    _click(app, "Continue")

    _play_nom(app, "xx")
    _click(app, "End Game and Save Result")

    assert len(load_state().games) == 1


def test_no_game_is_started_while_the_saved_one_cannot_be_read(monkeypatch) -> None:
    game = _start_name_one_more().session_state["name_one_more_game"]
    monkeypatch.setattr(running, "load_running_game", _fail)
    app = _open("name_one_more_game")

    _click(app, "Start game")

    assert any("cannot check" in error for error in _errors(app))
    assert "name_one_more_game" not in app.session_state
    assert load_running_game("name_one_more").game == game


def test_the_progress_is_saved_although_the_evening_cannot_be_read(
    monkeypatch,
) -> None:
    app = _start_name_one_more()
    monkeypatch.setattr(views, "load_state", _fail)

    # Not with `_click`: the error is expected here.
    next(item for item in app.button if item.label == "✓ Valid").click().run()

    assert app.exception
    assert len(load_running_game("name_one_more").game.current_round.turns) == 1
