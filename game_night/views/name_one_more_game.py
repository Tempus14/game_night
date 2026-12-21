"""Name One More, a sudden-death game played live in the app.

The host names a category, and the teams in turn name one more thing that
fits it. The host decides with one click per turn: a valid answer, or out. The
screen is meant to be mirrored to the audience.
"""

from __future__ import annotations

from functools import partial

import streamlit as st

from game_night.models import AppState
from game_night.sudden_death import (
    EliminationRound,
    RoundSpec,
    SuddenDeathGame,
    start_game,
)
from game_night.views.common import plain, text
from game_night.views.confirming import confirm
from game_night.views.inputs import game_columns, round_selection
from game_night.views.running import (
    render_interrupted_game,
    render_running_problem,
    render_start,
)
from game_night.views.scoreboard import render_compact_scoreboard
from game_night.views.sudden_death_ui import (
    last_place_first,
    render_round_ranking,
    render_team_status,
    render_timer,
    render_turn_banner,
    save_sudden_death_game,
    team_name,
)


# Like every input of this game, the running game starts with
# `name_one_more_`, so that it survives switching views and is cleared after
# saving. Buttons must not use this prefix: their state cannot be assigned
# again.
GAME_KEY = "name_one_more_game"
# When the current turn started, for the timer.
CLOCK_KEY = "name_one_more_turn_clock"
DEFAULT_TURN_SECONDS = 10


def render_add_name_one_more_game_result(state: AppState) -> None:
    st.title(text("nav.name_one_more_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    game = st.session_state.get(GAME_KEY)

    if isinstance(game, SuddenDeathGame):
        _render_game(state, game)
    else:
        _render_setup(state)


# Setup


def _render_setup(state: AppState) -> None:
    form_column, scoreboard_column = game_columns(0.62, 0.38)

    with form_column:
        render_interrupted_game(state, "name_one_more")
        st.caption(text("nom.setup_caption"))
        st.text_input(
            text("game.name"),
            placeholder=text("nom.default_name"),
            key="name_one_more_name",
        )
        order_mode = st.radio(
            text("nom.team_order"),
            ["leaderboard", "random"],
            horizontal=True,
            key="name_one_more_order",
            format_func=lambda mode: text(f"nom.order_{mode}"),
        )
        st.caption(text(f"nom.order_{order_mode}_caption"))
        round_count, active_round = round_selection(
            text("game.rounds"),
            "name_one_more",
        )

        for number in range(1, round_count + 1):
            _round_inputs(number, expanded=number == active_round)

        errors = _round_errors(round_count)

        for error in errors:
            st.error(error)

        render_start(
            state,
            "name_one_more",
            text("nom.start"),
            partial(_start, last_place_first(state)),
            disabled=bool(errors),
        )

    with scoreboard_column:
        render_compact_scoreboard(state)


def _round_inputs(number: int, *, expanded: bool) -> None:
    prefix = f"name_one_more_round_{number}"
    # Set before the widget is shown, instead of a default value: Streamlit
    # warns if a widget has both.
    st.session_state.setdefault(f"{prefix}_seconds", DEFAULT_TURN_SECONDS)

    with st.expander(text("game.round_label", number=number), expanded=expanded):
        st.text_input(
            text("nom.category"),
            placeholder=text("nom.category_placeholder"),
            key=f"{prefix}_category",
        )
        columns = st.columns(2)
        columns[0].number_input(
            text("nom.turn_seconds"),
            step=5,
            key=f"{prefix}_seconds",
            help=text("nom.turn_seconds_help"),
        )
        columns[1].toggle(
            text("nom.letters"),
            key=f"{prefix}_letters",
            help=text("nom.letters_help"),
        )


def _round_errors(round_count: int) -> list[str]:
    errors = []

    for number in range(1, round_count + 1):
        seconds = st.session_state.get(f"name_one_more_round_{number}_seconds")

        if seconds is None or seconds < 0:
            errors.append(
                text(
                    "nom.seconds_error",
                    round=text("game.round_label", number=number),
                )
            )

    return errors


def _start(team_order: list[str]) -> None:
    round_count = int(st.session_state.get("name_one_more_round_count", 1))

    # The inputs may have changed together with the click.
    if _round_errors(round_count):
        return

    specs = []

    for number in range(1, round_count + 1):
        prefix = f"name_one_more_round_{number}"
        specs.append(
            RoundSpec(
                name=str(st.session_state.get(f"{prefix}_category") or "").strip(),
                turn_seconds=int(st.session_state.get(f"{prefix}_seconds") or 0),
                with_letters=bool(st.session_state.get(f"{prefix}_letters")),
            )
        )

    name = str(st.session_state.get("name_one_more_name") or "").strip()
    st.session_state[GAME_KEY] = start_game(
        name,
        team_order,
        specs,
        shuffle_teams=st.session_state.get("name_one_more_order") == "random",
    )


# Playing


def _render_game(state: AppState, game: SuddenDeathGame) -> None:
    elimination_round = game.current_round
    teams = {team.id: team for team in state.teams}

    if set(game.team_ids) != set(teams):
        st.warning(text("nom.teams_changed"))

    render_running_problem("name_one_more")

    play_column, scoreboard_column = game_columns(0.62, 0.38)

    with play_column:
        heading = text(
            "nom.round_heading",
            number=game.current + 1,
            count=len(game.rounds),
        )

        if elimination_round.name:
            heading += f": {plain(elimination_round.name)}"

        st.subheader(heading)
        render_team_status(elimination_round, teams, "nom")
        step = _step(game)

        if elimination_round.current_team_id() is None:
            # No turn is running. Otherwise a turn that comes back, after
            # ending the round was taken back, would keep its old start time.
            st.session_state[CLOCK_KEY] = None

        if not elimination_round.started:
            _render_round_start(game, teams, step)
        elif elimination_round.is_finished():
            _render_round_result(state, game, teams)
        else:
            _render_turn(game, teams, step)

        if elimination_round.started:
            st.button(
                text("nom.undo"),
                key="nom_undo",
                disabled=not (elimination_round.turns or elimination_round.ended),
                on_click=_undo,
                args=(step,),
            )

        with st.expander(text("nom.host_controls")):
            if elimination_round.started and not elimination_round.is_finished():
                st.button(
                    text("nom.end_round"),
                    on_click=_end_round,
                    args=(step,),
                )
                st.caption(text("nom.end_round_caption"))

            if st.button(text("nom.abandon"), key="nom_abandon"):
                confirm("abandon", _abandon)

            st.caption(text("nom.abandon_caption"))

    with scoreboard_column:
        render_compact_scoreboard(state)


def _render_round_start(
    game: SuddenDeathGame,
    teams: dict,
    step: tuple,
) -> None:
    elimination_round = game.current_round
    # Per game: the category of an abandoned game is kept in the session
    # state, because inputs cannot be deleted.
    category_key = f"name_one_more_category_{game.id}_{game.current}"
    st.session_state.setdefault(category_key, elimination_round.name)
    st.text_input(
        text("nom.category"),
        placeholder=text("nom.category_placeholder"),
        key=category_key,
    )
    st.caption(
        text(
            "nom.first_team",
            team=plain(
                team_name(teams, elimination_round.team_order[0], "nom")
            ),
        )
    )
    st.button(
        text("nom.start_round"),
        type="primary",
        on_click=_start_round,
        args=(step, category_key),
    )


def _render_turn(game: SuddenDeathGame, teams: dict, step: tuple) -> None:
    elimination_round = game.current_round
    team_id = elimination_round.current_team_id()

    if team_id is None:
        return

    render_turn_banner(
        teams,
        team_id,
        text("nom.turn", team=team_name(teams, team_id, "nom")),
    )

    if elimination_round.turn_seconds:
        render_timer(
            CLOCK_KEY,
            (game.id, game.current, len(elimination_round.turns)),
            elimination_round.turn_seconds,
            text("nom.time_up"),
        )

    if elimination_round.letters:
        _render_letters(elimination_round, step)
        st.button(
            text("nom.out"),
            key="nom_out",
            width="stretch",
            on_click=_eliminate,
            args=(step,),
        )
        return

    columns = st.columns(2)
    columns[0].button(
        text("nom.valid"),
        key="nom_valid",
        type="primary",
        width="stretch",
        on_click=_answer,
        args=(step, ""),
    )
    columns[1].button(
        text("nom.out"),
        key="nom_out",
        width="stretch",
        on_click=_eliminate,
        args=(step,),
    )


def _render_letters(elimination_round: EliminationRound, step: tuple) -> None:
    st.caption(text("nom.letters_caption"))
    free = set(elimination_round.free_letters())
    letters = elimination_round.letters

    # Wraps by itself, so that every letter keeps the same size.
    with st.container(key="nom_letters", horizontal=True, gap="small"):
        for letter in letters:
            st.button(
                letter,
                key=f"nom_letter_{letter}",
                type="primary" if letter in free else "secondary",
                disabled=letter not in free,
                on_click=_answer,
                args=(step, letter),
            )

    if not free:
        st.info(text("nom.no_letters_left"))


def _render_round_result(
    state: AppState,
    game: SuddenDeathGame,
    teams: dict,
) -> None:
    render_round_ranking(
        game.current_round,
        teams,
        "nom",
        text("nom.ended_early"),
    )

    if not game.has_next_round():
        if st.button(text("game.end_and_save"), type="primary"):
            _save(state, game)
        return

    columns = st.columns(2)
    columns[0].button(
        text("nom.next_round"),
        type="primary",
        on_click=_next_round,
        args=(game.current,),
    )

    # Rounds that have not been played are not saved.
    if columns[1].button(text("game.end_and_save")):
        _save(state, game)


# Button callbacks. Each one gets the step it was rendered for, so that the
# second click of a double-click is ignored.


def _step(game: SuddenDeathGame) -> tuple:
    elimination_round = game.current_round
    return (
        game.current,
        elimination_round.started,
        len(elimination_round.turns),
        elimination_round.ended,
    )


def _change_round(step: tuple, change) -> None:
    game = st.session_state.get(GAME_KEY)

    if not isinstance(game, SuddenDeathGame) or _step(game) != step:
        return

    st.session_state[GAME_KEY] = game.with_current_round(
        change(game.current_round)
    )


def _start_round(step: tuple, category_key: str) -> None:
    name = str(st.session_state.get(category_key) or "").strip()
    _change_round(step, lambda elimination_round: elimination_round.with_start(name))


def _answer(step: tuple, letter: str) -> None:
    _change_round(
        step,
        lambda elimination_round: elimination_round.with_answer(letter),
    )


def _eliminate(step: tuple) -> None:
    _change_round(step, EliminationRound.with_elimination)


def _end_round(step: tuple) -> None:
    _change_round(step, EliminationRound.with_end)


def _undo(step: tuple) -> None:
    _change_round(step, EliminationRound.without_last_turn)


def _next_round(current: int) -> None:
    game = st.session_state.get(GAME_KEY)

    if isinstance(game, SuddenDeathGame) and game.current == current:
        st.session_state[GAME_KEY] = game.with_next_round()


def _abandon() -> None:
    # Not deleted: a deleted draft would be restored from its copy.
    st.session_state[GAME_KEY] = None
    st.session_state[CLOCK_KEY] = None


def _save(state: AppState, game: SuddenDeathGame) -> None:
    save_sudden_death_game(
        state,
        game,
        mode="name_one_more",
        default_name=text("nom.default_name"),
        details_key="name_one_more_rounds",
        round_name=lambda index: _round_name(game, index),
    )


def _round_name(game: SuddenDeathGame, index: int) -> str:
    return game.rounds[index].name or text("game.round_label", number=index + 1)

