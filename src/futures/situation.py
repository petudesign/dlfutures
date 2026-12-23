"""How the teams stood at one second of the match: souls, objectives, bosses, new big items."""

from __future__ import annotations

RECENT_SECONDS = 240
BIG_ITEM = 6400  # souls, the price of the top tier


def describe_situation(
    info: dict, names: dict[int, str], items: dict[int, dict], second: int
) -> dict:
    """`items` are the API's items by id. Pairs are [team 0, team 1]."""

    # The last saved numbers, minutes old at worst. Estimating forward from the next save would
    # let in what the fight itself changed.
    times = [s["time_stamp_s"] for p in info["players"] for s in p["stats"]]
    saved_at = max((at for at in times if at <= second), default=None)

    def souls(player: dict) -> int:
        return sum(s["net_worth"] for s in player["stats"] if s["time_stamp_s"] == saved_at)

    def big_items(player: dict) -> list[dict]:
        return [
            {
                "team": player["team"],
                "hero": names.get(player["hero_id"], "?"),
                "item": items[bought["item_id"]]["name"],
                "seconds_before": second - bought["game_time_s"],
            }
            for bought in player["items"]
            if 0 <= second - bought["game_time_s"] <= RECENT_SECONDS
            and (items.get(bought["item_id"], {}).get("cost") or 0) >= BIG_ITEM
        ]

    players = info["players"]
    destroyed = [
        o["team"]
        for o in info["objectives"]
        if 0 < o["destroyed_time_s"] <= second and o["team_objective_id"] != 0
    ]
    bosses = [b["team_claimed"] for b in info["mid_boss"] if b["destroyed_time_s"] <= second]
    recent = [item for player in players for item in big_items(player)]
    return {
        "second": second,
        "souls": [sum(souls(p) for p in players if p["team"] == t) for t in (0, 1)],
        "souls_at": saved_at,
        "objectives": [destroyed.count(1 - team) for team in (0, 1)],
        "bosses": [bosses.count(team) for team in (0, 1)],
        "big_items": sorted(recent, key=lambda item: item["seconds_before"]),
    }
