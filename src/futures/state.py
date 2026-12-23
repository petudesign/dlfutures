"""The simulated game state, for many matches at once."""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np

from futures.heroes import HeroTable, clock
from futures.matches import MAX_OBJECTIVES, Match

RECENT_TICKS = 3
BOSS_TICKS = 6


@dataclass
class State:
    """Team arrays have shape (n, 2); `recent_kills` has shape (n, RECENT_TICKS, 2)."""

    tick: np.ndarray
    kills: np.ndarray
    objectives: np.ndarray
    bosses: np.ndarray
    recent_kills: np.ndarray
    boss_age: np.ndarray
    heroes: np.ndarray  # (n, 2): team 0's hero lead, as level and growth (see heroes.py)

    def advance(self, kills: np.ndarray, objectives: np.ndarray, bosses: np.ndarray) -> State:
        """The state after one more tick with these events."""
        return State(
            tick=self.tick + 1,
            kills=self.kills + kills,
            objectives=np.minimum(self.objectives + objectives, MAX_OBJECTIVES),
            bosses=self.bosses + bosses,
            recent_kills=np.concatenate([self.recent_kills[:, 1:], kills[:, None]], axis=1),
            boss_age=np.where(bosses > 0, 0, np.minimum(self.boss_age + 1, BOSS_TICKS)),
            heroes=self.heroes,
        )

    def take(self, index: np.ndarray) -> State:
        return State(**{f.name: getattr(self, f.name)[index] for f in fields(self)})

    def put(self, index: np.ndarray, other: State) -> None:
        """Overwrite these rows in place."""
        for f in fields(self):
            getattr(self, f.name)[index] = getattr(other, f.name)

    def features(self, me: np.ndarray) -> np.ndarray:
        """Features seen from team `me` (0 or 1 per row), so that sides are interchangeable."""
        rows, them = np.arange(len(me)), 1 - me
        recent = self.recent_kills.sum(axis=1)
        edge = self.heroes[:, 0] + self.heroes[:, 1] * clock(self.tick)
        columns = [self.tick, self.kills[rows, me] - self.kills[rows, them], self.kills.sum(axis=1)]
        columns.append(np.where(me == 0, edge, -edge))
        for pair in (self.objectives, self.bosses, recent, self.boss_age):
            columns += [pair[rows, me], pair[rows, them]]
        return np.column_stack(columns)


def concat(states: list[State]) -> State:
    return State(
        **{f.name: np.concatenate([getattr(s, f.name) for s in states]) for f in fields(State)}
    )


def replay(match: Match, table: HeroTable) -> State:
    """The state before every tick. Row t holds only what happened before tick t."""

    def before(events: np.ndarray) -> np.ndarray:
        return np.vstack([np.zeros((1, 2), dtype=np.int64), np.cumsum(events, axis=0)[:-1]])

    ticks = np.arange(match.ticks)
    padded = np.vstack([np.zeros((RECENT_TICKS, 2), dtype=np.int64), match.kills])
    recent = np.stack([padded[i : i + match.ticks] for i in range(RECENT_TICKS)], axis=1)
    taken = np.where(match.bosses > 0, ticks[:, None], -BOSS_TICKS - 1)
    latest = np.vstack([np.full((1, 2), -BOSS_TICKS - 1), np.maximum.accumulate(taken)[:-1]])
    return State(
        tick=ticks,
        kills=before(match.kills),
        objectives=np.minimum(before(match.objectives), MAX_OBJECTIVES),
        bosses=before(match.bosses),
        recent_kills=recent,
        boss_age=np.minimum(ticks[:, None] - 1 - latest, BOSS_TICKS),
        heroes=np.tile(table.lead(match), (match.ticks, 1)),
    )
