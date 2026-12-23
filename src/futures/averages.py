"""What each hero's players usually do at each rank, from every public match of a month.

The API gives sums for each hero and rank. Here they are kept per ten minutes, because matches at
high ranks are shorter and sums for a whole match would only show that.

A rank is 1 to 11, the tens of the API's badges.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from futures import api

DAYS = 30
RANKS = range(1, 12)
EVERYONE = "all"


@dataclass(frozen=True)
class Stat:
    key: str
    label: str
    good: str  # which way is better: "low" or "high"
    column: str  # in the API's sums for a hero
    own: str  # in the last saved numbers of one player's match, or in the player's own


STATS = [
    Stat("souls", "Souls", "high", "total_net_worth", "net_worth"),
    Stat("damage", "Damage to heroes", "high", "total_player_damage", "player_damage"),
    Stat("kills", "Kills", "high", "total_kills", "kills"),
    Stat("assists", "Assists", "high", "total_assists", "assists"),
    Stat("deaths", "Deaths", "low", "total_deaths", "deaths"),
    Stat("objectives", "Damage to objectives", "high", "total_boss_damage", "boss_damage"),
    Stat("last_hits", "Last hits", "high", "total_last_hits", "last_hits"),
    Stat("denies", "Denies", "high", "total_denies", "denies"),
]


def count_stats(player: dict, duration_s: int) -> dict[str, list[float]]:
    """key: [amount, tens of minutes] of one player in one match."""
    # The player's own totals come first: they are what the API's sums are made of, and the saved
    # numbers have a few more kills and deaths.
    known = player["stats"][-1] | {k: v for k, v in player.items() if k != "stats"}
    return {stat.key: [float(known[stat.own]), duration_s / 600] for stat in STATS}


def _per_ten(rows: list[tuple[dict, float]]) -> dict:
    """`rows` are the API's sums for one hero, each with the usual length of those matches."""
    tens = sum(row["matches"] * seconds / 600 for row, seconds in rows)
    matches = sum(row["matches"] for row, _ in rows)
    return {stat.key: sum(row[stat.column] for row, _ in rows) / tens for stat in STATS} | {
        "won": sum(row["wins"] for row, _ in rows) / matches,
        "matches": matches,
    }


def fetch_averages() -> dict:
    """{rank or "all": {hero: {stat: per ten minutes, "won": share, "matches": n}}}, JSON keys."""
    since = int(time.time()) - DAYS * 86_400
    found, together = {}, {}
    for rank in RANKS:
        of_rank = f"min_unix_timestamp={since}&min_average_badge={rank}0&max_average_badge={rank}9"
        [lengths] = api.get(f"analytics/game-stats?{of_rank}")
        seconds = lengths["avg_duration_s"]
        rows = [row for row in api.get(f"analytics/hero-stats?{of_rank}") if row["matches"]]
        found[str(rank)] = {str(row["hero_id"]): _per_ten([(row, seconds)]) for row in rows}
        for row in rows:
            together.setdefault(str(row["hero_id"]), []).append((row, seconds))
    return found | {EVERYONE: {hero: _per_ten(rows) for hero, rows in together.items()}}


def rank_shares(averages: dict) -> dict[int, float]:
    """How large a part of all matches is played at each rank."""
    counts = {r: sum(h["matches"] for h in averages[str(r)].values()) for r in RANKS}
    return {rank: count / sum(counts.values()) for rank, count in counts.items()}
