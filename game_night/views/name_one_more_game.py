"""Name One More, a sudden-death game played live in the app.

The host names a category, and the teams in turn name one more thing that
fits it. The host decides with one click per turn: a valid answer, or out. The
screen is meant to be mirrored to the audience.
"""

from __future__ import annotations

import json
from html import escape
from time import time

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    build_scoreboard,
    ranking_from_scores,
    sum_round_scores,
)
from game_night.sudden_death import (
    EliminationRound,
    RoundSpec,
    SuddenDeathGame,
    start_game,
)
from game_night.views.common import plain, safe_hex_color, text
from game_night.views.inputs import game_columns, round_selection
from game_night.views.saving import save_game_result
from game_night.views.scoreboard import render_compact_scoreboard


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

        st.button(
            text("nom.start"),
            type="primary",
            disabled=bool(errors),
            on_click=_start,
            args=(_team_order(state),),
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


def _team_order(state: AppState) -> list[str]:
    """The last-placed team goes first. Going first is an advantage, because
    there are more answers left."""
    rows = sorted(
        build_scoreboard(state),
        key=lambda row: (row.total_points, row.team_name.lower()),
    )
    return [row.team_id for row in rows]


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
        _render_team_status(elimination_round, teams)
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

            st.button(text("nom.abandon"), on_click=_abandon)
            st.caption(text("nom.abandon_caption"))

    with scoreboard_column:
        render_compact_scoreboard(state)


def _render_team_status(elimination_round: EliminationRound, teams: dict) -> None:
    active = elimination_round.active_team_ids()
    current = elimination_round.current_team_id()
    chips = []

    for team_id in elimination_round.team_order:
        team = teams.get(team_id)
        name = escape(_team_name(teams, team_id))
        color = safe_hex_color(team.color if team else "")
        classes = ["hl-team"]

        if team_id not in active:
            classes.append("hl-team-out")
        if team_id == current:
            classes.append("hl-team-current")

        chips.append(
            f'<span class="{" ".join(classes)}" '
            f'style="--team-color: {color};">'
            f'<span class="compact-color-dot"></span>{name}</span>'
        )

    st.markdown(
        f'<div class="hl-teams">{"".join(chips)}</div>',
        unsafe_allow_html=True,
    )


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
            team=plain(_team_name(teams, elimination_round.team_order[0])),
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

    team = teams.get(team_id)
    color = safe_hex_color(team.color if team else "")
    st.markdown(
        f'<div class="nom-turn" style="--team-color: {color};">'
        f"{escape(text('nom.turn', team=_team_name(teams, team_id)))}</div>",
        unsafe_allow_html=True,
    )

    if elimination_round.turn_seconds:
        _render_timer(game)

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


def _render_timer(game: SuddenDeathGame) -> None:
    """A countdown that runs in the browser. Nothing happens when the time is
    up: the host decides."""
    elimination_round = game.current_round
    turn = (game.id, game.current, len(elimination_round.turns))
    clock = st.session_state.get(CLOCK_KEY)

    # The timer starts again for every turn, but not when the view is shown
    # again during a turn.
    if not isinstance(clock, dict) or tuple(clock.get("turn", ())) != turn:
        clock = {"turn": turn, "since": time()}
        st.session_state[CLOCK_KEY] = clock

    total = elimination_round.turn_seconds
    remaining = max(total - (time() - clock["since"]), 0)
    timer_id = f"nom-timer-{game.id}-{game.current}-{len(elimination_round.turns)}"
    settings = json.dumps(
        {
            "id": timer_id,
            "total": total,
            "remaining": round(remaining, 2),
            "timeUp": text("nom.time_up"),
        }
    )
    st.html(
        f"""
        <div class="nom-timer" id="{timer_id}">
            <div class="nom-timer-bar"><div class="nom-timer-fill"></div></div>
            <div class="nom-timer-value">{int(-(-remaining // 1))}</div>
        </div>
        <script>
        (() => {{
            const settings = {settings};
            const timer = document.getElementById(settings.id);
            if (!timer) return;
            const fill = timer.querySelector(".nom-timer-fill");
            const value = timer.querySelector(".nom-timer-value");
            const end = performance.now() + settings.remaining * 1000;
            let interval = null;
            const tick = () => {{
                if (!timer.isConnected) {{
                    clearInterval(interval);
                    return;
                }}
                const left = Math.max(0, (end - performance.now()) / 1000);
                fill.style.width = (100 * left / settings.total) + "%";
                timer.classList.toggle("nom-timer-low", left <= 3);
                if (left <= 0) {{
                    value.textContent = settings.timeUp;
                    timer.classList.add("nom-timer-done");
                    clearInterval(interval);
                    return;
                }}
                value.textContent = Math.ceil(left);
            }};
            tick();
            interval = setInterval(tick, 100);
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def _render_round_result(
    state: AppState,
    game: SuddenDeathGame,
    teams: dict,
) -> None:
    elimination_round = game.current_round

    if len(elimination_round.active_team_ids()) > 1:
        st.info(text("nom.ended_early"))
    else:
        winner = elimination_round.active_team_ids()[0]
        st.success(text("nom.winner", team=plain(_team_name(teams, winner))))

    st.markdown(f"**{text('nom.round_result')}**")

    for team_id, rank in sorted(
        elimination_round.ranking().items(),
        key=lambda item: (item[1], _team_name(teams, item[0]).lower()),
    ):
        st.write(f"#{rank} - {plain(_team_name(teams, team_id))}")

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
    # The teams may have changed since the game started. Removed teams are
    # left out, and added teams, which did not play, are ranked last.
    team_ids = [team.id for team in state.teams]
    players = [team_id for team_id in team_ids if team_id in game.team_ids]
    rounds = game.finished_rounds()
    round_points = [
        award_points(
            elimination_round.ranking(),
            len(elimination_round.team_order),
        )
        for _, elimination_round in rounds
    ]
    game_points = sum_round_scores(round_points, players)
    ranking = ranking_from_scores(game_points)

    for team_id in team_ids:
        if team_id not in ranking:
            ranking[team_id] = len(players) + 1
            game_points[team_id] = 0

    result = GameResult.create(
        name=game.name or text("nom.default_name"),
        mode="name_one_more",
        input_mode="points",
        point_direction="score",
        ranking=ranking,
        game_points=game_points,
        rounds=round_points,
        details={
            "team_order": game.order_mode,
            "name_one_more_rounds": [
                {
                    **elimination_round.to_dict(),
                    "name": _round_name(game, index),
                }
                for index, elimination_round in rounds
            ],
        },
        awarded_points=award_points(ranking, len(team_ids)),
    )
    save_game_result(state, result)


def _round_name(game: SuddenDeathGame, index: int) -> str:
    return game.rounds[index].name or text("game.round_label", number=index + 1)


def _team_name(teams: dict, team_id: str) -> str:
    team = teams.get(team_id)
    return team.name if team else text("nom.removed_team")

