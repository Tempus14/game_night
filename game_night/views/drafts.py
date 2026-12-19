"""Unsaved game inputs that must survive switching views."""

from __future__ import annotations

import streamlit as st

from game_night.views.common import current_locale


# A game mode names its page ("<mode>_game") and the prefix of its widget keys
# ("<mode>_..."). Inputs without that prefix are lost when switching views.
GAME_MODES = ("simple", "multi_round", "cutting")


def keep_drafts(page: str) -> None:
    """Keep game inputs while their view is not on screen.

    Streamlit drops the value of every widget that is not rendered. Assigning a
    value again keeps it. This is skipped while a view stays open, because it
    would overwrite what the user is typing.
    """
    stays_open = st.session_state.get("_rendered_view") == (page, current_locale())

    for mode in GAME_MODES:
        if stays_open and page == f"{mode}_game":
            continue

        for key in _draft_keys(mode):
            st.session_state[key] = st.session_state[key]


def language_changed() -> bool:
    _, locale = st.session_state.get("_rendered_view", (None, None))
    return locale is not None and locale != current_locale()


def mark_rendered(page: str) -> None:
    st.session_state["_rendered_view"] = (page, current_locale())


def finish_drafts(*modes: str) -> None:
    """Clear the inputs of these games on the next run."""
    st.session_state["_finished_drafts"] = modes


def discard_finished_drafts() -> None:
    for mode in st.session_state.pop("_finished_drafts", ()):
        for key in _draft_keys(mode):
            del st.session_state[key]


def _draft_keys(mode: str) -> list[str]:
    return [
        key
        for key in st.session_state
        if isinstance(key, str) and key.startswith(f"{mode}_")
    ]
