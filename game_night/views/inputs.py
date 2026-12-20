"""Input widgets shared by the game views."""

from __future__ import annotations

import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from game_night.models import AppState
from game_night.views.common import plain, text


def game_columns(left: float, right: float) -> list[DeltaGenerator]:
    """Two columns that are stacked when there is not enough room."""
    with st.container(key="game_layout"):
        return st.columns([left, right], gap="large")


def round_selection(label: str, key_prefix: str) -> tuple[int, int]:
    count_key = f"{key_prefix}_round_count"
    active_key = f"{key_prefix}_active_round"
    st.session_state.setdefault(count_key, 3)

    round_count = int(
        st.number_input(
            label,
            min_value=1,
            max_value=20,
            step=1,
            key=count_key,
        )
    )

    if st.session_state.get(active_key, 1) > round_count:
        st.session_state[active_key] = round_count

    active_round = st.radio(
        text("game.current_round"),
        list(range(1, round_count + 1)),
        horizontal=True,
        format_func=lambda number: text("game.round_label", number=number),
        key=active_key,
    )

    return round_count, int(active_round)


# The inputs for ranks, points and weights have no minimum or maximum. Streamlit
# keeps the previous value while the browser shows one that is out of range, so
# saving would silently use a number that is not on screen. The limits are
# checked when saving.


def ranking_inputs(
    state: AppState,
    key_prefix: str,
) -> dict[str, int | None]:
    ranks = {}

    for team in state.teams:
        # Starts empty, so that a forgotten team is not taken for a tie.
        ranks[team.id] = st.number_input(
            plain(team.name),
            value=None,
            step=1,
            key=f"{key_prefix}_{team.id}",
        )

    return ranks


def point_inputs(
    state: AppState,
    key_prefix: str,
) -> dict[str, int | None]:
    points = {}

    for team in state.teams:
        # Starts empty, so that a forgotten team is not saved with 0 points.
        # That would even win a game with penalty points.
        points[team.id] = st.number_input(
            plain(team.name),
            value=None,
            step=1,
            key=f"{key_prefix}_{team.id}",
        )

    return points


def teams_without_points(points: dict[str, int | None]) -> list[str]:
    return [team_id for team_id, value in points.items() if value is None]


def point_direction_input(key: str) -> str:
    mode = st.radio(
        text("game.point_scoring"),
        ["score", "penalty"],
        horizontal=True,
        key=key,
        format_func=_point_direction_label,
    )

    return mode


def point_mode_caption(point_direction: str) -> str:
    if point_direction == "penalty":
        return text("game.penalty_caption")

    return text("game.score_caption")


def input_mode_label(input_mode: str) -> str:
    if input_mode == "rank":
        return text("game.input_rank")

    return text("game.input_points")


def _point_direction_label(direction: str) -> str:
    if direction == "penalty":
        return text("game.penalty_points")

    return text("game.score_points")
