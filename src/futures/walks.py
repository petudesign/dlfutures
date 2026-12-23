"""Where everyone was through a whole match, for watching it on the map from start to end.

{"schema_version", "match_id", "players": [{
    "team", "hero",
    "x", "y"    a place for every second, in ten-thousandths of the map picture, or null while dead
    "sure"      a "1" or "0" for every second: whether the recording settles the place
    "health"    in percent, for every second
    "seen"      a "1" or "0" for every second: whether the other team had them on its map.
                Missing if there is no replay to tell it
    "carried"   see purchases.carried
}]}
"""

from __future__ import annotations

from futures.city import on_map
from futures.fight_map import WELL_KNOWN
from futures.movement import Movement
from futures.purchases import carried

WALKS_VERSION = 2
FINE = 10_000


def walk_all(
    match_id: int,
    movement: Movement,
    radius: float,
    items: dict[int, dict],
    seen: dict[int, str] | None = None,
) -> dict:
    """`radius` is the size of the map as in city.on_map, and `seen` is from vision.read."""
    seconds = range(movement.duration + 1)

    def walk(slot: int, player: dict) -> dict:
        spots = [movement.position(slot, s) if movement.alive(slot, s) else None for s in seconds]
        places = [spot and on_map(*spot[0], radius) for spot in spots]
        return {
            "team": player["team"],
            "hero": player["hero_id"],
            **{
                axis: [place and round(place[i] * FINE) for place in places]
                for i, axis in enumerate("xy")
            },
            "sure": "".join(str(int(bool(spot) and spot[1] <= WELL_KNOWN)) for spot in spots),
            "carried": carried(player, items),
            "health": [round(100 * movement.health(slot, s)) for s in seconds],
        } | ({"seen": seen[player["hero_id"]][: len(seconds)]} if seen else {})

    return {
        "schema_version": WALKS_VERSION,
        "match_id": match_id,
        "players": [walk(slot, player) for slot, player in movement.players.items()],
    }
