"""Every death of a match: who was near, what fell while the player was dead, and where it was.

second          when, on the match clock
hero, team      who died
killer          the hero that did it, or null for a tower, a camp or the like
alone           no living teammate was near as it happened, as in habits.py
mates, foes     living teammates and enemies near that place shortly before (see BEFORE)
hidden          how many of those enemies the team did not have on its map then, or null if the
                match has no replay to tell it (see vision.py)
first           the first to fall in a fight the team lost, as in habits.py
dead_s          how long the player was out
risk            how the risk of dying rose before it (see risk.py), or null at the very start
lost            what the team lost in that time: kinds as in city.py, and "boss" for a mid boss
map             where those who were near went (see fight_map.py), only in a match file. Enemies
                have `seen` too if it is known: "1" for each second they were on the team's map
"""

from __future__ import annotations

import numpy as np

from futures.city import KINDS
from futures.fight_map import AFTERMATH, LEAD_IN, trace
from futures.habits import COMPANY, is_alone, opened_fight
from futures.movement import Movement
from futures.risk import DeathRisk, trace_risk

BEFORE = 10  # seconds: about when it could still have gone otherwise
WARNED = 5  # seconds: a risk that rose earlier than this left some time to act
FLAGS = ("warned", "alone", "outnumbered", "first", "lost", "unseen")


def list_deaths(
    info: dict, movement: Movement, risk: DeathRisk, seen: dict[int, str] | None = None
) -> list[dict]:
    """`seen` is what vision.py knows of the match, if anything."""
    risks = trace_risk(risk, info, movement)
    listed = []
    for slot, player in movement.players.items():
        team = player["team"]
        for death in player["death_details"]:
            second, out = death["game_time_s"], death["death_duration_s"]
            spot = np.array([death["death_pos"][axis] for axis in "xy"])
            earlier = max(second - BEFORE, 0)
            close_by = [
                other
                for s, other in movement.players.items()
                if s != slot
                and movement.alive(s, earlier)
                and movement.distance(s, earlier, spot)[0] < COMPANY
            ]
            near = [other["team"] for other in close_by]
            hidden = seen and [
                other["hero_id"]
                for other in close_by
                if other["team"] != team and seen[other["hero_id"]][earlier] == "0"
            ]
            killer = movement.players.get(death["killer_player_slot"])
            fell = [
                KINDS[o["team_objective_id"]]
                for o in info["objectives"]
                if o["team"] == team
                and o["team_objective_id"] in KINDS
                and o["destroyed_time_s"]
                and second < o["destroyed_time_s"] <= second + out
            ]
            bosses = [
                "boss"
                for b in info["mid_boss"]
                if b["team_claimed"] == 1 - team and second < b["destroyed_time_s"] <= second + out
            ]
            listed.append(
                {
                    "second": second,
                    "hero": player["hero_id"],
                    "team": team,
                    "killer": killer and killer["hero_id"],
                    "alone": is_alone(movement, slot, second, spot),
                    "mates": near.count(team),
                    "foes": near.count(1 - team),
                    "hidden": None if hidden is None else len(hidden),
                    "first": bool(opened_fight(movement, slot, second)),
                    "dead_s": out,
                    "risk": risks.get((slot, second)),
                    "lost": bosses + fell,
                }
            )
    return sorted(listed, key=lambda death: death["second"])


def flags(death: dict) -> dict[str, bool | None]:
    """What can be said of a death. More than one can be true, and null is not known."""
    return {
        "warned": bool(death["risk"]) and (death["risk"]["lead"] or 0) >= WARNED,
        "alone": death["alone"],
        "outnumbered": death["foes"] > death["mates"] + 1,
        "first": death["first"],
        "lost": bool(death["lost"]),
        "unseen": None if death["hidden"] is None else death["hidden"] > 0,
    }


def with_maps(
    info: dict,
    movement: Movement,
    deaths: list[dict],
    radius: float,
    seen: dict[int, str] | None = None,
) -> list[dict]:
    """The same deaths, each with its map."""

    def draw(death: dict) -> dict:
        first = max(death["second"] - LEAD_IN, 0)
        last = min(death["second"] + AFTERMATH, info["duration_s"])
        drawn = trace(movement, first, last, radius, around=death["hero"])
        for player in drawn["players"]:
            if seen and player["team"] != death["team"]:
                player["seen"] = seen[player["hero"]][first : last + 1]
        return drawn

    return [death | {"map": draw(death)} for death in deaths]
