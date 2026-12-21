"""User interface parts that the sudden-death games share.

Texts are looked up with the prefix of the game, such as `nom` or `map`, so
that each game can word them its own way.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from html import escape
from time import time
from typing import Any

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    build_scoreboard,
    ranking_from_scores,
    sum_round_scores,
)
from game_night.sudden_death import SuddenDeathGame
from game_night.views.common import plain, safe_hex_color, text
from game_night.views.saving import save_game_result


def last_place_first(state: AppState) -> list[str]:
    """The team order in which the last-placed team goes first. Going first is
    an advantage, because there are more answers left."""
    rows = sorted(
        build_scoreboard(state),
        key=lambda row: (row.total_points, row.team_name.lower()),
    )
    return [row.team_id for row in rows]


def team_name(teams: dict, team_id: str, prefix: str) -> str:
    team = teams.get(team_id)
    return team.name if team else text(f"{prefix}.removed_team")


def render_team_status(elimination_round: Any, teams: dict, prefix: str) -> None:
    """The teams in their order. Teams that are out are crossed out, and the
    team whose turn it is stands out."""
    active = elimination_round.active_team_ids()
    current = elimination_round.current_team_id()
    chips = []

    for team_id in elimination_round.team_order:
        team = teams.get(team_id)
        name = escape(team_name(teams, team_id, prefix))
        color = safe_hex_color(team.color if team else "")
        classes = ["hl-team"]

        if team_id not in active:
            classes.append("hl-team-out")
        if team_id == current:
            classes.append("hl-team-current")

        chips.append(
            f'<span class="{" ".join(classes)}" '
            f'style="--team-color: {color};">'
            f'<span class="compact-color-dot"></span>{name}</span>'
        )

    st.markdown(
        f'<div class="hl-teams">{"".join(chips)}</div>',
        unsafe_allow_html=True,
    )


def render_turn_banner(teams: dict, team_id: str, message: str) -> None:
    team = teams.get(team_id)
    color = safe_hex_color(team.color if team else "")
    st.markdown(
        f'<div class="nom-turn" style="--team-color: {color};">'
        f"{escape(message)}</div>",
        unsafe_allow_html=True,
    )


def render_timer(clock_key: str, turn: tuple, total: int, time_up: str) -> None:
    """A countdown that runs in the browser. Nothing happens when the time is
    up: the host decides.

    The timer starts again for every new `turn`, but not when the view is
    shown again during a turn.
    """
    clock = st.session_state.get(clock_key)

    if not isinstance(clock, dict) or tuple(clock.get("turn", ())) != turn:
        clock = {"turn": turn, "since": time()}
        st.session_state[clock_key] = clock

    remaining = max(total - (time() - clock["since"]), 0)
    timer_id = "nom-timer-" + "-".join(str(part) for part in turn)
    settings = json.dumps(
        {
            "id": timer_id,
            "total": total,
            "remaining": round(remaining, 2),
            "timeUp": time_up,
        }
    )
    st.html(
        f"""
        <div class="nom-timer" id="{escape(timer_id)}">
            <div class="nom-timer-bar"><div class="nom-timer-fill"></div></div>
            <div class="nom-timer-value">{int(-(-remaining // 1))}</div>
        </div>
        <script>
        (() => {{
            const settings = {settings};
            const timer = document.getElementById(settings.id);
            if (!timer) return;
            const fill = timer.querySelector(".nom-timer-fill");
            const value = timer.querySelector(".nom-timer-value");
            const end = performance.now() + settings.remaining * 1000;
            let interval = null;
            const tick = () => {{
                if (!timer.isConnected) {{
                    clearInterval(interval);
                    return;
                }}
                const left = Math.max(0, (end - performance.now()) / 1000);
                fill.style.width = (100 * left / settings.total) + "%";
                timer.classList.toggle("nom-timer-low", left <= 3);
                if (left <= 0) {{
                    value.textContent = settings.timeUp;
                    timer.classList.add("nom-timer-done");
                    clearInterval(interval);
                    return;
                }}
                value.textContent = Math.ceil(left);
            }};
            tick();
            interval = setInterval(tick, 100);
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def render_round_ranking(
    elimination_round: Any,
    teams: dict,
    prefix: str,
    ended_early: str,
) -> None:
    """The winner of a finished round, or `ended_early` if more than one team
    is still in, followed by the ranking."""
    active = elimination_round.active_team_ids()

    if len(active) == 1:
        st.success(
            text(f"{prefix}.winner", team=plain(team_name(teams, active[0], prefix)))
        )
    else:
        st.info(ended_early)

    st.markdown(f"**{text(f'{prefix}.round_result')}**")

    for team_id, rank in sorted(
        elimination_round.ranking().items(),
        key=lambda item: (item[1], team_name(teams, item[0], prefix).lower()),
    ):
        st.write(f"#{rank} - {plain(team_name(teams, team_id, prefix))}")


def save_sudden_death_game(
    state: AppState,
    game: SuddenDeathGame,
    *,
    mode: str,
    default_name: str,
    details_key: str,
    round_name: Callable[[int], str],
) -> None:
    """Save the finished rounds. Each one gives evening-style points, and
    their sum decides the game."""
    # The teams may have changed since the game started. Removed teams are
    # left out, and added teams, which did not play, are ranked last.
    team_ids = [team.id for team in state.teams]
    players = [team_id for team_id in team_ids if team_id in game.team_ids]
    rounds = game.finished_rounds()
    round_points = [
        award_points(played_round.ranking(), len(played_round.team_order))
        for _, played_round in rounds
    ]
    game_points = sum_round_scores(round_points, players)
    ranking = ranking_from_scores(game_points)

    for team_id in team_ids:
        if team_id not in ranking:
            ranking[team_id] = len(players) + 1
            game_points[team_id] = 0

    result = GameResult.create(
        name=game.name or default_name,
        mode=mode,
        input_mode="points",
        point_direction="score",
        ranking=ranking,
        game_points=game_points,
        rounds=round_points,
        details={
            "game_id": game.id,
            "team_order": game.order_mode,
            details_key: [
                {**played_round.to_dict(), "name": round_name(index)}
                for index, played_round in rounds
            ],
        },
        awarded_points=award_points(ranking, len(team_ids)),
    )
    save_game_result(state, result)
