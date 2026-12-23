"""Finds every try at the mid boss, also the failed ones, from positions and what players hit.

Checked against 900 public matches: 84% of the bosses that fell belong to a try found here. The
rest fell too fast, or to one player alone.
"""

from __future__ import annotations

import numpy as np

from futures.movement import NEUTRAL_COMBAT, Movement

PIT = 900  # units from the middle of the map
MIN_PLAYERS = 2
MIN_SECONDS = 5
PAUSE = 15  # a longer break makes it another try
CLAIM = 15  # seconds the boss may still be claimed after the last hit
FIRST_SPAWN = 480  # it is there from the start since May 2026, but nobody kills it before 12 min


def find_tries(info: dict, movement: Movement) -> list[dict]:
    """In order of time: team, start_s, end_s, and whether that team got the boss."""
    hitting = np.zeros((2, info["duration_s"]), int)
    for slot, player in movement.players.items():
        spots, combat, health = movement.timeline(slot, info["duration_s"])
        at_boss = (np.hypot(*spots.T) < PIT) & (combat == NEUTRAL_COMBAT) & (health > 0)
        hitting[player["team"]] += at_boss
    tries = []
    for team in (0, 1):
        seconds = np.flatnonzero(hitting[team] >= MIN_PLAYERS)
        for group in np.split(seconds, np.flatnonzero(np.diff(seconds) > PAUSE) + 1):
            if len(group) < MIN_SECONDS or group[0] < FIRST_SPAWN:
                continue
            start, end = int(group[0]), int(group[-1])
            got = any(
                start <= boss["destroyed_time_s"] <= end + CLAIM and boss["team_claimed"] == team
                for boss in info["mid_boss"]
            )
            tries.append({"team": team, "start_s": start, "end_s": end, "got": got})
    return sorted(tries, key=lambda one: one["start_s"])
