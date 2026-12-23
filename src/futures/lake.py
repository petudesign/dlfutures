"""Training data from deadlock-api's public data lake (https://deadlock-api.com/data-dumps)."""

from __future__ import annotations

import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb

from futures.matches import Match, build_match

MANIFEST = "https://data.deadlock-api.com/v2/manifest.json"
MIN_BADGE = 85  # high-rank matches only, as the closest public thing to tournament play
_COLUMNS = """
    match_id, player_slot, duration_s, winning_team, team, hero_id,
    "death_details.game_time_s" AS deaths,
    "objectives.team_objective" AS objective_names,
    "objectives.team" AS objective_teams,
    "objectives.destroyed_time_s" AS objective_times,
    "mid_boss.team_claimed" AS boss_teams,
    "mid_boss.destroyed_time_s" AS boss_times
"""


def fetch(folder: Path, days: int) -> None:
    """Save every high-rank match of the last `days` days, a few columns only."""
    folder.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(MANIFEST, headers={"User-Agent": "futures/0.1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        manifest = json.load(response)
    since = time.time() - days * 86_400
    files = [
        file["key"]
        for file in manifest["tables"]["match_player"]["files"]
        if file.get("min_start_time", 0) >= since
    ]
    duckdb.connect().execute("INSTALL vortex; INSTALL httpfs")

    def save(key: str) -> None:
        target = folder / f"{Path(key).stem}.parquet"
        if target.exists():
            return
        partial = target.with_suffix(".partial")
        connection = duckdb.connect()
        connection.execute("LOAD vortex; LOAD httpfs; SET threads = 4")
        connection.execute(
            f"""COPY (
                SELECT {_COLUMNS} FROM read_vortex('{manifest["public_url"]}/{key}')
                WHERE average_badge >= {MIN_BADGE} AND game_mode = 'Normal'
                  AND NOT not_scored AND match_outcome = 'TeamWin'
            ) TO '{partial}' (FORMAT parquet)"""
        )
        partial.rename(target)  # an interrupted download never looks finished

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, files))


def load(folder: Path) -> list[Match]:
    """All complete saved matches, without duplicates, oldest first."""
    rows = duckdb.execute(
        f"""
        SELECT match_id, any_value(duration_s), any_value(winning_team),
               list(team ORDER BY team, player_slot), list(hero_id ORDER BY team, player_slot),
               list(deaths ORDER BY team, player_slot),
               any_value(objective_names), any_value(objective_teams), any_value(objective_times),
               any_value(boss_teams), any_value(boss_times)
        FROM (SELECT DISTINCT ON (match_id, player_slot) * FROM '{folder}/*.parquet')
        GROUP BY match_id HAVING count(*) = 12 ORDER BY match_id
        """
    ).fetchall()
    return [match for row in rows if (match := from_row(row)) is not None]


def from_row(row: tuple) -> Match | None:
    """One grouped row as a match, or None unless it is six against six."""
    match_id, duration, winner, teams, heroes, deaths, names, owners, times, claimers, killed = row
    teams = [_team(team) for team in teams]
    if teams != [0] * 6 + [1] * 6:
        return None
    return build_match(
        match_id,
        duration,
        _team(winner),
        [heroes[:6], heroes[6:]],
        [(s, 1 - team) for team, seconds in zip(teams, deaths, strict=True) for s in seconds],
        [
            (second, 1 - _team(owner))
            for name, owner, second in zip(names, owners, times, strict=True)
            if second and name != "Core"  # a time of 0 means it survived
        ],
        [(second, _team(team)) for team, second in zip(claimers, killed, strict=True)],
    )


def _team(value: str) -> int:
    return {"Team0": 0, "Team1": 1}[value]
