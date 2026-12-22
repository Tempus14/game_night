"""The Higher/Lower game, played live in the app.

The screen is meant to be mirrored to the audience. Once the game has started,
no value is sent to the browser before it is revealed.
"""

from __future__ import annotations

from functools import partial
from html import escape

import streamlit as st

from game_night.higher_lower import (
    HIGHER,
    LOWER,
    HigherLowerGame,
    Item,
    ItemListError,
    SetRound,
    SetSpec,
    decode_file,
    format_number,
    parse_word_list,
    start_game,
)
from game_night.models import AppState, GameResult
from game_night.scoring import (
    award_points,
    build_scoreboard,
    ranking_from_scores,
    sum_round_scores,
)
from game_night.views.common import (
    current_locale,
    plain,
    safe_hex_color,
    text,
)
from game_night.views.confirming import confirm
from game_night.views.inputs import game_columns, round_selection
from game_night.views.running import (
    render_interrupted_game,
    render_running_problem,
    render_start,
)
from game_night.views.saving import save_game_result
from game_night.views.scoreboard import render_compact_scoreboard


# Like every input of this game, the running game starts with `higher_lower_`,
# so that it survives switching views and is cleared after saving. Buttons must
# not use this prefix: their state cannot be assigned again.
GAME_KEY = "higher_lower_game"


def render_add_higher_lower_game_result(state: AppState) -> None:
    st.title(text("nav.higher_lower_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    game = st.session_state.get(GAME_KEY)

    if isinstance(game, HigherLowerGame):
        _render_game(state, game)
    else:
        _render_setup(state)


# Setup


def _render_setup(state: AppState) -> None:
    form_column, scoreboard_column = game_columns(0.62, 0.38)

    with form_column:
        render_interrupted_game(state, "higher_lower")
        st.caption(text("hl.setup_caption"))
        st.text_input(
            text("game.name"),
            placeholder=text("hl.default_name"),
            key="higher_lower_name",
        )
        order_mode = st.radio(
            text("hl.team_order"),
            ["leaderboard", "random"],
            horizontal=True,
            key="higher_lower_order",
            format_func=lambda mode: text(f"hl.order_{mode}"),
        )
        st.caption(text(f"hl.order_{order_mode}_caption"))
        round_count, active_round = round_selection(
            text("hl.sets"),
            "higher_lower",
        )

        for number in range(1, round_count + 1):
            _set_inputs(number, expanded=number == active_round)

        sets = _entered_sets()
        errors = [entry for entry in sets if isinstance(entry, str)]
        has_sets = any(isinstance(entry, SetSpec) for entry in sets)

        for error in errors:
            st.error(error)

        if not errors and not has_sets:
            st.caption(text("hl.no_sets"))

        # The leader plays first. Playing later is an advantage, because the
        # last team that is still in wins.
        team_order = [row.team_id for row in build_scoreboard(state)]
        # Starting reads the inputs again: they may have changed together with
        # the click.
        render_start(
            state,
            "higher_lower",
            text("hl.start"),
            partial(_start, team_order),
            disabled=bool(errors) or not has_sets,
        )

    with scoreboard_column:
        render_compact_scoreboard(state)


def _set_inputs(number: int, *, expanded: bool) -> None:
    default_name = text("game.round_label", number=number)
    word_list = _word_list(number)

    with st.expander(default_name, expanded=expanded):
        columns = st.columns(2)
        columns[0].text_input(
            text("hl.set_name"),
            placeholder=_default_set_name(word_list) or default_name,
            key=f"higher_lower_set_{number}_name",
        )
        columns[1].text_input(
            text("hl.unit"),
            placeholder=_default_unit(word_list) or text("hl.unit_placeholder"),
            key=f"higher_lower_set_{number}_unit",
        )

        if word_list is None:
            # Not prefixed: the state of a file uploader cannot be assigned
            # again. The file is kept as a copy instead.
            st.file_uploader(
                text("hl.file"),
                type=["csv", "txt", "tsv"],
                key=_upload_key(number),
                on_change=_store_upload,
                args=(number,),
            )
            st.caption(text("hl.file_caption"))
            return

        entry = _entered_set(number)

        # Only the number of words is shown: the screen may be shared. A
        # skipped header is named, so that a mistake can be noticed.
        if isinstance(entry, SetSpec):
            message = text(
                "hl.file_loaded",
                file=plain(word_list["name"]),
                count=len(entry.items),
            )
            header = _header(word_list)

            if header:
                message += " " + text("hl.header_skipped", header=plain(header))

            st.success(message)

        st.button(
            text("hl.remove_file"),
            key=f"hl_remove_file_{number}",
            on_click=_remove_upload,
            args=(number,),
        )


def _file_key(number: int) -> str:
    return f"higher_lower_set_{number}_file"


def _upload_key(number: int) -> str:
    # A new key after removing a file, so that the uploader starts empty.
    version = st.session_state.get(f"higher_lower_set_{number}_uploads", 0)
    return f"hl_upload_{number}_{version}"


def _word_list(number: int) -> dict[str, str] | None:
    word_list = st.session_state.get(_file_key(number))
    return word_list if isinstance(word_list, dict) else None


def _header(word_list: dict[str, str]) -> str:
    try:
        parsed = parse_word_list(word_list["text"])
    except ItemListError:
        return ""

    if not parsed.title:
        return ""

    return f"{parsed.word_title}; {parsed.title}"


def _header_columns(word_list: dict[str, str] | None) -> tuple[str, str]:
    """The headers of the word and the value column, empty without a header."""
    if word_list is None:
        return "", ""

    try:
        parsed = parse_word_list(word_list["text"])
    except ItemListError:
        return "", ""

    return parsed.word_title, parsed.title


def _default_set_name(word_list: dict[str, str] | None) -> str:
    """The header of the word column, or else the file name."""
    if word_list is None:
        return ""

    name = _header_columns(word_list)[0]
    return name or word_list["name"].rsplit(".", 1)[0]


def _default_unit(word_list: dict[str, str] | None) -> str:
    """The header of the value column."""
    return _header_columns(word_list)[1]


def _store_upload(number: int) -> None:
    upload = st.session_state.get(_upload_key(number))

    if upload is None:
        return

    st.session_state[_file_key(number)] = {
        "name": upload.name,
        "text": decode_file(upload.getvalue()),
    }


def _remove_upload(number: int) -> None:
    # Not deleted: a deleted draft would be restored from its copy.
    st.session_state[_file_key(number)] = None
    uploads_key = f"higher_lower_set_{number}_uploads"
    st.session_state[uploads_key] = st.session_state.get(uploads_key, 0) + 1


def _entered_sets() -> list[SetSpec | str | None]:
    round_count = int(st.session_state.get("higher_lower_round_count", 1))
    return [_entered_set(number) for number in range(1, round_count + 1)]


def _entered_set(number: int) -> SetSpec | str | None:
    """Return the set, an error message, or None if no file was loaded."""
    word_list = _word_list(number)

    if word_list is None:
        return None

    prefix = f"higher_lower_set_{number}"
    # Without a name, the header of the word column or the file name is used.
    # Kept empty without either, so that the default name follows the language.
    # Without a unit, the header of the value column is used.
    name = str(st.session_state.get(f"{prefix}_name") or "").strip()
    name = name or _default_set_name(word_list)
    unit = str(st.session_state.get(f"{prefix}_unit") or "").strip()
    unit = unit or _default_unit(word_list)
    file_name = plain(word_list["name"])

    try:
        items = parse_word_list(word_list["text"]).items
    except ItemListError as error:
        message = text(
            "hl.line_error",
            file=file_name,
            number=error.line_number,
            error=text(
                error.message_key,
                **{
                    key: plain(value) if isinstance(value, str) else value
                    for key, value in error.message_params.items()
                },
            ),
        )
        return _set_error(number, name, message)

    if len(items) < 2:
        return _set_error(
            number,
            name,
            text("hl.too_few_items", file=file_name),
        )

    return SetSpec(name, unit, tuple(items))


def _set_error(number: int, name: str, message: str) -> str:
    return text(
        "hl.set_error",
        name=plain(name or text("game.round_label", number=number)),
        error=message,
    )


def _start(team_order: list[str]) -> None:
    sets = _entered_sets()

    if any(isinstance(entry, str) for entry in sets):
        return

    specs = [entry for entry in sets if isinstance(entry, SetSpec)]

    if not specs:
        return

    name = str(st.session_state.get("higher_lower_name") or "").strip()
    st.session_state[GAME_KEY] = start_game(
        name,
        team_order,
        specs,
        shuffle_teams=st.session_state.get("higher_lower_order") == "random",
    )


# Playing


def _render_game(state: AppState, game: HigherLowerGame) -> None:
    set_round = game.current_round
    teams = {team.id: team for team in state.teams}

    if set(game.team_ids) != set(teams):
        st.warning(text("hl.teams_changed"))

    render_running_problem("higher_lower")

    play_column, scoreboard_column = game_columns(0.62, 0.38)

    with play_column:
        heading = text(
            "hl.set_heading",
            number=game.current + 1,
            count=len(game.rounds),
            name=plain(_set_name(game, game.current)),
        )

        if set_round.unit:
            heading += f" ({plain(set_round.unit)})"

        st.subheader(heading)
        _render_team_status(set_round, teams)

        if set_round.showing_result:
            _render_last_result(set_round, teams)
        elif not set_round.is_finished():
            _render_turn(set_round, teams)

        if set_round.is_finished():
            _render_set_result(state, game, teams)
        else:
            if set_round.showing_result:
                st.button(
                    text("hl.next_team"),
                    type="primary",
                    on_click=_see_result,
                    args=(len(set_round.guesses),),
                )

            st.caption(text("hl.words_left", count=set_round.words_left()))

        with st.expander(text("hl.host_controls")):
            st.button(
                text("hl.undo"),
                disabled=not set_round.guesses,
                on_click=_undo,
                args=(len(set_round.guesses),),
            )
            if st.button(text("hl.abandon"), key="hl_abandon"):
                confirm("abandon", _abandon)

            st.caption(text("hl.abandon_caption"))

    with scoreboard_column:
        render_compact_scoreboard(state)


def _render_team_status(set_round: SetRound, teams: dict) -> None:
    active = set_round.active_team_ids()
    turn = set_round.current_turn()
    current = turn.team_id if turn and not set_round.showing_result else None
    chips = []

    for team_id in set_round.team_order:
        team = teams.get(team_id)
        name = escape(_team_name(teams, team_id))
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


def _render_turn(set_round: SetRound, teams: dict) -> None:
    turn = set_round.current_turn()

    if turn is None:
        return

    st.markdown(
        "#### " + text(
            "hl.question",
            team=plain(_team_name(teams, turn.team_id)),
        )
    )
    _render_cards(set_round, turn.known, turn.new, revealed=False)
    columns = st.columns(2)
    turn_number = len(set_round.guesses)

    for column, guess in zip(columns, (HIGHER, LOWER)):
        column.button(
            text(f"hl.{guess}"),
            type="primary",
            width="stretch",
            on_click=_guess,
            args=(turn_number, guess),
        )


def _render_last_result(set_round: SetRound, teams: dict) -> None:
    last = set_round.last_turn()

    if last is None:
        return

    turn, guess = last
    team = plain(_team_name(teams, turn.team_id))
    st.markdown(
        "#### " + text(
            "hl.guessed",
            team=team,
            guess=text(f"hl.{guess.guess}"),
        )
    )
    _render_cards(set_round, turn.known, turn.new, revealed=True)

    if guess.correct:
        st.success(text("hl.correct", team=team))
    else:
        st.error(text("hl.wrong", team=team))


def _render_cards(
    set_round: SetRound,
    known: Item,
    new: Item,
    *,
    revealed: bool,
) -> None:
    locale = current_locale()
    unit = escape(set_round.unit)

    def value_html(item: Item) -> str:
        value = escape(format_number(item.value, locale))
        unit_html = f' <span class="hl-unit">{unit}</span>' if unit else ""
        return f"{value}{unit_html}"

    # The value of the new word is only sent once it is revealed.
    new_value = value_html(new) if revealed else "?"
    new_class = "hl-card hl-card-new"

    if revealed:
        new_class += " hl-card-revealed"

    st.markdown(
        f"""
        <div class="fit-width">
            <div class="hl-cards">
                <div class="hl-card">
                    <div class="hl-word">{escape(known.word)}</div>
                    <div class="hl-value">{value_html(known)}</div>
                </div>
                <div class="{new_class}">
                    <div class="hl-word">{escape(new.word)}</div>
                    <div class="hl-value">{new_value}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_set_result(
    state: AppState,
    game: HigherLowerGame,
    teams: dict,
) -> None:
    set_round = game.current_round

    if set_round.words_left() <= 0 and len(set_round.active_team_ids()) > 1:
        st.info(text("hl.out_of_words"))

    st.markdown(f"**{text('hl.set_result')}**")
    ranking = set_round.ranking()

    for team_id, rank in sorted(
        ranking.items(),
        key=lambda item: (item[1], _team_name(teams, item[0]).lower()),
    ):
        st.write(f"#{rank} - {plain(_team_name(teams, team_id))}")

    if not game.has_next_round():
        if st.button(text("game.end_and_save"), type="primary"):
            _save(state, game)
        return

    columns = st.columns(2)
    columns[0].button(
        text("hl.next_set"),
        type="primary",
        on_click=_next_set,
        args=(game.current,),
    )

    # Rounds that have not been played are not saved.
    if columns[1].button(text("game.end_and_save")):
        _save(state, game)


# Button callbacks. Each one gets the turn it was rendered for, so that the
# second click of a double-click is ignored.


def _change_round(turn_number: int, change) -> None:
    game = st.session_state.get(GAME_KEY)

    if not isinstance(game, HigherLowerGame):
        return

    if len(game.current_round.guesses) != turn_number:
        return

    st.session_state[GAME_KEY] = game.with_current_round(
        change(game.current_round)
    )


def _guess(turn_number: int, guess: str) -> None:
    _change_round(turn_number, lambda set_round: set_round.with_guess(guess))


def _see_result(turn_number: int) -> None:
    _change_round(turn_number, SetRound.with_result_seen)


def _undo(turn_number: int) -> None:
    _change_round(turn_number, SetRound.without_last_guess)


def _next_set(current: int) -> None:
    game = st.session_state.get(GAME_KEY)

    if isinstance(game, HigherLowerGame) and game.current == current:
        st.session_state[GAME_KEY] = game.with_next_round()


def _abandon() -> None:
    # Not deleted: a deleted draft would be restored from its copy.
    st.session_state[GAME_KEY] = None


def _save(state: AppState, game: HigherLowerGame) -> None:
    # The teams may have changed since the game started. Removed teams are
    # left out, and added teams, which did not play, are ranked last.
    team_ids = [team.id for team in state.teams]
    players = [team_id for team_id in team_ids if team_id in game.team_ids]
    rounds = game.finished_rounds()
    round_points = [
        award_points(set_round.ranking(), len(set_round.team_order))
        for _, set_round in rounds
    ]
    game_points = sum_round_scores(round_points, players)
    ranking = ranking_from_scores(game_points)

    for team_id in team_ids:
        if team_id not in ranking:
            ranking[team_id] = len(players) + 1
            game_points[team_id] = 0

    result = GameResult.create(
        name=game.name or text("hl.default_name"),
        mode="higher_lower",
        input_mode="points",
        point_direction="score",
        ranking=ranking,
        game_points=game_points,
        rounds=round_points,
        details={
            "game_id": game.id,
            "team_order": game.order_mode,
            "higher_lower_sets": [
                {**set_round.to_dict(), "name": _set_name(game, index)}
                for index, set_round in rounds
            ],
        },
        awarded_points=award_points(ranking, len(team_ids)),
    )
    save_game_result(state, result)


def _set_name(game: HigherLowerGame, index: int) -> str:
    return game.rounds[index].name or text("game.round_label", number=index + 1)


def _team_name(teams: dict, team_id: str) -> str:
    team = teams.get(team_id)
    return team.name if team else text("hl.removed_team")
