from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace
from html import escape

import streamlit as st

from game_night.i18n import DEFAULT_LOCALE, LOCALES, normalize_locale, t
from game_night.models import AppState, GameResult, Team
from game_night.scoring import (
    TieBreakValidationError,
    award_points,
    build_scoreboard,
    complete_cutting_weights,
    cutting_round_penalties,
    cutting_round_winner_points,
    ranking_from_scores,
    resolve_tied_ranking,
    sum_round_scores,
    team_name_by_id,
    tied_rank_groups,
    validate_competition_ranking,
)
from game_night.storage import load_state, update_state, write_backup
from game_night.theme import TEAM_COLORS


PAGE_LABEL_KEYS = {
    "scoreboard": "nav.scoreboard",
    "teams": "nav.teams",
    "simple_game": "nav.simple_game",
    "multi_round_game": "nav.multi_round_game",
    "cutting_game": "nav.cutting_game",
    "history": "nav.history",
}
PAGES = tuple(PAGE_LABEL_KEYS)
LEGACY_PAGE_IDS = {
    "Scoreboard": "scoreboard",
    "Teams": "teams",
    "Add Simple Game": "simple_game",
    "Add Multi-Round Game": "multi_round_game",
    "Add Cutting Game": "cutting_game",
    "Game History": "history",
}
# Widget key prefix of the inputs that belong to each game view.
DRAFT_KEY_PREFIXES = {
    "simple_game": "simple_",
    "multi_round_game": "multi_round_",
    "cutting_game": "cutting_",
}
SCOREBOARD_REFRESH_SECONDS = 3


class StateChangeError(Exception):
    """A change that does not fit the latest saved state."""

    def __init__(self, message_key: str) -> None:
        self.message_key = message_key
        super().__init__(message_key)


def run_app() -> None:
    st.set_page_config(
        page_title=t(DEFAULT_LOCALE, "app.title"),
        layout="wide",
    )
    _apply_styles()
    _apply_pending_navigation()
    _normalize_selected_view()

    page = st.sidebar.radio(
        _text("nav.view"),
        PAGES,
        key="selected_view",
        format_func=lambda page_id: _text(PAGE_LABEL_KEYS[page_id]),
    )
    st.sidebar.markdown(
        '<div class="sidebar-language-anchor"></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.radio(
        _text("nav.language"),
        LOCALES,
        index=LOCALES.index(DEFAULT_LOCALE),
        key="locale",
        format_func=str.upper,
        horizontal=True,
    )
    _discard_finished_drafts()
    _keep_drafts(page)

    if page == "scoreboard":
        render_live_scoreboard()
    elif page == "teams":
        render_teams(load_state())
    elif page == "simple_game":
        render_add_simple_game_result(load_state())
    elif page == "multi_round_game":
        render_add_multi_round_game_result(load_state())
    elif page == "cutting_game":
        render_add_cutting_game_result(load_state())
    else:
        render_game_history(load_state())

    st.session_state["_rendered_view"] = (page, _locale())


@st.fragment(run_every=SCOREBOARD_REFRESH_SECONDS)
def render_live_scoreboard() -> None:
    """Keep a scoreboard on a second screen up to date."""
    render_scoreboard(load_state())


def render_scoreboard(state: AppState) -> None:
    st.title(_text("nav.scoreboard"))

    if not state.teams:
        st.info(_text("scoreboard.empty"))
        return

    rows = build_scoreboard(state)

    if rows:
        leader = rows[0]
        leader_name = escape(leader.team_name)
        st.markdown(
            f"""
            <section class="leader">
                <div class="leader-label">
                    {_html_text("scoreboard.current_leader")}
                </div>
                <div class="leader-name">{leader_name}</div>
                <div class="leader-points">
                    {_html_text("scoreboard.leader_points", points=leader.total_points)}
                </div>
            </section>
            """,
            unsafe_allow_html=True,
        )

    for row in rows:
        team_name = escape(row.team_name)
        team_color = _safe_hex_color(row.team_color)
        rank_class = _rank_class(row.rank)
        st.markdown(
            f"""
            <div class="score-row" style="--team-color: {team_color};">
                <div class="rank {rank_class}">#{row.rank}</div>
                <div class="team">
                    <span class="color-dot"></span>
                    <span>{team_name}</span>
                </div>
                <div class="points">{row.total_points}</div>
                <div class="meta">
                    {_html_text(
                        "scoreboard.row_meta",
                        wins=row.games_won,
                        played=row.games_played,
                    )}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_teams(state: AppState) -> None:
    st.title(_text("nav.teams"))

    if state.games:
        st.warning(_text("teams.saved_warning"))

    with st.form("add_team", clear_on_submit=True):
        name = st.text_input(_text("teams.name"))
        color = st.color_picker(
            _text("teams.color"),
            TEAM_COLORS[len(state.teams) % len(TEAM_COLORS)],
        )
        submitted = st.form_submit_button(_text("teams.add"))

    if submitted:
        _add_team(name, color)

    st.subheader(_text("teams.configured"))

    if not state.teams:
        st.caption(_text("teams.none"))
        return

    for team in state.teams:
        cols = st.columns([0.4, 3, 1])
        cols[0].color_picker(
            _text("teams.color_collapsed"),
            value=team.color,
            key=f"color_{team.id}",
            disabled=True,
            label_visibility="collapsed",
        )
        cols[1].markdown(f"### {team.name}")

        if not state.games and cols[2].button(
            _text("teams.remove"),
            key=f"remove_{team.id}",
        ):
            _remove_team(team.id)
            st.rerun()

    st.divider()
    st.subheader(_text("teams.reset_title"))
    st.caption(_text("teams.reset_caption"))

    if st.button(_text("teams.reset_button")):
        _reset_session_dialog()


def render_add_simple_game_result(state: AppState) -> None:
    st.title(_text("nav.simple_game"))

    if len(state.teams) < 2:
        st.info(_text("game.need_two_teams"))
        return

    form_column, scoreboard_column = st.columns([0.62, 0.38], gap="large")

    with form_column:
        input_mode = st.radio(
            _text("game.input_mode"),
            ["points", "rank"],
            horizontal=True,
            key="simple_input_mode",
            format_func=_input_mode_label,
        )
        point_direction = "score"

        if input_mode == "points":
            point_direction = _point_direction_input(
                "simple_point_direction"
            )
            st.caption(_point_mode_caption(point_direction))
        else:
            st.caption(_text("game.tie_pattern_caption"))

        # Not an st.form: its inputs would be lost when switching views.
        with st.container(border=True):
            game_name = st.text_input(
                _text("game.name"),
                key="simple_game_name",
            )

            if input_mode == "rank":
                inputs = _ranking_inputs(state, "simple_rank")
            else:
                inputs = _point_inputs(state, "simple_points")

            submitted = st.button(_text("game.save_result"))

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


def render_add_multi_round_game_result(state: AppState) -> None:
    st.title(_text("nav.multi_round_game"))

    if len(state.teams) < 2:
        st.info(_text("game.need_two_teams"))
        return

    form_column, scoreboard_column = st.columns([0.62, 0.38], gap="large")

    with form_column:
        game_name = st.text_input(
            _text("game.name"),
            key="multi_round_game_name",
        )
        input_mode = st.radio(
            _text("game.input_mode"),
            ["points", "rank"],
            horizontal=True,
            key="multi_round_input_mode",
            format_func=_input_mode_label,
        )
        point_direction = "score"

        if input_mode == "points":
            point_direction = _point_direction_input(
                "multi_round_point_direction"
            )
            st.caption(_point_mode_caption(point_direction))

        round_count, active_round = _round_selection(
            _text("game.rounds"),
            "multi_round",
        )
        st.markdown(f"**{_text('game.round_inputs')}**")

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
            st.caption(_text("game.final_ranking_caption"))
            with st.container(border=True):
                inputs = {
                    "ranking": _ranking_inputs(
                        state,
                        "multi_round_rank",
                    )
                }

        if st.button(_text("game.end_and_save"), type="primary"):
            _save_multi_round_game(state, game_name, input_mode, inputs)

    with scoreboard_column:
        render_compact_scoreboard(state)


def render_add_cutting_game_result(state: AppState) -> None:
    st.title(_text("nav.cutting_game"))

    if len(state.teams) < 2:
        st.info(_text("game.need_two_teams"))
        return

    input_column, visual_column = st.columns(
        [0.36, 0.64],
        gap="large",
    )

    with input_column:
        game_name = st.text_input(
            _text("game.name"),
            placeholder=_text("cutting.default_name"),
            key="cutting_game_name",
        ).strip() or _text("cutting.default_name")
        round_count, active_round = _round_selection(
            _text("cutting.objects_rounds"),
            "cutting",
        )
        st.markdown(f"**{_text('game.round_inputs')}**")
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

        if st.button(_text("game.end_and_save"), type="primary"):
            _save_cutting_game(
                state,
                game_name,
                cutting_rounds,
                round_points,
                game_points,
                ranking,
            )

    with visual_column:
        st.subheader(_text("cutting.live_performance"))
        render_cutting_round_visual(
            state,
            cutting_rounds[active_round - 1],
            round_points[active_round - 1],
            active_round,
        )

        with st.expander(_text("cutting.game_totals"), expanded=False):
            render_cutting_game_totals(state, game_points, ranking)


def _round_selection(label: str, key_prefix: str) -> tuple[int, int]:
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
        _text("game.current_round"),
        list(range(1, round_count + 1)),
        horizontal=True,
        format_func=lambda number: _text("game.round_label", number=number),
        key=active_key,
    )

    return round_count, int(active_round)


def _cutting_round_inputs(
    state: AppState,
    round_count: int,
    active_round: int,
) -> list[dict[str, object]]:
    rounds = []

    for index in range(1, round_count + 1):
        expanded = index == active_round

        with st.expander(
            _text("game.round_label", number=index),
            expanded=expanded,
        ):
            default_name = _text("cutting.object_default", number=index)
            object_name = st.text_input(
                _text("cutting.object"),
                placeholder=default_name,
                key=f"cutting_object_{index}",
            ).strip() or default_name
            weights = {}

            for team in state.teams:
                st.markdown(f"**{team.name}**")
                columns = st.columns(2)
                part_a = columns[0].number_input(
                    _text("cutting.part_a_weight"),
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%g",
                    key=f"cutting_{index}_{team.id}_a",
                )
                part_b = columns[1].number_input(
                    _text("cutting.part_b_weight"),
                    min_value=0.0,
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
        or _text("cutting.object_default", number=round_number)
    )

    if not isinstance(weights, dict):
        return

    st.markdown(
        "#### "
        + _text(
            "cutting.round_heading",
            number=round_number,
            object_name=object_name,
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
            f"#{ranking[team.id]} - {team.name} - "
            f"{_text('cutting.round_winner_points', points=game_points[team.id])}"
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
    part_a = part_a or 0.0
    part_b = part_b or 0.0
    total = part_a + part_b
    part_a_percent = 50.0 if total <= 0 else (part_a / total) * 100
    part_b_percent = 100 - part_a_percent
    team_color = _safe_hex_color(team_color)
    safe_name = escape(team_name)

    if rank is None or penalty is None:
        stats = "&ndash;"
    else:
        stats = (
            f"#{rank} &middot; {round_points} "
            f"{_html_text('cutting.points_short')} &middot; {penalty:.1%}"
        )

    st.markdown(
        f"""
        <div class="cutting-row" style="--team-color: {team_color};">
            <div class="cutting-team">
                <span class="compact-color-dot"></span>
                <span>{safe_name}</span>
            </div>
            <div class="cutting-bar"
                aria-label="{_html_text("cutting.balance_label")}">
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
        """,
        unsafe_allow_html=True,
    )


def render_compact_scoreboard(state: AppState) -> None:
    st.subheader(_text("scoreboard.compact_title"))

    rows = build_scoreboard(state)

    st.markdown(
        f"""
        <div class="compact-scoreboard compact-scoreboard-header">
            <div>{_html_text("scoreboard.rank")}</div>
            <div>{_html_text("scoreboard.name")}</div>
            <div>{_html_text("scoreboard.points")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for row in rows:
        team_name = escape(row.team_name)
        team_color = _safe_hex_color(row.team_color)
        st.markdown(
            f"""
            <div class="compact-scoreboard compact-scoreboard-row"
                style="--team-color: {team_color};">
                <div>#{row.rank}</div>
                <div class="compact-team-name">
                    <span class="compact-color-dot"></span>
                    <span>{team_name}</span>
                </div>
                <div>{row.total_points}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _ranking_inputs(state: AppState, key_prefix: str) -> dict[str, int]:
    ranks = {}

    for team in state.teams:
        key = f"{key_prefix}_{team.id}"

        # A kept rank can be too high after a team was removed.
        if st.session_state.get(key, 1) > len(state.teams):
            st.session_state[key] = len(state.teams)

        ranks[team.id] = st.number_input(
            team.name,
            min_value=1,
            max_value=len(state.teams),
            step=1,
            key=key,
        )

    return ranks


def _point_inputs(state: AppState, key_prefix: str) -> dict[str, int]:
    points = {}

    for team in state.teams:
        points[team.id] = st.number_input(
            team.name,
            min_value=0,
            step=1,
            key=f"{key_prefix}_{team.id}",
        )

    return points


def _point_direction_input(key: str) -> str:
    mode = st.radio(
        _text("game.point_scoring"),
        ["score", "penalty"],
        horizontal=True,
        key=key,
        format_func=_point_direction_label,
    )

    return mode


def _point_mode_caption(point_direction: str) -> str:
    if point_direction == "penalty":
        return _text("game.penalty_caption")

    return _text("game.score_caption")


def _round_point_inputs(
    state: AppState,
    key_prefix: str,
    round_count: int,
    active_round: int,
) -> list[dict[str, int]]:
    rounds = []

    for index in range(1, round_count + 1):
        expanded = index == active_round

        with st.expander(
            _text("game.round_label", number=index),
            expanded=expanded,
        ):
            rounds.append(
                _point_inputs(state, f"{key_prefix}_{index}")
            )

    return rounds


def render_game_history(state: AppState) -> None:
    st.title(_text("nav.history"))

    if not state.games:
        st.info(_text("history.empty"))
        return

    names = team_name_by_id(state.teams)

    for game in reversed(state.games):
        with st.expander(game.name, expanded=False):
            st.caption(
                _text(
                    "history.mode_caption",
                    mode=_history_mode_label(game.mode),
                    input_mode=_history_input_mode_label(game.input_mode),
                    suffix=_history_point_direction(game),
                )
            )
            rows = sorted(
                game.ranking.items(),
                key=lambda item: (item[1], names.get(item[0], item[0])),
            )

            for team_id, rank in rows:
                points = game.awarded_points.get(team_id, 0)
                game_points = game.game_points.get(team_id)
                detail = ""
                if game_points is not None:
                    detail = (
                        f" - {_text('history.game_points')}: "
                        f"{game_points:g}"
                    )

                st.write(
                    f"#{rank} - {names.get(team_id, team_id)} - "
                    f"{points} {_text('history.evening_points')}{detail}"
                )

            if st.button(
                _text("history.remove_entry"),
                key=f"delete_game_{game.id}",
            ):
                _delete_game_dialog(state, game.id)


def _add_team(name: str, color: str) -> None:
    normalized_name = name.strip()

    if not normalized_name:
        st.error(_text("teams.name_empty"))
        return

    def add_team(state: AppState) -> AppState:
        if any(
            team.name.lower() == normalized_name.lower()
            for team in state.teams
        ):
            raise StateChangeError("teams.name_unique")

        return replace(
            state,
            teams=[*state.teams, Team.create(normalized_name, color)],
        )

    if _change_state(add_team):
        st.success(_text("teams.added"))
        st.rerun()


def _remove_team(team_id: str) -> None:
    def remove_team(state: AppState) -> AppState:
        # Another window may have saved the first game in the meantime.
        if state.games:
            return state

        return replace(
            state,
            teams=[team for team in state.teams if team.id != team_id],
        )

    _change_state(remove_team)


@st.dialog(t("en", "dialog.delete_game_title"))
def _delete_game_dialog_en(state: AppState, game_id: str) -> None:
    _delete_game_dialog_content(state, game_id)


@st.dialog(t("de", "dialog.delete_game_title"))
def _delete_game_dialog_de(state: AppState, game_id: str) -> None:
    _delete_game_dialog_content(state, game_id)


def _delete_game_dialog(state: AppState, game_id: str) -> None:
    if _locale() == "de":
        _delete_game_dialog_de(state, game_id)
        return

    _delete_game_dialog_en(state, game_id)


def _delete_game_dialog_content(state: AppState, game_id: str) -> None:
    game = next((item for item in state.games if item.id == game_id), None)

    if game is None:
        st.error(_text("dialog.delete_missing"))
        if st.button(_text("dialog.close")):
            st.rerun()
        return

    st.write(_text("dialog.delete_question", game_name=game.name))
    st.warning(_text("dialog.delete_warning"))

    columns = st.columns(2)

    if columns[0].button(_text("dialog.delete_confirm"), type="primary"):
        _delete_game(game_id)
        st.rerun()

    if columns[1].button(_text("dialog.cancel")):
        st.rerun()


@st.dialog(t("en", "dialog.reset_title"))
def _reset_session_dialog_en() -> None:
    _reset_session_dialog_content()


@st.dialog(t("de", "dialog.reset_title"))
def _reset_session_dialog_de() -> None:
    _reset_session_dialog_content()


def _reset_session_dialog() -> None:
    if _locale() == "de":
        _reset_session_dialog_de()
        return

    _reset_session_dialog_en()


def _reset_session_dialog_content() -> None:
    choice = st.radio(
        _text("dialog.reset_choice"),
        ["continue", "results", "all"],
        format_func=_reset_choice_label,
    )

    if choice == "results":
        st.warning(_text("dialog.reset_results_warning"))
    elif choice == "all":
        st.warning(_text("dialog.reset_all_warning"))
    else:
        st.info(_text("dialog.reset_none_info"))

    columns = st.columns(2)

    if columns[0].button(_text("dialog.apply_selection"), type="primary"):
        if choice == "results":
            _reset_results()
        elif choice == "all":
            _reset_all()

        st.rerun()

    if columns[1].button(_text("dialog.cancel")):
        st.rerun()


def _delete_game(game_id: str) -> None:
    write_backup()
    _change_state(
        lambda state: replace(
            state,
            games=[game for game in state.games if game.id != game_id],
        )
    )


def _reset_results() -> None:
    write_backup()
    _change_state(lambda state: replace(state, games=[]))
    _finish_drafts(*DRAFT_KEY_PREFIXES)


def _reset_all() -> None:
    write_backup()
    _change_state(lambda state: AppState())
    _finish_drafts(*DRAFT_KEY_PREFIXES)


def _save_game_result(state: AppState, game: GameResult) -> None:
    if tied_rank_groups(game.ranking):
        _tie_resolution_dialog(state, game)
        return

    _commit_game_result(game)


def _commit_game_result(game: GameResult) -> None:
    def add_game(state: AppState) -> AppState:
        if {team.id for team in state.teams} != set(game.ranking):
            raise StateChangeError("game.teams_changed")

        return replace(state, games=[*state.games, game])

    if not _change_state(add_game):
        return

    _finish_drafts(f"{game.mode}_game")
    st.session_state["_target_view"] = "scoreboard"
    st.rerun()


@st.dialog(t("en", "dialog.tie_title"))
def _tie_resolution_dialog_en(state: AppState, game: GameResult) -> None:
    _tie_resolution_dialog_content(state, game)


@st.dialog(t("de", "dialog.tie_title"))
def _tie_resolution_dialog_de(state: AppState, game: GameResult) -> None:
    _tie_resolution_dialog_content(state, game)


def _tie_resolution_dialog(state: AppState, game: GameResult) -> None:
    if _locale() == "de":
        _tie_resolution_dialog_de(state, game)
        return

    _tie_resolution_dialog_en(state, game)


def _tie_resolution_dialog_content(
    state: AppState,
    game: GameResult,
) -> None:
    tied_groups = tied_rank_groups(game.ranking)
    team_names = team_name_by_id(state.teams)

    st.write(_text("dialog.tie_intro"))

    choice = st.radio(
        _text("dialog.tie_handling"),
        ["use_ties", "resolve", "abort"],
        format_func=_tie_choice_label,
    )

    if choice == "use_ties":
        st.info(_text("dialog.tie_same_points"))
        if st.button(_text("dialog.tie_save_with_ties"), type="primary"):
            _commit_game_result(game)
        return

    if choice == "abort":
        st.warning(_text("dialog.tie_no_save"))
        if st.button(_text("dialog.tie_abort_save"), type="primary"):
            st.rerun()
        return

    tie_break_places: dict[int, dict[str, int]] = {}
    has_duplicate_places = False

    for rank, team_ids in tied_groups:
        ordered_team_ids = sorted(
            team_ids,
            key=lambda team_id: team_names.get(team_id, "").lower(),
        )
        st.markdown(f"**{_text('dialog.tie_for_rank', rank=rank)}**")
        st.caption(_text("dialog.tie_assign_caption"))

        places_by_team = {}

        for index, team_id in enumerate(ordered_team_ids):
            places_by_team[team_id] = st.selectbox(
                team_names.get(team_id, team_id),
                list(range(1, len(ordered_team_ids) + 1)),
                index=index,
                key=f"tie_break_{game.id}_{rank}_{team_id}",
                format_func=lambda place: _text(
                    "dialog.tie_place",
                    place=place,
                ),
            )

        if len(set(places_by_team.values())) != len(places_by_team):
            has_duplicate_places = True
            st.warning(_text("dialog.tie_duplicate_places"))

        tie_break_places[rank] = places_by_team

    if has_duplicate_places:
        disabled = True
        resolved_game = game
    else:
        disabled = False

        try:
            resolved_ranking = resolve_tied_ranking(
                game.ranking,
                tie_break_places,
            )
        except TieBreakValidationError as error:
            st.error(
                _text(error.message_key, **error.message_params)
            )
            disabled = True
            resolved_game = game
        except ValueError as error:
            st.error(str(error))
            disabled = True
            resolved_game = game
        else:
            resolved_game = replace(
                game,
                ranking=resolved_ranking,
                awarded_points=award_points(
                    resolved_ranking,
                    len(state.teams),
                ),
                details={
                    **game.details,
                    "tie_break": {
                        "original_ranking": game.ranking,
                        "resolved_ranking": resolved_ranking,
                    },
                },
            )

    if st.button(
        _text("dialog.tie_save_resolved"),
        type="primary",
        disabled=disabled,
    ):
        _commit_game_result(resolved_game)


def _save_simple_game(
    state: AppState,
    game_name: str,
    input_mode: str,
    inputs: dict[str, int],
    point_direction: str = "score",
) -> None:
    normalized_name = game_name.strip()

    if not normalized_name:
        st.error(_text("game.name_empty"))
        return

    if input_mode == "rank":
        ranking = inputs
        validation = validate_competition_ranking(
            ranking,
            [team.id for team in state.teams],
        )

        if not validation.is_valid:
            st.error(_validation_message(validation))
            return

        game_points = {}
        stored_input_mode = "rank"
    else:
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
    _save_game_result(state, game)


def _save_multi_round_game(
    state: AppState,
    game_name: str,
    input_mode: str,
    inputs: dict[str, object],
) -> None:
    normalized_name = game_name.strip()
    team_ids = [team.id for team in state.teams]

    if not normalized_name:
        st.error(_text("game.name_empty"))
        return

    if input_mode == "rank":
        ranking = inputs["ranking"]

        if not isinstance(ranking, dict):
            st.error(_text("game.invalid_ranking_input"))
            return

        validation = validate_competition_ranking(ranking, team_ids)

        if not validation.is_valid:
            st.error(_validation_message(validation))
            return

        rounds = []
        game_points = {}
        stored_input_mode = "rank"
        point_direction = "score"
    else:
        rounds = inputs["rounds"]
        raw_point_direction = inputs.get("point_direction", "score")

        if not isinstance(rounds, list):
            st.error(_text("game.invalid_round_input"))
            return

        if not isinstance(raw_point_direction, str):
            st.error(_text("game.invalid_point_scoring_input"))
            return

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
    _save_game_result(state, game)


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
        st.error(_text("game.name_empty"))
        return

    validation = _validate_cutting_rounds(cutting_rounds)

    if validation:
        st.error(_text(validation[0], **validation[1]))
        return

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
    _save_game_result(state, game)


def _validate_cutting_rounds(
    cutting_rounds: list[dict[str, object]],
) -> tuple[str, dict[str, object]] | None:
    for index, round_data in enumerate(cutting_rounds, start=1):
        weights = round_data["weights"]

        if not isinstance(weights, dict):
            return ("cutting.invalid_weights", {"number": index})

        if len(complete_cutting_weights(weights)) != len(weights):
            return ("cutting.missing_weights", {"number": index})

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


def _history_point_direction(game: GameResult) -> str:
    if game.input_mode != "points":
        return ""

    if game.point_direction == "penalty":
        return _text("history.point_direction_penalty")

    return _text("history.point_direction_score")


def _history_mode_label(mode: str) -> str:
    key = f"history.mode.{mode}"
    fallback = mode.replace("_", " ")
    label = _text(key)

    if label == key:
        return fallback

    return label


def _history_input_mode_label(input_mode: str) -> str:
    key = f"history.input_mode.{input_mode}"
    label = _text(key)

    if label == key:
        return input_mode

    return label


def _input_mode_label(input_mode: str) -> str:
    if input_mode == "rank":
        return _text("game.input_rank")

    return _text("game.input_points")


def _point_direction_label(direction: str) -> str:
    if direction == "penalty":
        return _text("game.penalty_points")

    return _text("game.score_points")


def _reset_choice_label(choice: str) -> str:
    labels = {
        "continue": "dialog.reset_continue",
        "results": "dialog.reset_results",
        "all": "dialog.reset_all",
    }
    return _text(labels[choice])


def _tie_choice_label(choice: str) -> str:
    labels = {
        "use_ties": "dialog.tie_use_scoring",
        "resolve": "dialog.tie_resolve",
        "abort": "dialog.tie_abort_return",
    }
    return _text(labels[choice])


def _validation_message(validation: object) -> str:
    message_key = getattr(validation, "message_key")
    message_params = getattr(validation, "message_params")
    return _text(message_key, **message_params)


def _keep_drafts(page: str) -> None:
    """Keep game inputs while their view is not on screen.

    Streamlit drops the value of every widget that is not rendered. Assigning a
    value again keeps it. This is skipped while a view stays open, because it
    would overwrite what the user is typing.
    """
    stays_open = st.session_state.get("_rendered_view") == (page, _locale())

    for view, prefix in DRAFT_KEY_PREFIXES.items():
        if view == page and stays_open:
            continue

        for key in _draft_keys(prefix):
            st.session_state[key] = st.session_state[key]


def _finish_drafts(*views: str) -> None:
    """Clear the inputs of these views on the next run."""
    st.session_state["_finished_drafts"] = views


def _discard_finished_drafts() -> None:
    for view in st.session_state.pop("_finished_drafts", ()):
        for key in _draft_keys(DRAFT_KEY_PREFIXES[view]):
            del st.session_state[key]


def _draft_keys(prefix: str) -> list[str]:
    return [
        key
        for key in st.session_state
        if isinstance(key, str) and key.startswith(prefix)
    ]


def _locale() -> str:
    return normalize_locale(st.session_state.get("locale"))


def _text(key: str, **values: object) -> str:
    return t(_locale(), key, **values)


def _html_text(key: str, **values: object) -> str:
    return escape(_text(key, **values))


def _apply_pending_navigation() -> None:
    target_view = st.session_state.pop("_target_view", None)

    if target_view in LEGACY_PAGE_IDS:
        target_view = LEGACY_PAGE_IDS[target_view]

    if target_view in PAGES:
        st.session_state.selected_view = target_view


def _normalize_selected_view() -> None:
    selected_view = st.session_state.get("selected_view")

    if selected_view in LEGACY_PAGE_IDS:
        st.session_state.selected_view = LEGACY_PAGE_IDS[selected_view]
    elif selected_view not in PAGES:
        st.session_state.selected_view = "scoreboard"

    for key in ("simple_input_mode", "multi_round_input_mode"):
        value = st.session_state.get(key)
        if value == "Point Mode":
            st.session_state[key] = "points"
        elif value == "Rank Mode":
            st.session_state[key] = "rank"

    for key in ("simple_point_direction", "multi_round_point_direction"):
        value = st.session_state.get(key)
        if value == "Score Points":
            st.session_state[key] = "score"
        elif value == "Penalty Points":
            st.session_state[key] = "penalty"


def _change_state(change: Callable[[AppState], AppState]) -> bool:
    try:
        update_state(change)
    except StateChangeError as error:
        st.error(_text(error.message_key))
        return False

    return True


def _safe_hex_color(color: str) -> str:
    if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return color

    return TEAM_COLORS[0]


def _rank_class(rank: int) -> str:
    if rank == 1:
        return "rank-first"

    if rank == 2:
        return "rank-second"

    if rank == 3:
        return "rank-third"

    return "rank-other"


def _apply_styles() -> None:
    st.markdown(
        """
        <style>
            .block-container {
                padding-top: 2rem;
                max-width: 1180px;
            }

            [data-testid="stSidebar"] {
                position: relative;
            }

            [data-testid="stSidebar"]
            [data-testid="stVerticalBlock"]
            > div:has(.sidebar-language-anchor) {
                display: none;
            }

            [data-testid="stSidebar"]
            [data-testid="stVerticalBlock"]
            > div:has(.sidebar-language-anchor) + div {
                bottom: 1.25rem;
                left: 1.5rem;
                position: absolute;
                right: 1.5rem;
            }

            h1 {
                font-size: 3rem;
                margin-bottom: 1.4rem;
            }

            .leader {
                background:
                    var(--blue-background-color, rgba(37, 99, 235, 0.16));
                color: var(--text-color);
                border:
                    1px solid var(--border-color, rgba(148, 163, 184, 0.35));
                border-left:
                    0.5rem solid var(--primary-color, #2563eb);
                padding: 1.5rem 1.8rem;
                border-radius: var(--base-radius, 0.5rem);
                margin-bottom: 1rem;
            }

            .leader-label {
                color: var(--text-color);
                font-size: 0.95rem;
                opacity: 0.72;
                text-transform: uppercase;
            }

            .leader-name {
                font-size: 3rem;
                font-weight: 800;
                line-height: 1.1;
                color: var(--text-color);
            }

            .leader-points {
                font-size: 1.3rem;
                color: var(--text-color);
                opacity: 0.82;
            }

            .score-row {
                display: grid;
                grid-template-columns: 5rem 1fr 8rem 11rem;
                align-items: center;
                gap: 1rem;
                background: var(--secondary-background-color);
                border:
                    1px solid var(--border-color, rgba(148, 163, 184, 0.35));
                border-left: 0.5rem solid var(--team-color);
                border-radius: var(--base-radius, 0.5rem);
                padding: 1rem 1.2rem;
                margin-bottom: 0.7rem;
                color: var(--text-color);
                box-shadow: 0 0.35rem 1.1rem rgba(0, 0, 0, 0.12);
            }

            .rank {
                align-items: center;
                border-radius: var(--base-radius, 0.5rem);
                display: flex;
                font-size: 1.7rem;
                font-weight: 800;
                justify-content: center;
                min-height: 3rem;
            }

            .rank-first {
                background:
                    var(--green-background-color, rgba(22, 163, 74, 0.18));
                color: var(--green-text-color, var(--text-color));
            }

            .rank-second {
                background:
                    var(--blue-background-color, rgba(37, 99, 235, 0.16));
                color: var(--blue-text-color, var(--text-color));
            }

            .rank-third {
                background:
                    var(--orange-background-color, rgba(234, 88, 12, 0.18));
                color: var(--orange-text-color, var(--text-color));
            }

            .rank-other {
                background:
                    var(--gray-background-color, rgba(100, 116, 139, 0.16));
                color: var(--gray-text-color, var(--text-color));
            }

            .team {
                display: flex;
                align-items: center;
                gap: 0.8rem;
                font-size: 1.6rem;
                font-weight: 700;
                min-width: 0;
                color: var(--text-color);
            }

            .team span:last-child {
                overflow-wrap: anywhere;
            }

            .color-dot {
                display: inline-block;
                width: 1.1rem;
                height: 1.1rem;
                border-radius: 50%;
                flex: 0 0 auto;
                background: var(--team-color);
            }

            .points {
                font-size: 2rem;
                font-weight: 800;
                text-align: right;
                color: var(--text-color);
            }

            .meta {
                color: var(--text-color);
                opacity: 0.7;
                text-align: right;
            }

            .compact-scoreboard {
                display: grid;
                grid-template-columns: 4rem minmax(0, 1fr) 4.5rem;
                gap: 0.75rem;
                align-items: center;
            }

            .compact-scoreboard-header {
                color: var(--text-color);
                font-size: 0.8rem;
                font-weight: 700;
                opacity: 0.7;
                padding: 0 0.75rem 0.4rem 1rem;
                text-transform: uppercase;
            }

            .compact-scoreboard-row {
                background: var(--secondary-background-color);
                border:
                    1px solid var(--border-color, rgba(148, 163, 184, 0.35));
                border-left: 0.35rem solid var(--team-color);
                border-radius: var(--base-radius, 0.5rem);
                color: var(--text-color);
                font-weight: 700;
                margin-bottom: 0.45rem;
                padding: 0.65rem 0.75rem 0.65rem 0.75rem;
            }

            .compact-scoreboard-row div:last-child {
                text-align: right;
            }

            .compact-team-name {
                align-items: center;
                display: flex;
                gap: 0.5rem;
                min-width: 0;
            }

            .compact-team-name span:last-child {
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .compact-color-dot {
                background: var(--team-color);
                border-radius: 50%;
                display: inline-block;
                flex: 0 0 auto;
                height: 0.7rem;
                width: 0.7rem;
            }

            .cutting-row {
                background: var(--secondary-background-color);
                border:
                    1px solid var(--border-color, rgba(148, 163, 184, 0.35));
                border-left: 0.35rem solid var(--team-color);
                border-radius: var(--base-radius, 0.5rem);
                color: var(--text-color);
                display: grid;
                grid-template-columns: minmax(8rem, 0.8fr) 2fr 8rem;
                gap: 0.75rem;
                align-items: center;
                margin-bottom: 0.55rem;
                padding: 0.65rem 0.75rem;
            }

            .cutting-team {
                align-items: center;
                display: flex;
                font-weight: 700;
                gap: 0.5rem;
                min-width: 0;
            }

            .cutting-team span:last-child {
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }

            .cutting-bar {
                background: var(--gray-background-color, rgba(100, 116, 139, 0.16));
                border-radius: var(--base-radius, 0.5rem);
                display: flex;
                min-height: 2.25rem;
                overflow: hidden;
            }

            .cutting-part {
                align-items: center;
                display: flex;
                font-size: 0.85rem;
                font-weight: 800;
                justify-content: center;
                min-width: 2.2rem;
                transition: width 160ms ease;
            }

            .cutting-part-a {
                background: var(--blue-background-color, rgba(37, 99, 235, 0.20));
                color: var(--blue-text-color, var(--text-color));
            }

            .cutting-part-b {
                background: var(--orange-background-color, rgba(234, 88, 12, 0.20));
                color: var(--orange-text-color, var(--text-color));
            }

            .cutting-stats {
                font-size: 0.9rem;
                font-weight: 800;
                text-align: right;
                white-space: nowrap;
            }

            @media (max-width: 760px) {
                .score-row {
                    grid-template-columns: 4rem 1fr 5rem;
                }

                .meta {
                    grid-column: 2 / 4;
                    text-align: left;
                }

                .cutting-row {
                    grid-template-columns: 1fr;
                }

                .cutting-stats {
                    text-align: left;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )
