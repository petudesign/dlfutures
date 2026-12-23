"""Finds the biggest swing: the two minutes that moved the odds most towards the winner.

It says when the odds moved and what happened then, not that one event caused the result.
"""

from __future__ import annotations

from futures.matches import Match

MAX_TICKS = 4  # two minutes: long enough for a fight and what the winners take after it
NEARLY_ALL = 0.9  # stretches this close to the biggest differ mostly by simulation noise
MIN_SWING = 0.1


def find_swing(match: Match, chance: list[float]) -> dict | None:
    """`chance` is team 0's chance before each tick. None if the odds never moved much."""
    team = match.winner
    share = [c if team == 0 else 1 - c for c in chance[: match.ticks]]
    gains = {
        (start, end): share[end] - share[start]
        for start in range(match.ticks)
        for end in range(start + 1, min(start + MAX_TICKS, match.ticks - 1) + 1)
    }
    if not gains or max(gains.values()) < MIN_SWING:
        return None
    peak = max(gains, key=gains.get)

    def score(window: tuple[int, int]) -> tuple[int, int, float]:
        """Prefer the whole fight over a part of it, then the shorter stretch."""
        start, end = window
        events = (match.kills + match.objectives + match.bosses)[start:end].sum(axis=0)
        return int(events[team] - events[1 - team]), start - end, gains[window]

    # Only stretches that overlap the biggest one: another fight is another swing.
    candidates = [
        window
        for window, gain in gains.items()
        if gain >= NEARLY_ALL * gains[peak] and window[0] < peak[1] and peak[0] < window[1]
    ]
    start, end = max(candidates, key=score)

    def won_by(events) -> list[int]:
        """[the winner's count, the loser's count] during the swing."""
        counts = events[start:end].sum(axis=0)
        return [int(counts[team]), int(counts[1 - team])]

    return {
        "team": team,
        "start_tick": start,
        "end_tick": end,
        "before": round(share[start], 3),
        "after": round(share[end], 3),
        "kills": won_by(match.kills),
        "objectives": won_by(match.objectives),
        "bosses": won_by(match.bosses),
        "lowest_after": round(min(share[end:]), 3),
    }
