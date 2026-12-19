from __future__ import annotations

from pathlib import Path

import streamlit as st


STYLES_PATH = Path(__file__).with_name("styles.css")


def apply_styles() -> None:
    styles = STYLES_PATH.read_text(encoding="utf-8")
    st.markdown(f"<style>\n{styles}</style>", unsafe_allow_html=True)
