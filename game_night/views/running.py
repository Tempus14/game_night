"""Keeping running games, so that they can be continued after a reload."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from functools import partial
from uuid import uuid4

import streamlit as st

from game_night.models import AppState, GameResult
from game_night.running_games import (
    SavedGame,
    delete_running_game,
    load_running_game,
    save_running_game,
    take_over_running_game,
    update_running_game,
)
from game_night.snapshots import RUNNING_MODES, RunningGame
from game_night.storage import StateFileError, load_state
from game_night.views.common import plain, text
from game_night.views.confirming import confirm


# The games that this window has saved, by mode, with their id.
SAVES_KEY = "_running_saves"
# Why the progress of a game is not kept, by mode.
PROBLEMS_KEY = "_running_problems"

_LOGGER = logging.getLogger(__name__)


def keep_running_games() -> None:
    """Save the progress of the games in this window. Called on every run,
    before the page is shown: all changes are made in callbacks or dialogs,
    which come before."""
    saves = st.session_state.setdefault(SAVES_KEY, {})
    problems = st.session_state.setdefault(PROBLEMS_KEY, {})

    for mode in RUNNING_MODES:
        game = st.session_state.get(_game_key(mode))
        problems.pop(mode, None)

        try:
            if isinstance(game, RunningGame):
                if saves.get(mode) != game.id:
                    save_running_game(mode, game, _window_id())
                    saves[mode] = game.id
                elif not update_running_game(mode, game, _window_id()):
                    problems[mode] = "running.taken_over"
            elif game is None and mode in saves:
                # Abandoned, saved or reset. A window without a game, such as
                # a reloaded one, must not delete the file. Anything else is a
                # game from before the code of the app changed: it can still
                # be continued from the file.
                delete_running_game(mode, saves[mode], _window_id())
                del saves[mode]
        except OSError:
            _LOGGER.warning("Could not keep the running game", exc_info=True)
            problems[mode] = "running.save_failed"


def render_running_problem(mode: str) -> None:
    """Tell the host if the running game would be lost by a reload."""
    problem = st.session_state.get(PROBLEMS_KEY, {}).get(mode)

    if problem:
        st.warning(text(problem))


def render_start(
    state: AppState,
    mode: str,
    label: str,
    start: Callable[[], None],
    *,
    disabled: bool,
) -> None:
    """The button that starts a game. Asks first if that would replace an
    interrupted one."""
    if _interrupted_game(state, mode) is None:
        # A callback, so that the game is shown in the same run.
        st.button(
            label,
            type="primary",
            disabled=disabled,
            on_click=_start_unless_interrupted,
            args=(mode, start),
            key=f"start_{mode}",
        )
    elif st.button(label, disabled=disabled, key=f"start_{mode}"):
        confirm("replace", start)


def _start_unless_interrupted(mode: str, start: Callable[[], None]) -> None:
    # Another window may have started a game since this page was drawn. It is
    # then shown instead, and the next click asks.
    try:
        saved = load_running_game(mode)
        state = load_state()
    except StateFileError:
        return
    except OSError:
        _LOGGER.warning("Could not look for a running game", exc_info=True)
        st.error(text("running.unreadable"))
        return

    if saved is None or is_already_saved(state, saved.game.id):
        start()


def interrupted_pages(state: AppState) -> set[str]:
    """The pages of games that were interrupted or run in another window. They
    are marked in the menu: after a restart, the app opens with the scoreboard.
    """
    saves = st.session_state.get(SAVES_KEY, {})
    return {
        _game_key(mode)
        for mode in RUNNING_MODES
        # The file of a game that was just abandoned here is deleted later in
        # the same run.
        if mode not in saves
        and st.session_state.get(_game_key(mode)) is None
        and _interrupted_game(state, mode) is not None
    }


def render_interrupted_game(state: AppState, mode: str) -> None:
    """Offer to continue a game that was interrupted, for example by reloading
    the page. Shows nothing that is still hidden in the game."""
    saved = _interrupted_game(state, mode)

    if saved is None:
        return

    game = saved.game

    with st.container(border=True, key=f"interrupted_{mode}"):
        st.markdown(f"**{text('running.title')}**")
        st.write(
            text(
                "running.found",
                name=plain(game.name or text(f"nav.menu.{mode}_game")),
                number=game.current + 1,
                count=len(game.rounds),
                time=_time_label(saved.saved_at),
            )
        )
        st.caption(text("running.other_window"))
        buttons = st.container(horizontal=True, gap="small")
        buttons.button(
            text("running.continue"),
            type="primary",
            key=f"continue_{mode}",
            on_click=_continue,
            args=(mode, game.id),
        )

        if buttons.button(text("running.discard"), key=f"discard_{mode}"):
            confirm("discard", partial(_discard, mode, game.id))


def forget_saved_result(game: GameResult) -> None:
    """The result is saved, so the game cannot be continued any more."""
    if game.mode in RUNNING_MODES:
        _discard(game.mode, str(game.details.get("game_id", "")))


def is_continued_elsewhere(game: GameResult) -> bool:
    """Whether another window has taken over the game, so that this result may
    be outdated."""
    game_id = game.details.get("game_id")

    # Only a window that has saved the game can have lost it. Otherwise the
    # file still names the window from before a reload.
    if not game_id or st.session_state.get(SAVES_KEY, {}).get(game.mode) != game_id:
        return False

    saved = _load(game.mode)
    return (
        saved is not None
        and saved.game.id == game_id
        and saved.window != _window_id()
    )


def is_already_saved(state: AppState, game_id: object) -> bool:
    return bool(game_id) and any(
        game.details.get("game_id") == game_id for game in state.games
    )


def _interrupted_game(state: AppState, mode: str) -> SavedGame | None:
    saved = _load(mode)

    if saved is None or is_already_saved(state, saved.game.id):
        return None

    return saved


def _load(mode: str) -> SavedGame | None:
    try:
        return load_running_game(mode)
    except OSError:
        _LOGGER.warning("Could not read the running game", exc_info=True)
        return None


def _continue(mode: str, game_id: str) -> None:
    try:
        game = take_over_running_game(mode, game_id, _window_id())
    except OSError:
        # The game can still be played. Saving is tried again as for a new
        # game.
        saved = _load(mode)
        game = saved.game if saved and saved.game.id == game_id else None
    else:
        if game is not None:
            st.session_state.setdefault(SAVES_KEY, {})[mode] = game_id

    if game is not None:
        st.session_state[_game_key(mode)] = game


def _discard(mode: str, game_id: str) -> None:
    try:
        delete_running_game(mode, game_id)
    except OSError:
        _LOGGER.warning("Could not delete the running game", exc_info=True)


def _game_key(mode: str) -> str:
    return f"{mode}_game"


def _window_id() -> str:
    return st.session_state.setdefault("_window_id", uuid4().hex)


def _time_label(saved_at: datetime) -> str:
    today = saved_at.date() == datetime.now().date()
    return saved_at.strftime("%H:%M" if today else "%Y-%m-%d %H:%M")
