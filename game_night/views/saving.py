"""Saving a finished game, including the tie-break dialog."""

from __future__ import annotations

from dataclasses import replace
from time import monotonic
from typing import Any

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    TieBreakValidationError,
    award_points,
    resolve_tied_ranking,
    team_name_by_id,
    tied_rank_groups,
)
from game_night.views.common import (
    StateChangeError,
    change_state,
    open_dialog,
    plain,
    text,
)
from game_night.views.drafts import finish_drafts
from game_night.views.running import (
    forget_saved_result,
    is_already_saved,
    is_continued_elsewhere,
)


# The second click of a double-click runs the save again with the same inputs.
DOUBLE_CLICK_SECONDS = 2


def save_game_result(state: AppState, game: GameResult) -> None:
    if tied_rank_groups(game.ranking):
        open_dialog(
            "dialog.tie_title",
            _tie_resolution_dialog,
            state,
            game,
        )
        return

    _commit_game_result(game)


def _commit_game_result(game: GameResult) -> None:
    # Looked up before saving and only changed in place afterwards: Streamlit
    # can interrupt a run for the next click whenever it uses the session state.
    last_save = st.session_state.setdefault("_last_save", {})

    if not _is_double_click(game, last_save):
        if not _add_game(game):
            return

        last_save.update(game=game, time=monotonic())
        forget_saved_result(game)

    finish_drafts(game.mode)
    st.session_state["_target_view"] = "scoreboard"
    st.rerun()


def _is_double_click(game: GameResult, last_save: dict[str, Any]) -> bool:
    if not last_save:
        return False

    # Every click creates a new id.
    same_result = replace(game, id=last_save["game"].id) == last_save["game"]
    return same_result and monotonic() - last_save["time"] < DOUBLE_CLICK_SECONDS


def _add_game(game: GameResult) -> bool:
    def add_game(state: AppState) -> AppState:
        if {team.id for team in state.teams} != set(game.ranking):
            raise StateChangeError("game.teams_changed")

        # A live game may have been continued and saved in another window.
        if is_already_saved(state, game.details.get("game_id")):
            raise StateChangeError("game.already_saved")

        if is_continued_elsewhere(game):
            raise StateChangeError("game.continued_elsewhere")

        return replace(state, games=[*state.games, game])

    return change_state(add_game)


def _tie_resolution_dialog(
    state: AppState,
    game: GameResult,
) -> None:
    tied_groups = tied_rank_groups(game.ranking)
    team_names = team_name_by_id(state.teams)

    st.write(text("dialog.tie_intro"))

    choice = st.radio(
        text("dialog.tie_handling"),
        ["use_ties", "resolve", "abort"],
        format_func=_tie_choice_label,
    )

    if choice == "use_ties":
        st.info(text("dialog.tie_same_points"))
        if st.button(text("dialog.tie_save_with_ties"), type="primary"):
            _commit_game_result(game)
        return

    if choice == "abort":
        st.warning(text("dialog.tie_no_save"))
        if st.button(text("dialog.tie_abort_save"), type="primary"):
            st.rerun()
        return

    tie_break_places: dict[int, dict[str, int]] = {}
    has_duplicate_places = False

    for rank, team_ids in tied_groups:
        ordered_team_ids = sorted(
            team_ids,
            key=lambda team_id: team_names.get(team_id, "").lower(),
        )
        st.markdown(f"**{text('dialog.tie_for_rank', rank=rank)}**")
        st.caption(text("dialog.tie_assign_caption"))

        places_by_team = {}

        for index, team_id in enumerate(ordered_team_ids):
            places_by_team[team_id] = st.selectbox(
                plain(team_names.get(team_id, team_id)),
                list(range(1, len(ordered_team_ids) + 1)),
                index=index,
                key=f"tie_break_{game.id}_{rank}_{team_id}",
                format_func=lambda place: text(
                    "dialog.tie_place",
                    place=place,
                ),
            )

        if len(set(places_by_team.values())) != len(places_by_team):
            has_duplicate_places = True
            st.warning(text("dialog.tie_duplicate_places"))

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
                text(error.message_key, **error.message_params)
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
        text("dialog.tie_save_resolved"),
        type="primary",
        disabled=disabled,
    ):
        _commit_game_result(resolved_game)


def _tie_choice_label(choice: str) -> str:
    labels = {
        "use_ties": "dialog.tie_use_scoring",
        "resolve": "dialog.tie_resolve",
        "abort": "dialog.tie_abort_return",
    }
    return text(labels[choice])
