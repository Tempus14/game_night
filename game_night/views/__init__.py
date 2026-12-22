"""The Streamlit user interface."""

from __future__ import annotations

from collections.abc import Callable
from html import escape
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
    mark_rendered,
)
from game_night.views.higher_lower_game import (
    render_add_higher_lower_game_result,
)
from game_night.views.history import render_game_history
from game_night.views.map_points_game import (
    render_add_map_points_game_result,
)
from game_night.views.multi_round_game import (
    render_add_multi_round_game_result,
)
from game_night.views.name_one_more_game import (
    render_add_name_one_more_game_result,
)
from game_night.views.recovery import render_recovery
from game_night.views.running import interrupted_pages, keep_running_games
from game_night.views.scoreboard import render_live_scoreboard
from game_night.views.simple_game import render_add_simple_game_result
from game_night.views.styles import apply_styles
from game_night.views.teams import render_teams


class Page(NamedTuple):
    label_key: str
    icon: str
    render: Callable[[AppState], None]


PAGES = {
    # The scoreboard loads the state itself each time it refreshes.
    "scoreboard": Page(
        "nav.scoreboard",
        ":material/leaderboard:",
        lambda state: render_live_scoreboard(),
    ),
    "teams": Page("nav.teams", ":material/groups:", render_teams),
    "history": Page(
        "nav.menu.history",
        ":material/history:",
        render_game_history,
    ),
    "simple_game": Page(
        "nav.menu.simple_game",
        ":material/edit_note:",
        render_add_simple_game_result,
    ),
    "multi_round_game": Page(
        "nav.menu.multi_round_game",
        ":material/format_list_numbered:",
        render_add_multi_round_game_result,
    ),
    "cutting_game": Page(
        "nav.menu.cutting_game",
        ":material/content_cut:",
        render_add_cutting_game_result,
    ),
    "higher_lower_game": Page(
        "nav.menu.higher_lower_game",
        ":material/swap_vert:",
        render_add_higher_lower_game_result,
    ),
    "name_one_more_game": Page(
        "nav.menu.name_one_more_game",
        ":material/timer:",
        render_add_name_one_more_game_result,
    ),
    "map_points_game": Page(
        "nav.menu.map_points_game",
        ":material/map:",
        render_add_map_points_game_result,
    ),
}

SECTIONS = {
    "nav.section.overview": ("scoreboard", "teams", "history"),
    "nav.section.results": ("simple_game", "multi_round_game"),
    "nav.section.play": (
        "cutting_game",
        "higher_lower_game",
        "name_one_more_game",
        "map_points_game",
    ),
}

DEFAULT_PAGE = "scoreboard"


def run_app() -> None:
    st.set_page_config(
        page_title=t(DEFAULT_LOCALE, "app.title"),
        layout="wide",
    )
    apply_styles()
    _restore_locale()
    st.logo(_logo(text("app.short_title")), size="large")

    state: AppState | None = None
    read_error: OSError | None = None

    try:
        state = load_state()
    except StateFileError:
        # Explained below, once the navigation is drawn.
        pass
    except OSError as error:
        read_error = error

    interrupted = interrupted_pages(state) if state else set()
    pages = {
        page_id: st.Page(
            lambda page_id=page_id: PAGES[page_id].render(state),
            title=(
                text("nav.interrupted", name=text(page.label_key))
                if page_id in interrupted
                else text(page.label_key)
            ),
            icon=(
                ":material/play_circle:"
                if page_id in interrupted
                else page.icon
            ),
            # The URL stays the same in every language.
            url_path=page_id,
            default=page_id == DEFAULT_PAGE,
        )
        for page_id, page in PAGES.items()
    }
    current = st.navigation(
        {
            text(section_key): [pages[page_id] for page_id in page_ids]
            for section_key, page_ids in SECTIONS.items()
        },
        expanded=True,
    )

    target_view = st.session_state.pop("_target_view", None)

    if target_view is not None and pages[target_view] is not current:
        st.switch_page(pages[target_view])

    page_id = next(
        page_id for page_id, page in pages.items() if page is current
    )
    _render_language_switch()
    discard_finished_drafts()
    keep_drafts(page_id)
    keep_running_games()

    if read_error is not None:
        # Raised only now, so that the running games are saved before.
        raise read_error

    if state is None:
        render_recovery()
        return

    current.run()
    mark_rendered(page_id)


def _restore_locale() -> None:
    """Bring back the language after st.switch_page.

    A page switch from code deletes the values of all widgets, so the language
    is also kept outside its widget. Restored first, because the navigation is
    translated before the language switch is drawn.
    """
    st.session_state.setdefault(
        "locale",
        st.session_state.get("_kept_locale", DEFAULT_LOCALE),
    )


def _render_language_switch() -> None:
    st.sidebar.markdown(
        '<div class="sidebar-language-anchor"></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.segmented_control(
        text("nav.language"),
        LOCALES,
        key="locale",
        format_func=str.upper,
        label_visibility="collapsed",
        required=True,
    )
    st.session_state["_kept_locale"] = st.session_state["locale"]


def _logo(title: str) -> str:
    # Drawn as SVG, because st.logo only shows images. An image cannot use
    # the fonts of the page, so this falls back to a system font.
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="240" height="40"
viewBox="0 0 240 40">
<rect x="2" y="6" width="28" height="28" rx="7" fill="#2563EB"/>
<circle cx="10" cy="14" r="2.6" fill="#FFFFFF"/>
<circle cx="16" cy="20" r="2.6" fill="#FFFFFF"/>
<circle cx="22" cy="26" r="2.6" fill="#FFFFFF"/>
<text x="40" y="28" fill="#0F172A" font-size="22" font-weight="700"
font-family="'Source Sans Pro', 'Segoe UI', Helvetica, Arial, sans-serif">{escape(title)}</text>
</svg>"""
