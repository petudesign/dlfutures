"""A player against the average of the same rank and of everyone, on the same heroes.

Each line of a scoreboard has
key, group, label, explained, unit, good
player, rank, everyone   the three rates. The averages are for the heroes the player played
events, counted          how many cases there were, and of what
gap                      how far the player is from the rank's average, as a share of it. For a
                         lead, which is near zero on average, as a share of all souls
margin                   how far off `gap` can be by luck, either way, 19 times out of 20. If it is
                         smaller than the gap, the gap is at least "likely"
tone                     "good", "bad" or "even", which it always is if neither way is better
sure                     "yes" (chance explains such a gap less than once in a hundred), "likely"
                         (less than once in twenty) or "no"
missing                  about how many more matches would make it "likely", or null
mostly                   {"hero", "matches"} if most of a gap comes from one hero that was played
                         in at most half of the matches, else null
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.stats import t as student_t

from futures.averages import EVERYONE, STATS
from futures.habits import HABITS

# The habits that only place a player on an axis of the play style: the stats tell their amounts.
_PLACES = {"style_damage", "style_objectives", "style_farm"}
EVEN = {"lane_won", "lane_lead"}  # one side's gain is the other's loss, whatever the time
MIN_MATCHES = 8  # fewer say nothing about a player
SURE, LIKELY = 0.99, 0.95
MOST = 2 / 3  # of a gap
MOST_MISSING = 100
_PLAIN = {"souls", "damage", "objectives"}  # large numbers, shown without decimals

LINES = [
    {
        "key": stat.key,
        "group": "output",
        "label": stat.label,
        "explained": "",
        "unit": "souls" if stat.key in _PLAIN else "number",
        "good": stat.good,
        "counted": "matches",
    }
    for stat in STATS
] + [
    {
        "key": habit.key if habit.key != "kills" else "kill_share",
        "group": habit.group,
        "label": habit.label,
        "explained": habit.explained,
        "unit": habit.unit,
        "good": habit.good,
        "counted": habit.events,
    }
    for habit in HABITS
]

# (key, hero, rank or "all") -> the usual rate and its deviation
Usual = Callable[[str, int, int | str], tuple[float, float]]


def usual_from(averages: dict, peers) -> Usual:
    stats = {stat.key for stat in STATS}

    def usual(key: str, hero: int, rank: int | str) -> tuple[float, float]:
        if key not in stats:
            return peers.usual("kills" if key == "kill_share" else key, hero, rank)
        of_rank = averages[str(rank)]
        return of_rank.get(str(hero), averages[EVERYONE][str(hero)])[key], 0.0

    return usual


def catch_up(
    others: list[tuple[int, dict[str, list[float]]]], rank: int, usual: Usual
) -> dict[str, tuple[float, float]]:
    """How the time of some matches differed from now: {key: (factor, its deviation)}.

    The averages are from the last month. In older matches the game was different, so what the
    `others` in them did, (hero, counts), tells how the averages have to be corrected.
    """
    heroes = np.array([hero for hero, _ in others])
    factors = {}
    for line in LINES:
        key = line["key"]
        if key in EVEN:
            continue
        counts = np.array([found[key] for _, found in others])
        rates = np.array([usual(key, hero, rank)[0] for hero in heroes.tolist()])
        expected = rates @ counts[:, 1]
        if expected <= 0:
            continue
        factor = counts[:, 0].sum() / expected
        left = counts[:, 0] - factor * rates * counts[:, 1]
        factors[key] = (float(factor), float(np.sqrt(left @ left) / expected))
    return factors


def corrected(usual: Usual, factors: dict[str, tuple[float, float]]) -> Usual:
    def then(key: str, hero: int, rank: int | str) -> tuple[float, float]:
        rate, deviation = usual(key, hero, rank)
        factor, unsure = factors.get(key, (1.0, 0.0))
        return rate * factor, float(np.hypot(deviation * factor, rate * unsure))

    return then


def _expected(heroes: np.ndarray, out_of: np.ndarray, key: str, rank, usual: Usual):
    rates = {hero: usual(key, hero, rank) for hero in np.unique(heroes).tolist()}
    total = max(out_of.sum(), 1e-9)
    rate = sum(rates[h][0] * out_of[heroes == h].sum() for h in rates) / total
    spread = sum((rates[h][1] * out_of[heroes == h].sum() / total) ** 2 for h in rates)
    return rate, float(np.sqrt(spread))


def gap_of(counts: np.ndarray, rates: np.ndarray, share: bool) -> tuple[float, float]:
    """The gap to what is usual, and the deviation that the player's own matches give it.

    Whole matches are compared, each with what is usual on its hero, since the cases in one match
    are not independent. With few cases the matches can look more alike than they are, so a share
    is taken to vary at least as much as coin tosses do.
    """
    out_of, total = counts[:, 1], counts[:, 1].sum()
    left = counts[:, 0] - rates * out_of
    around = left - left.sum() / total * out_of
    spread = (around @ around) * len(left) / (len(left) - 1)
    if share:
        spread = max(spread, float((rates * (1 - rates)) @ out_of))
    return float(left.sum() / total), float(np.sqrt(spread) / total)


def chance_of(gap: float, varies: float, deviation: float, matches: int) -> float:
    """How often a player who is just average would differ at least this much.

    `varies` is from the player's own matches, and `deviation` is that of the average.
    """
    unsure = np.hypot(varies, deviation)
    if unsure == 0:
        return float(gap == 0)
    return float(2 * student_t.sf(abs(gap) / unsure, matches - 1))


def _matches_missing(gap: float, varies: float, deviation: float, matches: int) -> int | None:
    """How many more matches would make the gap likely if it stayed the same, in full tens.

    None if that is more than MOST_MISSING, which is too far off to be worth telling.
    """
    for more in range(10, MOST_MISSING + 1, 10):
        then = matches + more
        if chance_of(gap, varies * np.sqrt(matches / then), deviation, then) < 1 - LIKELY:
            return more
    return None


def _mostly_from(heroes: np.ndarray, counts: np.ndarray, rates: np.ndarray) -> dict | None:
    left = counts[:, 0] - rates * counts[:, 1]
    of_hero = {hero: left[heroes == hero].sum() for hero in np.unique(heroes).tolist()}
    hero = max(of_hero, key=lambda one: of_hero[one] * np.sign(left.sum()))
    played = int((heroes == hero).sum())
    if played * 2 > len(heroes) or of_hero[hero] / (left.sum() or np.inf) < MOST:
        return None
    return {"hero": hero, "matches": played}


def compare_with_rank(
    matches: list[tuple[int, dict[str, list[float]]]], rank: int, usual: Usual
) -> list[dict]:
    """`matches` are (hero, {key: [times, out of]})."""
    heroes = np.array([hero for hero, _ in matches])
    board = []
    for line in LINES:
        if line["key"] in _PLACES:
            continue
        counts = np.array([found[line["key"]] for _, found in matches])
        out_of = counts[:, 1]
        if len(matches) < MIN_MATCHES or not out_of.sum():
            continue
        player = counts[:, 0].sum() / out_of.sum()
        same, deviation = _expected(heroes, out_of, line["key"], rank, usual)
        everyone, _ = _expected(heroes, out_of, line["key"], EVERYONE, usual)
        rates = np.array([usual(line["key"], hero, rank)[0] for hero in heroes.tolist()])
        off, varies = gap_of(counts, rates, line["unit"] == "percent")
        chance = chance_of(off, varies, deviation, len(matches))
        sure = "yes" if chance < 1 - SURE else "likely" if chance < 1 - LIKELY else "no"
        gap = player - same
        scale = (
            _expected(heroes, out_of, "lane_souls", rank, usual)[0]
            if line["key"] == "lane_lead"
            else same
        )
        luck = student_t.ppf((1 + LIKELY) / 2, len(matches) - 1) * np.hypot(varies, deviation)
        better = (gap > 0) == (line["good"] == "high")
        board.append(
            line
            | {
                "player": round(float(player), 3),
                "rank": round(float(same), 3),
                "everyone": round(float(everyone), 3),
                "events": int(out_of.sum()) if line["group"] != "output" else len(matches),
                "gap": round(float(gap / max(abs(scale), 1e-9)), 3),
                "margin": round(float(luck / max(abs(scale), 1e-9)), 3),
                "tone": "even" if sure == "no" or not line["good"] else "good" if better else "bad",
                "sure": sure,
                "missing": _matches_missing(off, varies, deviation, len(matches))
                if sure == "no"
                else None,
                "mostly": None if sure == "no" else _mostly_from(heroes, counts, rates),
            }
        )
    return board


SMALL = 0.05  # a gap that no one would notice, however sure it is
_TOLD_ONCE = {"lane_lead": "lane", "lane_won": "lane", "lane_souls": "lane"}


def pick_findings(boards: dict[int | None, list[dict]], most: int = 4) -> dict[str, list[dict]]:
    """The gaps worth acting on, {"bad": [...], "good": [...]}: the surest and largest first.

    `boards` has one scoreboard for all heroes under None, and one for each hero. What holds for
    all heroes is not repeated for one of them, unless that hero is what makes it so: then only the
    hero is told.
    """
    found = {"bad": [], "good": []}
    for hero, board in boards.items():
        for line in board:
            # One hero has few cases, and there are many heroes to find a chance gap in.
            enough = line["sure"] == "yes" or (hero is None and line["sure"] == "likely")
            if line["tone"] in found and enough and abs(line["gap"]) >= SMALL:
                found[line["tone"]].append(line | {"hero": hero})
    for tone, lines in found.items():
        of_hero = {(line["key"], line["hero"]) for line in lines}
        lines = [
            line
            for line in lines
            if line["hero"] is not None
            or not line["mostly"]
            or (line["key"], line["mostly"]["hero"]) not in of_hero
        ]
        lines.sort(
            key=lambda one: (one["sure"] != "yes", one["hero"] is not None, -abs(one["gap"]))
        )
        told, kept = set(), []
        for line in lines:
            what = _TOLD_ONCE.get(line["key"], line["key"])
            if (what, None) in told or (what, line["hero"]) in told:
                continue
            told.add((what, line["hero"]))
            kept.append({"hero": line["hero"], "key": line["key"]})
        found[tone] = kept[:most]
    return found
