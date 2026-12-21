"""Rules of Name the Map Point, without any user interface.

A map shows numbered points without their names. The teams take turns, as in
every sudden-death game, and a round has one of two modes:

- Point and name: the team picks a hidden point and names it. The host clicks
  the point, then reveals its name and decides. A wrong answer puts the team
  out, and the point stays revealed, so nobody can name it any more.
- Name any place: the team names a place that is still hidden. A right answer
  reveals its point. A wrong answer puts the team out, and the place that was
  named can be drawn where it really is. A place close to a hidden point is
  revealed and decided as in "point and name".

The round ends when one team is left, when all points are revealed, or when
the host ends it.
"""

from __future__ import annotations

import csv
import io
import math
import random
import re
import unicodedata
from dataclasses import dataclass, replace
from typing import Any

from game_night.higher_lower import parse_number
from game_night.sudden_death import (
    EliminationRound,
    RoundSpec,
    SuddenDeathGame,
    start_game as start_elimination_game,
)


POINT_AND_NAME = "point"
NAME_ANY = "name"
MODES = (POINT_AND_NAME, NAME_ANY)

# A place that is named, but not found among the points, may still be meant
# as one of them: "Cologne" for "Köln". It is if it lies this close: a bit
# more on a large map, but never so far that a neighbouring town counts.
NEAR_KM = 15
NEAR_SHARE_OF_MAP = 0.01
NEAR_MAX_KM = 40


class PointListError(ValueError):
    """A line of a point list cannot be read."""

    def __init__(
        self,
        message_key: str,
        line_number: int,
        message_params: dict[str, object] | None = None,
    ) -> None:
        self.message_key = message_key
        self.line_number = line_number
        self.message_params = message_params or {}
        super().__init__(message_key)


@dataclass(frozen=True)
class PlaceRow:
    """A line of a point list. Without coordinates, they are looked up."""

    line_number: int
    name: str
    lat: float | None = None
    lon: float | None = None

    @property
    def has_position(self) -> bool:
        return self.lat is not None and self.lon is not None


@dataclass(frozen=True)
class PointList:
    rows: list[PlaceRow]
    # The header of the name column, such as "Capitals". Empty without a
    # header row.
    title: str = ""


@dataclass(frozen=True)
class MapPoint:
    # The number shown on the map.
    id: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Miss:
    """A place that was named, but is not one of the hidden points."""

    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Reveal:
    """What a turn showed on the map."""

    # The index of the turn in the round.
    turn: int
    point_id: str = ""
    miss: Miss | None = None


@dataclass(frozen=True)
class MapRound:
    name: str
    mode: str
    points: tuple[MapPoint, ...]
    elimination: EliminationRound
    reveals: tuple[Reveal, ...] = ()
    # The point the current team picked, before the host decides.
    pending: str = ""
    # Whether the name of the picked point is shown. Until then, the host can
    # still pick another point, for example after a misclick.
    shown: bool = False

    # The parts every sudden-death round has.

    @property
    def team_order(self) -> tuple[str, ...]:
        return self.elimination.team_order

    @property
    def turn_seconds(self) -> int:
        return self.elimination.turn_seconds

    @property
    def turns(self):
        return self.elimination.turns

    @property
    def started(self) -> bool:
        return self.elimination.started

    @property
    def ended(self) -> bool:
        return self.elimination.ended

    def active_team_ids(self) -> list[str]:
        return self.elimination.active_team_ids()

    def eliminated_team_ids(self) -> list[str]:
        return self.elimination.eliminated_team_ids()

    def ranking(self) -> dict[str, int]:
        return self.elimination.ranking()

    def is_finished(self) -> bool:
        if self.elimination.is_finished():
            return True

        return self.started and not self.pending and not self.hidden_points()

    def current_team_id(self) -> str | None:
        if self.is_finished():
            return None

        return self.elimination.current_team_id()

    # The map.

    def point(self, point_id: str) -> MapPoint | None:
        return next((point for point in self.points if point.id == point_id), None)

    def named_point_ids(self) -> dict[str, str]:
        """The points that were named right, with the team that named them."""
        return {
            reveal.point_id: self.turns[reveal.turn].team_id
            for reveal in self.reveals
            if reveal.point_id and self.turns[reveal.turn].valid
        }

    def missed_point_ids(self) -> set[str]:
        """The points that were revealed by a wrong answer."""
        return {
            reveal.point_id
            for reveal in self.reveals
            if reveal.point_id and not self.turns[reveal.turn].valid
        }

    def hidden_points(self) -> list[MapPoint]:
        """The points that can still be named."""
        revealed = {reveal.point_id for reveal in self.reveals}
        return [
            point
            for point in self.points
            if point.id not in revealed and point.id != self.pending
        ]

    def misses(self) -> list[Miss]:
        return [reveal.miss for reveal in self.reveals if reveal.miss]

    # Changes. Each one returns the round unchanged if it does not fit.

    def with_start(self) -> "MapRound":
        return replace(self, elimination=self.elimination.with_start())

    def with_pending(self, point_id: str, *, shown: bool = False) -> "MapRound":
        """The current team picked a hidden point. Another point can be picked
        until its name is shown."""
        if (
            self.shown
            or self.current_team_id() is None
            or not (self._is_hidden(point_id) or point_id == self.pending)
        ):
            return self

        return replace(self, pending=point_id, shown=shown)

    def with_shown(self) -> "MapRound":
        """Reveal the name of the picked point."""
        if not self.pending or self.current_team_id() is None:
            return self

        return replace(self, shown=True)

    def with_decision(self, valid: bool) -> "MapRound":
        """The host decides about the picked point, once its name is shown."""
        if not self.shown or self.current_team_id() is None:
            return self

        return self._with_turn(valid, Reveal(len(self.turns), self.pending))

    def with_named_point(self, point_id: str) -> "MapRound":
        """Name any place: the current team named this hidden point."""
        if (
            self.mode != NAME_ANY
            or self.current_team_id() is None
            or not self._is_hidden(point_id)
        ):
            return self

        return self._with_turn(True, Reveal(len(self.turns), point_id))

    def with_elimination(self, miss: Miss | None = None) -> "MapRound":
        """The current team is out without naming a point, for example
        because the time is up. A point that was picked, but not revealed,
        stays hidden. A wrong place can be drawn on the map."""
        if self.shown or self.current_team_id() is None:
            return self

        if miss is None:
            return self._with_turn(False, None)

        return self._with_turn(False, Reveal(len(self.turns), miss=miss))

    def with_end(self) -> "MapRound":
        """The host ends the round. A picked point is hidden again, unless
        its name was shown: then the host has to decide first."""
        if not self.started or self.shown:
            return self

        return replace(
            self,
            elimination=self.elimination.with_end(),
            pending="",
            shown=False,
        )

    def without_last_turn(self) -> "MapRound":
        """Take back the last click: a picked point, ending the round, or else
        the last turn. A name that was shown cannot be hidden again: everybody
        has seen it, so the host has to decide first."""
        if self.shown:
            return self

        if self.pending:
            return replace(self, pending="", shown=False)

        elimination = self.elimination.without_last_turn()
        reveals = tuple(
            reveal for reveal in self.reveals if reveal.turn < len(elimination.turns)
        )
        return replace(self, elimination=elimination, reveals=reveals)

    def _is_hidden(self, point_id: str) -> bool:
        return any(point.id == point_id for point in self.hidden_points())

    def _with_turn(self, valid: bool, reveal: Reveal | None) -> "MapRound":
        if valid:
            elimination = self.elimination.with_answer()
        else:
            elimination = self.elimination.with_elimination()

        if elimination is self.elimination:
            return self

        reveals = self.reveals if reveal is None else (*self.reveals, reveal)
        return replace(
            self,
            elimination=elimination,
            reveals=reveals,
            pending="",
            shown=False,
        )

    def to_dict(self) -> dict[str, Any]:
        reveals = {reveal.turn: reveal for reveal in self.reveals}
        turns = []

        for index, turn in enumerate(self.turns):
            entry: dict[str, Any] = {"team_id": turn.team_id, "valid": turn.valid}
            reveal = reveals.get(index)

            if reveal and reveal.point_id:
                entry["point"] = reveal.point_id

            if reveal and reveal.miss:
                entry["miss"] = {
                    "name": reveal.miss.name,
                    "lat": reveal.miss.lat,
                    "lon": reveal.miss.lon,
                }

            turns.append(entry)

        return {
            "name": self.name,
            "mode": self.mode,
            "team_order": list(self.team_order),
            "turn_seconds": self.turn_seconds,
            "points": [
                {"id": point.id, "name": point.name, "lat": point.lat, "lon": point.lon}
                for point in self.points
            ],
            "turns": turns,
            "ended": self.ended,
            "ranking": self.ranking(),
        }


@dataclass(frozen=True)
class MapRoundSpec:
    """A round as entered by the host, before the game starts."""

    name: str
    mode: str
    points: tuple[MapPoint, ...]
    turn_seconds: int = 0


def start_game(
    name: str,
    team_order: list[str],
    specs: list[MapRoundSpec],
    *,
    shuffle_teams: bool,
    rng: random.Random | None = None,
) -> SuddenDeathGame:
    """Random team orders differ per round."""
    game = start_elimination_game(
        name,
        team_order,
        [RoundSpec(spec.name, spec.turn_seconds) for spec in specs],
        shuffle_teams=shuffle_teams,
        rng=rng,
    )
    rounds = tuple(
        MapRound(
            name=spec.name,
            mode=spec.mode if spec.mode in MODES else POINT_AND_NAME,
            points=spec.points,
            elimination=elimination,
        )
        for spec, elimination in zip(specs, game.rounds)
    )
    return replace(game, rounds=rounds)


# Point lists


def parse_point_list(text: str) -> PointList:
    """Read a place per line, as saved by a spreadsheet.

    A line has the name, latitude and longitude, or only the name. Then the
    position is looked up. The columns are separated by tabs or semicolons,
    whichever the file uses, or by commas if the file has neither and its
    positions use decimal points. A first row whose latitude and longitude have
    no digits is taken for a header, and so is a first row with a single word
    such as "Cities".
    """
    delimiter = _delimiter(text)
    rows = []
    title = ""
    seen_row = False
    # The ways to write each name so far, with its line.
    names: list[tuple[set[str], int]] = []

    for line_number, line in enumerate(text.splitlines(), start=1):
        row = next(csv.reader([line], delimiter=delimiter), [])
        fields = [cell.strip() for cell in row]

        # Spreadsheets add empty columns, for example `Berlin;;`.
        while fields and not fields[-1]:
            fields.pop()

        if not fields:
            continue

        is_first_row = not seen_row
        seen_row = True

        if len(fields) not in (1, 3):
            raise PointListError(
                "map.error_columns",
                line_number,
                {"count": len(fields)},
            )

        name = fields[0]

        if len(fields) == 1:
            if is_first_row and name.casefold() in HEADER_WORDS:
                title = name
                continue

            place = PlaceRow(line_number, name)
        else:
            raw_lat, raw_lon = fields[1], fields[2]

            if is_first_row and not re.search(r"[0-9]", raw_lat + raw_lon):
                title = name
                continue

            place = PlaceRow(
                line_number,
                name,
                _coordinate(raw_lat, "lat", line_number),
                _coordinate(raw_lon, "lon", line_number),
            )

        keys = name_keys(name)

        # A name needs a letter or a digit, so that it can be typed.
        if not any(keys):
            raise PointListError("map.error_name", line_number)

        same = next((line for other, line in names if other & keys), None)

        # Only line numbers are named: the screen may be shared.
        if same is not None:
            raise PointListError(
                "map.error_duplicate",
                line_number,
                {"line": same},
            )

        names.append((keys, line_number))
        rows.append(place)

    return PointList(rows, title)


# A first row with a single one of these words is a header.
HEADER_WORDS = {
    "name", "names", "place", "places", "city", "cities", "capital",
    "capitals", "country", "countries", "location", "locations",
    "ort", "orte", "stadt", "städte", "staedte", "hauptstadt",
    "hauptstädte", "hauptstaedte", "land", "länder", "laender",
}
LIMITS = {"lat": 90, "lon": 180}


def _delimiter(text: str) -> str:
    if "\t" in text:
        return "\t"

    if ";" in text or "," not in text:
        return ";"

    # Commas only, as English spreadsheets save CSV files: the positions then
    # use decimal points, as in `Berlin,52.52,13.40` or `"Washington, D.C.",
    # 38.9,-77.0`. Empty position columns count too: `Berlin,,`.
    number = r"\s*[+\-\u2212\u2013]?\d+(\.\d+)?\s*"
    name = r'(?:\s*"[^"]*"\s*|[^,"]*)'
    lines = [line for line in text.splitlines() if line.strip()]

    if any(
        re.fullmatch(rf"{name},({number})?,({number})?,*", line) for line in lines
    ):
        return ","

    return ";"


def _coordinate(raw: str, axis: str, line_number: int) -> float:
    # Wikipedia and word processors write a minus sign or a dash.
    cleaned = raw.replace("\u2212", "-").replace("\u2013", "-")

    try:
        value = float(parse_number(cleaned))
    except ValueError:
        raise PointListError(
            "map.error_number",
            line_number,
            {"value": raw},
        ) from None

    if not -LIMITS[axis] <= value <= LIMITS[axis]:
        raise PointListError(f"map.error_{axis}_range", line_number, {"value": raw})

    return value


def number_points(places: list[tuple[str, float, float]]) -> tuple[MapPoint, ...]:
    """Number the places from north to south, so that the numbers do not give
    away the order of the file."""
    ordered = sorted(places, key=lambda place: (-place[1], place[2], place[0]))
    return tuple(
        MapPoint(str(number), name, lat, lon)
        for number, (name, lat, lon) in enumerate(ordered, start=1)
    )


def points_to_text(points: tuple[MapPoint, ...], header: tuple[str, str, str]) -> str:
    """A point list with positions, so that nothing has to be looked up the
    next time. The first header is the category of the round."""
    output = io.StringIO()
    # Quotes names that contain a semicolon.
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow([_one_line(title) for title in header])
    writer.writerows(
        (_one_line(point.name), f"{point.lat:.5f}", f"{point.lon:.5f}")
        for point in points
    )
    return output.getvalue()


def _one_line(value: str) -> str:
    """Without tabs and line breaks, which would be taken for columns or rows."""
    return " ".join(value.split())


# Answers


# Letters that Unicode does not take apart into a letter and an accent.
PLAIN_LETTERS = str.maketrans(
    {
        "ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ł": "l", "đ": "d",
        "ð": "d", "þ": "th", "ı": "i", "ħ": "h",
        # Marks such as in Nukuʻalofa, which Unicode takes for letters.
        **{chr(code): "" for code in range(0x2B9, 0x2C0)},
    }
)
SPELLED_LETTERS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ø": "oe"})


def name_keys(name: str) -> set[str]:
    """Ways to write a name, so that case, accents, spaces and dashes do not
    matter. Letters such as ä, ø or å may be spelled out (`ae`, `oe`, `aa`) or
    written as plain letters."""
    # Some files store an umlaut as a letter and separate dots.
    folded = unicodedata.normalize("NFC", name.casefold())
    spelled = folded.translate(SPELLED_LETTERS)
    return {
        _letters_only(folded),
        _letters_only(spelled),
        _letters_only(spelled.replace("å", "aa")),
    }


def _letters_only(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.translate(PLAIN_LETTERS))
    return "".join(
        char for char in decomposed if char.isalnum() and not unicodedata.combining(char)
    )


def find_point(points: list[MapPoint], answer: str) -> MapPoint | None:
    keys = name_keys(answer)

    if not any(keys):
        return None

    return next((point for point in points if keys & name_keys(point.name)), None)


def distance_km(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    lat_a, lon_a, lat_b, lon_b = map(math.radians, (lat_a, lon_a, lat_b, lon_b))
    a = (
        math.sin((lat_b - lat_a) / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin((lon_b - lon_a) / 2) ** 2
    )
    return 2 * 6371 * math.asin(min(1, math.sqrt(a)))


def near_point(points: tuple[MapPoint, ...], lat: float, lon: float) -> MapPoint | None:
    """The point this position may be meant for, if one is close enough. How
    close depends on the size of the map. All points are looked at, so that a
    place close to a revealed point is not taken for a hidden neighbour."""
    if not points:
        return None

    nearest = min(points, key=lambda point: distance_km(point.lat, point.lon, lat, lon))
    limit = min(
        max(NEAR_KM, NEAR_SHARE_OF_MAP * _map_size_km(points)),
        NEAR_MAX_KM,
    )

    if distance_km(nearest.lat, nearest.lon, lat, lon) <= limit:
        return nearest

    return None


def _map_size_km(points: tuple[MapPoint, ...]) -> float:
    south, west, north, east = bounds(points)
    return distance_km(south, west, north, east)


# Map view

# Width and height of the map in pixels, as long as the real ones are not
# known.
DEFAULT_MAP_SIZE = (700, 420)
# The width of the whole world at zoom 0, in pixels.
WORLD_PIXELS = 512


def meridian_shift(points) -> float | None:
    """For points on both sides of the 180th meridian that belong together,
    such as Fiji and Samoa: how to draw them next to each other, see
    `map_lon`. None for all other maps, also for a map of the whole world.

    Western longitudes are first moved east of 180. If the middle of the
    points is then east of 180 too, everything is moved back by 360, because
    the map keeps its centre between -180 and 180.
    """
    lons = [point.lon for point in points]
    shifted = [lon + 360 if lon < 0 else lon for lon in lons]

    if not max(shifted) - min(shifted) <= 180 < max(lons) - min(lons):
        return None

    return -360.0 if (min(shifted) + max(shifted)) / 2 > 180 else 0.0


def map_lon(lon: float, shift: float | None) -> float:
    """The longitude to draw, see `meridian_shift`."""
    if shift is None:
        return lon

    return (lon + 360 if lon < 0 else lon) + shift


def bounds(points) -> tuple[float, float, float, float]:
    """South, west, north and east of the points, as drawn: across the 180th
    meridian, west or east lie beyond 180."""
    shift = meridian_shift(points)
    lats = [point.lat for point in points]
    lons = [map_lon(point.lon, shift) for point in points]
    return min(lats), min(lons), max(lats), max(lons)


def view_for(
    points,
    size: tuple[int, int] = DEFAULT_MAP_SIZE,
) -> tuple[float, float, float]:
    """Latitude, longitude and zoom that show all points, with some room."""
    south, west, north, east = bounds(points)
    return fit_view([south, north], [west, east], size)


def nearest_copy(lon: float, center: float) -> float:
    """The longitude, moved by whole turns of 360, that is closest to the
    centre: a wrong place is drawn next to the points, not a world away."""
    return lon + 360 * round((center - lon) / 360)


@dataclass(frozen=True)
class Layout:
    """Where to draw the points and wrong places, and the view on them. All
    longitudes fit to the view, also across the 180th meridian."""

    point_lons: dict[str, float]
    miss_lons: list[float]
    view: tuple[float, float, float]


def layout(
    points,
    misses: list[Miss],
    wrong_place: Miss | None,
    size: tuple[int, int] = DEFAULT_MAP_SIZE,
) -> Layout:
    """The view fits the points, and the wrong place that was just named, if
    any. Earlier wrong places are drawn, but do not move the view. Every
    wrong place is drawn on the side of the world next to the points."""
    shift = meridian_shift(points)
    point_lons = {point.id: map_lon(point.lon, shift) for point in points}
    middle = (min(point_lons.values()) + max(point_lons.values())) / 2
    all_misses = [*misses, *([wrong_place] if wrong_place else [])]
    miss_lons = [nearest_copy(miss.lon, middle) for miss in all_misses]
    lats = [point.lat for point in points]
    lons = list(point_lons.values())

    if wrong_place is not None:
        lats.append(wrong_place.lat)
        lons.append(miss_lons[-1])

    lat, lon, zoom = fit_view(lats, lons, size)
    # The map keeps its centre between -180 and 180: everything drawn moves
    # with it.
    turn = -360 if lon > 180 else 360 if lon < -180 else 0
    return Layout(
        {point_id: value + turn for point_id, value in point_lons.items()},
        [value + turn for value in miss_lons],
        (lat, lon + turn, zoom),
    )


def fit_view(
    lats: list[float],
    lons: list[float],
    size: tuple[int, int] = DEFAULT_MAP_SIZE,
) -> tuple[float, float, float]:
    """Latitude, longitude and zoom at which these positions, as drawn, fill
    a map of this size. The longitude may lie beyond 180; the caller keeps the
    centre in range."""
    west, east = min(lons), max(lons)
    top, bottom = mercator_y(max(lats)), mercator_y(min(lats))
    # Room at the edges for the names, which are wider than the points.
    width = max(size[0] * 0.8 - 40, 100)
    height = max(size[1] * 0.86 - 40, 100)
    zoom = min(
        math.log2(width / WORLD_PIXELS / max((east - west) / 360, 1e-6)),
        math.log2(height / WORLD_PIXELS / max(bottom - top, 1e-6)),
    )
    middle = (top + bottom) / 2
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * middle))))
    return lat, (west + east) / 2, round(min(max(zoom, 0.0), 12.0), 2)


def mercator_y(lat: float) -> float:
    """The height on a web map, from 0 at the top to 1 at the bottom. The
    poles are not on it."""
    radians = math.radians(min(max(lat, -85.0), 85.0))
    return (1 - math.asinh(math.tan(radians)) / math.pi) / 2


def search_bounds(points) -> tuple[float, float, float, float] | None:
    """The area in which a named place is searched first: the map, and as
    much again around it. None across the 180th meridian."""
    if meridian_shift(points) is not None:
        return None

    south, west, north, east = bounds(points)

    lat_room = max((north - south) / 2, 1)
    lon_room = max((east - west) / 2, 1)
    return (
        max(south - lat_room, -90),
        max(west - lon_room, -180),
        min(north + lat_room, 90),
        min(east + lon_room, 180),
    )
