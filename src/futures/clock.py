"""Whose side is time on? Finds when the heroes' advantage changes hands."""

from __future__ import annotations

import numpy as np

from futures.heroes import FIRST_MINUTE, LAST_MINUTE, HeroTable, clock
from futures.matches import TICK_SECONDS, Match

# Percentage points the edge must move between minutes 10 and 40. Below this, resampling the
# training matches moves the turn by tens of minutes; above it, by about three.
MIN_SWING = 10


def _points(log_odds: np.ndarray) -> np.ndarray:
    """What the edge is worth in an otherwise even match, in percentage points."""
    return 100 / (1 + np.exp(-log_odds)) - 50


def read_clock(table: HeroTable, match: Match, names: dict[int, str]) -> dict | None:
    """None if the two line-ups age alike."""
    level, growth = table.lead(match)
    minute_ticks = np.array([10, 40]) * 60 // TICK_SECONDS
    early, late = _points(level + growth * clock(minute_ticks))
    if abs(late - early) < MIN_SWING:
        return None
    late_team = 0 if growth > 0 else 1

    ticks = np.arange(match.ticks + 1)
    edge = level + growth * clock(ticks)
    first, last = (minute * 60 // TICK_SECONDS for minute in (FIRST_MINUTE, LAST_MINUTE))
    favours_late = edge > 0 if late_team == 0 else edge < 0
    turned = np.flatnonzero(favours_late[1:] & ~favours_late[:-1]) + 1
    turn = int(turned[0]) if len(turned) and first < turned[0] < min(last, match.ticks) else None

    def growers(team: int, sign: int) -> list[str]:
        """The two heroes who gain (or lose) the most with time."""
        change = {int(h): sign * table.growth.get(int(h), 0.0) for h in match.heroes[team]}
        best = sorted(change, key=change.get, reverse=True)[:2]
        return [names.get(hero, f"Hero {hero}") for hero in best if change[hero] > 0]

    return {
        "late_team": late_team,
        "turn_tick": turn,
        "edge": _points(edge).round(1).tolist(),
        "growing": growers(late_team, 1),
        "fading": growers(1 - late_team, -1),
    }
