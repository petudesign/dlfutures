"""How much each hero helps its team, early and late.

A hero's strength is what it adds to the odds of winning when the match is otherwise the
same: same kills, objectives and mid bosses. It changes in a straight line over time.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.linear_model import LogisticRegression

from futures.matches import TICK_SECONDS, Match

MIDDLE_MINUTE = 20
# Outside these minutes there are too few matches to say how a hero does.
FIRST_MINUTE, LAST_MINUTE = 5, 45


def clock(tick: np.ndarray) -> np.ndarray:
    """Time in units of 10 minutes from MIDDLE_MINUTE."""
    minutes = np.clip(np.asarray(tick) * TICK_SECONDS / 60, FIRST_MINUTE, LAST_MINUTE)
    return (minutes - MIDDLE_MINUTE) / 10


@dataclass(frozen=True)
class HeroTable:
    """Log-odds per hero at MIDDLE_MINUTE, and their change per 10 minutes."""

    level: dict[int, float] = field(default_factory=dict)
    growth: dict[int, float] = field(default_factory=dict)

    def lead(self, match: Match) -> tuple[float, float]:
        """Team 0's level and growth minus team 1's. Unknown heroes count as average."""

        def total(table: dict[int, float], team: int) -> float:
            return sum(table.get(int(hero), 0.0) for hero in match.heroes[team])

        return tuple(total(t, 0) - total(t, 1) for t in (self.level, self.growth))


def fit_heroes(matches: list[Match], states, owner: np.ndarray) -> HeroTable:
    """`states` holds moments of `matches`; owner[i] is the index of row i's match."""
    ids = np.unique([match.heroes for match in matches])
    heroes = np.searchsorted(ids, np.array([match.heroes for match in matches]))[owner]
    won = np.array([match.winner == 0 for match in matches])[owner]
    rows, n = np.arange(len(owner)), len(owner)

    # The state of the match, with its own weights for every five minutes.
    leads = [states.kills, states.objectives, states.bosses]
    leads += [states.recent_kills.sum(axis=1), -states.boss_age]
    period = np.minimum(states.tick * TICK_SECONDS // 300, 11)
    situation = np.zeros((n, len(leads) * 12), dtype=np.float32)
    for i, pair in enumerate(leads):
        situation[rows, i * 12 + period] = pair[:, 0] - pair[:, 1]

    present = np.zeros((n, len(ids)), dtype=np.float32)
    for team, sign in ((0, 1), (1, -1)):
        for slot in range(heroes.shape[2]):
            present[rows, heroes[:, team, slot]] += sign
    time = clock(states.tick)[:, None].astype(np.float32)

    features = np.hstack([situation, present, present * time])
    scale = features.std(axis=0) + 1e-6
    fitted = LogisticRegression(alpha=20, fit_intercept=False, max_iter=300)
    weights = fitted.fit(features / scale, won).coef_[0] / scale
    level, growth = np.split(weights[situation.shape[1] :], 2)
    return HeroTable(
        dict(zip(ids.tolist(), (level - level.mean()).tolist(), strict=True)),
        dict(zip(ids.tolist(), (growth - growth.mean()).tolist(), strict=True)),
    )
