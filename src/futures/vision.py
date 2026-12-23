"""Which enemies each team had on its map, second by second.

It is only in a match's full replay. The API reads the replay on its side and returns the columns
that were asked for, so the replay itself is never downloaded. Not every match has one.

What is saved: {"seen": {hero: "0110..."}}, one character per second of the match clock, "1" where
the other team had the hero on its map. The map is shared by a team: it does not tell what one
player noticed or heard.
"""

from __future__ import annotations

import json
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb

from futures.api import API, download

TICKS = 64  # a second
HERO_ICON = 1  # `m_eClass` of a hero among the icons on a team's map
WAIT_S = 3600  # a replay takes from seconds to minutes to read
AT_ONCE = 4
AGREES = 0.9  # share of the deaths that must fall on the same second in the replay
INDEX = 0x3FFF  # the part of a handle that tells which entity it is

_RULES = "m_pGameRules__m_"
_PLAYER = "m_PlayerDataGlobal__m_"
_ICON = "m_vecFOWEntities__m_"


def _latest(name: str, column: str) -> str:
    return f'last_value("{column}" order by tick) as {name}'


# A replay has a row only when something changed, so each second asks for the newest row in it, and
# read_answers carries that on until the next one.
QUERIES = [
    f'select min(tick) as tick, "{_RULES}nTotalPausedTicks" as paused '
    "from CCitadelGameRulesProxy group by 2",
    f"select tick / {TICKS} as real, entity_index, {_latest('pawn', 'm_hHeroPawn')}, "
    f"{_latest('hero', _PLAYER + 'nHeroID')}, {_latest('health', _PLAYER + 'iHealth')} "
    f'from CCitadelPlayerController where "{_PLAYER}nHeroID" > 0 group by 1, 2',
    f"select tick / {TICKS} as real, {_latest('team', 'm_iTeamNum')}, "
    f"{_latest('icon', _ICON + 'nEntIndex')}, {_latest('side', _ICON + 'nTeam')}, "
    f"{_latest('visible', _ICON + 'bVisibleOnMap')}, {_latest('class', _ICON + 'eClass')} "
    'from CCitadelTeam where "m_iTeamNum" in (2, 3) group by 1, entity_index',
]


class NoReplay(Exception):
    """The match has no replay that can be read, or it does not fit the match."""


def _ask(match_id: int) -> list[list[tuple]]:
    """The rows of each of QUERIES."""
    url = f"{API}/matches/demo/query"
    body = {"match_id": match_id, "queries": QUERIES, "format": "parquet"}
    headers = {"User-Agent": "futures/0.1", "Content-Type": "application/json"}
    request = urllib.request.Request(url, headers=headers, data=json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=60) as response:
        job = json.load(response)
    until = time.monotonic() + WAIT_S
    # Even an answer that was ready at once comes without its addresses: they are asked for here.
    while "result_urls" not in job and job["status"] != "failed":
        if time.monotonic() > until:
            raise TimeoutError("reading it took too long")  # worth another try later
        time.sleep(0 if job["status"] == "done" else 5)
        job = json.loads(download(f"{url}/{job['job_id']}"))
    if job["status"] == "failed":
        raise NoReplay(job.get("error"))
    answers = []
    with tempfile.TemporaryDirectory() as folder, duckdb.connect() as db:
        for i, address in enumerate(job["result_urls"]):
            path = Path(folder) / f"{i}.parquet"
            path.write_bytes(download(address))
            answers.append(db.execute("select * from read_parquet(?)", [str(path)]).fetchall())
    return answers


def _match_clock(pauses: list) -> list[int]:
    """The second of the replay at each second of the match, as long as it could last.

    Tick 0 is the start of the match, and ticks go on through a pause."""
    pauses = sorted((tick, paused or 0) for tick, paused in pauses)
    clock: dict[int, int] = {}
    gone = 0
    for real in range(4 * 3600):
        while pauses and pauses[0][0] <= real * TICKS:
            gone = max(gone, pauses.pop(0)[1])
        clock.setdefault(round(real - gone / TICKS), real)
    return [clock[second] for second in range(max(clock)) if second in clock]


def _carried(rows: dict[int, object], upto: int) -> list:
    """The newest of `rows` at each second."""
    held, newest = [], None
    for real in range(upto + 1):
        newest = rows.get(real, newest)
        held.append(newest)
    return held


def read_answers(pauses: list, players: list, teams: list, info: dict) -> dict:
    """What is saved of one match. Raises NoReplay if its deaths are not where `info` has them."""
    duration = info["duration_s"]
    clock = _match_clock(pauses)[: duration + 1]
    if len(clock) <= duration:
        raise NoReplay("it ends before the match does")

    rows: dict[int, dict] = {}
    for real, entity, *state in players:
        rows.setdefault(entity, {})[real] = state
    controllers = [_carried(of_one, clock[-1]) for of_one in rows.values()]
    icons: dict[int, dict] = {}
    for real, team, *state in teams:
        icons.setdefault(team, {})[real] = state
    maps = {team: _carried(of_one, clock[-1]) for team, of_one in icons.items()}

    health: dict[int, list] = {}
    seen = {player["hero_id"]: ["0"] * (duration + 1) for player in info["players"]}
    for second, real in enumerate(clock):
        heroes = {}
        for held in controllers:
            if held[real]:
                pawn, hero, left = held[real]
                heroes[pawn & INDEX] = hero
                health.setdefault(hero, [None] * (duration + 1))[second] = left
        for team, held in maps.items():
            for icon, side, visible, kind in zip(*(held[real] or [[]] * 4), strict=True):
                if visible and side != team and int.from_bytes(kind or b"", "little") == HERO_ICON:
                    hero = heroes.get(icon >> 1)
                    if hero in seen:
                        seen[hero][second] = "1"

    fits = [
        bool(marks[max(second - 2, 0)]) and marks[min(second + 2, duration)] == 0
        for player in info["players"]
        for death in player["death_details"]
        for second in [death["game_time_s"]]
        if (marks := health.get(player["hero_id"], [None] * (duration + 1)))
    ]
    if fits and sum(fits) < AGREES * len(fits):
        raise NoReplay(f"only {sum(fits)} of {len(fits)} deaths fall on the same second")
    return {"seen": {hero: "".join(marks) for hero, marks in seen.items()}}


def fetch(folder: Path, infos: list[dict]) -> None:
    """Save what is not saved yet. A match without a replay is saved as null, not asked again."""
    folder.mkdir(parents=True, exist_ok=True)

    def save(info: dict) -> None:
        match_id = info["match_id"]
        try:
            found = read_answers(*_ask(match_id), info)
        except NoReplay as reason:
            print(f"{match_id}: no vision, {reason}")
            found = None
        except urllib.error.HTTPError as error:
            print(f"{match_id}: no vision, {error}")
            if error.code not in (400, 404):  # busy or over the limit: worth another try later
                return
            found = None
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"{match_id}: no vision this time, {error}")
            return
        partial = folder / f"{match_id}.partial"
        partial.write_text(json.dumps(found, separators=(",", ":")))
        partial.rename(folder / f"{match_id}.json")

    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(save, (i for i in infos if not (folder / f"{i['match_id']}.json").exists())))


def read(folder: Path, match_id: int) -> dict[int, str] | None:
    """{hero: "0110..."} or null if it is not known."""
    path = folder / f"{match_id}.json"
    found = json.loads(path.read_text()) if path.exists() else None
    return found and {int(hero): marks for hero, marks in found["seen"].items()}
