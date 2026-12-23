"""How likely a player was to die within the next ten seconds, at any moment of a match.

It knows where everyone was, also the enemies that the player could not see. So it tells that there
was a risk, never that the player should have known.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

from futures import recordings
from futures.movement import METRE, NEUTRAL_COMBAT, PLAYER_COMBAT, Movement

AHEAD = 10  # seconds that the risk is about
ALARM = 0.25
QUIET = 4  # seconds under ALARM that end a risky spell
RISE = 3  # seconds before the alarm that it is compared with
LOOK_BACK = 15  # seconds of the curve before a death, as on its map
NEARBY = 2500  # units, as in habits.py
FAR = 20_000  # stands for nobody at all
FIRST = 8  # seconds: the features look this far back
EVERY = 9  # seconds between the moments that are learned from
TELLING = 0.05  # a cause that moved the risk less than this is left out

_FEATURES = {
    "health": ("health", "fell_3", "fell_8"),
    "foes": ("foes_close", "foes_near", "foes_wide", "foe_1", "foe_2", "foe_3", "closing")
    + ("foe_health", "foes_fighting"),
    "mates": ("mates_close", "mates_near", "mates_wide", "mate_1", "mate_2")
    + ("mate_health", "mates_fighting"),
    "rest": ("second", "fights", "neutral", "speed", "foes_alive", "mates_alive", "own_side"),
}
NAMES = [name for names in _FEATURES.values() for name in names]
_AT = {name: i for i, name in enumerate(NAMES)}
_GROUPS = {group: [_AT[name] for name in names] for group, names in _FEATURES.items()}


def read_moments(movement: Movement, duration: int) -> tuple[list[int], np.ndarray, np.ndarray]:
    """(slots, features, alive) at every second: arrays of [second, player] and [.., feature]."""
    slots = list(movement.players)
    lines = [movement.timeline(slot, duration) for slot in slots]
    xy = np.stack([line[0] for line in lines], axis=1).astype(float)
    combat = np.stack([line[1] for line in lines], axis=1)
    health = np.stack([line[2] for line in lines], axis=1) / 100
    team = np.array([movement.players[slot]["team"] for slot in slots])
    alive = np.ones((duration, len(slots)), dtype=bool)
    for i, slot in enumerate(slots):
        for death in movement.players[slot]["death_details"]:
            at = death["game_time_s"]
            alive[at : at + death["death_duration_s"] + 1, i] = False

    def earlier(values: np.ndarray, seconds: int) -> np.ndarray:
        return values[np.maximum(np.arange(duration) - seconds, 0)]

    apart = np.linalg.norm(xy[:, :, None] - xy[:, None], axis=-1)
    before = earlier(apart, RISE)
    found = np.zeros((duration, len(slots), len(NAMES)), dtype=np.float32)

    def side(i: int, others: np.ndarray, kind: str) -> tuple[np.ndarray, dict]:
        away = np.where(alive[:, others], apart[:, i, others], FAR)
        ranked = np.pad(np.sort(away, axis=1), ((0, 0), (0, 3)), constant_values=FAR)
        near = away < NEARBY
        plural = f"{kind}s"
        return away, {
            f"{plural}_close": (away < 1000).sum(axis=1),
            f"{plural}_near": near.sum(axis=1),
            f"{plural}_wide": (away < 3500).sum(axis=1),
            **{f"{kind}_{k + 1}": ranked[:, k] for k in range(3)},
            f"{kind}_health": np.where(near, health[:, others], 0).sum(axis=1),
            f"{plural}_fighting": (near & (combat[:, others] == PLAYER_COMBAT)).sum(axis=1),
            f"{plural}_alive": alive[:, others].sum(axis=1),
        }

    for i in range(len(slots)):
        foes = np.flatnonzero(team != team[i])
        mates = np.flatnonzero((team == team[i]) & (np.arange(len(slots)) != i))
        away, told = side(i, foes, "foe")
        nearest = foes[away.argmin(axis=1)]
        rows = np.arange(duration)
        told |= side(i, mates, "mate")[1]
        told |= {
            "second": rows,
            "health": health[:, i],
            "fell_3": earlier(health, 3)[:, i] - health[:, i],
            "fell_8": earlier(health, FIRST)[:, i] - health[:, i],
            "fights": combat[:, i] == PLAYER_COMBAT,
            "neutral": combat[:, i] == NEUTRAL_COMBAT,
            "speed": np.linalg.norm(xy[:, i] - earlier(xy, 3)[:, i], axis=1).clip(0, 4000),
            "closing": np.where(
                away.min(axis=1) < FAR, before[rows, i, nearest] - apart[rows, i, nearest], 0
            ).clip(-3000, 3000),
            "own_side": xy[:, i, 1] * (1 if team[i] == 0 else -1),
        }
        for name, at in _AT.items():
            found[:, i, at] = told[name]
    return slots, found, alive


class DeathRisk:
    def fit(self, features: np.ndarray, died: np.ndarray) -> DeathRisk:
        self._model = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, min_samples_leaf=300, l2_regularization=1
        ).fit(features, died)
        return self

    def chance(self, features: np.ndarray) -> np.ndarray:
        return self._model.predict_proba(features)[:, 1]


def causes(risk: DeathRisk, quiet: np.ndarray, risky: np.ndarray) -> list[dict[str, float]]:
    """How much each group of features moved the risk between two moments, row by row.

    Each is changed alone, both forwards from the quiet moment and backwards from the risky one.
    """
    mixed = [quiet, risky]
    for at in _GROUPS.values():
        for start, end in ((quiet, risky), (risky, quiet)):
            one = start.copy()
            one[:, at] = end[:, at]
            mixed.append(one)
    low, high, *swapped = risk.chance(np.vstack(mixed)).reshape(len(mixed), -1)
    moved = {
        group: ((forward - low) + (high - back)) / 2
        for group, forward, back in zip(_GROUPS, swapped[::2], swapped[1::2], strict=True)
    }
    return [{group: float(by[i]) for group, by in moved.items()} for i in range(len(quiet))]


def _facts(moved: dict[str, float], quiet: np.ndarray, risky: np.ndarray) -> list[list]:
    """The causes that can be put in numbers, the strongest first: [what, before, after]."""

    def pair(name: str) -> tuple[float, float]:
        return float(quiet[_AT[name]]), float(risky[_AT[name]])

    told = []
    for group in sorted(moved, key=moved.get, reverse=True):
        if moved[group] < TELLING:
            break
        if group == "health":
            before, after = pair("health")
            if after < before:
                told.append(["health", round(before, 2), round(after, 2)])
        elif group == "foes":
            (before, after), (far, close) = pair("foes_near"), pair("foe_1")
            if after > before:
                told.append(["foes", int(before), int(after)])
            elif close < far < FAR:
                told.append(["nearest", round(far / METRE), round(close / METRE)])
        elif group == "mates":
            before, after = pair("mates_near")
            if after < before:
                told.append(["mates", int(before), int(after)])
    return told


def alarm_before(curve: np.ndarray) -> int | None:
    """Where the risky spell began that lasts to the end of the curve, or None if there is none."""
    risky = np.flatnonzero(curve >= ALARM)
    if not len(risky) or len(curve) - risky[-1] > QUIET:
        return None
    start = risky[-1]
    for at in risky[-2::-1]:
        if start - at > QUIET:
            break
        start = at
    return int(start)


def trace_risk(risk: DeathRisk, info: dict, movement: Movement) -> dict[tuple[int, int], dict]:
    """By (slot, second) of every death, how the risk rose before it:

    curve   the risk at every second, up to the one before the death
    lead    how many seconds before the death it passed ALARM for good, or null if it never did
    rise    the risk RISE seconds before that and just then, or null
    causes  what changed between those two: [what, before, after], see _facts
    """
    slots, features, _ = read_moments(movement, info["duration_s"])
    spans = [
        (i, death["game_time_s"])
        for i, slot in enumerate(slots)
        for death in movement.players[slot]["death_details"]
        if FIRST < death["game_time_s"] < info["duration_s"]
    ]
    if not spans:
        return {}
    cuts = [features[max(at - LOOK_BACK, FIRST) : at, i] for i, at in spans]
    chances = np.split(risk.chance(np.vstack(cuts)), np.cumsum([len(cut) for cut in cuts])[:-1])
    starts = [alarm_before(curve) for curve in chances]
    pairs = [
        (features[max(at - len(curve) + start - RISE, 0), i], cut[start])
        for (i, at), cut, curve, start in zip(spans, cuts, chances, starts, strict=True)
        if start is not None
    ]
    if pairs:
        quiet, risky = (np.array(rows) for rows in zip(*pairs, strict=True))
        rises = zip(risk.chance(quiet), causes(risk, quiet, risky), quiet, risky, strict=True)
    traced = {}
    for (i, at), curve, start in zip(spans, chances, starts, strict=True):
        one = {"curve": curve.round(2).tolist(), "lead": None, "rise": None, "causes": []}
        if start is not None:
            before, moved, *moments = next(rises)
            one["lead"] = len(curve) - start
            one["rise"] = [round(float(before), 2), round(float(curve[start]), 2)]
            one["causes"] = _facts(moved, *moments)
        traced[slots[i], at] = one
    return traced


def _learn_from(path: Path, every: int) -> tuple[int, np.ndarray, np.ndarray] | None:
    """In a process of its own: (when, features, died soon) of moments when a player was alive."""
    info = recordings.read(path)
    if not info.get("match_paths") or len(info["players"]) != 12:
        return None
    movement, duration = Movement(info), info["duration_s"]
    slots, features, alive = read_moments(movement, duration)
    seconds = np.arange(60 + info["match_id"] % every, duration - AHEAD, every)
    soon = np.zeros(alive.shape, dtype=bool)
    for i, slot in enumerate(slots):
        for death in movement.players[slot]["death_details"]:
            at = death["game_time_s"]
            soon[max(at - AHEAD, 0) : at, i] = True
    usable = alive[seconds] & alive[seconds - FIRST]
    return info["start_time"], features[seconds][usable], soon[seconds][usable]


def learn_risk(paths: list[Path], workers: int) -> tuple[DeathRisk, dict]:
    """Test on the newest third of the matches what the rest teaches, then learn from them all."""
    with ProcessPoolExecutor(workers, initializer=threadpool_limits, initargs=(1,)) as pool:
        read = pool.map(partial(_learn_from, every=EVERY), paths, chunksize=8)
        found = sorted((one for one in read if one), key=lambda one: one[0])
    cut = len(found) * 2 // 3

    def of(matches: list) -> tuple[np.ndarray, np.ndarray]:
        return np.vstack([m[1] for m in matches]), np.concatenate([m[2] for m in matches])

    newest, died = of(found[cut:])
    chance = DeathRisk().fit(*of(found[:cut])).chance(newest)
    edges = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.01]
    bins = [(chance >= low) & (chance < high) for low, high in zip(edges, edges[1:], strict=False)]
    evaluation = {
        "test_matches": len(found) - cut,
        "brier": round(float(np.mean((chance - died) ** 2)), 4),
        "brier_of_the_average": round(float(np.mean((died.mean() - died) ** 2)), 4),
        "said_happened_n": [
            [round(float(chance[b].mean()), 3), round(float(died[b].mean()), 3), int(b.sum())]
            for b in bins
            if b.any()
        ],
    }
    return DeathRisk().fit(*of(found)), evaluation
