"""How often players of each rank do the things in habits.py, counted from full recordings.

Every player of a sample of matches from each rank is counted once per match. A baseline can then
be asked for any hero, either near one rank or over all players.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from futures.averages import EVERYONE
from futures.habits import HABITS

NEAR = 1  # ranks on each side that count as the same: one rank alone has too few matches per hero
PRIOR = 20  # matches' worth of the average of all heroes that is mixed into each hero's own


class Peers:
    """`rank` and `hero` have one entry per player and match, `counts` [times, out of] by habit."""

    def __init__(self, rank: np.ndarray, hero: np.ndarray, counts: np.ndarray, shares: dict):
        self.rank, self.hero, self.counts = rank, hero, counts
        self._keys = {habit.key: i for i, habit in enumerate(HABITS)}
        self._shares = shares

    def save(self, path: Path) -> None:
        ranks, parts = zip(*self._shares.items(), strict=True)
        np.savez_compressed(
            path, rank=self.rank, hero=self.hero, counts=self.counts, ranks=ranks, parts=parts
        )

    @classmethod
    def load(cls, path: Path) -> Peers:
        saved = np.load(path)
        shares = dict(zip(saved["ranks"].tolist(), saved["parts"].tolist(), strict=True))
        return cls(saved["rank"], saved["hero"], saved["counts"], shares)

    def of(self, key: str) -> np.ndarray:
        """The rate of one habit for every player and match, zero where there was nothing to do."""
        times, out_of = self.counts[:, self._keys[key]].T
        return times / np.maximum(out_of, 1e-9)

    def rates(self, key: str, hero: int, rank: int) -> np.ndarray:
        """What each player near this rank did on this hero, one number for each match."""
        same = (self.hero == hero) & (np.abs(self.rank - rank) <= NEAR)
        times, out_of = self.counts[same, self._keys[key]].T
        return times[out_of > 0] / out_of[out_of > 0]

    def usual(self, key: str, hero: int, rank: int | str) -> tuple[float, float]:
        """The usual rate of one habit on one hero, and how far off it may be (one deviation)."""
        counts = self.counts[:, self._keys[key]]
        if rank == EVERYONE:
            # As many players from each rank were counted, though most play in the middle ones.
            here = np.isin(self.rank, list(self._shares))
            sampled = np.bincount(self.rank[here], minlength=20)
            weight = np.zeros(len(self.rank))
            weight[here] = [self._shares[r] / sampled[r] for r in self.rank[here].tolist()]
            weight *= here.sum()
        else:
            weight = (np.abs(self.rank - rank) <= NEAR).astype(float)
        own = weight * (self.hero == hero)
        out_of = weight @ counts[:, 1]
        together = (weight @ counts[:, 0]) / max(out_of, 1e-9)
        prior = PRIOR * out_of / max(weight.sum(), 1e-9)
        total = own @ counts[:, 1] + prior
        rate = (own @ counts[:, 0] + prior * together) / max(total, 1e-9)
        left = own * (counts[:, 0] - rate * counts[:, 1])
        return float(rate), float(np.sqrt(left @ left) / max(total, 1e-9))
