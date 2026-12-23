"""Every team fight of a match: the odds as it began, what it was worth, and how it went.

One entry per fight, in the order the teams met. Pairs are [team 0, team 1], and players go by their
hero.

contact_s, first_death_s, last_death_s
near, coming, items   how the teams stood as they met (see fight_odds.Opening), or null
health                added up over those near, in full health bars, or null
chance                team 0's chance of winning the fight, or null if one side was not there yet
why                   how far each thing moved that chance from 50%, or null. In order: players,
                      players on the way, missing health, items, how the match stood
worth                 for each team, what real matches say it had to win and lose (see
                      real_fights.py), or null if there are too few to say
fallen                deaths on each side
winner                the team with clearly fewer deaths, or null for a trade
match_chance          team 0's chance of winning the match, before and a minute after the fight
there                 who was near as it began, or killed or died in it
took_part             how many that is on each side: a fight often grows after it began
home                  the team in whose base it was, or null
kills, deaths         by hero, as strings because JSON has no other keys
arrived               how those who were there came to be, by hero: "went" there before it began,
                      "helped" by coming after it began, "caught" when the enemies came to them,
                      or "there" already. It tells how they moved, not what they meant to do
map                   where everyone was (see fight_map.py)
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

import numpy as np

from futures.fight import (
    BEFORE_CONTACT,
    MIN_DEATHS,
    MOVED_AWAY,
    NEAR,
    first_contact,
    group_deaths,
)
from futures.fight_map import trace_fight
from futures.fight_odds import CLEAR_MARGIN, WARM_UP, FightOdds, read_opening
from futures.matches import TICK_SECONDS
from futures.movement import Movement
from futures.real_fights import RealFights

PATRONS = ((-1279, -8034), (1279, 8049))  # in game units
BASE = 3000  # units around the Patron
WORTH_TICKS = 4  # the two minutes in which a fight and what follows it play out


def _home(place: np.ndarray) -> int | None:
    away = [np.hypot(*(place - patron)) for patron in PATRONS]
    return int(np.argmin(away)) if min(away) < BASE else None


def _arrivals(
    movement: Movement, there: list[int], near: list[int], contact: int, place: np.ndarray
) -> dict[int, str]:
    """How each player in `there` got into the fight. `near` are those close as it began."""
    before = max(contact - BEFORE_CONTACT, 0)
    came = {
        slot: movement.distance(slot, before, place)[0] - movement.distance(slot, contact, place)[0]
        for slot in near
        if movement.alive(slot, before)
    }

    def how(slot: int) -> str:
        if slot not in near:
            return "helped"
        if came.get(slot, 0) >= MOVED_AWAY:
            return "went"
        team = movement.players[slot]["team"]
        foes = [far for other, far in came.items() if movement.players[other]["team"] != team]
        return "caught" if foes and np.median(foes) >= MOVED_AWAY else "there"

    return {slot: how(slot) for slot in there}


def list_fights(
    info: dict,
    movement: Movement,
    chances: np.ndarray,
    odds: FightOdds,
    costs: dict[int, int],
    real: RealFights | None,
    radius: float,
) -> list[dict]:
    """`chances` are team 0's of winning the match at every tick. `radius` is that of the map."""
    heroes = {slot: player["hero_id"] for slot, player in movement.players.items()}
    teams = [[s for s, p in movement.players.items() if p["team"] == t] for t in (0, 1)]
    deaths = sorted(
        (d["game_time_s"], d["death_pos"]["x"], d["death_pos"]["y"], slot, d["killer_player_slot"])
        for slot, player in movement.players.items()
        for d in player["death_details"]
        if d["game_time_s"] >= WARM_UP
    )
    listed = []
    for fight in group_deaths(deaths):
        if len(fight) < MIN_DEATHS:
            continue
        place = np.median([d[1:3] for d in fight[:MIN_DEATHS]], axis=0)
        first, last = fight[0][0], fight[-1][0]
        contact = first_contact(movement, teams, first, place)
        tick = min(contact // TICK_SECONDS, len(chances) - 1)
        before = float(chances[tick])
        opening = read_opening(movement, teams, costs, contact, place)
        chance = why = None
        if opening:
            opening = replace(opening, match_chance=float(np.clip(before, 0.01, 0.99)))
            chance = round(float(odds.chance([opening])[0]), 3)
            why = odds.reasons(opening)
        died = Counter(heroes[d[3]] for d in fight)
        killed = Counter(heroes[d[4]] for d in fight if d[4] in heroes)
        near = [
            slot
            for slot in heroes
            if movement.alive(slot, contact) and movement.distance(slot, contact, place)[0] < NEAR
        ]
        there = {*near, *(d[3] for d in fight), *(d[4] for d in fight if d[4] in heroes)}
        arrived = _arrivals(movement, sorted(there), near, contact, place)
        fallen = [sum(movement.players[d[3]]["team"] == team for d in fight) for team in (0, 1)]
        clear = abs(fallen[0] - fallen[1]) >= CLEAR_MARGIN
        after = last // TICK_SECONDS + 2
        over = after >= len(chances)
        listed.append(
            {
                "contact_s": contact,
                "first_death_s": first,
                "last_death_s": last,
                "near": opening and opening.near,
                "coming": opening and opening.coming,
                "health": opening and opening.health,
                "items": opening and opening.items,
                "revives": opening and opening.revives,
                "chance": chance,
                "why": why,
                "worth": [
                    real and real.worth(share, tick, WORTH_TICKS, info["match_id"])
                    for share in (before, 1 - before)
                ],
                "fallen": fallen,
                "winner": int(fallen[0] > fallen[1]) if clear else None,
                "match_chance": [
                    round(before, 3),
                    1 - info["winning_team"] if over else round(float(chances[after]), 3),
                ],
                "there": sorted(heroes[slot] for slot in there),
                "took_part": [sum(slot in there for slot in team) for team in teams],
                "home": _home(place),
                "arrived": {str(heroes[slot]): how for slot, how in arrived.items()},
                "kills": {str(hero): n for hero, n in killed.items()},
                "deaths": {str(hero): n for hero, n in died.items()},
                "map": trace_fight(
                    info, {"contact_s": contact, "last_death_s": last}, last, radius
                ),
            }
        )
    # Of two fights at the same time the later one can have the longer build-up.
    return sorted(listed, key=lambda fight: fight["contact_s"])
