"""Running games as JSON, so that they can be continued later.

A snapshot holds everything about a game, unlike `to_dict` of a round, which
is the shorter form for the game history.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, fields, is_dataclass
from functools import lru_cache
from typing import Any, get_args, get_origin, get_type_hints

from game_night.higher_lower import Guess, HigherLowerGame, Item, Number, SetRound
from game_night.map_points import MapPoint, MapRound, Miss, Reveal
from game_night.sudden_death import EliminationRound, SuddenDeathGame, Turn


RunningGame = HigherLowerGame | SuddenDeathGame


class SnapshotError(ValueError):
    """A snapshot does not describe a game that can be continued."""


def game_to_snapshot(game: RunningGame) -> dict[str, Any]:
    return asdict(game)


def game_from_snapshot(mode: str, data: Any) -> RunningGame:
    try:
        game = _LOADERS[mode](data)
        _check(game)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        raise SnapshotError(mode) from error

    return game


def _check(game: RunningGame) -> None:
    """Fail now rather than in the middle of the game."""
    _check_types(game)

    if not game.id or not 0 <= game.current < len(game.rounds):
        raise ValueError("no current round")

    for game_round in game.rounds:
        if set(game_round.team_order) != set(game.team_ids):
            raise ValueError("other teams")

        game_round.ranking()
        game_round.is_finished()

        if isinstance(game_round, MapRound):
            _check_map(game_round)


def _check_types(value: Any) -> None:
    """Dataclasses accept any type, for example a text as the value of a word."""
    for name, hint in _field_types(type(value)):
        _check_type(getattr(value, name), hint)


def _check_type(value: Any, hint: Any) -> None:
    if get_origin(hint) is tuple:
        for item in value:
            _check_type(item, get_args(hint)[0])
    elif is_dataclass(value):
        _check_types(value)
    elif hint in (float, Number):
        if type(value) not in (int, float):
            raise TypeError("not a number")
    elif hint in (bool, int, str) and type(value) is not hint:
        raise TypeError(f"not of type {hint.__name__}")


@lru_cache
def _field_types(cls: type) -> tuple[tuple[str, Any], ...]:
    hints = get_type_hints(cls)
    return tuple((field.name, hints[field.name]) for field in fields(cls))


def _check_map(map_round: MapRound) -> None:
    ids = {reveal.point_id for reveal in map_round.reveals} | {map_round.pending}

    if not map_round.points or any(id and not map_round.point(id) for id in ids):
        raise ValueError("unknown point")

    map_round.named_point_ids()


def _higher_lower_game(data: dict[str, Any]) -> HigherLowerGame:
    return HigherLowerGame(
        **{
            **data,
            "team_ids": tuple(data["team_ids"]),
            "rounds": tuple(_set_round(item) for item in data["rounds"]),
        }
    )


def _set_round(data: dict[str, Any]) -> SetRound:
    return SetRound(
        **{
            **data,
            "items": tuple(Item(**item) for item in data["items"]),
            "team_order": tuple(data["team_order"]),
            "guesses": tuple(Guess(**guess) for guess in data["guesses"]),
        }
    )


def _sudden_death_game(
    data: dict[str, Any],
    load_round: Callable[[dict[str, Any]], Any],
) -> SuddenDeathGame:
    return SuddenDeathGame(
        **{
            **data,
            "team_ids": tuple(data["team_ids"]),
            "rounds": tuple(load_round(item) for item in data["rounds"]),
        }
    )


def _elimination_round(data: dict[str, Any]) -> EliminationRound:
    return EliminationRound(
        **{
            **data,
            "team_order": tuple(data["team_order"]),
            "letters": tuple(data["letters"]),
            "turns": tuple(Turn(**turn) for turn in data["turns"]),
        }
    )


def _map_round(data: dict[str, Any]) -> MapRound:
    return MapRound(
        **{
            **data,
            "points": tuple(MapPoint(**point) for point in data["points"]),
            "elimination": _elimination_round(data["elimination"]),
            "reveals": tuple(_reveal(reveal) for reveal in data["reveals"]),
        }
    )


def _reveal(data: dict[str, Any]) -> Reveal:
    miss = data["miss"]
    return Reveal(**{**data, "miss": Miss(**miss) if miss else None})


_LOADERS: dict[str, Callable[[Any], RunningGame]] = {
    "higher_lower": _higher_lower_game,
    "name_one_more": lambda data: _sudden_death_game(data, _elimination_round),
    "map_points": lambda data: _sudden_death_game(data, _map_round),
}
# The games that are played live in the app, by their mode.
RUNNING_MODES = tuple(_LOADERS)
