from __future__ import annotations

import logging
from dataclasses import replace

import streamlit as st

from game_night.models import AppState, Team
from game_night.running_games import delete_all_running_games
from game_night.theme import TEAM_COLORS
from game_night.views.common import (
    StateChangeError,
    change_state,
    open_dialog,
    plain,
    text,
)
from game_night.views.drafts import GAME_MODES, finish_drafts


_LOGGER = logging.getLogger(__name__)


def render_teams(state: AppState) -> None:
    st.title(text("nav.teams"))

    if state.games:
        st.warning(text("teams.saved_warning"))

    with st.form("add_team", clear_on_submit=True):
        name = st.text_input(text("teams.name"))
        color = st.color_picker(
            text("teams.color"),
            TEAM_COLORS[len(state.teams) % len(TEAM_COLORS)],
        )
        submitted = st.form_submit_button(text("teams.add"))

    if submitted:
        _add_team(name, color)

    st.subheader(text("teams.configured"))

    if not state.teams:
        st.caption(text("teams.none"))
        return

    for team in state.teams:
        cols = st.columns([0.4, 3, 1])
        cols[0].color_picker(
            text("teams.color_collapsed"),
            value=team.color,
            key=f"color_{team.id}",
            disabled=True,
            label_visibility="collapsed",
        )
        cols[1].markdown(f"### {plain(team.name)}")

        if not state.games and cols[2].button(
            text("teams.remove"),
            key=f"remove_{team.id}",
        ):
            if _remove_team(team.id):
                st.rerun()

    st.divider()
    st.subheader(text("teams.reset_title"))
    st.caption(text("teams.reset_caption"))

    if st.button(text("teams.reset_button")):
        open_dialog("dialog.reset_title", _reset_session_dialog)


def _add_team(name: str, color: str) -> None:
    normalized_name = name.strip()

    if not normalized_name:
        st.error(text("teams.name_empty"))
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

    if change_state(add_team):
        st.rerun()


def _remove_team(team_id: str) -> bool:
    def remove_team(state: AppState) -> AppState:
        # Another window may have saved the first game in the meantime.
        if state.games:
            return state

        return replace(
            state,
            teams=[team for team in state.teams if team.id != team_id],
        )

    return change_state(remove_team)


def _reset_session_dialog() -> None:
    choice = st.radio(
        text("dialog.reset_choice"),
        ["continue", "results", "all"],
        format_func=_reset_choice_label,
    )

    if choice == "results":
        st.warning(text("dialog.reset_results_warning"))
    elif choice == "all":
        st.warning(text("dialog.reset_all_warning"))
    else:
        st.info(text("dialog.reset_none_info"))

    columns = st.columns(2)

    if columns[0].button(text("dialog.apply_selection"), type="primary"):
        if _apply_reset(choice):
            st.rerun()

    if columns[1].button(text("dialog.cancel")):
        st.rerun()


def _apply_reset(choice: str) -> bool:
    def reset(state: AppState) -> AppState:
        return AppState() if choice == "all" else replace(state, games=[])

    if choice == "continue":
        return True

    if not change_state(reset, backup_first=True):
        return False

    finish_drafts(*GAME_MODES)

    try:
        delete_all_running_games()
    except OSError:
        _LOGGER.warning("Could not delete the running games", exc_info=True)

    return True


def _reset_choice_label(choice: str) -> str:
    labels = {
        "continue": "dialog.reset_continue",
        "results": "dialog.reset_results",
        "all": "dialog.reset_all",
    }
    return text(labels[choice])
