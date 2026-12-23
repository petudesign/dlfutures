"""Second-by-second positions around the fight, as shares of the map picture (0–1)."""

from __future__ import annotations

import numpy as np

from futures.city import on_map
from futures.movement import Movement

LEAD_IN = 15
AFTERMATH = 4
WELL_KNOWN = 800  # game units
AROUND = 5000  # units: whoever stays further than this from the one player that matters is left out


def trace_fight(info: dict, fight: dict, until: int, radius: float) -> dict:
    """From just before the teams met until `until`, or the end of the fight if that is later."""
    first = max(fight["contact_s"] - LEAD_IN, 0)
    last = min(max(fight["last_death_s"] + AFTERMATH, until), info["duration_s"])
    return trace(Movement(info), first, last, radius)


def trace(
    movement: Movement, first: int, last: int, radius: float, around: int | None = None
) -> dict:
    """Everyone's way from `first` to `last`, or only of those who came near the hero `around`.

    `radius` is half the side of the square the map picture covers, in game units.

    Each player has one [x, y, sure] per second from `from_s` on, or null while dead. `sure` is 0
    where the recording leaves the position open by more than WELL_KNOWN.
    """
    seconds = range(first, last + 1)
    known = {
        slot: [movement.position(slot, s) if movement.alive(slot, s) else None for s in seconds]
        for slot in movement.players
    }
    middle = next(
        (known[slot] for slot, p in movement.players.items() if p["hero_id"] == around), None
    )

    def came_near(path: list) -> bool:
        return any(
            one and other and np.hypot(*(one[0] - other[0])) < AROUND
            for one, other in zip(path, middle, strict=True)
        )

    return {
        "from_s": first,
        "to_s": last,
        "players": [
            {
                "team": player["team"],
                "hero": player["hero_id"],
                "path": [
                    spot and [*on_map(*spot[0], radius), int(spot[1] <= WELL_KNOWN)]
                    for spot in known[slot]
                ],
            }
            for slot, player in movement.players.items()
            if middle is None or came_near(known[slot])
        ],
    }
