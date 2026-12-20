"""The Streamlit user interface."""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

import streamlit as st

from game_night.i18n import DEFAULT_LOCALE, LOCALES, t
from game_night.models import AppState
from game_night.storage import StateFileError, load_state
from game_night.views.common import text
from game_night.views.cutting_game import render_add_cutting_game_result
from game_night.views.drafts import (
    discard_finished_drafts,
    keep_drafts,
    language_changed,
    mark_rendered,
)
from game_night.views.higher_lower_game import (
    render_add_higher_lower_game_result,
)
from game_night.views.history import render_game_history
from game_night.views.multi_round_game import (
    render_add_multi_round_game_result,
)
from game_night.views.name_one_more_game import (
    render_add_name_one_more_game_result,
)
from game_night.views.recovery import render_recovery
from game_night.views.scoreboard import render_live_scoreboard
from game_night.views.simple_game import render_add_simple_game_result
from game_night.views.styles import apply_styles
from game_night.views.teams import render_teams


class Page(NamedTuple):
    label_key: str
    render: Callable[[AppState], None]


PAGES = {
    # The scoreboard loads the state itself each time it refreshes.
    "scoreboard": Page(
        "nav.scoreboard",
        lambda state: render_live_scoreboard(),
    ),
    "teams": Page("nav.teams", render_teams),
    "simple_game": Page("nav.simple_game", render_add_simple_game_result),
    "multi_round_game": Page(
        "nav.multi_round_game",
        render_add_multi_round_game_result,
    ),
    "cutting_game": Page("nav.cutting_game", render_add_cutting_game_result),
    "higher_lower_game": Page(
        "nav.higher_lower_game",
        render_add_higher_lower_game_result,
    ),
    "name_one_more_game": Page(
        "nav.name_one_more_game",
        render_add_name_one_more_game_result,
    ),
    "history": Page("nav.history", render_game_history),
}


def run_app() -> None:
    st.set_page_config(
        page_title=t(DEFAULT_LOCALE, "app.title"),
        layout="wide",
    )
    apply_styles()
    _apply_pending_navigation()

    page = st.sidebar.radio(
        text("nav.view"),
        list(PAGES),
        key="selected_view",
        format_func=lambda page_id: text(PAGES[page_id].label_key),
    )
    st.sidebar.markdown(
        '<div class="sidebar-language-anchor"></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.radio(
        text("nav.language"),
        LOCALES,
        index=LOCALES.index(DEFAULT_LOCALE),
        key="locale",
        format_func=str.upper,
        horizontal=True,
    )
    discard_finished_drafts()
    keep_drafts(page)

    try:
        state = load_state()
    except StateFileError:
        render_recovery()
        return

    PAGES[page].render(state)
    mark_rendered(page)


def _apply_pending_navigation() -> None:
    target_view = st.session_state.pop("_target_view", None)

    if target_view is None and language_changed():
        # Some Streamlit versions treat a radio with translated labels as a
        # new widget and would jump back to the first view.
        target_view = st.session_state.get("selected_view")

    if target_view is not None:
        st.session_state.selected_view = target_view
