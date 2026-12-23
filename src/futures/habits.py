"""What a player does more or less often than others do on the same heroes.

To add a habit, write a function that returns (times, out of how many) for one player in one
match, and list it in HABITS. Everything else, the comparison and the page, follows from the list.
Run `futures peers` after that, so that it is counted for the players of each rank too.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from futures.movement import METRE, Movement
from futures.parting import AWAY, PARTS_IN, parted_from_mate

COMPANY = 2500  # units: a teammate nearer than this could have helped
SAME_FIGHT = 20  # seconds
LOST_FIGHT = 3  # deaths of one team
LOW_ODDS = 0.4
LANE_ENDS = 540  # seconds; the game saves everyone's souls at this moment


def _deaths(player: dict) -> list[tuple[int, np.ndarray]]:
    return [
        (death["game_time_s"], np.array([death["death_pos"][axis] for axis in "xy"]))
        for death in player["death_details"]
    ]


def _mates(movement: Movement, slot: int) -> list[int]:
    team = movement.players[slot]["team"]
    return [s for s, p in movement.players.items() if p["team"] == team and s != slot]


def is_alone(movement: Movement, slot: int, second: int, spot: np.ndarray) -> bool:
    """Whether no living teammate was near `spot`."""
    return not any(
        movement.alive(mate, second) and movement.distance(mate, second, spot)[0] < COMPANY
        for mate in _mates(movement, slot)
    )


def opened_fight(movement: Movement, slot: int, second: int) -> bool | None:
    """Whether this death was the team's first in a lost fight, or None if it was in none."""
    fight = sorted(
        (death["game_time_s"], s)
        for s in [slot, *_mates(movement, slot)]
        for death in movement.players[s]["death_details"]
        if abs(death["game_time_s"] - second) <= SAME_FIGHT
    )
    return fight[0][1] == slot if len(fight) >= LOST_FIGHT else None


def died_alone(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    alone = [is_alone(movement, slot, *death) for death in _deaths(movement.players[slot])]
    return sum(alone), len(alone)


def died_first(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    """Of the deaths in lost fights, how many opened the fight."""
    opened = [opened_fight(movement, slot, at) for at, _ in _deaths(movement.players[slot])]
    return opened.count(True), len(opened) - opened.count(None)


def took_part_in_kills(
    movement: Movement, slot: int, info: dict, fights: list
) -> tuple[float, float]:
    player = movement.players[slot]
    team = sum(p["kills"] for p in info["players"] if p["team"] == player["team"])
    return min(player["kills"] + player["assists"], team), team


def _bad_fights(*ways: str) -> Callable:
    """Counts the team fights at low odds that the player got into in one of these ways, out of all
    their team fights. Fights and ways are as in fight_list.py."""

    def count(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
        player = movement.players[slot]
        own = [
            (
                fight["chance"] if player["team"] == 0 else 1 - fight["chance"],
                fight["arrived"][str(player["hero_id"])],
            )
            for fight in fights
            if fight["chance"] is not None and player["hero_id"] in fight["there"]
        ]
        return sum(chance < LOW_ODDS and way in ways for chance, way in own), len(own)

    return count


def _souls_then(player: dict) -> int | None:
    return next((s["net_worth"] for s in player["stats"] if s["time_stamp_s"] == LANE_ENDS), None)


def _against(movement: Movement, slot: int) -> float | None:
    """The average souls of the enemies on the same lane as it ended."""
    player = movement.players[slot]
    souls = [
        _souls_then(p)
        for p in movement.players.values()
        if p["team"] != player["team"] and p["assigned_lane"] == player["assigned_lane"]
    ]
    return None if not souls or None in souls else sum(souls) / len(souls)


def won_lane(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    own, theirs = _souls_then(movement.players[slot]), _against(movement, slot)
    return (0, 0) if own is None or theirs is None else (float(own > theirs), 1)


def lane_lead(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    own, theirs = _souls_then(movement.players[slot]), _against(movement, slot)
    return (0, 0) if own is None or theirs is None else (own - theirs, 1)


def lane_souls(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    own = _souls_then(movement.players[slot])
    return (0, 0) if own is None else (own, 1)


def lane_deaths(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
    deaths = movement.players[slot]["death_details"]
    return sum(d["game_time_s"] <= LANE_ENDS for d in deaths), 1


def _in_ten_minutes(*saved: str) -> Callable:
    """Adds up these numbers of the player's last saved ones, out of the tens of minutes played."""

    def count(movement: Movement, slot: int, info: dict, fights: list) -> tuple[float, float]:
        stats = movement.players[slot].get("stats")
        if not stats:
            return 0, 0
        return sum(stats[-1].get(name) or 0 for name in saved), info["duration_s"] / 600

    return count


@dataclass(frozen=True)
class Habit:
    key: str
    group: str  # "lane", "fights", "entries" for how fights at low odds began, or
    # "style" for what the time went to
    label: str
    explained: str
    unit: str  # "percent", "number" for a small rate, or "souls" for a large one
    good: str  # which way is better: "low", "high", or "" for neither
    events: str  # what is counted, for telling how many there were
    count: Callable[[Movement, int, dict, list[dict]], tuple[float, float]]


HABITS = [
    Habit(
        "lane_won",
        "lane",
        "Wins the lane",
        "More souls at 9 minutes than the enemies on the same lane have on average.",
        "percent",
        "high",
        "lanes",
        won_lane,
    ),
    Habit(
        "lane_lead",
        "lane",
        "Soul lead over the lane",
        "Souls at 9 minutes against the average of the enemies on the same lane.",
        "souls",
        "high",
        "lanes",
        lane_lead,
    ),
    Habit(
        "lane_souls",
        "lane",
        "Souls at 9 minutes",
        "Everything earned by then, whoever was on the lane.",
        "souls",
        "high",
        "lanes",
        lane_souls,
    ),
    Habit(
        "lane_deaths",
        "lane",
        "Deaths in the first 9 minutes",
        "The average for one match.",
        "number",
        "low",
        "lanes",
        lane_deaths,
    ),
    Habit(
        "went_bad",
        "fights",
        "Goes into fights at low odds",
        f"Share of team fights that they moved into before the start, at under {LOW_ODDS:.0%}.",
        "percent",
        "low",
        "fights",
        _bad_fights("went"),
    ),
    Habit(
        "bad_fights",
        "entries",
        "All fights at low odds",
        "",
        "percent",
        "",
        "fights",
        _bad_fights("went", "helped", "caught", "there"),
    ),
    Habit(
        "helped_bad",
        "entries",
        "Came to help after it began",
        "",
        "percent",
        "",
        "fights",
        _bad_fights("helped"),
    ),
    Habit(
        "caught_bad",
        "entries",
        "The enemy came to them",
        "",
        "percent",
        "",
        "fights",
        _bad_fights("caught"),
    ),
    Habit(
        "there_bad",
        "entries",
        "Was already there",
        "",
        "percent",
        "",
        "fights",
        _bad_fights("there"),
    ),
    Habit(
        "died_alone",
        "fights",
        "Dies alone",
        f"Share of deaths with no living teammate within {COMPANY / METRE:.0f} metres.",
        "percent",
        "low",
        "deaths",
        died_alone,
    ),
    Habit(
        "died_first",
        "fights",
        "Dies first in a lost fight",
        f"When {LOST_FIGHT} or more of the team die together: how often this player is the first.",
        "percent",
        "low",
        "deaths in lost fights",
        died_first,
    ),
    Habit(
        "parted",
        "fights",
        "Parts from a teammate on the enemy side",
        "After the lanes, past the middle with a teammate and no enemy near: how often no "
        f"teammate is within {AWAY / METRE:.0f} metres {PARTS_IN} seconds later.",
        "percent",
        "low",
        "such moments",
        parted_from_mate,
    ),
    Habit(
        "kills",
        "fights",
        "Takes part in kills",
        "Share of the team's kills with a kill or an assist by this player.",
        "percent",
        "high",
        "team kills",
        took_part_in_kills,
    ),
    Habit(
        "style_damage",
        "style",
        "Damage to heroes",
        "",
        "souls",
        "",
        "matches",
        _in_ten_minutes("player_damage"),
    ),
    Habit(
        "style_help",
        "style",
        "Healing and shields for teammates",
        "",
        "souls",
        "",
        "matches",
        _in_ten_minutes("teammate_healing", "teammate_barriering"),
    ),
    Habit(
        "style_taken",
        "style",
        "Damage taken",
        "",
        "souls",
        "",
        "matches",
        _in_ten_minutes("player_damage_taken"),
    ),
    Habit(
        "style_objectives",
        "style",
        "Damage to objectives",
        "",
        "souls",
        "",
        "matches",
        _in_ten_minutes("boss_damage"),
    ),
    Habit(
        "style_farm",
        "style",
        "Souls",
        "",
        "souls",
        "",
        "matches",
        _in_ten_minutes("net_worth"),
    ),
]


def count_habits(
    info: dict, movement: Movement, slot: int, fights: list[dict]
) -> dict[str, list[float]]:
    """key: [times, out of] for one player in one match."""
    return {
        habit.key: [float(value) for value in habit.count(movement, slot, info, fights)]
        for habit in HABITS
    }
