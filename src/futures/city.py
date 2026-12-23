"""The map of the whole match: lanes, towers and when they fell, and where players died.

All places are shares of the square map picture, from 0 to 1, with y growing downwards.
"""

from __future__ import annotations

# The API's `team_objective_id` of the towers it also gives a place for.
_TOWERS = {1: "tier1_1", 3: "tier1_3", 4: "tier1_4", 5: "tier2_1", 7: "tier2_3", 8: "tier2_4"}
_TOWERS |= {9: "titan", 0: "core"}
# Everything that can fall, by `team_objective_id`. 9 is only the Patron's first phase: the
# match goes on for a minute or two, until the core falls.
KINDS = {i: "guardian" for i in (1, 2, 3, 4)} | {i: "walker" for i in (5, 6, 7, 8)}
KINDS |= {9: "patron", 10: "shrine", 11: "shrine"}
KINDS |= {i: "base_guardian" for i in (12, 13, 14, 15)}
# The API places the corner of each icon. These lead from there to its middle.
_TO_MIDDLE = {"core": (0.15, 0.04)}
_USUAL = (0.05, 0.05)


def on_map(x: float, y: float, radius: float) -> list[float]:
    """Game units to shares. `radius` is half the side of the square the picture covers."""
    return [round((x + radius) / (2 * radius), 4), round((radius - y) / (2 * radius), 4)]


def describe_city(info: dict, city: dict) -> dict:
    """`city` is the API's map description."""
    towers = []
    for objective in info["objectives"]:
        name = _TOWERS.get(objective["team_objective_id"])
        if name is None:
            continue
        corner = city["objective_positions"][f"team{objective['team']}_{name}"]
        right, down = _TO_MIDDLE.get(name, _USUAL)
        towers.append(
            {
                "team": objective["team"],
                "big": name in ("titan", "core"),
                "x": round(corner["left_relative"] + right, 4),
                "y": round(corner["top_relative"] + down, 4),
                "gone_s": objective["destroyed_time_s"] or None,
            }
        )
    radius = city["radius"]
    lanes = [
        [
            on_map(lane["origin"][0] + x, lane["origin"][1] + y, radius)
            for x, y, _ in lane["P0_points"]
        ]
        for lane in city["zipline_paths"]
    ]
    deaths = [
        [d["game_time_s"], player["team"], d["death_pos"]["x"], d["death_pos"]["y"]]
        for player in info["players"]
        for d in player["death_details"]
    ]
    bosses = [[b["destroyed_time_s"], b["team_claimed"]] for b in info["mid_boss"]]
    return {
        "lanes": lanes,
        "towers": towers,
        "deaths": [[at, team, *on_map(x, y, radius)] for at, team, x, y in sorted(deaths)],
        "bosses": bosses,
        # [second, team that lost it, kind]
        "fallen": sorted(
            [o["destroyed_time_s"], o["team"], KINDS[o["team_objective_id"]]]
            for o in info["objectives"]
            if o["destroyed_time_s"] and o["team_objective_id"] in KINDS
        ),
    }
