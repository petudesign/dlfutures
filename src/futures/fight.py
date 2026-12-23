"""How the swing's fight came about: who came to whom, with how many, and who left in time.

It describes where players moved. What they intended, or had seen, is not in the data.
"""

from __future__ import annotations

import numpy as np

from futures.matches import TICK_SECONDS
from futures.movement import METRE, Movement

NEAR = 2500  # game units, about 63 m: close enough to take part
LULL = 20  # deaths further apart than this belong to different fights
APART = 5000  # units, and so do deaths this far apart: two lanes can fight at the same time
MIN_DEATHS = 3
LONGEST_BUILD_UP = 40
BREATHER = 10
BEFORE_CONTACT = 15
CLEARLY_FURTHER = 1.5
MOVED_AWAY = 400


def group_deaths(deaths: list[tuple]) -> list[list[tuple]]:
    """Deaths as (second, x, y, ...) in time order, split by time and by place.

    The fights come in the order they began, and two of them can overlap in time.
    """
    fights: list[list[tuple]] = []
    for death in deaths:
        for fight in reversed(fights):
            if any(
                death[0] - other[0] <= LULL
                and np.hypot(death[1] - other[1], death[2] - other[2]) <= APART
                for other in fight
            ):
                fight.append(death)
                break
        else:
            fights.append([death])
    return fights


def is_near(movement: Movement, slot: int, second: int, place: np.ndarray) -> bool | None:
    """None if the player's position is not known well enough to say."""
    shortest, longest = movement.distance(slot, second, place)
    return True if longest < NEAR else False if shortest >= NEAR else None


def fighters(
    movement: Movement, teams: list[list[int]], second: int, place: np.ndarray
) -> list[list[int]]:
    """Who is surely fighting other players near `place`, by team."""
    return [
        [s for s in t if movement.fighting(s, second) and is_near(movement, s, second, place)]
        for t in teams
    ]


def first_contact(
    movement: Movement, teams: list[list[int]], first_death: int, place: np.ndarray
) -> int:
    """When both teams began to fight there, looking back from the first death."""
    contact = first_death
    for second in range(first_death, max(first_death - LONGEST_BUILD_UP, 0), -1):
        if all(fighters(movement, teams, second, place)):
            contact = second
        elif contact - second > BREATHER:
            break
    return contact


def describe_fight(info: dict, names: dict[int, str], swing: dict) -> dict | None:
    """None if the swing had no real fight, or the match has no movement data."""
    if not info.get("match_paths"):
        return None
    start, end = swing["start_tick"] * TICK_SECONDS, swing["end_tick"] * TICK_SECONDS
    deaths = sorted(
        (d["game_time_s"], d["death_pos"]["x"], d["death_pos"]["y"])
        for player in info["players"]
        for d in player["death_details"]
        if start <= d["game_time_s"] < end
    )
    fight = max(group_deaths(deaths), key=len, default=[])
    if len(fight) < MIN_DEATHS:
        return None
    first_death = fight[0][0]
    place = np.median([d[1:] for d in fight[:MIN_DEATHS]], axis=0)  # long fights wander

    movement = Movement(info)
    loser = 1 - swing["team"]
    teams = [[s for s, p in movement.players.items() if p["team"] == t] for t in (0, 1)]

    def near(slot: int, second: int) -> bool | None:
        return is_near(movement, slot, second, place)

    def away(slot: int, second: int) -> float:
        return sum(movement.distance(slot, second, place)) / 2

    contact = first_contact(movement, teams, first_death, place)
    living = [[s for s in team if movement.alive(s, first_death)] for team in teams]
    present = [[s for s in team if near(s, first_death)] for team in living]
    unsure = any(near(s, first_death) is None for team in living for s in team)
    if not all(present):
        return None
    earlier = max(contact - BEFORE_CONTACT, 0)
    came_from = [float(np.median([away(s, earlier) for s in team])) for team in present]
    further = came_from[loser] / max(came_from[1 - loser], 1)
    at_contact = [s for s in teams[loser] if movement.alive(s, contact) and near(s, contact)]
    left = [s for s in at_contact if away(s, first_death) > away(s, contact) + MOVED_AWAY]
    absent = [
        names.get(movement.players[s]["hero_id"], "?")
        for s in living[loser]
        if near(s, first_death) is False
    ]
    return {
        "contact_s": contact,
        "first_death_s": first_death,
        "last_death_s": fight[-1][0],
        "came": loser
        if further > CLEARLY_FURTHER
        else 1 - loser
        if further < 1 / CLEARLY_FURTHER
        else None,
        "metres_before": [round(distance / METRE) for distance in came_from],
        "present": None if unsure else [len(team) for team in present],
        "loser_absent": absent,
        "loser_at_contact": len(at_contact),
        "loser_left": len(left),
        "place": [float(value) for value in place],
    }
