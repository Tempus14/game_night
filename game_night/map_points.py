"""Rules of Name the Map Point, without any user interface.

A map shows numbered points without their names. The teams take turns, as in
every sudden-death game, and a round has one of two modes:

- Point and name: the team picks a hidden point and names it. The host clicks
  the point, its name is revealed, and the host decides. A wrong answer puts
  the team out, and the point stays revealed, so nobody can name it any more.
- Name any place: the team names a place that is still hidden. A right answer
  reveals its point. A wrong answer puts the team out, and the place that was
  named can be drawn where it really is.

The round ends when one team is left, when all points are revealed, or when
the host ends it.
"""

from __future__ import annotations

import csv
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

# A place that is named, but not found among the hidden points, may still be
# meant as one of them: "Cologne" for "Köln". It is if it lies this close, or
# closer on a large map.
NEAR_KM = 15
NEAR_SHARE_OF_MAP = 0.03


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
    # In the mode "point and name": the point the current team picked. Its
    # name is shown while the host decides.
    pending: str = ""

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

    def with_pending(self, point_id: str) -> "MapRound":
        """Point and name: the current team picked a hidden point."""
        if (
            self.mode != POINT_AND_NAME
            or self.pending
            or self.current_team_id() is None
            or not self._is_hidden(point_id)
        ):
            return self

        return replace(self, pending=point_id)

    def with_decision(self, valid: bool) -> "MapRound":
        """Point and name: the host decides about the picked point."""
        if not self.pending or self.current_team_id() is None:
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
        """The current team is out without picking a point, for example
        because the time is up. A wrong place can be drawn on the map."""
        if self.pending or self.current_team_id() is None:
            return self

        if miss is None:
            return self._with_turn(False, None)

        return self._with_turn(False, Reveal(len(self.turns), miss=miss))

    def with_end(self) -> "MapRound":
        """The host ends the round. A picked point is hidden again."""
        if not self.started:
            return self

        return replace(self, elimination=self.elimination.with_end(), pending="")

    def without_last_turn(self) -> "MapRound":
        """Take back the last click: a picked point, ending the round, or else
        the last turn."""
        if self.pending:
            return replace(self, pending="")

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
        return replace(self, elimination=elimination, reveals=reveals, pending="")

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
    whichever the file uses. A first row with three columns whose latitude
    does not start with a digit is taken for a header.
    """
    delimiter = "\t" if "\t" in text else ";"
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
            place = PlaceRow(line_number, name)
        else:
            raw_lat, raw_lon = fields[1], fields[2]

            if is_first_row and not re.match(r"[+-]?[0-9]", raw_lat):
                title = name
                continue

            place = PlaceRow(
                line_number,
                name,
                _coordinate(raw_lat, 90, line_number),
                _coordinate(raw_lon, 180, line_number),
            )

        if not name:
            raise PointListError("map.error_name", line_number)

        keys = name_keys(name)
        same = next((line for other, line in names if other & keys), None)

        if same is not None:
            raise PointListError(
                "map.error_duplicate",
                line_number,
                {"name": name, "line": same},
            )

        names.append((keys, line_number))
        rows.append(place)

    return PointList(rows, title)


def _coordinate(raw: str, limit: int, line_number: int) -> float:
    try:
        value = float(parse_number(raw))
    except ValueError:
        raise PointListError(
            "map.error_number",
            line_number,
            {"value": raw},
        ) from None

    if not -limit <= value <= limit:
        raise PointListError(
            "map.error_range",
            line_number,
            {"value": raw, "limit": limit},
        )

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
    next time."""
    lines = [";".join(header)]
    lines.extend(f"{point.name};{point.lat:.5f};{point.lon:.5f}" for point in points)
    return "\n".join(lines) + "\n"


# Answers


def name_keys(name: str) -> set[str]:
    """Ways to write a name, so that case, accents, spaces and dashes do not
    matter. Umlauts may be written as `ae` or without dots."""
    folded = name.casefold().replace("ß", "ss")
    spelled = folded.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return {_letters_only(folded), _letters_only(spelled)}


def _letters_only(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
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


def near_point(
    points: list[MapPoint],
    lat: float,
    lon: float,
    *,
    all_points: tuple[MapPoint, ...],
) -> MapPoint | None:
    """The point this position may be meant for, if one is close enough. How
    close depends on the size of the whole map."""
    if not points:
        return None

    nearest = min(points, key=lambda point: distance_km(point.lat, point.lon, lat, lon))
    limit = max(NEAR_KM, NEAR_SHARE_OF_MAP * _map_size_km(all_points))

    if distance_km(nearest.lat, nearest.lon, lat, lon) <= limit:
        return nearest

    return None


def _map_size_km(points: tuple[MapPoint, ...]) -> float:
    south, west, north, east = bounds(points)
    return distance_km(south, west, north, east)


# Map view


def bounds(points) -> tuple[float, float, float, float]:
    """South, west, north and east of the points."""
    lats = [point.lat for point in points]
    lons = [point.lon for point in points]
    return min(lats), min(lons), max(lats), max(lons)


def view_for(points) -> tuple[float, float, float]:
    """Latitude, longitude and zoom that show all points, with some room."""
    south, west, north, east = bounds(points)
    lat = (south + north) / 2
    lon = (west + east) / 2
    # Web maps stretch the north-south direction away from the equator.
    stretch = 1 / max(math.cos(math.radians(lat)), 0.2)
    span = max(east - west, (north - south) * stretch * 1.6, 0.05)
    zoom = math.log2(360 / span) - 0.6
    return lat, lon, round(min(max(zoom, 1.0), 12.0), 2)


def search_bounds(points) -> tuple[float, float, float, float]:
    """The area in which a named place is searched first: the map, and as
    much again around it."""
    south, west, north, east = bounds(points)
    lat_room = max((north - south) / 2, 1)
    lon_room = max((east - west) / 2, 1)
    return (
        max(south - lat_room, -90),
        max(west - lon_room, -180),
        min(north + lat_room, 90),
        min(east + lon_room, 180),
    )
