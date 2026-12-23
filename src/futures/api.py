"""The public Deadlock API (https://api.deadlock-api.com)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

API = "https://api.deadlock-api.com/v1"
NORMAL_MODE = 1


class NoMatches(Exception):
    """The player has no public matches."""


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "futures/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def get(path: str):
    return json.loads(download(f"{API}/{path}"))


def latest_matches(account_id: int, count: int) -> list[int]:
    """Ids of the player's newest normal matches that they played to the end."""
    history = [
        match
        for match in get(f"players/{account_id}/match-history")
        if match["game_mode"] == NORMAL_MODE and not match["abandoned_time_s"]
    ]
    if not history:
        raise NoMatches(
            f"No public matches for player {account_id}. "
            "Either the id is wrong or the player keeps their matches private."
        )
    history.sort(key=lambda match: -match["start_time"])
    return [match["match_id"] for match in history[:count]]


def steam_profile(account_id: int) -> dict | None:
    profiles = get(f"players/steam?account_ids={account_id}")
    return profiles[0] if profiles else None


def career(account_id: int) -> dict[int, tuple[int, int]]:
    """(matches, won) by hero over all matches that the API knows."""
    rows = get(f"players/{account_id}/hero-stats")
    return {row["hero_id"]: (row["matches_played"], row["wins"]) for row in rows}


def usual_rank(account_ids: list[int]) -> int | None:
    """The middle rank (1-11) of those who have one."""
    found = []
    for start in range(0, len(account_ids), 100):
        some = ",".join(map(str, account_ids[start : start + 100]))
        found += [one["rank"] for one in get(f"players/rank?account_ids={some}") if one["rank"]]
    return sorted(found)[len(found) // 2] if found else None


def matches_at(rank: int, start: int, end: int, count: int) -> list[int]:
    """Ids of normal matches between two moments whose players average this rank."""
    found = get(
        f"matches/metadata?min_average_badge={rank}0&max_average_badge={rank}9"
        f"&min_unix_timestamp={start}&max_unix_timestamp={end}&limit={count}"
        "&game_mode=normal&include_info=true"
    )
    return [match["match_id"] for match in found if not match.get("not_scored")]


def rank_badge(account_id: int) -> int:
    """Ten times the rank plus its step, or 0 without ranked matches."""
    try:
        return get(f"players/{account_id}/rank")["badge"] or 0
    except urllib.error.HTTPError as problem:
        if problem.code == 404:
            return 0
        raise
