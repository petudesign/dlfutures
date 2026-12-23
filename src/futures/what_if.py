"""Replays the biggest swing with one thing changed, to see which part of it cost the most.

These are the model's odds for a match that stood differently, not proof of what would have
happened: a team that loses a fight can seldom choose to lose nothing else.
"""

from __future__ import annotations

import numpy as np

from futures.matches import Match
from futures.model import MatchModel
from futures.state import concat

SIMULATIONS = 3000


def replay_swing(
    model: MatchModel, match: Match, swing: dict, seed: int, simulations: int = SIMULATIONS
) -> dict[str, list[float]]:
    """Team 0's chance at every tick of the swing after its first, for each changed version.

    quiet       nobody got anything
    fight_only  every kill as it was, but the winner took no objective or mid boss.
                Left out unless there was a fight and something was taken.
    """
    span = slice(swing["start_tick"], swing["end_tick"])
    kills, objectives, bosses = match.kills[span], match.objectives[span], match.bosses[span]
    versions = {"quiet": (kills * 0, objectives * 0, bosses * 0)}
    took = swing["objectives"][0] + swing["bosses"][0]
    if swing["kills"][0] and took:
        loser_only = np.arange(2) != swing["team"]
        versions["fight_only"] = (kills, objectives * loser_only, bosses * loser_only)

    states = []
    for events in versions.values():
        state = model.states(match).take(np.array([span.start]))
        for tick in range(len(kills)):
            state = state.advance(*(event[[tick]] for event in events))
            states.append(state)
    rows = np.repeat(np.arange(len(states)), simulations)
    winners = model.simulate(concat(states).take(rows), np.random.default_rng(seed)).winner
    chances = (winners == 0).reshape(len(versions), len(kills), simulations).mean(axis=2)
    return dict(zip(versions, chances.round(3).tolist(), strict=True))
