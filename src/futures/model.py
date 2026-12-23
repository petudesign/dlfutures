"""Learns what happens in the next 30 seconds, and plays matches forward with it.

Each tick is drawn in a fixed order, and every draw sees the ones before it:
my kills, their kills, my objectives, their objectives, mid boss, match end.
"Me" is a randomly chosen side, which keeps the model fair to both teams.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from futures.heroes import HeroTable, fit_heroes
from futures.matches import Match
from futures.state import State, concat, replay

MAX_TICKS = 180  # 90 minutes; longer simulations are reported as undecided.
UNDECIDED = -1
SOON_TICKS = 10  # "soon" is the next five minutes
_CAPS = {"my_kills": 5, "their_kills": 5, "my_objectives": 3, "their_objectives": 3}
ENDING_SPAN = 5  # ticks that share one correction, see `ending_corrections`
DRAW_MATCHES = 12_000  # the newest ones; more makes training slower, not better
_DRAWS = (*_CAPS, "boss", "end")  # boss and end: 0 nobody, 1 me, 2 them


@dataclass(frozen=True)
class Futures:
    """Simulated continuations. `end_tick` is the first tick after the match ended."""

    winner: np.ndarray
    end_tick: np.ndarray
    final: State
    soon: State  # after `soon` ticks, or at the end of a shorter match
    first_boss: np.ndarray  # team that takes the next mid boss, -1 if nobody does
    first_boss_tick: np.ndarray
    # (tracked rows, ticks): team 0's chance along the way, exactly 0 or 1 once decided.
    chances: np.ndarray | None = None


def _outcomes(match: Match, me: np.ndarray) -> np.ndarray:
    """What really happened in each tick, in draw order, seen from `me`."""
    rows, them = np.arange(match.ticks), 1 - me

    def side(pair: np.ndarray) -> np.ndarray:
        return np.where(pair[rows, me] > 0, 1, np.where(pair[rows, them] > 0, 2, 0))

    end = np.zeros(match.ticks, dtype=np.int64)
    end[-1] = 1 if match.winner == me[-1] else 2
    return np.column_stack(
        [
            np.minimum(match.kills[rows, me], _CAPS["my_kills"]),
            np.minimum(match.kills[rows, them], _CAPS["their_kills"]),
            np.minimum(match.objectives[rows, me], _CAPS["my_objectives"]),
            np.minimum(match.objectives[rows, them], _CAPS["their_objectives"]),
            side(match.bosses),
            end,
        ]
    )


def training_rows(
    matches: list[Match], table: HeroTable, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Features, what happened next, and whether "me" won, for every tick."""
    states, sides, outcomes, won = [], [], [], []
    for match in matches:
        me = rng.integers(0, 2, match.ticks)
        states.append(replay(match, table))
        sides.append(me)
        outcomes.append(_outcomes(match, me))
        won.append(me == match.winner)
    features = concat(states).features(np.concatenate(sides))
    return features, np.concatenate(outcomes), np.concatenate(won)


def ending_corrections(matches: list[Match], ticks: np.ndarray, said: np.ndarray) -> np.ndarray:
    """For every tick, how many times as often as `said` real matches ended there.

    The trees give even the first seconds the small chance to end that rare endings have, and
    a simulation meets it again at every tick. It is 0 where no match has ever ended.
    `said` holds the learned chances to end at `ticks`.
    """
    spans = MAX_TICKS // ENDING_SPAN + 1
    lengths = np.array([match.ticks for match in matches])
    ended = np.bincount((lengths - 1) // ENDING_SPAN, minlength=spans)[:spans]
    first = np.arange(spans) * ENDING_SPAN
    played = np.array([np.clip(lengths - start, 0, ENDING_SPAN).sum() for start in first])
    span = ticks.astype(int) // ENDING_SPAN
    expected = np.bincount(span, said, spans)[:spans] / np.maximum(
        np.bincount(span, minlength=spans)[:spans], 1
    )
    known = (played > 0) & (expected > 0)
    corrections = np.ones(spans)
    corrections[known] = (ended[known] / played[known]) / expected[known]
    # Long matches are too few to correct anything by.
    corrections[ended.cumsum() > 0.9 * ended.sum()] = 1
    return np.repeat(corrections, ENDING_SPAN)[: MAX_TICKS + 1]


class MatchModel:
    def __init__(self, **options) -> None:
        settings = {"max_iter": 80, "learning_rate": 0.1, "min_samples_leaf": 200} | options
        self.heroes = HeroTable()
        self._draws = [HistGradientBoostingClassifier(**settings) for _ in _DRAWS]
        self._winner = HistGradientBoostingClassifier(**settings)

    def fit(self, matches: list[Match], seed: int = 0) -> MatchModel:
        # Every tenth tick is enough: neighbouring moments of a match say the same thing.
        moments = [replay(m, self.heroes).take(np.arange(10, m.ticks, 10)) for m in matches]
        owner = np.repeat(np.arange(len(matches)), [len(m.tick) for m in moments])
        self.heroes = fit_heroes(matches, concat(moments), owner)

        newest = matches[-DRAW_MATCHES:]
        features, outcomes, won = training_rows(newest, self.heroes, np.random.default_rng(seed))
        for i, draw in enumerate(self._draws):
            draw.fit(np.column_stack([features, outcomes[:, :i]]), outcomes[:, i])
        self._winner.fit(features, won)
        self._correct_endings(matches, features, outcomes)
        return self

    def _correct_endings(self, matches: list[Match], features, outcomes) -> None:
        seen = np.column_stack([features, outcomes[:, :-1]])
        said = 1 - self._draws[-1].predict_proba(seen)[:, 0]
        self._endings = ending_corrections(matches, features[:, 0], said)

    def states(self, match: Match) -> State:
        return replay(match, self.heroes)

    def chance(self, state: State) -> np.ndarray:
        """Team 0's chance in one look, without simulating. Fair to both sides."""
        first, second = (
            self._winner.predict_proba(state.features(np.full(len(state.tick), me)))[:, 1]
            for me in (0, 1)
        )
        return (first + 1 - second) / 2

    def _step(self, state: State, rng: np.random.Generator) -> tuple[State, np.ndarray]:
        n = len(state.tick)
        rows, me = np.arange(n), rng.integers(0, 2, n)
        them = 1 - me
        seen = state.features(me)
        for draw in self._draws:
            chances = draw.predict_proba(seen)
            if draw is self._draws[-1]:
                chances[:, 1:] *= self._endings[state.tick][:, None]
                chances[:, 0] = np.maximum(1 - chances[:, 1:].sum(axis=1), 0)
            cumulative = chances.cumsum(axis=1)
            picked = (rng.random((n, 1)) > cumulative[:, :-1]).sum(axis=1)
            seen = np.column_stack([seen, draw.classes_[picked]])
        my_kills, their_kills, my_objectives, their_objectives, boss, end = (
            seen[:, -len(_DRAWS) :].astype(np.int64).T
        )

        def pair(mine: np.ndarray, theirs: np.ndarray) -> np.ndarray:
            out = np.zeros((n, 2), dtype=np.int64)
            out[rows, me], out[rows, them] = mine, theirs
            return out

        following = state.advance(
            pair(my_kills, their_kills),
            pair(my_objectives, their_objectives),
            pair(boss == 1, boss == 2),
        )
        return following, np.where(end == 1, me, np.where(end == 2, them, UNDECIDED))

    def simulate(
        self,
        state: State,
        rng: np.random.Generator,
        *,
        track: np.ndarray | None = None,
        soon: int = SOON_TICKS,
    ) -> Futures:
        """Play every row of `state` to the end. Rows in `track` also record their chances."""
        soon_ticks = soon
        n = len(state.tick)
        winner, end_tick = np.full(n, UNDECIDED), np.full(n, MAX_TICKS)
        final, soon = state.take(np.arange(n)), state.take(np.arange(n))
        first_boss, first_boss_tick = np.full(n, -1), np.full(n, -1)
        steps = 0
        paths = [] if track is None else [self.chance(state.take(track))]
        active = np.arange(n)
        while len(active):
            bosses = state.bosses
            state, won = self._step(state, rng)
            steps += 1
            final.put(active, state)
            if steps <= soon_ticks:
                soon.put(active, state)
            taken = state.bosses - bosses
            first = (first_boss[active] == -1) & (taken.sum(axis=1) > 0)
            first_boss[active[first]] = taken[first].argmax(axis=1)
            first_boss_tick[active[first]] = state.tick[first]
            winner[active] = won
            if track is not None:
                result = winner[track]
                following = np.where(result == UNDECIDED, paths[-1], result == 0)
                playing = (result == UNDECIDED) & (final.tick[track] < MAX_TICKS)
                if playing.any():
                    following[playing] = self.chance(final.take(track[playing]))
                paths.append(following)
            over = won != UNDECIDED
            end_tick[active[over]] = state.tick[over]
            going = ~over & (state.tick < MAX_TICKS)
            active, state = active[going], state.take(going)
        chances = None if track is None else np.column_stack(paths)
        return Futures(winner, end_tick, final, soon, first_boss, first_boss_tick, chances)
