from __future__ import annotations

import re
from collections.abc import Callable
from html import escape

import streamlit as st

from game_night.i18n import normalize_locale, t
from game_night.models import AppState
from game_night.scoring import RankingValidation
from game_night.storage import update_state
from game_night.theme import TEAM_COLORS


class StateChangeError(Exception):
    """A change that does not fit the latest saved state."""

    def __init__(self, message_key: str) -> None:
        self.message_key = message_key
        super().__init__(message_key)


def current_locale() -> str:
    return normalize_locale(st.session_state.get("locale"))


def text(key: str, **values: object) -> str:
    return t(current_locale(), key, **values)


def html_text(key: str, **values: object) -> str:
    return escape(text(key, **values))


def plain(value: str) -> str:
    """Escape user input, such as a team name, for labels and Markdown."""
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|~$:])", r"\\\1", value)


def validation_message(validation: RankingValidation) -> str:
    return text(validation.message_key, **validation.message_params)


def change_state(change: Callable[[AppState], AppState]) -> bool:
    try:
        update_state(change)
    except StateChangeError as error:
        st.error(text(error.message_key))
        return False

    return True


def safe_hex_color(color: str) -> str:
    if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return color

    return TEAM_COLORS[0]


def open_dialog(title_key: str, content: Callable[..., None], *args) -> None:
    """Open a dialog. The title is translated when the dialog is opened."""
    st.dialog(text(title_key))(content)(*args)
