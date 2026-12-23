"""Who played and what they did, for people to look at. The model never sees this."""

from __future__ import annotations

from futures.matches import TICK_SECONDS

UNDEFENDED = 2  # this many or fewer alive, out of six


def describe_players(info: dict, names: dict[int, str], swing: dict | None) -> list[list[dict]]:
    """Both line-ups, from the API's `match_info`, richest first. Each player has:

    hero, name                  id and name of the hero
    kills                       second of every kill
    deaths                      [second, seconds until back in the match] of every death
    saved                       [second, souls, assists], which the game saves every few minutes
    swing_kills, swing_deaths   how many of each fell within the swing
    """
    first, end = (swing["start_tick"], swing["end_tick"]) if swing else (0, 0)

    def in_swing(seconds: list[int]) -> int:
        # The same rounding as the ticks of a Match, so the players add up to the swing's totals.
        return sum(first <= second // TICK_SECONDS < end for second in seconds)

    kills: dict[int, list[int]] = {player["player_slot"]: [] for player in info["players"]}
    for player in info["players"]:
        for death in player["death_details"]:
            # Towers and creeps kill too, and are nobody's kill.
            if death["killer_player_slot"] in kills:
                kills[death["killer_player_slot"]].append(death["game_time_s"])

    def describe(player: dict) -> dict:
        deaths = [[d["game_time_s"], d["death_duration_s"]] for d in player["death_details"]]
        return {
            "hero": player["hero_id"],
            "name": names.get(player["hero_id"], f"Hero {player['hero_id']}"),
            "kills": sorted(kills[player["player_slot"]]),
            "deaths": sorted(deaths),
            "saved": [
                [0, 0, 0],
                *([s["time_stamp_s"], s["net_worth"], s["assists"]] for s in player["stats"]),
            ],
            "swing_kills": in_swing(kills[player["player_slot"]]),
            "swing_deaths": in_swing([second for second, _ in deaths]),
        }

    richest_first = sorted(info["players"], key=lambda player: -player["net_worth"])
    return [[describe(p) for p in richest_first if p["team"] == team] for team in (0, 1)]


def count_undefended(info: dict, swing: dict) -> int:
    """How many objectives and mid bosses the swing's winner took while the losers were dead.

    That is, with at most UNDEFENDED of them alive.
    """
    loser = 1 - swing["team"]
    deaths = [
        [(d["game_time_s"], d["game_time_s"] + d["death_duration_s"]) for d in p["death_details"]]
        for p in info["players"]
        if p["team"] == loser
    ]
    taken = [
        o["destroyed_time_s"]
        for o in info["objectives"]
        if o["team"] == loser and o["destroyed_time_s"] and o["team_objective_id"] != 0
    ]
    taken += [b["destroyed_time_s"] for b in info["mid_boss"] if b["team_claimed"] != loser]

    def alive(second: int) -> int:
        return sum(not any(start <= second < end for start, end in player) for player in deaths)

    return sum(
        swing["start_tick"] <= second // TICK_SECONDS < swing["end_tick"]
        and alive(second) <= UNDEFENDED
        for second in taken
    )
