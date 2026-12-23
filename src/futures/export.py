"""The JSON file the animation reads. All chances are team 0's, from 0 to 1.

schema_version  15
duration_s      length of the match
winner          0 or 1, the team that really won
tick_seconds    seconds between ticks
chance          real match: share of futures team 0 won, before each tick, then the result (0 or 1)
futures         one entry per tick: {"winners": [...], "lines": [[chance per tick], ...]}
                A decided line ends at exactly 1 (team 0 won) or 0. Winner -1 is undecided.
swing           when the odds moved most, and what happened then (see swing.py), or null
stakes          what a fight was worth just before the swing (see stakes.py), or null. Counted
                from real matches when there are enough (see real_fights.py): it then has
                `lost_fights` and `as_bad`
fight           how it came about, added by the command line (see fight.py), or null. Its `odds`
                say how the fight looked as it began (see fight_odds.py), or null
fight_map       where everyone was during it (see fight_map.py), or null
city            the map: lanes, towers, deaths, mid bosses, what fell (see city.py)
bought          every top-tier item: [second, team, hero, item] (see purchases.py)
situation       how the teams stood when that fight or swing began (see situation.py), or null
what_if         the swing with one thing changed (see what_if.py), or null
last_chance     the loser's last real chance and what it needed (see last_chance.py), or null
players         both line-ups, added by the command line (see players.py)
clock           whose heroes time favours (see clock.py), or null
"""

from __future__ import annotations

import numpy as np

from futures.clock import read_clock
from futures.last_chance import find_last_chance
from futures.matches import TICK_SECONDS, Match
from futures.model import MatchModel
from futures.stakes import weigh_fight
from futures.swing import find_swing
from futures.what_if import replay_swing

PLAYED_VERSION = 7


def simulate_match(
    model: MatchModel, match: Match, simulations: int, lines: int, seed: int
) -> tuple[np.ndarray, list[dict]]:
    """Team 0's share of wins from every tick, and the `futures` to draw."""
    if lines > simulations:
        raise ValueError("cannot draw more lines than there are simulations")
    # One big batch: the model is far faster on many rows at once than on many small calls.
    start = model.states(match).take(np.repeat(np.arange(match.ticks), simulations))
    drawn = np.arange(len(start.tick)).reshape(match.ticks, simulations)[:, :lines]
    result = model.simulate(start, np.random.default_rng(seed), track=drawn.ravel())
    winners = result.winner.reshape(match.ticks, simulations)
    lengths = (result.end_tick - start.tick + 1)[drawn]
    paths = result.chances.reshape(match.ticks, lines, -1).round(3)
    futures = [
        {
            "winners": winners[tick, :lines].tolist(),
            "lines": [paths[tick, i, : lengths[tick, i]].tolist() for i in range(lines)],
        }
        for tick in range(match.ticks)
    ]
    return (winners == 0).mean(axis=1), futures


def export_match(
    model: MatchModel,
    match: Match,
    names: dict[int, str],
    simulations: int,
    lines: int,
    seed: int,
) -> dict:
    """Simulate from every tick. All simulations count; only `lines` per tick are drawn."""
    share, futures = simulate_match(model, match, simulations, lines, seed)
    chance = share.tolist()
    swing = find_swing(match, chance)
    return {
        "schema_version": 15,
        "match_id": match.match_id,
        "duration_s": match.duration_s,
        "winner": match.winner,
        "tick_seconds": TICK_SECONDS,
        "simulations_per_tick": simulations,
        "chance": [*chance, 1 - match.winner],
        "futures": futures,
        "swing": swing,
        "stakes": weigh_fight(model, match, swing, seed) if swing else None,
        "what_if": replay_swing(model, match, swing, seed) if swing else None,
        "last_chance": find_last_chance(model, match, chance, seed),
        "clock": read_clock(model.heroes, match, names),
    }


def export_played(
    match: Match,
    chances: np.ndarray,
    futures: list[dict],
    fights: list[dict],
    deaths: list[dict],
    partings: list[dict],
) -> dict:
    """The file for one of a player's own matches: the same futures, with every fight explained.

    Here `chance` comes straight from the model, as on the player's page, and `fights`,
    `deaths` and `partings` from fight_list.py, deaths.py and parting.py. The command line adds
    players and city. It has no swing.
    """
    return {
        "schema_version": PLAYED_VERSION,
        "match_id": match.match_id,
        "duration_s": match.duration_s,
        "winner": match.winner,
        "tick_seconds": TICK_SECONDS,
        "chance": [*chances.round(3).tolist(), 1 - match.winner],
        "futures": futures,
        "fights": fights,
        "deaths": deaths,
        "partings": partings,
    }
