from __future__ import annotations

from dataclasses import replace

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import team_name_by_id
from game_night.storage import write_backup
from game_night.views.common import change_state, open_dialog, plain, text


def render_game_history(state: AppState) -> None:
    st.title(text("nav.history"))

    if not state.games:
        st.info(text("history.empty"))
        return

    names = team_name_by_id(state.teams)

    for game in reversed(state.games):
        with st.expander(plain(game.name), expanded=False):
            st.caption(
                text(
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
                        f" - {text('history.game_points')}: "
                        f"{game_points:g}"
                    )

                st.write(
                    f"#{rank} - {plain(names.get(team_id, team_id))} - "
                    f"{points} {text('history.evening_points')}{detail}"
                )

            if st.button(
                text("history.remove_entry"),
                key=f"delete_game_{game.id}",
            ):
                open_dialog(
                    "dialog.delete_game_title",
                    _delete_game_dialog,
                    state,
                    game.id,
                )


def _delete_game_dialog(state: AppState, game_id: str) -> None:
    game = next((item for item in state.games if item.id == game_id), None)

    if game is None:
        st.error(text("dialog.delete_missing"))
        if st.button(text("dialog.close")):
            st.rerun()
        return

    st.write(text("dialog.delete_question", game_name=game.name))
    st.warning(text("dialog.delete_warning"))

    columns = st.columns(2)

    if columns[0].button(text("dialog.delete_confirm"), type="primary"):
        _delete_game(game_id)
        st.rerun()

    if columns[1].button(text("dialog.cancel")):
        st.rerun()


def _delete_game(game_id: str) -> None:
    write_backup()
    change_state(
        lambda state: replace(
            state,
            games=[game for game in state.games if game.id != game_id],
        )
    )


def _history_point_direction(game: GameResult) -> str:
    if game.input_mode != "points":
        return ""

    if game.point_direction == "penalty":
        return text("history.point_direction_penalty")

    return text("history.point_direction_score")


def _history_mode_label(mode: str) -> str:
    key = f"history.mode.{mode}"
    fallback = mode.replace("_", " ")
    label = text(key)

    if label == key:
        return fallback

    return label


def _history_input_mode_label(input_mode: str) -> str:
    key = f"history.input_mode.{input_mode}"
    label = text(key)

    if label == key:
        return input_mode

    return label
