"""Abandoning a running game, after asking."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from game_night.views.common import open_dialog, text
from game_night.views.drafts import show_drafts_again


def abandon_button(prefix: str, abandon: Callable[[], None]) -> None:
    """Abandon a running game, after asking. The texts have the prefix of the
    game, such as `hl`."""
    # Not a callback: a dialog cannot be opened from one.
    if st.button(text(f"{prefix}.abandon"), key=f"{prefix}_abandon"):
        open_dialog("dialog.abandon_title", _abandon_dialog, abandon)

    st.caption(text(f"{prefix}.abandon_caption"))


def _abandon_dialog(abandon: Callable[[], None]) -> None:
    st.warning(text("dialog.abandon_warning"))
    columns = st.columns(2)

    if columns[0].button(text("dialog.abandon_confirm"), type="primary"):
        abandon()
        show_drafts_again()
        st.rerun()

    if columns[1].button(text("dialog.abandon_cancel")):
        st.rerun()
