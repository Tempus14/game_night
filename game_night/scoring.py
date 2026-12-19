from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from game_night.i18n import DEFAULT_LOCALE, t
from game_night.models import AppState, Team


Number = int | float


@dataclass(frozen=True)
class RankingValidation:
    is_valid: bool
    message_key: str
    message_params: dict[str, object] = field(default_factory=dict)
    # The teams whose input has to be corrected.
    team_ids: list[str] = field(default_factory=list)

    @property
    def message(self) -> str:
        return t(DEFAULT_LOCALE, self.message_key, **self.message_params)


class TieBreakValidationError(ValueError):
    def __init__(
        self,
        message_key: str,
        message_params: dict[str, object] | None = None,
    ) -> None:
        self.message_key = message_key
        self.message_params = message_params or {}
        super().__init__(
            t(DEFAULT_LOCALE, self.message_key, **self.message_params)
        )


@dataclass(frozen=True)
class ScoreboardRow:
    rank: int
    team_id: str
    team_name: str
    team_color: str
    total_points: int
    games_played: int
    games_won: int


def validate_competition_ranking(
    ranks_by_team: dict[str, int | None],
    team_ids: list[str],
) -> RankingValidation:
    if not team_ids:
        return RankingValidation(False, "validation.add_team_first")

    expected_team_ids = set(team_ids)
    submitted_team_ids = set(ranks_by_team)

    missing = [
        team_id for team_id in team_ids if ranks_by_team.get(team_id) is None
    ]
    extra = submitted_team_ids - expected_team_ids

    if missing:
        return RankingValidation(
            False,
            "validation.missing_rank",
            team_ids=missing,
        )

    if extra:
        return RankingValidation(False, "validation.unknown_teams")

    ranks = list(ranks_by_team.values())
    team_count = len(team_ids)

    out_of_range = [
        team_id
        for team_id in team_ids
        if not 1 <= ranks_by_team[team_id] <= team_count
    ]

    if out_of_range:
        return RankingValidation(
            False,
            "validation.rank_range",
            {"team_count": team_count},
            out_of_range,
        )

    submitted = sorted(ranks)
    expected = _expected_competition_ranks(submitted)

    if submitted != expected:
        wrong_rank, expected_rank = next(
            (rank, expected_rank)
            for rank, expected_rank in zip(submitted, expected)
            if rank != expected_rank
        )
        return RankingValidation(
            False,
            "validation.tie_pattern",
            {"rank": wrong_rank, "expected_rank": expected_rank},
            [
                team_id
                for team_id in team_ids
                if ranks_by_team[team_id] == wrong_rank
            ],
        )

    return RankingValidation(True, "validation.ranking_valid")


def award_points(
    ranks_by_team: dict[str, int],
    team_count: int,
) -> dict[str, int]:
    return {
        team_id: max(team_count - rank, 0)
        for team_id, rank in ranks_by_team.items()
    }


def tied_rank_groups(
    ranks_by_team: dict[str, int],
) -> list[tuple[int, list[str]]]:
    groups: dict[int, list[str]] = {}

    for team_id, rank in ranks_by_team.items():
        groups.setdefault(rank, []).append(team_id)

    return [
        (rank, sorted(team_ids))
        for rank, team_ids in sorted(groups.items())
        if len(team_ids) > 1
    ]


def resolve_tied_ranking(
    ranks_by_team: dict[str, int],
    tie_break_places: dict[int, dict[str, int]],
) -> dict[str, int]:
    resolved = dict(ranks_by_team)

    for rank, places_by_team in tie_break_places.items():
        tied_team_ids = {
            team_id
            for team_id, team_rank in ranks_by_team.items()
            if team_rank == rank
        }
        submitted_team_ids = set(places_by_team)

        if submitted_team_ids != tied_team_ids:
            raise TieBreakValidationError("validation.tie_break_missing")

        places = sorted(places_by_team.values())
        expected_places = list(range(1, len(tied_team_ids) + 1))

        if places != expected_places:
            raise TieBreakValidationError("validation.tie_break_unique")

        for team_id, place in places_by_team.items():
            resolved[team_id] = rank + place - 1

    return resolved


def ranking_from_scores(
    scores_by_team: dict[str, Number],
    *,
    higher_is_better: bool = True,
) -> dict[str, int]:
    sorted_items = sorted(
        scores_by_team.items(),
        key=lambda item: (
            -item[1] if higher_is_better else item[1],
            item[0],
        ),
    )
    sorted_scores = [score for _, score in sorted_items]
    ranks = competition_ranks_for_scores(
        sorted_scores,
        higher_is_better=higher_is_better,
    )

    return {
        team_id: rank
        for (team_id, _), rank in zip(sorted_items, ranks)
    }


def sum_round_scores(
    rounds: list[dict[str, int]],
    team_ids: list[str],
) -> dict[str, int]:
    totals = {team_id: 0 for team_id in team_ids}

    for round_scores in rounds:
        for team_id in team_ids:
            totals[team_id] += round_scores.get(team_id, 0)

    return totals


def cutting_penalty(part_a_weight: float, part_b_weight: float) -> float:
    larger = max(part_a_weight, part_b_weight)
    smaller = min(part_a_weight, part_b_weight)

    if larger <= 0:
        return 0.0

    # Equal ratios such as 1:3 and 1.1:3.3 differ in the last float digits.
    # Without rounding they would not be recognized as a tie.
    return round(1 - (smaller / larger), 12)


def complete_cutting_weights(
    round_weights: dict[str, tuple[float | None, float | None]],
) -> dict[str, tuple[float, float]]:
    """Return only the teams that have both part weights entered."""
    return {
        team_id: (part_a, part_b)
        for team_id, (part_a, part_b) in round_weights.items()
        if part_a and part_b and part_a > 0 and part_b > 0
    }


def cutting_round_penalties(
    round_weights: dict[str, tuple[float, float]],
) -> dict[str, float]:
    return {
        team_id: cutting_penalty(part_a, part_b)
        for team_id, (part_a, part_b) in round_weights.items()
    }


def cutting_round_winner_points(
    round_weights: dict[str, tuple[float, float]],
    team_count: int,
) -> dict[str, int]:
    penalties = cutting_round_penalties(round_weights)
    ranking = ranking_from_scores(penalties, higher_is_better=False)
    return award_points(ranking, team_count)


def build_scoreboard(state: AppState) -> list[ScoreboardRow]:
    totals = {team.id: 0 for team in state.teams}
    games_played = {team.id: 0 for team in state.teams}
    games_won = {team.id: 0 for team in state.teams}

    for game in state.games:
        for team_id, points in game.awarded_points.items():
            if team_id in totals:
                totals[team_id] += points
                games_played[team_id] += 1

        for team_id, rank in game.ranking.items():
            if team_id in games_won and rank == 1:
                games_won[team_id] += 1

    sorted_teams = sorted(
        state.teams,
        key=lambda team: (-totals[team.id], team.name.lower()),
    )

    ranks = competition_ranks_for_scores(
        [totals[team.id] for team in sorted_teams],
        higher_is_better=True,
    )

    return [
        ScoreboardRow(
            rank=rank,
            team_id=team.id,
            team_name=team.name,
            team_color=team.color,
            total_points=totals[team.id],
            games_played=games_played[team.id],
            games_won=games_won[team.id],
        )
        for team, rank in zip(sorted_teams, ranks)
    ]


def competition_ranks_for_scores(
    scores: list[int],
    *,
    higher_is_better: bool,
) -> list[int]:
    if not scores:
        return []

    ordered_scores = scores
    if higher_is_better:
        ordered_scores = sorted(scores, reverse=True)
    else:
        ordered_scores = sorted(scores)

    ranks_by_score = {}
    position = 1

    for score, count in Counter(ordered_scores).items():
        ranks_by_score[score] = position
        position += count

    return [ranks_by_score[score] for score in scores]


def team_name_by_id(teams: list[Team]) -> dict[str, str]:
    return {team.id: team.name for team in teams}


def _expected_competition_ranks(submitted: list[int]) -> list[int]:
    expected = []
    position = 1

    for rank, count in Counter(submitted).items():
        expected.extend([position] * count)
        position += count

        if rank != expected[-1]:
            break

    return expected
