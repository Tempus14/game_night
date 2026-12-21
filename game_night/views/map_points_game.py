"""Name the Map Point, a sudden-death game on a map without names.

The host loads a list of places per round. The map shows them as numbered
points, and the teams in turn name them. The screen is meant to be mirrored to
the audience, so a name only reaches the browser once it is revealed.

The map needs an internet connection, and so does looking up places. Without
one, the game still runs: the points are shown without a map behind them.
"""

from __future__ import annotations

from functools import partial
from html import escape
from pathlib import PurePath

import pydeck as pdk
import streamlit as st

from game_night import geo
from game_night.higher_lower import decode_file
from game_night.map_points import (
    MODES,
    NAME_ANY,
    POINT_AND_NAME,
    MapPoint,
    MapRound,
    MapRoundSpec,
    Miss,
    PointListError,
    find_point,
    near_point,
    number_points,
    parse_point_list,
    points_to_text,
    search_bounds,
    start_game,
    view_for,
)
from game_night.models import AppState
from game_night.sudden_death import SuddenDeathGame
from game_night.views.common import current_locale, plain, safe_hex_color, text
from game_night.views.inputs import game_columns, round_selection
from game_night.views.scoreboard import render_compact_scoreboard
from game_night.views.sudden_death_ui import (
    last_place_first,
    render_round_ranking,
    render_team_status,
    render_timer,
    render_turn_banner,
    save_sudden_death_game,
    team_name,
)


# Like every input of this game, the running game starts with `map_points_`,
# so that it survives switching views and is cleared after saving. Buttons,
# file uploaders and the map must not use this prefix: their state cannot be
# assigned again. They start with `mp_`.
GAME_KEY = "map_points_game"
# When the current turn started, for the timer.
CLOCK_KEY = "map_points_turn_clock"
# The result of checking a named place, in the mode "name any place".
CHECK_KEY = "map_points_check"
DEFAULT_TURN_SECONDS = 15
MAP_HEIGHT = 520

# Colors of the map, as RGB.
HIDDEN_COLOR = [30, 41, 59]
PENDING_COLOR = [234, 179, 8]
MISSED_COLOR = [148, 163, 184]
WRONG_PLACE_COLOR = [220, 38, 38]
LABEL_COLOR = [15, 23, 42]
WHITE = [255, 255, 255]


def render_add_map_points_game_result(state: AppState) -> None:
    st.title(text("nav.map_points_game"))

    if len(state.teams) < 2:
        st.info(text("game.need_two_teams"))
        return

    game = st.session_state.get(GAME_KEY)

    if isinstance(game, SuddenDeathGame):
        _render_game(state, game)
    else:
        _render_setup(state)


# Setup


def _render_setup(state: AppState) -> None:
    form_column, scoreboard_column = game_columns(0.62, 0.38)

    with form_column:
        st.caption(text("map.setup_caption"))
        st.text_input(
            text("game.name"),
            placeholder=text("map.default_name"),
            key="map_points_name",
        )
        order_mode = st.radio(
            text("map.team_order"),
            ["leaderboard", "random"],
            horizontal=True,
            key="map_points_order",
            format_func=lambda mode: text(f"map.order_{mode}"),
        )
        st.caption(text(f"map.order_{order_mode}_caption"))
        round_count, active_round = round_selection(
            text("game.rounds"),
            "map_points",
        )

        for number in range(1, round_count + 1):
            _round_inputs(number, expanded=number == active_round)

        entries = [_entered_round(number) for number in range(1, round_count + 1)]
        errors = [entry for entry in entries if isinstance(entry, str)]

        for error in errors:
            st.error(error)

        if not any(isinstance(entry, MapRoundSpec) for entry in entries):
            st.info(text("map.no_rounds"))

        st.button(
            text("map.start"),
            type="primary",
            disabled=bool(errors) or not any(entries),
            on_click=_start,
            args=(last_place_first(state),),
        )

    with scoreboard_column:
        render_compact_scoreboard(state)


def _round_inputs(number: int, *, expanded: bool) -> None:
    prefix = f"map_points_round_{number}"
    point_file = _point_file(number)
    # Set before the widgets are shown, instead of a default value: Streamlit
    # warns if a widget has both.
    st.session_state.setdefault(f"{prefix}_seconds", DEFAULT_TURN_SECONDS)
    st.session_state.setdefault(f"{prefix}_mode", POINT_AND_NAME)

    with st.expander(text("game.round_label", number=number), expanded=expanded):
        st.text_input(
            text("map.round_name"),
            placeholder=_default_round_name(point_file)
            or text("map.round_name_placeholder"),
            key=f"{prefix}_title",
        )
        mode = st.radio(
            text("map.mode"),
            MODES,
            horizontal=True,
            key=f"{prefix}_mode",
            format_func=lambda mode: text(f"map.mode_{mode}"),
        )
        st.caption(text(f"map.mode_{mode}_caption"))
        st.number_input(
            text("map.turn_seconds"),
            step=5,
            key=f"{prefix}_seconds",
            help=text("map.turn_seconds_help"),
        )

        if point_file is None:
            # Not prefixed: the state of a file uploader cannot be assigned
            # again. The file is kept as a copy instead.
            st.file_uploader(
                text("map.file"),
                type=["csv", "txt", "tsv"],
                key=_upload_key(number),
                on_change=_store_upload,
                args=(number,),
            )
            st.caption(text("map.file_caption"))
            return

        entry = _entered_round(number)

        # Only the number of places is shown: the screen may be shared.
        if isinstance(entry, MapRoundSpec):
            st.success(
                text(
                    "map.file_loaded",
                    file=plain(point_file["name"]),
                    count=len(entry.points),
                )
            )

            if _has_rows_without_position(point_file):
                st.download_button(
                    text("map.download"),
                    points_to_text(entry.points, _file_header()),
                    file_name=_completed_file_name(point_file["name"]),
                    mime="text/csv",
                    key=f"mp_download_{number}",
                    help=text("map.download_help"),
                )

            if st.toggle(
                text("map.preview"),
                key=f"mp_preview_{number}",
                help=text("map.preview_help"),
            ):
                _render_map(
                    _preview_round(entry),
                    {},
                    key=f"mp_preview_map_{number}",
                    show_all=True,
                )

        st.button(
            text("map.remove_file"),
            key=f"mp_remove_file_{number}",
            on_click=_remove_upload,
            args=(number,),
        )


def _file_key(number: int) -> str:
    return f"map_points_round_{number}_file"


def _upload_key(number: int) -> str:
    # A new key after removing a file, so that the uploader starts empty.
    version = st.session_state.get(f"map_points_round_{number}_uploads", 0)
    return f"mp_upload_{number}_{version}"


def _point_file(number: int) -> dict[str, str] | None:
    point_file = st.session_state.get(_file_key(number))
    return point_file if isinstance(point_file, dict) else None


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
    uploads_key = f"map_points_round_{number}_uploads"
    st.session_state[uploads_key] = st.session_state.get(uploads_key, 0) + 1


def _default_round_name(point_file: dict[str, str] | None) -> str:
    """The header of the name column, or else the file name."""
    if point_file is None:
        return ""

    try:
        title = parse_point_list(point_file["text"]).title
    except PointListError:
        title = ""

    return title or PurePath(point_file["name"]).stem


def _has_rows_without_position(point_file: dict[str, str]) -> bool:
    try:
        rows = parse_point_list(point_file["text"]).rows
    except PointListError:
        return False

    return not all(row.has_position for row in rows)


def _file_header() -> tuple[str, str, str]:
    return (text("map.column_name"), text("map.column_lat"), text("map.column_lon"))


def _completed_file_name(name: str) -> str:
    return f"{PurePath(name).stem}{text('map.download_suffix')}.csv"


def _entered_round(number: int) -> MapRoundSpec | str | None:
    """Return the round, an error message, or None if no file was loaded."""
    point_file = _point_file(number)

    if point_file is None:
        return None

    prefix = f"map_points_round_{number}"
    # Kept empty without a title, header or file name, so that the default
    # name follows the language.
    name = str(st.session_state.get(f"{prefix}_title") or "").strip()
    name = name or _default_round_name(point_file)
    file_name = plain(point_file["name"])

    def error(message: str) -> str:
        return text(
            "map.round_error",
            name=plain(name or text("game.round_label", number=number)),
            error=message,
        )

    seconds = st.session_state.get(f"{prefix}_seconds")

    if seconds is None or seconds < 0:
        return error(text("map.seconds_error"))

    try:
        rows = parse_point_list(point_file["text"]).rows
    except PointListError as problem:
        return error(
            text(
                "map.line_error",
                file=file_name,
                number=problem.line_number,
                error=text(
                    problem.message_key,
                    **{
                        key: plain(value) if isinstance(value, str) else value
                        for key, value in problem.message_params.items()
                    },
                ),
            )
        )

    if len(rows) < 2:
        return error(text("map.too_few_points", file=file_name))

    places, missing, unreachable = _look_up(rows)

    # Only line numbers are named: the screen may be shared.
    if unreachable:
        return error(
            text(
                "map.lookup_offline",
                file=file_name,
                lines=_line_list(unreachable),
            )
        )

    if missing:
        return error(
            text("map.not_found", file=file_name, lines=_line_list(missing))
        )

    mode = st.session_state.get(f"{prefix}_mode")
    return MapRoundSpec(
        name=name,
        mode=mode if mode in MODES else POINT_AND_NAME,
        points=number_points(places),
        turn_seconds=int(seconds),
    )


def _look_up(rows) -> tuple[list[tuple[str, float, float]], list[int], list[int]]:
    """Find the positions that the file does not give. Returns the places,
    and the lines that were not found or could not be looked up."""
    places = []
    missing = []
    unreachable = []
    to_find = [row for row in rows if not row.has_position]
    spinner = (
        st.spinner(text("map.looking_up", count=len(to_find)))
        if to_find
        else _no_spinner()
    )

    with spinner:
        for row in rows:
            if row.has_position:
                places.append((row.name, row.lat, row.lon))
                continue

            if unreachable:
                # Offline: do not wait for every line.
                unreachable.append(row.line_number)
                continue

            try:
                place = geo.search_place(row.name, language=current_locale())
            except geo.GeoServiceError:
                unreachable.append(row.line_number)
                continue

            if place is None:
                missing.append(row.line_number)
            else:
                places.append((row.name, place.lat, place.lon))

    return places, missing, unreachable


class _no_spinner:
    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None


def _line_list(numbers: list[int]) -> str:
    return ", ".join(str(number) for number in numbers)


def _preview_round(spec: MapRoundSpec) -> MapRound:
    """A round that shows the whole map, for the host."""
    game = start_game("", ["preview"], [spec], shuffle_teams=False)
    return game.current_round


def _start(team_order: list[str]) -> None:
    round_count = int(st.session_state.get("map_points_round_count", 1))
    entries = [_entered_round(number) for number in range(1, round_count + 1)]

    # The inputs may have changed together with the click.
    if any(isinstance(entry, str) for entry in entries):
        return

    specs = [entry for entry in entries if isinstance(entry, MapRoundSpec)]

    if not specs:
        return

    name = str(st.session_state.get("map_points_name") or "").strip()
    st.session_state[GAME_KEY] = start_game(
        name,
        team_order,
        specs,
        shuffle_teams=st.session_state.get("map_points_order") == "random",
    )
    st.session_state[CHECK_KEY] = None


# Playing


def _render_game(state: AppState, game: SuddenDeathGame) -> None:
    map_round: MapRound = game.current_round
    teams = {team.id: team for team in state.teams}

    if set(game.team_ids) != set(teams):
        st.warning(text("map.teams_changed"))

    play_column, scoreboard_column = game_columns(0.68, 0.32)

    with play_column:
        heading = text(
            "map.round_heading",
            number=game.current + 1,
            count=len(game.rounds),
        )

        if map_round.name:
            heading += f": {plain(map_round.name)}"

        st.subheader(heading)
        _render_connection()
        render_team_status(map_round, teams, "map")
        step = _step(game)

        if map_round.current_team_id() is None:
            # No turn is running. Otherwise a turn that comes back, after
            # ending the round was taken back, would keep its old start time.
            st.session_state[CLOCK_KEY] = None

        if not map_round.started:
            _render_round_start(map_round, teams, step)
        elif map_round.is_finished():
            _render_round_result(state, game, teams)
        else:
            _render_turn(game, teams, step)

        if map_round.started:
            st.button(
                text("map.undo"),
                key="mp_undo",
                disabled=not (map_round.turns or map_round.ended or map_round.pending),
                on_click=_undo,
                args=(step,),
            )

        with st.expander(text("map.host_controls")):
            if map_round.started and not map_round.is_finished():
                st.button(text("map.end_round"), on_click=_end_round, args=(step,))
                st.caption(text("map.end_round_caption"))

            st.button(text("map.abandon"), on_click=_abandon)
            st.caption(text("map.abandon_caption"))

    with scoreboard_column:
        render_compact_scoreboard(state)


def _render_connection() -> None:
    if geo.is_online():
        return

    st.warning(text("map.offline"))
    st.button(text("map.check_again"), key="mp_check_again", on_click=geo.check_again)


def _render_round_start(map_round: MapRound, teams: dict, step: tuple) -> None:
    st.caption(text(f"map.mode_{map_round.mode}_caption"))
    st.caption(
        text(
            "map.first_team",
            team=plain(team_name(teams, map_round.team_order[0], "map")),
            count=len(map_round.points),
        )
    )
    st.button(
        text("map.start_round"),
        type="primary",
        on_click=_start_round,
        args=(step,),
    )
    _render_map(map_round, teams, key=f"mp_map_{'_'.join(map(str, step))}")


def _render_turn(game: SuddenDeathGame, teams: dict, step: tuple) -> None:
    map_round: MapRound = game.current_round
    team_id = map_round.current_team_id()

    if team_id is None:
        return

    render_turn_banner(
        teams,
        team_id,
        text(f"map.turn_{map_round.mode}", team=team_name(teams, team_id, "map")),
    )

    if map_round.turn_seconds and not map_round.pending:
        render_timer(
            CLOCK_KEY,
            (game.id, game.current, len(map_round.turns)),
            map_round.turn_seconds,
            text("map.time_up"),
        )

    if map_round.mode == POINT_AND_NAME:
        _render_point_turn(map_round, step)
    else:
        _render_name_turn(map_round, step)

    _render_map(
        map_round,
        teams,
        key=f"mp_map_{game.id}_{'_'.join(map(str, step))}",
        on_click=None if map_round.pending else partial(_map_clicked, step),
        wrong_place=_checked_place(step),
    )
    st.caption(
        text(
            "map.points_left",
            count=len(map_round.hidden_points()),
            total=len(map_round.points),
        )
    )

    # Below the map, which is what the host uses most in this mode.
    if map_round.mode == POINT_AND_NAME and not map_round.pending:
        _out_button(step, text("map.out"))


def _render_point_turn(map_round: MapRound, step: tuple) -> None:
    point = map_round.point(map_round.pending)

    if point is None:
        st.caption(text("map.click_point"))
        return

    st.markdown(
        '<div class="map-reveal">'
        f'<span class="map-reveal-number">{escape(point.id)}</span>'
        f'<span class="map-reveal-name">{escape(point.name)}</span></div>',
        unsafe_allow_html=True,
    )
    st.caption(text("map.decide"))
    columns = st.columns(2)
    columns[0].button(
        text("map.right"),
        key="mp_right",
        type="primary",
        width="stretch",
        on_click=_decide,
        args=(step, True),
    )
    columns[1].button(
        text("map.wrong"),
        key="mp_wrong",
        width="stretch",
        on_click=_decide,
        args=(step, False),
    )


def _render_name_turn(map_round: MapRound, step: tuple) -> None:
    with st.form(key="mp_answer_form", clear_on_submit=True, border=False):
        columns = st.columns([0.7, 0.3], vertical_alignment="bottom")
        columns[0].text_input(
            text("map.answer"),
            key="mp_answer",
            placeholder=text("map.answer_placeholder"),
        )
        columns[1].form_submit_button(
            text("map.check"),
            type="primary",
            width="stretch",
            on_click=_check_answer,
            args=(step,),
        )

    check = _check(step)

    if check is None:
        st.caption(text("map.click_named_point"))
        _out_button(step, text("map.out"))
        return

    answer = plain(check["answer"])
    place = plain(check["place"]["name"]) if check.get("place") else ""

    if check["kind"] == "revealed":
        st.warning(text("map.check_revealed", answer=answer))
    elif check["kind"] == "near":
        same = check["place"]["name"].casefold() == check["answer"].casefold()
        key = "map.check_near" if same else "map.check_near_as"
        st.info(text(key, answer=answer, place=place, point=check["point"]))
        st.button(
            text("map.accept_near", point=check["point"]),
            key="mp_accept_near",
            type="primary",
            width="stretch",
            on_click=_accept_near,
            args=(step, check["point"]),
        )
    elif check["kind"] == "miss":
        same = check["place"]["name"].casefold() == check["answer"].casefold()
        key = "map.check_miss" if same else "map.check_miss_as"
        st.error(text(key, answer=answer, place=place))
    elif check["kind"] == "not_found":
        st.warning(text("map.check_not_found", answer=answer))
    else:
        st.warning(text("map.check_offline", answer=answer))

    _out_button(step, text("map.out_wrong"))


def _out_button(step: tuple, label: str) -> None:
    st.button(
        label,
        key="mp_out",
        width="stretch",
        on_click=_eliminate,
        args=(step,),
    )


def _render_round_result(
    state: AppState,
    game: SuddenDeathGame,
    teams: dict,
) -> None:
    map_round: MapRound = game.current_round
    ended_early = (
        text("map.ended_early")
        if map_round.hidden_points()
        else text("map.all_revealed")
    )
    render_round_ranking(map_round, teams, "map", ended_early)
    st.caption(text("map.solution"))
    _render_map(
        map_round,
        teams,
        key=f"mp_map_{game.id}_{game.current}_result",
        show_all=True,
    )

    if not game.has_next_round():
        if st.button(text("game.end_and_save"), type="primary"):
            _save(state, game)
        return

    columns = st.columns(2)
    columns[0].button(
        text("map.next_round"),
        type="primary",
        on_click=_next_round,
        args=(game.current,),
    )

    # Rounds that have not been played are not saved.
    if columns[1].button(text("game.end_and_save")):
        _save(state, game)


# The map


def _render_map(
    map_round: MapRound,
    teams: dict,
    *,
    key: str,
    on_click=None,
    show_all: bool = False,
    wrong_place: Miss | None = None,
) -> None:
    """Draw the points. A name is only sent to the browser once it is
    revealed, or with `show_all`.

    The key changes with every step, so that the map starts without a
    selection, and a point can be clicked again after a click was taken back.
    """
    named = map_round.named_point_ids()
    missed = map_round.missed_point_ids()
    hidden = []
    shown = []

    for point in map_round.points:
        if point.id == map_round.pending:
            shown.append(_label(point, PENDING_COLOR, point.name, LABEL_COLOR))
        elif point.id in named:
            team = teams.get(named[point.id])
            color = _rgb(safe_hex_color(team.color if team else ""))
            shown.append(_label(point, color, point.name, LABEL_COLOR))
        elif point.id in missed:
            shown.append(_label(point, MISSED_COLOR, point.name, MISSED_COLOR))
        elif show_all:
            shown.append(_label(point, HIDDEN_COLOR, point.name, MISSED_COLOR))
        else:
            hidden.append(
                {"id": point.id, "lat": point.lat, "lon": point.lon, "label": point.id}
            )

    misses = [*map_round.misses(), *([wrong_place] if wrong_place else [])]
    wrong = [
        {"lat": miss.lat, "lon": miss.lon, "label": miss.name, "cross": "✕"}
        for miss in misses
    ]
    # Wrong places are shown too, even if they are far away.
    lat, lon, zoom = view_for([*map_round.points, *misses])
    layers = [
        pdk.Layer(
            "ScatterplotLayer",
            hidden,
            id="hidden",
            get_position=["lon", "lat"],
            get_fill_color=HIDDEN_COLOR,
            get_line_color=WHITE,
            stroked=True,
            line_width_min_pixels=2,
            get_radius=1,
            radius_min_pixels=13,
            pickable=on_click is not None,
            auto_highlight=on_click is not None,
            highlight_color=[37, 99, 235, 255],
        ),
        _text_layer("hidden_numbers", hidden, WHITE, size=13, offset=0, outline=False),
        pdk.Layer(
            "ScatterplotLayer",
            shown,
            id="shown",
            get_position=["lon", "lat"],
            get_fill_color="color",
            get_line_color=WHITE,
            stroked=True,
            line_width_min_pixels=2,
            get_radius=1,
            radius_min_pixels=9,
        ),
        _text_layer("shown_names", shown, "label_color", size=17, offset=-20),
        # A cross, so that a wrong place never looks like a point, whatever
        # the colors of the teams.
        _text_layer(
            "wrong_crosses",
            wrong,
            WRONG_PLACE_COLOR,
            size=26,
            offset=0,
            text_field="cross",
        ),
        _text_layer("wrong_names", wrong, WRONG_PLACE_COLOR, size=15, offset=-22),
    ]
    deck = pdk.Deck(
        layers=layers,
        initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=zoom),
        map_style=geo.BASEMAP_STYLE,
        map_provider="carto",
        tooltip=False,
    )

    with st.container(key="mp_map_frame"):
        if on_click is None:
            st.pydeck_chart(deck, height=MAP_HEIGHT, key=key)
        else:
            st.pydeck_chart(
                deck,
                height=MAP_HEIGHT,
                key=key,
                on_select=on_click,
                selection_mode="single-object",
            )


def _label(point: MapPoint, color: list[int], label: str, label_color) -> dict:
    return {
        "lat": point.lat,
        "lon": point.lon,
        "label": label,
        "color": color,
        "label_color": label_color,
    }


def _text_layer(
    layer_id,
    data,
    color,
    *,
    size,
    offset,
    outline=True,
    text_field="label",
) -> pdk.Layer:
    options = {}

    if outline:
        # A white edge keeps names readable on any part of the map.
        options = {
            "font_settings": {"sdf": True},
            "outline_width": 4,
            "outline_color": WHITE,
        }

    return pdk.Layer(
        "TextLayer",
        data,
        id=layer_id,
        get_position=["lon", "lat"],
        get_text=text_field,
        get_color=color,
        get_size=size,
        get_pixel_offset=[0, offset],
        # Quoted, so that pydeck passes it on as text.
        font_family="'Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif'",
        font_weight=700,
        # "auto" collects the letters from the labels, umlauts included.
        character_set="'auto'",
        **options,
    )


def _rgb(color: str) -> list[int]:
    return [int(color[index : index + 2], 16) for index in (1, 3, 5)]


# Button callbacks. Each one gets the step it was rendered for, so that the
# second click of a double-click is ignored.


def _step(game: SuddenDeathGame) -> tuple:
    map_round: MapRound = game.current_round
    return (
        game.current,
        map_round.started,
        len(map_round.turns),
        map_round.ended,
        map_round.pending,
    )


def _change_round(step: tuple, change) -> None:
    game = st.session_state.get(GAME_KEY)

    if not isinstance(game, SuddenDeathGame) or _step(game) != step:
        return

    st.session_state[GAME_KEY] = game.with_current_round(change(game.current_round))
    st.session_state[CHECK_KEY] = None


def _check(step: tuple) -> dict | None:
    check = st.session_state.get(CHECK_KEY)

    if isinstance(check, dict) and tuple(check.get("step", ())) == step:
        return check

    return None


def _checked_place(step: tuple) -> Miss | None:
    """The wrong place that was looked up in this turn, if any."""
    check = _check(step)

    if not check or not check.get("place") or check["kind"] not in ("miss", "near"):
        return None

    place = check["place"]
    return Miss(place["name"], place["lat"], place["lon"])


def _start_round(step: tuple) -> None:
    _change_round(step, MapRound.with_start)


def _map_clicked(step: tuple) -> None:
    game = st.session_state.get(GAME_KEY)

    if not isinstance(game, SuddenDeathGame):
        return

    key = f"mp_map_{game.id}_{'_'.join(map(str, step))}"
    selection = (st.session_state.get(key) or {}).get("selection") or {}
    objects = (selection.get("objects") or {}).get("hidden") or []

    if not objects:
        return

    point_id = str(objects[0].get("id", ""))

    if game.current_round.mode == POINT_AND_NAME:
        _change_round(step, lambda map_round: map_round.with_pending(point_id))
    else:
        _change_round(step, lambda map_round: map_round.with_named_point(point_id))


def _decide(step: tuple, valid: bool) -> None:
    _change_round(step, lambda map_round: map_round.with_decision(valid))


def _check_answer(step: tuple) -> None:
    """Name any place: look for the named place among the points, and else on
    the map of the world."""
    game = st.session_state.get(GAME_KEY)
    answer = str(st.session_state.get("mp_answer") or "").strip()

    if not isinstance(game, SuddenDeathGame) or _step(game) != step or not answer:
        return

    map_round: MapRound = game.current_round
    hidden = map_round.hidden_points()
    point = find_point(hidden, answer)

    if point is not None:
        _change_round(step, lambda current: current.with_named_point(point.id))
        return

    check = {"step": list(step), "answer": answer}

    if find_point(list(map_round.points), answer) is not None:
        st.session_state[CHECK_KEY] = {**check, "kind": "revealed"}
        return

    try:
        place = geo.search_place(
            answer,
            language=current_locale(),
            bounds=search_bounds(map_round.points),
        )
    except geo.GeoServiceError:
        st.session_state[CHECK_KEY] = {**check, "kind": "offline"}
        return

    if place is None:
        st.session_state[CHECK_KEY] = {**check, "kind": "not_found"}
        return

    check["place"] = {"name": place.name, "lat": place.lat, "lon": place.lon}
    near = near_point(
        list(map_round.points),
        place.lat,
        place.lon,
        all_points=map_round.points,
    )

    if near is None:
        st.session_state[CHECK_KEY] = {**check, "kind": "miss"}
    elif near in hidden:
        st.session_state[CHECK_KEY] = {**check, "kind": "near", "point": near.id}
    else:
        st.session_state[CHECK_KEY] = {**check, "kind": "revealed"}


def _accept_near(step: tuple, point_id: str) -> None:
    _change_round(step, lambda map_round: map_round.with_named_point(point_id))


def _eliminate(step: tuple) -> None:
    """Out. A wrong place that was looked up is drawn on the map."""
    miss = _checked_place(step)
    _change_round(step, lambda map_round: map_round.with_elimination(miss))


def _end_round(step: tuple) -> None:
    _change_round(step, MapRound.with_end)


def _undo(step: tuple) -> None:
    _change_round(step, MapRound.without_last_turn)


def _next_round(current: int) -> None:
    game = st.session_state.get(GAME_KEY)

    if isinstance(game, SuddenDeathGame) and game.current == current:
        st.session_state[GAME_KEY] = game.with_next_round()
        st.session_state[CHECK_KEY] = None


def _abandon() -> None:
    # Not deleted: a deleted draft would be restored from its copy.
    st.session_state[GAME_KEY] = None
    st.session_state[CLOCK_KEY] = None
    st.session_state[CHECK_KEY] = None


def _save(state: AppState, game: SuddenDeathGame) -> None:
    save_sudden_death_game(
        state,
        game,
        mode="map_points",
        default_name=text("map.default_name"),
        details_key="map_points_rounds",
        round_name=lambda index: game.rounds[index].name
        or text("game.round_label", number=index + 1),
    )
