"""Rules of the Higher/Lower game, without any user interface.

A start word is shown with its value. Each team in turn guesses whether the
value of the next word is higher or lower than the value of the word before.
A wrong guess eliminates the team. Teams are ranked by the order in which they
were eliminated, and the last team that is still in wins the set.
"""

from __future__ import annotations

import codecs
import csv
import random
import re
from dataclasses import dataclass, replace
from typing import Any

from game_night.i18n import DEFAULT_LOCALE
from game_night.models import new_id


Number = int | float

HIGHER = "higher"
LOWER = "lower"


class ItemListError(ValueError):
    """A line of a word list cannot be read."""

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
class Item:
    word: str
    value: Number


@dataclass(frozen=True)
class WordList:
    items: list[Item]
    # The header of the value column, such as "Height in m". Empty without a
    # header row.
    title: str = ""
    # The header of the word column.
    word_title: str = ""


@dataclass(frozen=True)
class Guess:
    team_id: str
    guess: str
    correct: bool


@dataclass(frozen=True)
class Turn:
    """The situation before the next guess."""

    team_id: str
    known: Item
    new: Item


@dataclass(frozen=True)
class SetRound:
    """One word set, played until one team is left or the words run out."""

    name: str
    unit: str
    # The first item is the start word, its value is shown from the start.
    items: tuple[Item, ...]
    team_order: tuple[str, ...]
    guesses: tuple[Guess, ...] = ()
    # The result of the last guess is shown until the host moves on.
    showing_result: bool = False

    def active_team_ids(self) -> list[str]:
        return _replay(self)[0]

    def eliminated_team_ids(self) -> list[str]:
        """Eliminated teams, in the order they were eliminated."""
        return [guess.team_id for guess in self.guesses if not guess.correct]

    def words_left(self) -> int:
        """The number of words that have not been revealed yet."""
        return len(self.items) - len(self.guesses) - 1

    def is_finished(self) -> bool:
        return len(self.active_team_ids()) <= 1 or self.words_left() <= 0

    def current_turn(self) -> Turn | None:
        if self.is_finished():
            return None

        active, position = _replay(self)
        index = len(self.guesses)
        return Turn(active[position], self.items[index], self.items[index + 1])

    def last_turn(self) -> tuple[Turn, Guess] | None:
        """The last guess, with the words it was about."""
        if not self.guesses:
            return None

        guess = self.guesses[-1]
        index = len(self.guesses) - 1
        turn = Turn(guess.team_id, self.items[index], self.items[index + 1])
        return turn, guess

    def ranking(self) -> dict[str, int]:
        """Rank the teams. Teams that are still in share the first place."""
        active = self.active_team_ids()
        ranking = {team_id: 1 for team_id in active}
        rank = len(self.team_order)

        for team_id in self.eliminated_team_ids():
            ranking[team_id] = rank
            rank -= 1

        return ranking

    def with_guess(self, guess: str) -> "SetRound":
        turn = self.current_turn()

        if turn is None or self.showing_result:
            return self

        return replace(
            self,
            guesses=(
                *self.guesses,
                Guess(turn.team_id, guess, is_correct(turn, guess)),
            ),
            showing_result=True,
        )

    def without_last_guess(self) -> "SetRound":
        return replace(self, guesses=self.guesses[:-1], showing_result=False)

    def with_result_seen(self) -> "SetRound":
        return replace(self, showing_result=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "unit": self.unit,
            "team_order": list(self.team_order),
            "items": [
                {"word": item.word, "value": item.value} for item in self.items
            ],
            "guesses": [
                {
                    "team_id": guess.team_id,
                    "guess": guess.guess,
                    "correct": guess.correct,
                }
                for guess in self.guesses
            ],
            "ranking": self.ranking(),
        }


@dataclass(frozen=True)
class SetSpec:
    """A word set as entered by the host, before the game starts."""

    name: str
    unit: str
    items: tuple[Item, ...]


@dataclass(frozen=True)
class HigherLowerGame:
    name: str
    team_ids: tuple[str, ...]
    rounds: tuple[SetRound, ...]
    current: int = 0
    order_mode: str = "leaderboard"
    # Recognizes the game when it is continued or saved in another window.
    id: str = ""

    @property
    def current_round(self) -> SetRound:
        return self.rounds[self.current]

    def has_next_round(self) -> bool:
        return self.current + 1 < len(self.rounds)

    def finished_rounds(self) -> list[tuple[int, SetRound]]:
        """The rounds that count, with their index. Later rounds were not
        played."""
        played = self.rounds[: self.current + 1]
        return [
            (index, set_round)
            for index, set_round in enumerate(played)
            if set_round.is_finished()
        ]

    def with_current_round(self, set_round: SetRound) -> "HigherLowerGame":
        rounds = list(self.rounds)
        rounds[self.current] = set_round
        return replace(self, rounds=tuple(rounds))

    def with_next_round(self) -> "HigherLowerGame":
        if not self.current_round.is_finished() or not self.has_next_round():
            return self

        game = self.with_current_round(self.current_round.with_result_seen())
        return replace(game, current=self.current + 1)


def start_game(
    name: str,
    team_order: list[str],
    sets: list[SetSpec],
    *,
    shuffle_teams: bool,
    rng: random.Random | None = None,
) -> HigherLowerGame:
    """Shuffle the words of every set. Random team orders differ per set."""
    rng = rng or random.Random()
    rounds = []

    for spec in sets:
        items = list(spec.items)
        rng.shuffle(items)
        order = list(team_order)

        if shuffle_teams:
            rng.shuffle(order)

        rounds.append(
            SetRound(
                name=spec.name,
                unit=spec.unit,
                items=tuple(items),
                team_order=tuple(order),
            )
        )

    return HigherLowerGame(
        name=name,
        team_ids=tuple(team_order),
        rounds=tuple(rounds),
        order_mode="random" if shuffle_teams else "leaderboard",
        id=new_id("higher_lower"),
    )


def is_correct(turn: Turn, guess: str) -> bool:
    """Equal values count as correct for both guesses."""
    if guess == HIGHER:
        return turn.new.value >= turn.known.value

    return turn.new.value <= turn.known.value


def decode_file(data: bytes) -> str:
    """Decode a word list. Excel on Windows does not always write UTF-8:
    "Unicode Text" is UTF-16, and CSV files use the Windows code page."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")

    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def parse_word_list(text: str) -> WordList:
    """Read a word and its value per line, as saved by a spreadsheet.

    The columns are separated by tabs or semicolons, whichever the file uses.
    Commas are not, because they can be decimal separators. A first row whose
    value does not start with a digit is taken for a header. A value such as
    `8.849m` is reported as an error instead, so that no word is lost.
    """
    delimiter = _delimiter(text)
    items = []
    title = ""
    word_title = ""
    # Rows such as `;;` count as empty, also above the header.
    seen_row = False

    for line_number, line in enumerate(text.splitlines(), start=1):
        row = next(csv.reader([line], delimiter=delimiter), [])
        fields = [field.strip() for field in row]

        # Spreadsheets add empty columns, for example `Berlin;891;;`.
        while fields and not fields[-1]:
            fields.pop()

        if not fields:
            continue

        is_first_row = not seen_row
        seen_row = True

        if len(fields) == 1:
            raise ItemListError("hl.error_separator", line_number)

        if len(fields) != 2:
            raise ItemListError(
                "hl.error_columns",
                line_number,
                {"count": len(fields)},
            )

        word, raw_value = fields

        try:
            value = parse_number(raw_value)
        except ValueError:
            if is_first_row and not re.match(r"[+-]?[0-9]", raw_value):
                word_title, title = word, raw_value
                continue

            raise ItemListError(
                "hl.error_number",
                line_number,
                {"value": raw_value},
            ) from None

        if not word:
            raise ItemListError("hl.error_word", line_number)

        items.append(Item(word, value))

    return WordList(items, title, word_title)


def parse_number(raw: str) -> Number:
    """Read a number with a dot or a comma as decimal separator.

    Thousands separators are not allowed: `1,234` is 1.234, never 1234.
    """
    value = raw.strip()

    if not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", value):
        raise ValueError(raw)

    if re.search(r"[.,]", value):
        return float(value.replace(",", "."))

    return int(value)


def format_number(value: Number, locale: str = DEFAULT_LOCALE) -> str:
    if isinstance(value, int):
        formatted = f"{value:,}"
    else:
        formatted = f"{value:,.12g}"

    if locale == "de":
        formatted = formatted.translate(str.maketrans(",.", ".,"))

    return formatted


def _delimiter(text: str) -> str:
    return "\t" if "\t" in text else ";"


def _replay(set_round: SetRound) -> tuple[list[str], int]:
    """Return the teams still in and the position of the next one."""
    active = list(set_round.team_order)
    position = 0

    for guess in set_round.guesses:
        position = active.index(guess.team_id)

        if guess.correct:
            position += 1
        else:
            active.pop(position)

        if active:
            position %= len(active)

    return active, position
