from __future__ import annotations

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    ranking_from_scores,
    sum_round_scores,
    validate_competition_ranking,
)
from game_night.views.common import plain_team_names, text, validation_message
from game_night.views.inputs import (
    game_columns,
    input_mode_label,
    point_direction_input,
    point_inputs,
    point_mode_caption,
    ranking_inputs,
    round_selection,
    teams_without_points,
)
from game_night.views.saving import save_game_result
from game_night.views.scoreboard import render_compact_scoreboard


def render_add_multi_round_game_result(state: AppState) -> None:
    st.title(text("nav.multi_round_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    form_column, scoreboard_column = game_columns(0.62, 0.38)

    with form_column:
        game_name = st.text_input(
            text("game.name"),
            key="multi_round_game_name",
        )
        input_mode = st.radio(
            text("game.input_mode"),
            ["points", "rank"],
            horizontal=True,
            key="multi_round_input_mode",
            format_func=input_mode_label,
        )
        point_direction = "score"

        if input_mode == "points":
            point_direction = point_direction_input(
                "multi_round_point_direction"
            )
            st.caption(point_mode_caption(point_direction))

        round_count, active_round = round_selection(
            text("game.rounds"),
            "multi_round",
        )
        st.markdown(f"**{text('game.round_inputs')}**")

        if input_mode == "points":
            rounds = _round_point_inputs(
                state,
                "multi_round_points",
                round_count,
                active_round,
            )
            inputs = {
                "rounds": rounds,
                "point_direction": point_direction,
            }
        else:
            st.caption(text("game.final_ranking_caption"))
            with st.container(border=True):
                inputs = {
                    "ranking": ranking_inputs(
                        state,
                        "multi_round_rank",
                    )
                }

        if st.button(text("game.end_and_save"), type="primary"):
            _save_multi_round_game(state, game_name, input_mode, inputs)

    with scoreboard_column:
        render_compact_scoreboard(state)


def _round_point_inputs(
    state: AppState,
    key_prefix: str,
    round_count: int,
    active_round: int,
) -> list[dict[str, int | None]]:
    rounds = []

    for index in range(1, round_count + 1):
        expanded = index == active_round

        with st.expander(
            text("game.round_label", number=index),
            expanded=expanded,
        ):
            rounds.append(
                point_inputs(state, f"{key_prefix}_{index}")
            )

    return rounds


def _save_multi_round_game(
    state: AppState,
    game_name: str,
    input_mode: str,
    inputs: dict[str, object],
) -> None:
    normalized_name = game_name.strip()
    team_ids = [team.id for team in state.teams]

    if not normalized_name:
        st.error(text("game.name_empty"))
        return

    if input_mode == "rank":
        ranking = inputs["ranking"]

        if not isinstance(ranking, dict):
            st.error(text("game.invalid_ranking_input"))
            return

        validation = validate_competition_ranking(ranking, team_ids)

        if not validation.is_valid:
            st.error(validation_message(validation, state.teams))
            return

        rounds = []
        game_points = {}
        stored_input_mode = "rank"
        point_direction = "score"
    else:
        rounds = inputs["rounds"]
        raw_point_direction = inputs.get("point_direction", "score")

        if not isinstance(rounds, list):
            st.error(text("game.invalid_round_input"))
            return

        if not isinstance(raw_point_direction, str):
            st.error(text("game.invalid_point_scoring_input"))
            return

        error = _rounds_error(state, rounds)

        if error:
            st.error(error)
            return

        rounds = [points for points in rounds if _is_played(points)]
        point_direction = raw_point_direction
        game_points = sum_round_scores(rounds, team_ids)
        ranking = ranking_from_scores(
            game_points,
            higher_is_better=point_direction == "score",
        )
        stored_input_mode = "points"

    points = award_points(ranking, len(state.teams))
    game = GameResult.create(
        name=normalized_name,
        mode="multi_round",
        input_mode=stored_input_mode,
        point_direction=point_direction,
        ranking=ranking,
        game_points=game_points,
        rounds=rounds,
        awarded_points=points,
    )
    save_game_result(state, game)


def _is_played(points: dict[str, int | None]) -> bool:
    """Return whether any points were entered. Other rounds are not saved."""
    return any(value is not None for value in points.values())


def _rounds_error(
    state: AppState,
    rounds: list[dict[str, int | None]],
) -> str | None:
    if not any(_is_played(points) for points in rounds):
        return text("game.no_points")

    for number, points in enumerate(rounds, start=1):
        missing = teams_without_points(points)

        if _is_played(points) and missing:
            return text(
                "game.missing_round_points",
                number=number,
                teams=plain_team_names(state.teams, missing),
            )

    return None
