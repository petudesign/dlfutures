"""Everything the player page shows, for any player: `report_player` gives the JSON it reads.

schema_version  18
updated_at      when the matches were looked up, in Unix seconds
account_id, name
avatar          whether <account_id>.jpg lies next to the report
rank            {"badge", "name"}, or null
compared_with   the rank everything is held against, {"rank", "name", "own"}. For a player without
                a rank it is the usual one in their matches, and `own` is false. `old` tells that
                the averages were corrected to the time of the matches (see scoreboard.catch_up)
form            how the player does for their rank (see form.py), or null
boards          the player against that rank and everyone (see scoreboard.py): under "all", and
                under each hero with enough matches
findings        the lines of the boards that matter most (see scoreboard.pick_findings)
trends          what has changed in the newest matches (see trend.py), or null with too few
pool            the heroes played, with all matches ever on them and what is usual at that rank
turns           where lost matches turned: how many had a lost fight, a mid boss, objectives
leads           lost matches in which the team was clearly ahead for two minutes, and how usual
                that is
deaths          the player's deaths in these matches, the newest match first (see deaths.py), with
                `match_id` and `killer_name`, and of the risk only its `lead`. `others` is how often
                the same was true of the deaths of the other players in these matches
mid_boss        the team's tries when behind, level and ahead, and how often it then lost
fights          the player's clearly decided fights by the odds they began at: how many there were,
                how many were won, and how many the odds promised
fights_verdict  whether chance could explain the difference: "better", "worse", "same", "too few"
fights_sure     how sure a "better" or "worse" is, "yes" or "likely" as in scoreboard.py, or "no"
matches         newest first. `chance` is the player's team's chance at every tick, and `turn` the
                two minutes that moved it most, or null. Its `spot` is where on the map most of
                those who fell then did, or null if nobody fell
Other players are only counted together: nothing in the file tells who they were.
"""

from __future__ import annotations

import math
from collections import Counter

import numpy as np
from scipy.stats import binom

from futures.averages import count_stats
from futures.city import on_map
from futures.deaths import FLAGS, flags
from futures.form import judge_form
from futures.habits import LOW_ODDS, count_habits
from futures.matches import TICK_SECONDS, from_api
from futures.mid_boss import find_tries
from futures.model import MatchModel
from futures.movement import Movement
from futures.parting import list_partings
from futures.peers import Peers
from futures.scoreboard import (
    LIKELY,
    MIN_MATCHES,
    SURE,
    Usual,
    catch_up,
    compare_with_rank,
    corrected,
    pick_findings,
)
from futures.style import link_axes, measure_style
from futures.swing import find_swing
from futures.trend import find_trends

SCHEMA_VERSION = 18
MIN_EVENTS = 30
RESAMPLES = 4000
COMFORT_MATCHES = 40  # on one hero, ever
COMFORT_PICKS = 3  # at most, or the word would mean nothing
SITUATIONS = {"behind": (0, 0.4), "level": (0.4, 0.6), "ahead": (0.6, 1.01)}
CLEARLY_AHEAD = 0.7
HELD_TICKS = 4  # two minutes: a lead of one moment is no lead
SETTLED_TICKS = 10  # leads in the first five minutes mean little
MIN_TRIES = 20
FIGHT_KILLS = 2  # that many more kills than the other side


def _chance_of(chance: np.ndarray, team: int) -> np.ndarray:
    return chance if team == 0 else 1 - chance


def _tries(info: dict, movement: Movement, chance: np.ndarray) -> list[dict]:
    """Both teams' tries at the mid boss, each with that team's chance as it began."""
    return [
        one
        | {
            "chance": float(
                _chance_of(chance, one["team"])[
                    min(one["start_s"] // TICK_SECONDS, len(chance) - 1)
                ]
            ),
            "lost": info["winning_team"] != one["team"],
        }
        for one in find_tries(info, movement)
    ]


def _best_of_loser(chance: np.ndarray, winner: int) -> float:
    """The best chance that the losing team held for HELD_TICKS on end."""
    lost = _chance_of(chance, 1 - winner)[SETTLED_TICKS:]
    if len(lost) < HELD_TICKS:
        return 0.0
    return float(np.lib.stride_tricks.sliding_window_view(lost, HELD_TICKS).min(axis=1).max())


def _by_situation(tries: list[dict]) -> dict[str, dict]:
    return {
        name: {
            "tries": len(some),
            "got": sum(one["got"] for one in some),
            "lost": sum(one["lost"] for one in some),
        }
        for name, (low, high) in SITUATIONS.items()
        for some in [[one for one in tries if low <= one["chance"] < high]]
    }


def own_fights(fights: list[dict], team: int, hero: int) -> list[dict]:
    """The fights (see fight_list.py) this player was in, with their own team's odds."""
    return [
        {
            "chance": fight["chance"] if team == 0 else 1 - fight["chance"],
            "won": None if fight["winner"] is None else fight["winner"] == team,
        }
        for fight in fights
        if hero in fight["there"] and fight["chance"] is not None
    ]


def _fights_by_odds(fights: list[dict]) -> dict[str, dict]:
    # The odds are about clearly decided fights, so trades have no place in the count.
    decided = [fight for fight in fights if fight["won"] is not None]
    return {
        name: {
            "fights": len(some),
            "won": sum(fight["won"] for fight in some),
            "expected": round(sum(fight["chance"] for fight in some), 1),
        }
        for name, (low, high) in SITUATIONS.items()
        for some in [[fight for fight in decided if low <= fight["chance"] < high]]
    }


def judge_results(matches: list[list[dict]], seed: int = 0) -> tuple[str, str]:
    """Whether the player's teams won more or fewer of these fights than the odds promised, and
    how sure that is."""
    gaps = np.array(
        [sum(f["won"] - f["chance"] for f in m if f["won"] is not None) for m in matches]
    )
    if sum(f["won"] is not None for m in matches for f in m) < MIN_EVENTS:
        return "too few", "no"
    # Whole matches are drawn again, since the fights of one match are not independent.
    rng = np.random.default_rng(seed)
    again = gaps[rng.integers(0, len(gaps), (RESAMPLES, len(gaps)))].sum(axis=1)
    for confidence, sure in ((SURE, "yes"), (LIKELY, "likely")):
        tail = (1 - confidence) / 2
        low, high = np.quantile(again, [tail, 1 - tail])
        if low > 0 or high < 0:
            return "better" if low > 0 else "worse", sure
    return "same", "no"


def _list_deaths(matches: list[dict]) -> dict:
    others = [found for match in matches for found in match["_others_deaths"]]
    return {
        "own": [death for match in matches for death in match["_deaths"]],
        "others": {
            flag: round(sum(known) / max(len(known), 1), 3)
            for flag in FLAGS
            for known in [[found[flag] for found in others if found[flag] is not None]]
        },
    }


def usual_numbers(model: MatchModel, recordings) -> dict:
    """What is usual in public matches: how tries at the mid boss end and leads are lost."""
    tries, best = [], []
    for info in recordings:
        chance = model.chance(model.states(from_api(info)))
        tries += _tries(info, Movement(info), chance)
        best.append(_best_of_loser(chance, info["winning_team"]))
    return {
        "matches": len(best),
        "mid_boss": _by_situation(tries),
        "lead_lost": round(float(np.mean(np.array(best) > CLEARLY_AHEAD)), 3),
    }


def _count(info: dict, movement: Movement, me: dict, fights: list[dict]) -> dict:
    habits = count_habits(info, movement, me["player_slot"], fights)
    habits["kill_share"] = habits.pop("kills")  # the stats have a "kills" of their own
    return habits | count_stats(me, info["duration_s"])


def judge_pool(matches: list[dict], career: dict[int, tuple[int, int]], averages: dict) -> list:
    """The heroes of these matches, most played first. `career` has (matches, won) ever by hero.

    label  "new" for a hero played little, "struggle" for one that wins less than usual by more
           than chance explains (once in twenty), "comfort" for the rest of the player's most played
           heroes ever, and "known" for all others
    """
    played = {hero: ever for hero, (ever, _) in career.items()}
    for hero, count in Counter(match["hero"] for match in matches).items():
        played[hero] = max(played.get(hero, 0), count)
    favourites = sorted(played, key=played.get, reverse=True)[:COMFORT_PICKS]
    pool = []
    for hero, count in Counter(match["hero"] for match in matches).most_common():
        own = [match for match in matches if match["hero"] == hero]
        ever, ever_won = career.get(hero, (0, 0))
        ever, ever_won = max(ever, count), max(ever_won, sum(match["won"] for match in own))
        usual = averages[str(hero)]["won"] if str(hero) in averages else 0.5
        by_chance = binom.cdf(ever_won, ever, usual)
        if ever < COMFORT_MATCHES:
            label = "new"
        elif by_chance < 0.05:
            label = "struggle"
        else:
            label = "comfort" if hero in favourites else "known"
        pool.append(
            {
                "hero": hero,
                "name": own[0]["hero_name"],
                "matches": count,
                "won": sum(match["won"] for match in own),
                "ever": ever,
                "ever_won": ever_won,
                "usual_won": round(usual, 3),
                "label": label,
                "fights": _fights_by_odds([one for match in own for one in match["_fights"]]),
            }
        )
    return pool


def _spot_of(info: dict, start: int, end: int, radius: float) -> list[float] | None:
    """Where players fell from tick `start` to `end`: the one place closest to all others."""
    fallen = [
        (d["death_pos"]["x"], d["death_pos"]["y"])
        for player in info["players"]
        for d in player["death_details"]
        if start <= d["game_time_s"] // TICK_SECONDS < end
    ]
    if not fallen:
        return None
    return on_map(
        *min(fallen, key=lambda one: sum(math.dist(one, other) for other in fallen)), radius
    )


def read_match(
    model: MatchModel,
    info: dict,
    account_id: int,
    names: dict[int, str],
    fights: list[dict],
    deaths: list[dict],
    radius: float,
) -> dict:
    """One match from the player's side, with its fights as in fight_list.py and its deaths
    as in deaths.py. `radius` is the size of the map as in city.on_map.

    Keys that start with _ are only for the totals.
    """
    match, movement = from_api(info), Movement(info)
    me = next(p for p in info["players"] if p["account_id"] == account_id)
    team = me["team"]
    all_chances = model.chance(model.states(match))
    chance = _chance_of(all_chances, team)
    swing = find_swing(match, all_chances.tolist())
    turn = None
    if swing:
        start, end = swing["start_tick"], swing["end_tick"]
        turn = {
            "start_tick": start,
            "end_tick": end,
            "before": round(float(chance[start]), 3),
            "after": round(float(chance[end]), 3),
            "kills": swing["kills"],
            "objectives": swing["objectives"][0],
            "mid_boss": swing["bosses"][0] > 0,
            "spot": _spot_of(info, start, end, radius),
            "deaths": sum(
                start <= d["game_time_s"] // TICK_SECONDS < end for d in me["death_details"]
            ),
        }
    own = own_fights(fights, team, me["hero_id"])
    return {
        "match_id": info["match_id"],
        "start_time": info["start_time"],
        "duration_s": info["duration_s"],
        "hero": me["hero_id"],
        "hero_name": names.get(me["hero_id"], f"Hero {me['hero_id']}"),
        "team": team,
        "won": match.winner == team,
        "kills": me["kills"],
        "deaths": me["deaths"],
        "assists": me["assists"],
        "chance": [round(float(c), 3) for c in chance],
        "turn": turn,
        "fights": len(own),
        "low_odds": sum(fight["chance"] < LOW_ODDS for fight in own),
        "_fights": own,
        "_deaths": [
            {key: value for key, value in death.items() if key not in ("team", "risk")}
            | {
                "match_id": info["match_id"],
                "killer_name": names.get(death["killer"]),
                "lead": death["risk"] and death["risk"]["lead"],
            }
            for death in deaths
            if death["hero"] == me["hero_id"]
        ],
        "_partings": [
            {key: value for key, value in one.items() if key != "team"}
            | {"match_id": info["match_id"], "mate_name": names.get(one["mate"])}
            for one in list_partings(movement)
            if one["hero"] == me["hero_id"]
        ],
        "_others_deaths": [flags(death) for death in deaths if death["hero"] != me["hero_id"]],
        "_tries": [t for t in _tries(info, movement, all_chances) if t["team"] == team],
        "_counts": _count(info, movement, me, fights),
        "_others": [
            (other["hero_id"], _count(info, movement, other, fights))
            for other in info["players"]
            if other is not me
        ],
        "_best_of_loser": _best_of_loser(all_chances, match.winner),
    }


def report_player(
    account_id: int,
    profile: dict,
    matches: list[dict],
    usual: dict,
    compared_with: dict,
    averages: dict,
    usual_rate: Usual,
    form_model: dict,
    career: dict[int, tuple[int, int]],
    updated_at: int,
    peers: Peers | None = None,
) -> dict:
    """Totals over `matches`, as read by `read_match`. `profile` has name, avatar and rank.

    `averages` are those of averages.py, and `usual_rate` is from scoreboard.usual_from.
    """
    rank = compared_with["rank"]
    counts = [(match["hero"], match["_counts"]) for match in matches]
    newest = sorted(matches, key=lambda match: -match["start_time"])
    trends = find_trends(
        [(match["hero"], match["_counts"]) for match in newest],
        [match["_others"] for match in newest],
        rank,
        usual_rate,
    )
    of_rank = averages[str(rank)]
    if compared_with["old"]:
        factors = catch_up([one for m in matches for one in m["_others"]], rank, usual_rate)
        usual_rate = corrected(usual_rate, factors)
        of_rank = {
            hero: {key: rate * factors.get(key, (1.0, 0.0))[0] for key, rate in rates.items()}
            for hero, rates in of_rank.items()
        }
    else:
        factors = {}
    boards = {None: compare_with_rank(counts, rank, usual_rate)}
    styles = {None: measure_style(counts, rank, peers, factors)} if peers else {}
    for hero, played in Counter(hero for hero, _ in counts).most_common():
        if played >= MIN_MATCHES:
            own = [one for one in counts if one[0] == hero]
            boards[hero] = compare_with_rank(own, rank, usual_rate)
            if peers:
                styles[hero] = measure_style(own, rank, peers, factors)
    verdict, sure = judge_results([match["_fights"] for match in matches])
    lost = [match for match in matches if not match["won"]]
    turns = [match["turn"] for match in lost if match["turn"]]
    boss = _by_situation([one for match in matches for one in match["_tries"]])
    for situation, counts in boss.items():
        same = usual["mid_boss"][situation]
        counts["usual_lost"] = round(same["lost"] / same["tries"], 3) if same["tries"] else None
        counts["enough"] = counts["tries"] >= MIN_TRIES
    return {
        "schema_version": SCHEMA_VERSION,
        "updated_at": updated_at,
        "account_id": account_id,
        **profile,
        "tick_seconds": TICK_SECONDS,
        "compared_with": compared_with,
        "form": judge_form(
            [(m["hero"], m["_counts"], m["won"]) for m in matches], of_rank, form_model
        ),
        "boards": {"all" if hero is None else str(hero): b for hero, b in boards.items()},
        "styles": {"all" if hero is None else str(hero): s for hero, s in styles.items() if s},
        "style_links": link_axes(peers) if peers else {},
        "findings": pick_findings(boards),
        "trends": trends,
        "pool": judge_pool(matches, career, averages[str(rank)]),
        "turns": {
            "lost": len(turns),
            "fight": sum(t["kills"][0] - t["kills"][1] >= FIGHT_KILLS for t in turns),
            "mid_boss": sum(t["mid_boss"] for t in turns),
            "objectives": sum(t["objectives"] >= 2 for t in turns),
            "minutes": sorted(round(t["start_tick"] * TICK_SECONDS / 60, 1) for t in turns),
        },
        "leads": {
            "lost": len(lost),
            "once_ahead": sum(match["_best_of_loser"] > CLEARLY_AHEAD for match in lost),
            "usual": usual["lead_lost"],
        },
        "mid_boss": boss,
        "fights": _fights_by_odds([one for match in matches for one in match["_fights"]]),
        "fights_verdict": verdict,
        "fights_sure": sure,
        "deaths": _list_deaths(newest),
        "partings": [one for match in newest for one in match["_partings"]],
        "matches": [
            {key: value for key, value in match.items() if not key.startswith("_")}
            for match in sorted(matches, key=lambda match: -match["start_time"])
        ],
    }


def _insight(report: dict) -> dict:
    """The strongest point of each kind, with only the lines of the report that tell it."""
    findings = {tone: found[:1] for tone, found in report["findings"].items()}
    told = {(one["hero"] or "all", one["key"]) for found in findings.values() for one in found}
    told |= {("all", change["key"]) for change in (report["trends"] or {}).get("changes", [])}
    boards = {}
    for hero, key in told:
        lines = report["boards"].get(hero) or report["boards"][str(hero)]  # numbers turn into text
        boards.setdefault(str(hero), []).extend(line for line in lines if line["key"] == key)
    kept = ("compared_with", "trends", "fights", "fights_verdict", "fights_sure")
    return {key: report[key] for key in kept} | {
        "findings": findings,
        "boards": boards,
        "pool": [{"hero": one["hero"], "name": one["name"]} for one in report["pool"]],
    }


def summarize(report: dict) -> dict:
    """What the front page shows of a report. Heroes are the most played ones first."""
    matches = report["matches"]
    return {key: report[key] for key in ("account_id", "name", "avatar", "rank")} | {
        "matches": len(matches),
        "won": sum(match["won"] for match in matches),
        "last_match": matches[0]["start_time"],
        "heroes": [hero for hero, _ in Counter(m["hero"] for m in matches).most_common(3)],
        "insight": _insight(report),
    }
