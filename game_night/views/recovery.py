from __future__ import annotations

import streamlit as st

from game_night.models import AppState
from game_night.storage import latest_backup, replace_damaged_state
from game_night.views.common import text


def render_recovery() -> None:
    """Offer a way out when the saved state cannot be read."""
    st.title(text("recovery.title"))
    st.error(text("recovery.explanation"))

    backup = latest_backup()

    if backup is None:
        st.info(text("recovery.no_backup"))
    else:
        st.write(
            text(
                "recovery.backup_info",
                saved_at=backup.saved_at.strftime("%Y-%m-%d %H:%M"),
                teams=len(backup.state.teams),
                games=len(backup.state.games),
            )
        )

        if st.button(text("recovery.restore"), type="primary"):
            _replace_state(backup.state)

    if st.button(text("recovery.start_fresh")):
        _replace_state(AppState())


def _replace_state(state: AppState) -> None:
    try:
        replace_damaged_state(state)
    except OSError:
        st.error(text("storage.save_failed"))
        return

    st.rerun()
