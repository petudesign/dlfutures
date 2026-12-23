"""What real matches the model has never seen say about a fight like this one.

The simulator makes lost fights look somewhat cheaper, and very costly ones rarer, than they are.
So what is said about a fight is counted from real matches whenever there are enough of them.
"""

from __future__ import annotations

import numpy as np

from futures.matches import Match
from futures.model import MatchModel
from futures.stakes import CLEAR_MARGIN
from futures.state import concat

NEAR_CHANCE = 0.04
NEAR_TICKS = 9  # four and a half minutes
MIN_LOST = 300


class RealFights:
    """Moments of real matches, looked through once and then asked about many fights."""

    def __init__(self, model: MatchModel, matches: list[Match]) -> None:
        states = [model.states(match) for match in matches]
        together = concat(states)
        sizes = [len(state.tick) for state in states]
        self._chance = model.chance(together)
        self._tick, self._kills = together.tick, together.kills
        self._ticks_left = np.concatenate([np.arange(size)[::-1] for size in sizes])
        self._winner = np.repeat([match.winner for match in matches], sizes)
        self._match = np.repeat([match.match_id for match in matches], sizes)

    def _like(self, chance: float, tick: int, length: int, skip: int | None) -> tuple:
        """Matches won, the odds after, and which moments saw a fight won, a fight lost or none."""
        start = np.flatnonzero(
            (np.abs(self._tick - tick) <= NEAR_TICKS)
            & (self._ticks_left >= length)
            & (self._match != skip)
        )
        kills = self._kills[start + length] - self._kills[start]
        seen = []
        for team in (0, 1):
            before, after = (
                self._chance[at] if team == 0 else 1 - self._chance[at]
                for at in (start, start + length)
            )
            near = np.abs(before - chance) <= NEAR_CHANCE
            lead = kills[:, team] - kills[:, 1 - team]
            won = self._winner[start] == team
            seen.append(np.column_stack([lead, kills.sum(axis=1), won, after])[near])
        lead, total, won_match, after = np.concatenate(seen).T
        fought = total > CLEAR_MARGIN
        cases = {
            "won": fought & (lead >= CLEAR_MARGIN),
            "lost": fought & (lead <= -CLEAR_MARGIN),
            "quiet": ~fought,
        }
        return won_match, after, cases

    @staticmethod
    def _shares(won_match: np.ndarray, cases: dict[str, np.ndarray]) -> dict | None:
        if cases["lost"].sum() < MIN_LOST or not all(case.any() for case in cases.values()):
            return None
        shares = {name: float(won_match[case].mean()) for name, case in cases.items()}
        if not shares["lost"] < shares["quiet"] < shares["won"]:
            return None
        gain, cost = shares["won"] - shares["quiet"], shares["quiet"] - shares["lost"]
        shares["break_even"] = cost / (gain + cost)
        return shares

    def worth(self, chance: float, tick: int, length: int, skip: int | None = None) -> dict | None:
        """won, lost, quiet and break_even, for a team with this chance of winning the match."""
        won_match, _, cases = self._like(chance, tick, length, skip)
        shares = self._shares(won_match, cases)
        return shares and {name: round(share, 3) for name, share in shares.items()}

    def compare(self, swing: dict) -> dict | None:
        """See `count_similar`."""
        length = swing["end_tick"] - swing["start_tick"]
        won_match, after, cases = self._like(1 - swing["before"], swing["start_tick"], length, None)
        shares, lost = self._shares(won_match, cases), cases["lost"]
        if not shares:
            return None
        shares["win_rate"] = float(cases["won"].sum() / (cases["won"] | lost).sum())
        shares["as_bad"] = float((after[lost] <= 1 - swing["after"]).mean())
        return {name: round(share, 3) for name, share in shares.items()} | {
            "lost_range": [round(float(edge), 3) for edge in np.quantile(after[lost], [0.1, 0.9])],
            "lost_fights": int(lost.sum()),
        }


def count_similar(model: MatchModel, matches: list[Match], swing: dict) -> dict | None:
    """Moments at about the same time of the match and with about the same odds for the loser.

    won, lost, quiet, break_even, win_rate  as in stakes.py
    lost_range        its odds right after most lost fights (80%)
    as_bad            the share of lost fights that left it as low as the real one, or lower
    lost_fights       how many lost fights that is based on
    None if there are fewer than MIN_LOST, or fighting could not pay off.
    """
    return RealFights(model, matches).compare(swing)
