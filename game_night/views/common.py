from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from html import escape

import streamlit as st

from game_night.i18n import normalize_locale, t
from game_night.models import AppState, Team
from game_night.scoring import RankingValidation, team_name_by_id
from game_night.storage import update_state, write_backup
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


def plain_team_names(teams: list[Team], team_ids: Iterable[str]) -> str:
    names = team_name_by_id(teams)
    return ", ".join(plain(names.get(team_id, team_id)) for team_id in team_ids)


def validation_message(
    validation: RankingValidation,
    teams: list[Team],
) -> str:
    message = text(validation.message_key, **validation.message_params)

    if not validation.team_ids:
        return message

    return f"{plain_team_names(teams, validation.team_ids)}: {message}"


def change_state(
    change: Callable[[AppState], AppState],
    *,
    backup_first: bool = False,
) -> bool:
    """Save a change. Show an error and return False if that is not possible.

    With `backup_first`, nothing is changed unless a backup could be written.
    """
    try:
        if backup_first:
            write_backup()

        update_state(change)
    except StateChangeError as error:
        st.error(text(error.message_key))
        return False
    except OSError:
        st.error(text("storage.save_failed"))
        return False

    return True


def safe_hex_color(color: str) -> str:
    if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return color

    return TEAM_COLORS[0]


def open_dialog(title_key: str, content: Callable[..., None], *args) -> None:
    """Open a dialog. The title is translated when the dialog is opened."""
    st.dialog(text(title_key))(content)(*args)


def abandon_button(prefix: str, abandon: Callable[[], None]) -> None:
    """Abandon a running game, after asking. The texts have the prefix of the
    game, such as `hl`."""
    # Not a callback: a dialog cannot be opened from one.
    if st.button(text(f"{prefix}.abandon"), key=f"{prefix}_abandon"):
        open_dialog("dialog.abandon_title", _abandon_dialog, abandon)

    st.caption(text(f"{prefix}.abandon_caption"))


def _abandon_dialog(abandon: Callable[[], None]) -> None:
    st.write(text("dialog.abandon_warning"))
    columns = st.columns(2)

    if columns[0].button(text("dialog.abandon_confirm"), type="primary"):
        abandon()
        st.rerun()

    if columns[1].button(text("dialog.abandon_cancel")):
        st.rerun()
