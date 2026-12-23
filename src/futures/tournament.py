"""Do the odds hold in tournament matches? The models have only ever learned from public ones.

The matches are those of the Deadlock Night Shift tournaments, as listed by dlns-stats.co.uk.
"""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

import numpy as np

from futures import recordings
from futures.fight_odds import FightOdds, collect_fights
from futures.matches import from_api
from futures.model import MatchModel

SITEMAP = "https://dlns-stats.co.uk/sitemap.xml"
EVERY = 4  # ticks, so two minutes, between the moments of a match that are judged
RESAMPLES = 1000


def list_ids() -> list[int]:
    request = urllib.request.Request(SITEMAP, headers={"User-Agent": "futures/0.1"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return sorted({int(i) for i in re.findall(r"/matches/(\d+)", answer.read().decode())})


def judge(said: list[np.ndarray], won: list[np.ndarray], seed: int = 0) -> dict:
    """How well chances held. One array per match, since what is in one match is not independent.

    held    [said, happened, how many] for the side that was the favourite, in steps of 10 points
    """
    errors = np.array([((s - w) ** 2).sum() for s, w in zip(said, won, strict=True)])
    sizes = np.array([len(s) for s in said])
    again = np.random.default_rng(seed).integers(0, len(said), (RESAMPLES, len(said)))
    low, high = np.quantile(errors[again].sum(axis=1) / sizes[again].sum(axis=1), [0.025, 0.975])
    chance, happened = np.concatenate(said), np.concatenate(won).astype(bool)
    favourite = np.maximum(chance, 1 - chance)
    held = np.where(chance > 0.5, happened, ~happened)
    steps = []
    for start in (0.5, 0.6, 0.7, 0.8, 0.9):
        rows = (favourite >= start) & (favourite < start + 0.1 + 1e-9)
        if rows.any():
            shares = [round(float(x[rows].mean()), 3) for x in (favourite, held)]
            steps.append([*shares, int(rows.sum())])
    return {
        "cases": int(sizes.sum()),
        "brier": round(float(errors.sum() / sizes.sum()), 4),
        "brier_range": [round(float(low), 4), round(float(high), 4)],
        "held": steps,
    }


def _is_whole(path: dict) -> bool:
    return all(path.get(name) for name in ("x_pos", "y_pos", "health", "combat_type"))


def evaluate(
    folder: Path, model: MatchModel, odds: FightOdds, costs: dict[int, int]
) -> tuple[dict, set[int]]:
    """How the odds of matches and of fights held, and the ids of the matches that were judged."""
    paths, matches = [], []
    for path in recordings.paths(folder):
        info = recordings.read(path)
        if len(info["players"]) == 12 and info.get("winning_team") in (0, 1):
            match = from_api(info)
            if match.ticks > EVERY:
                lists = (info.get("match_paths") or {}).get("paths", [])
                # A few old recordings lack what some of the players did.
                paths.append((path, len(lists) == 12 and all(map(_is_whole, lists))))
                matches.append(match)
    said = [model.chance(model.states(match))[EVERY::EVERY] for match in matches]
    won = [
        np.full(len(chances), match.winner == 0)
        for chances, match in zip(said, matches, strict=True)
    ]
    fights = collect_fights(model, [path for path, moves in paths if moves], costs)
    fights = [some for some in fights if some]
    openings = [odds.chance([opening for opening, _ in some]) for some in fights]
    winners = [np.array([winner == 0 for _, winner in some]) for some in fights]
    return {
        "matches": len(matches),
        "match": judge(said, won),
        "fight": judge(openings, winners) | {"matches": len(fights)},
    }, {match.match_id for match in matches}
