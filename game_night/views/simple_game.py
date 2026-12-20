from __future__ import annotations

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    ranking_from_scores,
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
    teams_without_points,
)
from game_night.views.saving import save_game_result
from game_night.views.scoreboard import render_compact_scoreboard


def render_add_simple_game_result(state: AppState) -> None:
    st.title(text("nav.simple_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    form_column, scoreboard_column = game_columns(0.62, 0.38)

    with form_column:
        input_mode = st.radio(
            text("game.input_mode"),
            ["points", "rank"],
            horizontal=True,
            key="simple_input_mode",
            format_func=input_mode_label,
        )
        point_direction = "score"

        if input_mode == "points":
            point_direction = point_direction_input(
                "simple_point_direction"
            )
            st.caption(point_mode_caption(point_direction))
        else:
            st.caption(text("game.tie_pattern_caption"))

        # Not an st.form: its inputs would be lost when switching views.
        with st.container(border=True):
            game_name = st.text_input(
                text("game.name"),
                key="simple_game_name",
            )

            if input_mode == "rank":
                inputs = ranking_inputs(state, "simple_rank")
            else:
                inputs = point_inputs(state, "simple_points")

            submitted = st.button(text("game.save_result"))

        if submitted:
            _save_simple_game(
                state,
                game_name,
                input_mode,
                inputs,
                point_direction,
            )

    with scoreboard_column:
        render_compact_scoreboard(state)


def _save_simple_game(
    state: AppState,
    game_name: str,
    input_mode: str,
    inputs: dict[str, int | None],
    point_direction: str = "score",
) -> None:
    normalized_name = game_name.strip()

    if not normalized_name:
        st.error(text("game.name_empty"))
        return

    if input_mode == "rank":
        ranking = inputs
        validation = validate_competition_ranking(
            ranking,
            [team.id for team in state.teams],
        )

        if not validation.is_valid:
            st.error(validation_message(validation, state.teams))
            return

        game_points = {}
        stored_input_mode = "rank"
    else:
        missing = teams_without_points(inputs)

        if missing:
            st.error(
                text(
                    "game.missing_points",
                    teams=plain_team_names(state.teams, missing),
                )
            )
            return

        ranking = ranking_from_scores(
            inputs,
            higher_is_better=point_direction == "score",
        )
        game_points = inputs
        stored_input_mode = "points"

    points = award_points(ranking, len(state.teams))
    game = GameResult.create(
        name=normalized_name,
        mode="simple",
        input_mode=stored_input_mode,
        point_direction=point_direction,
        ranking=ranking,
        game_points=game_points,
        awarded_points=points,
    )
    save_game_result(state, game)
