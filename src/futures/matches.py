"""Matches as per-tick event counts, whichever source they came from."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

TICK_SECONDS = 30
# Everything a team can destroy before the Core: 3 guardians, 3 walkers,
# 3 barracks bosses, 2 shield generators and the Titan. The Core ends the match.
MAX_OBJECTIVES = 12


@dataclass(frozen=True)
class Match:
    """One match. Event arrays have shape (ticks, 2) and credit the team that benefits."""

    match_id: int
    duration_s: int
    winner: int
    heroes: np.ndarray  # hero ids, shape (2, 6)
    kills: np.ndarray
    objectives: np.ndarray
    bosses: np.ndarray

    @property
    def ticks(self) -> int:
        return len(self.kills)


def build_match(
    match_id: int,
    duration_s: int,
    winner: int,
    heroes: list[list[int]],
    kills: list[tuple[int, int]],
    objectives: list[tuple[int, int]],
    bosses: list[tuple[int, int]],
) -> Match:
    """Events are (second, team that benefits). Leave the Core out: it reveals the winner."""
    ticks = duration_s // TICK_SECONDS + 1

    def count(events: list[tuple[int, int]]) -> np.ndarray:
        counts = np.zeros((ticks, 2), dtype=np.int64)
        for second, team in events:
            counts[min(second // TICK_SECONDS, ticks - 1), team] += 1
        return counts

    return Match(
        match_id,
        duration_s,
        winner,
        np.array(heroes),
        count(kills),
        count(objectives),
        count(bosses),
    )


def from_api(info: dict) -> Match:
    """Parse `match_info` of the single-match endpoint, the only one with tournament matches."""
    return build_match(
        info["match_id"],
        info["duration_s"],
        info["winning_team"],
        [[p["hero_id"] for p in info["players"] if p["team"] == team] for team in (0, 1)],
        [(d["game_time_s"], 1 - p["team"]) for p in info["players"] for d in p["death_details"]],
        # A time of 0 means the objective survived, and objective 0 is the Core.
        [
            (o["destroyed_time_s"], 1 - o["team"])
            for o in info["objectives"]
            if o["destroyed_time_s"] and o["team_objective_id"] != 0
        ],
        [(b["destroyed_time_s"], b["team_claimed"]) for b in info["mid_boss"]],
    )


def split_by_time(matches: list[Match], test_share: float = 0.25) -> tuple[list, list]:
    """Hold out the newest matches whole, so no match is on both sides."""
    cut = round(len(matches) * (1 - test_share))
    return matches[:cut], matches[cut:]
