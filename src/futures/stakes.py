"""What was at stake just before the swing: the odds after a won fight, a lost one, or none."""

from __future__ import annotations

import numpy as np

from futures.matches import Match
from futures.model import MatchModel

SIMULATIONS = 6000
CLEAR_MARGIN = 2  # kills
MIN_FUTURES = 200


def weigh_fight(
    model: MatchModel, match: Match, swing: dict, seed: int, simulations: int = SIMULATIONS
) -> dict | None:
    """The losing team's view, from futures that start where the swing did.

    won, lost   its chance once it is CLEAR_MARGIN kills up or down after the swing's length
    quiet       its chance if that time passes with hardly a kill
    break_even  how often it had to win such a fight for fighting to beat staying out
    win_rate    how often it does win one, of the futures where either side clearly won
    lost_range  where most lost fights (80%) leave it right after: `lost` is only their average
    quiet_boss  if it stays quiet: how often [the team, its opponent] take the next mid boss
    None if one of these is too rare to put a number on, or fighting could not pay off.
    """
    loser = 1 - swing["team"]
    length = swing["end_tick"] - swing["start_tick"]
    start = model.states(match).take(np.full(simulations, swing["start_tick"]))
    result = model.simulate(start, np.random.default_rng(seed), soon=length)
    won_match = result.winner == loser
    kills = result.soon.kills - start.kills
    lead = kills[:, loser] - kills[:, 1 - loser]
    fought = kills.sum(axis=1) > CLEAR_MARGIN
    cases = {
        "won": fought & (lead >= CLEAR_MARGIN),
        "lost": fought & (lead <= -CLEAR_MARGIN),
        "quiet": ~fought,
    }
    if min(case.sum() for case in cases.values()) < min(MIN_FUTURES, simulations // 20):
        return None
    won, lost, quiet = (float(won_match[case].mean()) for case in cases.values())
    if not lost < quiet < won:
        return None
    odds = {
        "won": won,
        "lost": lost,
        "quiet": quiet,
        "break_even": (quiet - lost) / (won - lost),
        "win_rate": float(cases["won"].sum() / (cases["won"] | cases["lost"]).sum()),
    }
    chance = model.chance(result.soon)
    chance = chance if loser == 0 else 1 - chance
    chance = np.where(result.end_tick <= swing["end_tick"], won_match, chance)[cases["lost"]]
    bosses = result.first_boss[cases["quiet"]]
    return {name: round(value, 3) for name, value in odds.items()} | {
        "lost_range": [round(float(edge), 3) for edge in np.quantile(chance, [0.1, 0.9])],
        "quiet_boss": [round(float((bosses == team).mean()), 3) for team in (loser, 1 - loser)],
    }
