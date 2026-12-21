"""Rules of sudden-death games, without any user interface.

The teams take turns in a fixed order. In each turn the host decides whether
the team gave a valid answer or is out. Teams are ranked by the order in which
they were eliminated, and the last team that is still in wins the round.

Optionally, each answer uses up one letter: a letter that has been used cannot
be used again in the same round.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from typing import Any

from game_night.models import new_id


LETTERS = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ")


@dataclass(frozen=True)
class Turn:
    team_id: str
    # False if the team is out.
    valid: bool
    # The letter the answer used up, in a round with letters.
    letter: str = ""


@dataclass(frozen=True)
class EliminationRound:
    """One round, played until one team is left or the host ends it."""

    name: str
    team_order: tuple[str, ...]
    # The time a team has for its answer. 0 means no time limit.
    turn_seconds: int = 0
    # The letters that can be used, or empty for a round without letters.
    letters: tuple[str, ...] = ()
    turns: tuple[Turn, ...] = ()
    # The round is shown before it starts, so that the host can name the
    # category before the first turn and its timer begin.
    started: bool = False
    # The host ended the round with more than one team still in.
    ended: bool = False

    def active_team_ids(self) -> list[str]:
        return _replay(self)[0]

    def eliminated_team_ids(self) -> list[str]:
        """Eliminated teams, in the order they were eliminated."""
        return [turn.team_id for turn in self.turns if not turn.valid]

    def used_letters(self) -> list[str]:
        return [turn.letter for turn in self.turns if turn.letter]

    def free_letters(self) -> list[str]:
        used = set(self.used_letters())
        return [letter for letter in self.letters if letter not in used]

    def is_finished(self) -> bool:
        return self.ended or len(self.active_team_ids()) <= 1

    def current_team_id(self) -> str | None:
        if not self.started or self.is_finished():
            return None

        active, position = _replay(self)
        return active[position]

    def ranking(self) -> dict[str, int]:
        """Rank the teams. Teams that are still in share the first place."""
        ranking = {team_id: 1 for team_id in self.active_team_ids()}
        rank = len(self.team_order)

        for team_id in self.eliminated_team_ids():
            ranking[team_id] = rank
            rank -= 1

        return ranking

    def with_start(self, name: str | None = None) -> "EliminationRound":
        if self.started:
            return self

        return replace(
            self,
            name=self.name if name is None else name,
            started=True,
        )

    def with_answer(self, letter: str = "") -> "EliminationRound":
        """The current team gave a valid answer.

        In a round with letters, the answer has to use up a free letter.
        """
        team_id = self.current_team_id()

        if team_id is None:
            return self

        if bool(self.letters) != bool(letter):
            return self

        if letter and letter not in self.free_letters():
            return self

        return replace(
            self,
            turns=(*self.turns, Turn(team_id, True, letter)),
        )

    def with_elimination(self) -> "EliminationRound":
        team_id = self.current_team_id()

        if team_id is None:
            return self

        return replace(self, turns=(*self.turns, Turn(team_id, False)))

    def with_end(self) -> "EliminationRound":
        if not self.started:
            return self

        return replace(self, ended=True)

    def without_last_turn(self) -> "EliminationRound":
        """Take back the last click: ending the round, or else the last
        turn."""
        if self.ended:
            return replace(self, ended=False)

        return replace(self, turns=self.turns[:-1])

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "team_order": list(self.team_order),
            "turn_seconds": self.turn_seconds,
            "letters": "".join(self.letters),
            "turns": [
                {
                    "team_id": turn.team_id,
                    "valid": turn.valid,
                    **({"letter": turn.letter} if turn.letter else {}),
                }
                for turn in self.turns
            ],
            "ended": self.ended,
            "ranking": self.ranking(),
        }


@dataclass(frozen=True)
class RoundSpec:
    """A round as entered by the host, before the game starts."""

    name: str
    turn_seconds: int = 0
    with_letters: bool = False


@dataclass(frozen=True)
class SuddenDeathGame:
    name: str
    team_ids: tuple[str, ...]
    # Elimination rounds, or rounds of a game built on them, such as
    # `map_points.MapRound`.
    rounds: tuple[EliminationRound, ...]
    current: int = 0
    order_mode: str = "leaderboard"
    # Tells games apart, so that a new game does not take over what the user
    # interface kept for an abandoned one.
    id: str = ""

    @property
    def current_round(self) -> EliminationRound:
        return self.rounds[self.current]

    def has_next_round(self) -> bool:
        return self.current + 1 < len(self.rounds)

    def finished_rounds(self) -> list[tuple[int, EliminationRound]]:
        """The rounds that count, with their index. Later rounds were not
        played."""
        played = self.rounds[: self.current + 1]
        return [
            (index, elimination_round)
            for index, elimination_round in enumerate(played)
            if elimination_round.is_finished()
        ]

    def with_current_round(
        self,
        elimination_round: EliminationRound,
    ) -> "SuddenDeathGame":
        rounds = list(self.rounds)
        rounds[self.current] = elimination_round
        return replace(self, rounds=tuple(rounds))

    def with_next_round(self) -> "SuddenDeathGame":
        if not self.current_round.is_finished() or not self.has_next_round():
            return self

        return replace(self, current=self.current + 1)


def start_game(
    name: str,
    team_order: list[str],
    specs: list[RoundSpec],
    *,
    shuffle_teams: bool,
    rng: random.Random | None = None,
) -> SuddenDeathGame:
    """Random team orders differ per round."""
    rng = rng or random.Random()
    rounds = []

    for spec in specs:
        order = list(team_order)

        if shuffle_teams:
            rng.shuffle(order)

        rounds.append(
            EliminationRound(
                name=spec.name,
                team_order=tuple(order),
                turn_seconds=max(int(spec.turn_seconds), 0),
                letters=LETTERS if spec.with_letters else (),
            )
        )

    return SuddenDeathGame(
        name=name,
        team_ids=tuple(team_order),
        rounds=tuple(rounds),
        order_mode="random" if shuffle_teams else "leaderboard",
        id=new_id("sudden_death"),
    )


def _replay(elimination_round: EliminationRound) -> tuple[list[str], int]:
    """Return the teams still in and the position of the next one."""
    active = list(elimination_round.team_order)
    position = 0

    for turn in elimination_round.turns:
        position = active.index(turn.team_id)

        if turn.valid:
            position += 1
        else:
            active.pop(position)

        if active:
            position %= len(active)

    return active, position
