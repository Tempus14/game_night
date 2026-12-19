from __future__ import annotations

from html import escape
from itertools import compress

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    complete_cutting_weights,
    cutting_round_penalties,
    cutting_round_winner_points,
    ranking_from_scores,
    sum_round_scores,
    team_name_by_id,
)
from game_night.views.common import (
    html_text,
    plain,
    plain_team_names,
    safe_hex_color,
    text,
)
from game_night.views.inputs import game_columns, round_selection
from game_night.views.saving import save_game_result


def render_add_cutting_game_result(state: AppState) -> None:
    st.title(text("nav.cutting_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    input_column, visual_column = game_columns(0.36, 0.64)

    with input_column:
        game_name = st.text_input(
            text("game.name"),
            placeholder=text("cutting.default_name"),
            key="cutting_game_name",
        ).strip() or text("cutting.default_name")
        round_count, active_round = round_selection(
            text("cutting.objects_rounds"),
            "cutting",
        )
        st.markdown(f"**{text('game.round_inputs')}**")
        cutting_rounds = _cutting_round_inputs(
            state,
            round_count,
            active_round,
        )
        round_points = _cutting_round_points(cutting_rounds, len(state.teams))
        game_points = sum_round_scores(
            round_points,
            [team.id for team in state.teams],
        )
        ranking = ranking_from_scores(game_points)

        if st.button(text("game.end_and_save"), type="primary"):
            _save_cutting_game(
                state,
                game_name,
                cutting_rounds,
                round_points,
                game_points,
                ranking,
            )

    with visual_column:
        st.subheader(text("cutting.live_performance"))
        render_cutting_round_visual(
            state,
            cutting_rounds[active_round - 1],
            round_points[active_round - 1],
            active_round,
        )

        with st.expander(text("cutting.game_totals"), expanded=False):
            render_cutting_game_totals(state, game_points, ranking)


def _cutting_round_inputs(
    state: AppState,
    round_count: int,
    active_round: int,
) -> list[dict[str, object]]:
    rounds = []

    for index in range(1, round_count + 1):
        expanded = index == active_round

        with st.expander(
            text("game.round_label", number=index),
            expanded=expanded,
        ):
            default_name = text("cutting.object_default", number=index)
            object_name = st.text_input(
                text("cutting.object"),
                placeholder=default_name,
                key=f"cutting_object_{index}",
            ).strip() or default_name
            weights = {}

            for team in state.teams:
                st.markdown(f"**{plain(team.name)}**")
                columns = st.columns(2)
                part_a = columns[0].number_input(
                    text("cutting.part_a_weight"),
                    value=None,
                    step=0.1,
                    format="%g",
                    key=f"cutting_{index}_{team.id}_a",
                )
                part_b = columns[1].number_input(
                    text("cutting.part_b_weight"),
                    value=None,
                    step=0.1,
                    format="%g",
                    key=f"cutting_{index}_{team.id}_b",
                )
                weights[team.id] = (part_a, part_b)

            rounds.append({"object": object_name, "weights": weights})

    return rounds


def _cutting_round_points(
    cutting_rounds: list[dict[str, object]],
    team_count: int,
) -> list[dict[str, int]]:
    round_points = []

    for round_data in cutting_rounds:
        weights = round_data["weights"]

        if not isinstance(weights, dict):
            round_points.append({})
            continue

        round_points.append(
            cutting_round_winner_points(
                complete_cutting_weights(weights),
                team_count,
            )
        )

    return round_points


def render_cutting_round_visual(
    state: AppState,
    round_data: dict[str, object],
    round_points: dict[str, int],
    round_number: int,
) -> None:
    team_names = team_name_by_id(state.teams)
    weights = round_data["weights"]
    object_name = str(
        round_data.get("object")
        or text("cutting.object_default", number=round_number)
    )

    if not isinstance(weights, dict):
        return

    st.markdown(
        "#### "
        + text(
            "cutting.round_heading",
            number=round_number,
            object_name=plain(object_name),
        )
    )
    penalties = cutting_round_penalties(complete_cutting_weights(weights))
    ranking = ranking_from_scores(penalties, higher_is_better=False)
    sorted_team_ids = sorted(
        weights,
        key=lambda team_id: (
            ranking.get(team_id, len(weights) + 1),
            team_names.get(team_id, ""),
        ),
    )

    for team_id in sorted_team_ids:
        part_a, part_b = weights[team_id]
        team = next(team for team in state.teams if team.id == team_id)
        points = round_points.get(team_id, 0)
        render_cutting_team_row(
            team_name=team.name,
            team_color=team.color,
            part_a=part_a,
            part_b=part_b,
            penalty=penalties.get(team_id),
            rank=ranking.get(team_id),
            round_points=points,
        )


def render_cutting_game_totals(
    state: AppState,
    game_points: dict[str, int],
    ranking: dict[str, int],
) -> None:
    sorted_teams = sorted(
        state.teams,
        key=lambda team: (ranking[team.id], team.name.lower()),
    )

    for team in sorted_teams:
        st.write(
            f"#{ranking[team.id]} - {plain(team.name)} - "
            f"{text('cutting.round_winner_points', points=game_points[team.id])}"
        )


def render_cutting_team_row(
    *,
    team_name: str,
    team_color: str,
    part_a: float | None,
    part_b: float | None,
    penalty: float | None,
    rank: int | None,
    round_points: int,
) -> None:
    """Render one team. Rank and penalty are None until both parts are set."""
    part_a = max(part_a or 0.0, 0.0)
    part_b = max(part_b or 0.0, 0.0)
    total = part_a + part_b
    part_a_percent = 50.0 if total <= 0 else (part_a / total) * 100
    part_b_percent = 100 - part_a_percent
    team_color = safe_hex_color(team_color)
    safe_name = escape(team_name)

    if rank is None or penalty is None:
        stats = "&ndash;"
    else:
        stats = (
            f"#{rank} &middot; {round_points} "
            f"{html_text('cutting.points_short')} &middot; {penalty:.1%}"
        )

    st.markdown(
        f"""
        <div class="fit-width">
            <div class="cutting-row" style="--team-color: {team_color};">
                <div class="cutting-team">
                    <span class="compact-color-dot"></span>
                    <span>{safe_name}</span>
                </div>
                <div class="cutting-bar"
                    aria-label="{html_text("cutting.balance_label")}">
                    <div class="cutting-part cutting-part-a"
                        style="width: {part_a_percent:.2f}%;">
                        {part_a:.1f}
                    </div>
                    <div class="cutting-part cutting-part-b"
                        style="width: {part_b_percent:.2f}%;">
                        {part_b:.1f}
                    </div>
                </div>
                <div class="cutting-stats">{stats}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _save_cutting_game(
    state: AppState,
    game_name: str,
    cutting_rounds: list[dict[str, object]],
    round_points: list[dict[str, int]],
    game_points: dict[str, int],
    ranking: dict[str, int],
) -> None:
    normalized_name = game_name.strip()

    if not normalized_name:
        st.error(text("game.name_empty"))
        return

    error = _cutting_rounds_error(state, cutting_rounds)

    if error:
        st.error(error)
        return

    played = [_is_played(round_data) for round_data in cutting_rounds]
    cutting_rounds = list(compress(cutting_rounds, played))
    round_points = list(compress(round_points, played))

    points = award_points(ranking, len(state.teams))
    game = GameResult.create(
        name=normalized_name,
        mode="cutting",
        input_mode="points",
        point_direction="score",
        ranking=ranking,
        game_points=game_points,
        rounds=round_points,
        details={"cutting_rounds": _serialize_cutting_rounds(cutting_rounds)},
        awarded_points=points,
    )
    save_game_result(state, game)


def _is_played(round_data: dict[str, object]) -> bool:
    """Return whether any weight was entered. Other rounds are not saved."""
    weights = round_data["weights"]

    if not isinstance(weights, dict):
        return True

    return any(
        part is not None for parts in weights.values() for part in parts
    )


def _cutting_rounds_error(
    state: AppState,
    cutting_rounds: list[dict[str, object]],
) -> str | None:
    if not any(_is_played(round_data) for round_data in cutting_rounds):
        return text("cutting.no_weights")

    for index, round_data in enumerate(cutting_rounds, start=1):
        if not _is_played(round_data):
            continue

        weights = round_data["weights"]

        if not isinstance(weights, dict):
            return text("cutting.invalid_weights", number=index)

        complete = complete_cutting_weights(weights)
        incomplete = [team_id for team_id in weights if team_id not in complete]

        if incomplete:
            return text(
                "cutting.missing_weights",
                number=index,
                teams=plain_team_names(state.teams, incomplete),
            )

    return None


def _serialize_cutting_rounds(
    cutting_rounds: list[dict[str, object]],
) -> list[dict[str, object]]:
    serialized_rounds = []

    for round_data in cutting_rounds:
        weights = round_data["weights"]

        if not isinstance(weights, dict):
            weights = {}

        serialized_rounds.append(
            {
                "object": str(round_data.get("object", "")),
                "weights": {
                    team_id: {"part_a": part_a, "part_b": part_b}
                    for team_id, (part_a, part_b) in weights.items()
                },
            }
        )

    return serialized_rounds
