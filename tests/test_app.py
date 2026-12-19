from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from game_night import storage
from game_night.models import AppState, GameResult, Team
from game_night.storage import STATE_PATH, load_state, save_state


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
    app.radio(key="selected_view").set_value(view).run()
    assert not app.exception

    if view.endswith("_game"):
        # Streamlit warns if a widget has both a default and a kept value.
        assert not app.warning

    return app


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

    app.radio(key="locale").set_value("de").run()

    assert app.radio(key="selected_view").value == "multi_round_game"
    assert app.number_input(key="multi_round_round_count").value == 5
    assert app.number_input(key="multi_round_points_5_a").value == 7


def test_input_mode_survives_switching_language() -> None:
    app = _open("multi_round_game")
    app.radio(key="multi_round_input_mode").set_value("rank").run()
    app.number_input(key="multi_round_rank_a").set_value(3).run()

    app.radio(key="locale").set_value("de").run()

    assert app.radio(key="multi_round_input_mode").value == "rank"
    assert app.number_input(key="multi_round_rank_a").value == 3


def test_inputs_are_cleared_after_saving() -> None:
    app = _open("simple_game")
    _save_simple_game(app, "Darts")
    assert app.radio(key="selected_view").value == "scoreboard"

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


def test_negative_points_can_be_saved() -> None:
    app = _open("simple_game")
    app.text_input(key="simple_game_name").set_value("Quiz")
    app.number_input(key="simple_points_a").set_value(-5)
    app.number_input(key="simple_points_b").set_value(3)

    _click(app, "Save result")

    game = load_state().games[0]
    assert game.game_points == {"a": -5, "b": 3, "c": 0}
    assert game.ranking == {"b": 1, "c": 2, "a": 3}


def _block_state_file(monkeypatch) -> None:
    def fail(*args) -> None:
        raise PermissionError

    monkeypatch.setattr(storage.Path, "replace", fail)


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
    def fail(*args) -> None:
        raise PermissionError

    app = _open("simple_game")
    monkeypatch.setattr(storage.shutil, "copy2", fail)

    _save_simple_game(app, "Darts")

    assert app.radio(key="selected_view").value == "scoreboard"
    assert [game.name for game in load_state().games] == ["Darts"]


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


def test_every_view_handles_markdown_in_names() -> None:
    teams = [Team(id="a", name="*A* [x](y)"), Team(id="b", name="B $1$ :+1:")]
    game = GameResult.create("# _Quiz_", "simple", {"a": 1, "b": 2}, {"a": 1})
    save_state(AppState(teams=teams, games=[game]))

    app = _open("simple_game")
    assert app.number_input(key="simple_points_a").label == (
        r"\*A\* \[x\]\(y\)"
    )

    for view in ("multi_round_game", "cutting_game", "teams", "history"):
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
