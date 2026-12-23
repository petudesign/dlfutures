"""When two teammates part on the enemy's side of the map, and when they stay together.

A moment counts once the lanes are over, when a player is past the middle with a living teammate
near, and no enemy near and no fight going on. PARTS_IN seconds later the two have either parted,
so that no teammate at all is near, or not. Moments that end in a death are left out.

second      when, on the match clock
hero, team  whose moment it is: the teammate may have one of their own
mate        the hero of the nearest teammate
parted      whether they parted
left        whether the player moved further than the teammate did, or null if they did not part
died        seconds from the parting to the player's death, or null if they lived on for AFTER
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from futures.fight_map import trace
from futures.movement import PLAYER_COMBAT, Movement

LANES_OVER = 600  # seconds
PAST_MIDDLE = 1500  # units
NEARBY = 2500  # units, as in habits.py
AWAY = 3500  # units: a teammate further than this is no longer with the player
PARTS_IN = 8  # seconds
APART = 20  # seconds between two moments of the same player
AFTER = 40  # seconds that a death is still told with the parting
LEAD_IN = 5  # seconds of the map before the moment
MAP_AFTER = 20  # and after it


@lru_cache(maxsize=2)  # every player of a match is asked for, one after another
def find_moments(movement: Movement) -> list[dict]:
    """All such moments of all players, in order of time."""
    slots = list(movement.players)
    players = [movement.players[slot] for slot in slots]
    duration = movement.duration
    lines = [movement.timeline(slot, duration) for slot in slots]
    xy = np.stack([line[0] for line in lines], axis=1).astype(float)
    fights = np.stack([line[1] for line in lines], axis=1) == PLAYER_COMBAT
    team = np.array([player["team"] for player in players])
    alive = np.ones((duration, len(slots)), dtype=bool)
    for i, player in enumerate(players):
        for death in player["death_details"]:
            at = death["game_time_s"]
            alive[at : at + death["death_duration_s"] + 1, i] = False

    found = []
    for i, player in enumerate(players):
        away = np.linalg.norm(xy - xy[:, i : i + 1], axis=2)
        away[~alive] = np.inf
        away[:, i] = np.inf
        mates, foes = away[:, team == team[i]], away[:, team != team[i]]
        past = xy[:, i, 1] * (1 if team[i] == 0 else -1) > PAST_MIDDLE
        fits = (
            alive[:, i]
            & past
            & ~fights[:, i]
            & (mates.min(axis=1) < NEARBY)
            & (foes.min(axis=1) >= NEARBY)
        )
        deaths = sorted(death["game_time_s"] for death in player["death_details"])
        last = -APART
        for at in np.flatnonzero(fits).tolist():
            then = at + PARTS_IN
            if at <= LANES_OVER or at - last < APART or then >= duration:
                continue
            mate = int(np.where(team == team[i], away[at], np.inf).argmin())
            if not (alive[at : then + 1, i].all() and alive[then, mate]):
                continue
            last = at
            parted = bool(mates[then].min() >= AWAY)
            moved = np.linalg.norm(xy[then, [i, mate]] - xy[at, [i, mate]], axis=1)
            died = next((d - then for d in deaths if then < d <= then + AFTER), None)
            found.append(
                {
                    "second": at,
                    "hero": player["hero_id"],
                    "team": player["team"],
                    "mate": players[mate]["hero_id"],
                    "parted": parted,
                    "left": bool(moved[0] > moved[1]) if parted else None,
                    "died": died,
                }
            )
    return sorted(found, key=lambda moment: moment["second"])


def list_partings(movement: Movement) -> list[dict]:
    return [
        {key: value for key, value in moment.items() if key != "parted"}
        for moment in find_moments(movement)
        if moment["parted"]
    ]


def parted_from_mate(
    movement: Movement, slot: int, info: dict, fights: list
) -> tuple[float, float]:
    """A habit, see habits.py."""
    hero = movement.players[slot]["hero_id"]
    own = [moment["parted"] for moment in find_moments(movement) if moment["hero"] == hero]
    return sum(own), len(own)


def with_maps(movement: Movement, partings: list[dict], radius: float) -> list[dict]:
    """The same partings, each with its map as in fight_map.py."""
    last = movement.duration - 1
    return [
        one
        | {
            "map": trace(
                movement,
                one["second"] - LEAD_IN,
                min(one["second"] + MAP_AFTER, last),
                radius,
                around=one["hero"],
            )
        }
        for one in partings
    ]
