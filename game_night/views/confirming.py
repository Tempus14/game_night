"""Asking before something is lost."""

from __future__ import annotations

from collections.abc import Callable

import streamlit as st

from game_night.views.common import open_dialog, text
from game_night.views.drafts import show_drafts_again


def confirm(name: str, action: Callable[[], None]) -> None:
    """Open a dialog that does the action once it is confirmed. Its texts start
    with `dialog.<name>_`. Must not be called from a callback: a dialog cannot
    be opened from one."""
    open_dialog(f"dialog.{name}_title", _confirm_dialog, name, action)


def _confirm_dialog(name: str, action: Callable[[], None]) -> None:
    st.warning(text(f"dialog.{name}_warning"))
    columns = st.columns(2)

    if columns[0].button(text(f"dialog.{name}_confirm"), type="primary"):
        action()
        show_drafts_again()
        st.rerun()

    if columns[1].button(text(f"dialog.{name}_cancel")):
        st.rerun()
