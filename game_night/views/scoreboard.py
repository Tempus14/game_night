from __future__ import annotations

from html import escape

import streamlit as st

from game_night.models import AppState
from game_night.scoring import ScoreboardRow, build_scoreboard
from game_night.storage import StateFileError, load_state
from game_night.views.common import html_text, safe_hex_color, text


SCOREBOARD_REFRESH_SECONDS = 3


@st.fragment(run_every=SCOREBOARD_REFRESH_SECONDS)
def render_live_scoreboard() -> None:
    """Keep a scoreboard on a second screen up to date."""
    try:
        state = load_state()
    except StateFileError:
        # Only a full rerun can show the recovery page.
        st.rerun()

    render_scoreboard(state)


def render_scoreboard(state: AppState) -> None:
    st.title(text("nav.scoreboard"))

    if not state.teams:
        st.info(text("scoreboard.empty"))
        return

    rows = build_scoreboard(state)

    if state.games:
        _render_leaders([row for row in rows if row.rank == 1])

    for row in rows:
        team_name = escape(row.team_name)
        team_color = safe_hex_color(row.team_color)
        rank_class = _rank_class(row.rank)
        st.markdown(
            f"""
            <div class="fit-width">
                <div class="score-row" style="--team-color: {team_color};">
                    <div class="rank {rank_class}">#{row.rank}</div>
                    <div class="team">
                        <span class="color-dot"></span>
                        <span>{team_name}</span>
                    </div>
                    <div class="points">{row.total_points}</div>
                    <div class="meta">
                        {html_text(
                            "scoreboard.row_meta",
                            wins=row.games_won,
                            played=row.games_played,
                        )}
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_compact_scoreboard(state: AppState) -> None:
    st.subheader(text("scoreboard.compact_title"))

    rows = build_scoreboard(state)

    st.markdown(
        f"""
        <div class="fit-width">
            <div class="compact-scoreboard compact-scoreboard-header">
                <div>{html_text("scoreboard.rank")}</div>
                <div>{html_text("scoreboard.name")}</div>
                <div>{html_text("scoreboard.points")}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for row in rows:
        team_name = escape(row.team_name)
        team_color = safe_hex_color(row.team_color)
        st.markdown(
            f"""
            <div class="fit-width">
                <div class="compact-scoreboard compact-scoreboard-row"
                    style="--team-color: {team_color};">
                    <div>#{row.rank}</div>
                    <div class="compact-team-name">
                        <span class="compact-color-dot"></span>
                        <span>{team_name}</span>
                    </div>
                    <div>{row.total_points}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_leaders(leaders: list[ScoreboardRow]) -> None:
    if len(leaders) == 1:
        label_key = "scoreboard.current_leader"
    else:
        label_key = "scoreboard.current_leaders"

    names = " &middot; ".join(escape(row.team_name) for row in leaders)
    points = leaders[0].total_points
    st.markdown(
        f"""
        <section class="leader">
            <div class="leader-label">{html_text(label_key)}</div>
            <div class="leader-name">{names}</div>
            <div class="leader-points">
                {html_text("scoreboard.leader_points", points=points)}
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def _rank_class(rank: int) -> str:
    if rank == 1:
        return "rank-first"

    if rank == 2:
        return "rank-second"

    if rank == 3:
        return "rank-third"

    return "rank-other"
