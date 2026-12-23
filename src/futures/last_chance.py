"""Finds the loser's last real chance, and what usually happened when they took it.

This describes simulated futures. It does not prove that the event causes the win:
a team often gets the mid boss because it has just won a fight.
"""

from __future__ import annotations

import numpy as np

from futures.matches import Match
from futures.model import SOON_TICKS, MatchModel

REAL_CHANCE = 0.15
SIMULATIONS = 8000
MIN_FUTURES = 200  # on both sides of a condition, or its percentages are too noisy to show
KILL_MARGIN = 3
OBJECTIVES = 2


def _real_events(match: Match, tick: int, team: int) -> dict[str, bool]:
    soon = slice(tick, tick + SOON_TICKS)
    kills, objectives = match.kills[soon].sum(axis=0), match.objectives[soon].sum(axis=0)
    boss_ticks = np.flatnonzero(match.bosses[tick:].sum(axis=1))
    first_boss = match.bosses[tick + boss_ticks[0]] if len(boss_ticks) else np.zeros(2)
    return {
        "mid_boss": bool(first_boss[team] > 0),
        "fights": bool(kills[team] - kills[1 - team] >= KILL_MARGIN),
        "objectives": bool(objectives[team] >= OBJECTIVES),
    }


def find_last_chance(
    model: MatchModel,
    match: Match,
    chance: list[float],
    seed: int,
    simulations: int = SIMULATIONS,
    min_futures: int = MIN_FUTURES,
) -> dict | None:
    """`chance` is team 0's chance before each tick. None if no event stands out."""
    team = 1 - match.winner
    share = np.array(chance[: match.ticks])
    share = share if team == 0 else 1 - share
    if not (share >= REAL_CHANCE).any():
        return None
    tick = int(np.flatnonzero(share >= REAL_CHANCE)[-1])

    start = model.states(match).take(np.full(simulations, tick))
    result = model.simulate(start, np.random.default_rng(seed), track=np.arange(simulations))
    won = result.winner == team
    kills = result.soon.kills - start.kills
    objectives = result.soon.objectives - start.objectives
    events = {
        "mid_boss": result.first_boss == team,
        "fights": kills[:, team] - kills[:, 1 - team] >= KILL_MARGIN,
        "objectives": objectives[:, team] >= OBJECTIVES,
    }

    def explained(event: np.ndarray) -> float:
        """How much of the uncertainty about the winner this event removes."""
        if min(event.sum(), (~event).sum()) < min_futures or won[event].mean() <= won.mean():
            return 0.0
        return event.mean() * (~event).mean() * (won[event].mean() - won[~event].mean()) ** 2

    kind = max(events, key=lambda name: explained(events[name]))
    event = events[kind]
    if explained(event) == 0:
        return None

    # Show an ordinary comeback, not the wildest one: the one of middling length.
    comebacks = np.flatnonzero(event & won)
    lengths = result.end_tick[comebacks] - tick
    row = comebacks[np.argsort(lengths, kind="stable")[len(comebacks) // 2]]
    length = int(result.end_tick[row]) - tick
    event_tick = int(result.first_boss_tick[row]) if kind == "mid_boss" else tick + SOON_TICKS
    return {
        "team": team,
        "tick": tick,
        "kind": kind,
        "chance": round(float(won.mean()), 3),
        "event_share": round(float(event.mean()), 3),
        "chance_with": round(float(won[event].mean()), 3),
        "chance_without": round(float(won[~event].mean()), 3),
        "happened": _real_events(match, tick, team)[kind],
        "route": result.chances[row, : length + 1].round(3).tolist(),
        "route_event_tick": min(event_tick, tick + length),
    }
