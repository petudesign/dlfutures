"""Whether a player does better than others of the same rank, on the same heroes.

Souls or kills alone say nothing about rank: opponents get better too, so the averages of high
ranks are no higher. What does say something is how a player compares with the others at the same
rank. `fit_form` learns what such a comparison is worth: it takes many players' numbers from one
month, wins included, and predicts how much they won in the next. `evaluation` in what it returns
tells how well. The effect is small, since matches are made even: the page has to say so.
"""

from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import KFold

from futures import api
from futures.averages import RANKS, STATS

BEFORE, AFTER = 35, 25  # days
MIN_MATCHES = 20  # in both spans
BATCH = 50
_KEYS = [stat.key for stat in STATS]
_FEATURES = [*_KEYS, "won"]


def compare(amounts: dict[int, dict[str, float]], averages: dict) -> list[float] | None:
    """How a player's numbers relate to `averages` of a rank: one log ratio per stat and the
    difference in the share of wins. All are 0 for an average player.

    `amounts` has for each hero the sums of the stats, "tens" of minutes, "matches" and "won".
    """
    known = {hero: sums for hero, sums in amounts.items() if str(hero) in averages}
    if not known:
        return None
    ratios = []
    for key in _KEYS:
        usual = sum(averages[str(hero)][key] * sums["tens"] for hero, sums in known.items())
        ratios.append(math.log((sum(s[key] for s in known.values()) + 0.5) / (usual + 0.5)))
    matches = sum(sums["matches"] for sums in known.values())
    usual_won = sum(averages[str(hero)]["won"] * s["matches"] for hero, s in known.items())
    ratios.append((sum(sums["won"] for sums in known.values()) - usual_won) / matches)
    return ratios


def _amounts(rows: list[dict]) -> dict[int, dict[str, float]]:
    """The API's numbers of one player by hero, as sums."""
    found = {}
    for row in rows:
        minutes = row["time_played"] / 60
        found[row["hero_id"]] = {
            "tens": minutes / 10,
            "matches": row["matches_played"],
            "won": row["wins"],
            "souls": row["networth_per_min"] * minutes,
            "damage": row["damage_per_min"] * minutes,
            "kills": row["kills"],
            "assists": row["assists"],
            "deaths": row["deaths"],
            "objectives": row["obj_damage_per_min"] * minutes,
            "last_hits": row["last_hits_per_min"] * minutes,
            "denies": row["denies_per_match"] * row["matches_played"],
        }
    return found


def collect(accounts: list[int], averages: dict) -> dict[str, np.ndarray]:
    """The players among `accounts` who have a rank and played enough in both spans."""
    now = int(time.time())
    middle = now - AFTER * 86_400
    spans = [(middle - BEFORE * 86_400, middle), (middle, now)]
    batches = [",".join(map(str, accounts[i : i + BATCH])) for i in range(0, len(accounts), BATCH)]

    def rows(batch: str) -> tuple[list, list, list]:
        ranks = api.get(f"players/rank?account_ids={batch}")
        return ranks, *(
            api.get(
                f"players/hero-stats?account_ids={batch}"
                f"&min_unix_timestamp={start}&max_unix_timestamp={end}"
            )
            for start, end in spans
        )

    ranks, before, after = {}, {}, {}
    with ThreadPoolExecutor(3) as pool:
        for some_ranks, *both in pool.map(rows, batches):
            ranks |= {one["account_id"]: one["rank"] for one in some_ranks}
            for found, part in zip((before, after), both, strict=True):
                for row in part:
                    found.setdefault(row["account_id"], []).append(row)
    ratios, won, matches, won_before = [], [], [], []
    for account, played in before.items():
        rank, later = ranks.get(account), after.get(account, [])
        counts = [sum(row["matches_played"] for row in part) for part in (played, later)]
        if rank not in RANKS or min(counts) < MIN_MATCHES:
            continue
        ratios.append(compare(_amounts(played), averages[str(rank)]))
        won_before.append(sum(row["wins"] for row in played) / counts[0])
        won.append(sum(row["wins"] for row in later) / counts[1])
        matches.append(counts[1])
    return {
        "ratios": np.array(ratios),
        "won": np.array(won),
        "matches": np.array(matches),
        "won_before": np.array(won_before)[:, None],
    }


def _fit(features: np.ndarray, won: np.ndarray, matches: np.ndarray):
    middle, spread = features.mean(axis=0), features.std(axis=0)
    ridge = RidgeCV(np.logspace(-1, 5, 13)).fit((features - middle) / spread, won, matches)
    weights = ridge.coef_ / spread
    return weights, float(ridge.intercept_ - weights @ middle)


def _unseen(features: np.ndarray, won: np.ndarray, matches: np.ndarray) -> np.ndarray:
    guesses = np.zeros(len(won))
    for known, held_out in KFold(10, shuffle=True, random_state=0).split(features):
        weights, start = _fit(features[known], won[known], matches[known])
        guesses[held_out] = features[held_out] @ weights + start
    return guesses


def fit_form(data: dict[str, np.ndarray]) -> dict:
    """The model as JSON: weights by stat, every player's guess for ranking, and the test."""
    ratios, won, matches = data["ratios"], data["won"], data["matches"]
    guesses = _unseen(ratios, won, matches)
    from_wins = _unseen(data["won_before"], won, matches)
    order = np.argsort(guesses)
    thirds = [
        round(float(np.average(won[part], weights=matches[part])), 3)
        for part in np.array_split(order, 3)
    ]
    weights, start = _fit(ratios, won, matches)
    return {
        "weights": dict(zip(_FEATURES, weights.round(5).tolist(), strict=True)),
        "start": round(start, 5),
        "guesses": np.sort(ratios @ weights + start).round(4).tolist(),
        "evaluation": {
            "players": len(won),
            "correlation": round(float(np.corrcoef(guesses, won)[0, 1]), 3),
            "correlation_of_earlier_wins": round(float(np.corrcoef(from_wins, won)[0, 1]), 3),
            "later_wins_by_third": thirds,
        },
    }


def judge_form(matches: list[tuple[int, dict, bool]], averages: dict, model: dict) -> dict | None:
    """Where the player stands among others of the same rank, 0 to 1, and how sure that is.

    `matches` are (hero, counts as from averages.count_stats, won). `range` holds the
    standing in 90% of the cases when the same matches are drawn again.
    """
    if len(matches) < MIN_MATCHES:
        return None
    weights = np.array([model["weights"][key] for key in _FEATURES])
    guesses = np.array(model["guesses"])

    def standing(some: list[tuple[int, dict, bool]]) -> float | None:
        amounts: dict[int, dict[str, float]] = {}
        for hero, counts, won in some:
            sums = amounts.setdefault(hero, dict.fromkeys([*_FEATURES, "tens", "matches"], 0.0))
            sums["matches"] += 1
            sums["won"] += won
            sums["tens"] += counts["souls"][1]
            for key in _KEYS:
                sums[key] += counts[key][0]
        ratios = compare(amounts, averages)
        if ratios is None:
            return None
        return float(np.mean(guesses < np.array(ratios) @ weights + model["start"]))

    own = standing(matches)
    if own is None:
        return None
    rng = np.random.default_rng(0)
    again = [
        standing([matches[i] for i in rng.integers(0, len(matches), len(matches))])
        for _ in range(400)
    ]
    low, high = np.quantile([one for one in again if one is not None], [0.05, 0.95])
    verdict = "above" if low > 0.5 else "below" if high < 0.5 else "level"
    third = min(int(own * 3), 2)
    return {
        "standing": round(own, 3),
        "range": [round(float(low), 3), round(float(high), 3)],
        "verdict": verdict,
        "third": third,
        "third_won_later": model["evaluation"]["later_wins_by_third"],
        "players": model["evaluation"]["players"],
    }
