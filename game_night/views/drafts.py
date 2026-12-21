"""Unsaved game inputs that must survive switching views."""

from __future__ import annotations

from collections.abc import Iterable

import streamlit as st

from game_night.views.common import current_locale


# A game mode names its page ("<mode>_game") and the prefix of its widget keys
# ("<mode>_..."). Inputs without that prefix are lost when switching views.
GAME_MODES = (
    "simple",
    "multi_round",
    "cutting",
    "higher_lower",
    "name_one_more",
    "map_points",
)


def keep_drafts(page: str) -> None:
    """Keep game inputs while their view is not on screen.

    Streamlit drops the value of every widget that is not rendered. Assigning a
    value again keeps it. This is skipped while a view stays open, because it
    would overwrite what the user is typing.

    An open view can hide inputs too, for example after lowering the round
    count. These are only known once they are gone, so they are restored from a
    copy.
    """
    copies = st.session_state.setdefault("_draft_copies", {})

    for key, value in copies.items():
        if key not in st.session_state:
            st.session_state[key] = value

    for mode in GAME_MODES:
        copies.update(
            {
                key: st.session_state[key]
                for key in _draft_keys(mode, st.session_state)
            }
        )

    stays_open = st.session_state.get("_rendered_view") == (page, current_locale())

    for mode in GAME_MODES:
        if stays_open and page == f"{mode}_game":
            continue

        for key in _draft_keys(mode, st.session_state):
            st.session_state[key] = st.session_state[key]


def mark_rendered(page: str) -> None:
    st.session_state["_rendered_view"] = (page, current_locale())


def show_drafts_again() -> None:
    """Send the kept inputs to the browser on the next run. Needed when an open
    view shows its inputs again, because they would look empty otherwise."""
    st.session_state.pop("_rendered_view", None)


def finish_drafts(*modes: str) -> None:
    """Clear the inputs of these games on the next run."""
    st.session_state["_finished_drafts"] = modes


def discard_finished_drafts() -> None:
    copies = st.session_state.get("_draft_copies", {})

    for mode in st.session_state.pop("_finished_drafts", ()):
        # Inputs that were hidden while saving only exist as a copy.
        for key in _draft_keys(mode, copies):
            del copies[key]

        for key in _draft_keys(mode, st.session_state):
            del st.session_state[key]


def _draft_keys(mode: str, keys: Iterable[object]) -> list[str]:
    return [
        key
        for key in keys
        if isinstance(key, str) and key.startswith(f"{mode}_")
    ]
