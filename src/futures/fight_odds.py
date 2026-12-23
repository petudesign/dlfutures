"""How likely each side is to win one particular fight, judged from the second it began.

Learned from real fights in public matches. Everything it looks at was already so when the teams
met, and nothing that happened afterwards is used.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from functools import partial
from itertools import product
from math import comb
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from futures import recordings
from futures.fight import MIN_DEATHS, NEAR, fighters, first_contact, group_deaths
from futures.matches import TICK_SECONDS, Match, from_api
from futures.model import MatchModel
from futures.movement import Movement
from futures.state import concat

ON_THE_WAY = 6000  # game units, about 150 m: can still arrive in time
CLEAR_MARGIN = 2  # kills
EARLY = 600
STRONG = 0.75
REVIVE_FROM, REVIVE_UNTIL = 10, 180  # s after the mid boss fell: its crystals land, run out
WARM_UP = 300  # the laning phase has duels, not team fights


@dataclass(frozen=True)
class Opening:
    """One fight as it began. Pairs are [team 0, team 1]."""

    second: int
    near: list[int]  # players close enough to take part
    coming: list[int]  # alive and on the way
    health: list[float]  # added up over those near, in full health bars
    items: list[float]  # value of what those near carry, in thousands of souls, each on average
    revives: tuple[int, int] = (0, 0)  # 1 for a team that has the mid boss's revives
    match_chance: float = 0.5  # team 0's chance of winning the match at that point

    def features(self) -> list[float]:
        """Team 0 minus team 1, so that swapping the teams only flips every sign."""
        lost_health = [n - h for n, h in zip(self.near, self.health, strict=True)]
        gaps = [self.near, self.coming, lost_health, np.log(np.maximum(self.items, 0.5))]
        gaps.append(self.revives)
        lead = float(np.log(self.match_chance / (1 - self.match_chance)))
        return [*(float(pair[0] - pair[1]) for pair in gaps), lead]


def carried(player: dict, costs: dict[int, int], second: int) -> int:
    """Souls' worth of items the player has bought and not sold or built into others."""
    return sum(
        costs.get(item["item_id"], 0)
        for item in player["items"]
        if item["game_time_s"] <= second and not 0 < item["sold_time_s"] <= second
    )


def has_revives(bosses: list[dict], second: int) -> tuple[int, int]:
    """Which teams took the mid boss's crystals so lately that they still revive players.

    Some of the revives may be used already: the data does not say.
    """
    lately = {
        boss["team_claimed"]
        for boss in bosses
        if REVIVE_FROM <= second - boss["destroyed_time_s"] <= REVIVE_UNTIL
    }
    return tuple(int(team in lately) for team in (0, 1))


def read_opening(
    movement: Movement, teams: list[list[int]], costs: dict[int, int], second: int, place
) -> Opening | None:
    """None if nobody of one side was there yet."""
    engaged = [slot for team in fighters(movement, teams, second, place) for slot in team]
    if engaged:  # where they met, not where people later died
        place = np.mean([movement.position(slot, second)[0] for slot in engaged], axis=0)
    away = {
        slot: float(np.linalg.norm(movement.position(slot, second)[0] - place))
        for team in teams
        for slot in team
        if movement.alive(slot, second)
    }
    near = [[s for s in team if away.get(s, np.inf) < NEAR] for team in teams]
    if not all(near):
        return None
    return Opening(
        second=second,
        near=[len(team) for team in near],
        coming=[sum(NEAR <= away.get(s, np.inf) < ON_THE_WAY for s in team) for team in teams],
        health=[round(sum(movement.health(s, second) for s in team), 2) for team in near],
        items=[
            round(
                sum(carried(movement.players[s], costs, second) for s in team) / len(team) / 1000, 1
            )
            for team in near
        ],
        revives=has_revives(movement.bosses, second),
    )


def find_fights(info: dict, costs: dict[int, int]) -> list[tuple[Opening, int]]:
    """Every clearly decided team fight of a match, and who won it."""
    movement = Movement(info)
    teams = [[s for s, p in movement.players.items() if p["team"] == t] for t in (0, 1)]
    deaths = sorted(
        (d["game_time_s"], d["death_pos"]["x"], d["death_pos"]["y"], player["team"])
        for player in info["players"]
        for d in player["death_details"]
        if d["game_time_s"] >= WARM_UP
    )
    found = []
    for fight in group_deaths(deaths):
        fallen = [sum(d[3] == team for d in fight) for team in (0, 1)]
        if len(fight) < MIN_DEATHS or abs(fallen[0] - fallen[1]) < CLEAR_MARGIN:
            continue
        place = np.median([d[1:3] for d in fight[:MIN_DEATHS]], axis=0)
        contact = first_contact(movement, teams, fight[0][0], place)
        opening = read_opening(movement, teams, costs, contact, place)
        if opening:
            found.append((opening, int(fallen[0] > fallen[1])))
    return found


def _fights_of(path: Path, costs: dict[int, int]) -> tuple[Match, list[tuple[Opening, int]]]:
    info = recordings.read(path)
    return from_api(info), find_fights(info, costs) if info.get("match_paths") else []


def _with_match_chance(
    model: MatchModel, matches: list[tuple[Match, list[tuple[Opening, int]]]]
) -> list[list[tuple[Opening, int]]]:
    """Fill in how the match stood at the start of the tick in which each fight began."""
    moments = [
        model.states(match).take(
            np.array([min(o.second // TICK_SECONDS, match.ticks - 1) for o, _ in fights], dtype=int)
        )
        for match, fights in matches
    ]
    chances = iter(np.clip(model.chance(concat(moments)), 0.01, 0.99).round(3).tolist())
    return [
        [(replace(opening, match_chance=next(chances)), winner) for opening, winner in fights]
        for _, fights in matches
    ]


def collect_fights(
    model: MatchModel, paths: list[Path], costs: dict[int, int]
) -> list[list[tuple[Opening, int]]]:
    """The fights of each recording, in the order of `paths`."""
    with ProcessPoolExecutor(6) as pool:
        matches = list(pool.map(partial(_fights_of, costs=costs), paths, chunksize=10))
    return _with_match_chance(model, matches)


class FightOdds:
    def __init__(self) -> None:
        # No intercept: with both sides equal the answer has to be exactly 50%.
        self._model = make_pipeline(
            StandardScaler(with_mean=False), LogisticRegression(fit_intercept=False)
        )

    def fit(self, fights: list[tuple[Opening, int]]) -> FightOdds:
        openings, winners = zip(*fights, strict=True)
        rows, won = np.array([o.features() for o in openings]), np.array(winners) == 0
        # Every fight is seen from both sides, which keeps the model fair to both.
        self._model.fit(np.vstack([rows, -rows]), np.concatenate([won, ~won]))
        return self

    def chance(self, openings: list[Opening]) -> np.ndarray:
        """Chance that team 0 wins each fight."""
        return self._model.predict_proba([o.features() for o in openings])[:, 1]

    def reasons(self, opening: Opening) -> list[float]:
        """How far each feature, in their order, moves team 0's chance from 50%.

        They add up to exactly the chance. What one of them adds depends on which others are already
        counted, so each gets its average over every possible order (its Shapley value).
        """
        scaler, model = self._model[0], self._model[-1]
        pushes = np.array(opening.features()) / scaler.scale_ * model.coef_[0]
        size = len(pushes)
        chances = {
            used: 1 / (1 + np.exp(-float(pushes @ used))) for used in product((0, 1), repeat=size)
        }
        moved = np.zeros(size)
        for used, chance in chances.items():
            for i in np.flatnonzero(np.array(used) == 0):
                added = (*used[:i], 1, *used[i + 1 :])
                moved[i] += (chances[added] - chance) / (size * comb(size - 1, sum(used)))
        return [round(float(share), 4) for share in moved]


def _early_and_strong(fights: list[list[tuple[Opening, int]]], parts: int = 5) -> list:
    """[said, held, how many] for the favourites of early fights that got strong odds.

    They are few, so every fight is judged by a model learned from the other matches.
    """
    said, held = [], []
    for part in range(parts):
        known = [f for i, match in enumerate(fights) if i % parts != part for f in match]
        early = [f for match in fights[part::parts] for f in match if f[0].second < EARLY]
        if not known or not early:
            continue
        chances = FightOdds().fit(known).chance([opening for opening, _ in early])
        for chance, (_, winner) in zip(chances, early, strict=True):
            if max(chance, 1 - chance) > STRONG:
                said.append(max(chance, 1 - chance))
                held.append(winner == int(chance < 0.5))
    return [round(float(np.mean(x)), 3) if x else None for x in (said, held)] + [len(said)]


def evaluate_fights(fights: list[list[tuple[Opening, int]]], test_share: float = 1 / 3) -> dict:
    """Learn from the older matches, then compare with what happened in the newer ones."""
    cut = round(len(fights) * (1 - test_share))
    known, unseen = ([f for match in part for f in match] for part in (fights[:cut], fights[cut:]))
    said = FightOdds().fit(known).chance([opening for opening, _ in unseen])
    won = np.array([winner == 0 for _, winner in unseen])
    favourite, held = np.where(said > 0.5, said, 1 - said), np.where(said > 0.5, won, ~won)
    calibration = []
    for low in (0.5, 0.6, 0.7, 0.8, 0.9):
        rows = (favourite >= low) & (favourite < low + 0.1)
        if rows.any():
            shares = favourite[rows].mean(), held[rows].mean()
            calibration.append([*(round(float(s), 3) for s in shares), int(rows.sum())])
    return {
        "train_fights": len(known),
        "test_fights": len(unseen),
        "test_matches": len(fights) - cut,
        "brier": round(brier_score_loss(won, said), 4),
        "log_loss": round(log_loss(won, said), 4),
        "brier_of_a_coin": 0.25,
        "favourite_said_happened_n": calibration,
        "early_strong_said_happened_n": _early_and_strong(fights),
    }


def judge_fight(
    odds: FightOdds, model: MatchModel, info: dict, costs: dict[int, int], fight: dict
) -> dict | None:
    """The fight found by `describe_fight` as it looked when it began, with team 0's chance."""
    movement = Movement(info)
    teams = [[s for s, p in movement.players.items() if p["team"] == t] for t in (0, 1)]
    opening = read_opening(movement, teams, costs, fight["contact_s"], np.array(fight["place"]))
    if opening is None:
        return None
    [[(opening, _)]] = _with_match_chance(model, [(from_api(info), [(opening, 0)])])
    return asdict(opening) | {"chance": round(float(odds.chance([opening])[0]), 3)}
