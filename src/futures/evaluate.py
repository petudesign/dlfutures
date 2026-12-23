"""Compares simulated matches with held-out real ones."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss

from futures.matches import TICK_SECONDS, Match
from futures.model import MatchModel
from futures.state import State, concat

MINUTES = (5, 10, 15, 20, 25, 30)


def _snapshots(model: MatchModel, matches: list[Match]) -> tuple[State, np.ndarray]:
    """States at each of MINUTES while the match still ran, and whether team 0 won."""
    ticks = np.array(MINUTES) * 60 // TICK_SECONDS
    parts = [model.states(match).take(ticks[ticks < match.ticks]) for match in matches]
    won = np.repeat([match.winner == 0 for match in matches], [len(p.tick) for p in parts])
    return concat(parts), won


def _kill_lead(states: State) -> np.ndarray:
    return states.kills[:, [0]] - states.kills[:, [1]]


def win_probability(model: MatchModel, start: State, simulations: int, rng) -> np.ndarray:
    """Share of futures team 0 wins, pulled slightly to 50% so it is never exactly 0 or 1."""
    rows = np.repeat(np.arange(len(start.tick)), simulations)
    wins = (model.simulate(start.take(rows), rng).winner == 0).reshape(-1, simulations)
    return (wins.sum(axis=1) + 0.5) / (simulations + 1)


def evaluate(model: MatchModel, train, test, simulations: int = 100, seed: int = 1) -> dict:
    rng = np.random.default_rng(seed)
    snapshots, won = _snapshots(model, test)
    predicted = win_probability(model, snapshots, simulations, rng)
    at_a_glance = model.chance(snapshots)

    known, known_won = _snapshots(model, train[-2000:])
    baseline = LogisticRegression().fit(_kill_lead(known), known_won)
    from_kills = baseline.predict_proba(_kill_lead(snapshots))[:, 1]

    def score(p: np.ndarray) -> dict:
        return {
            "brier": round(brier_score_loss(won, p), 4),
            "log_loss": round(log_loss(won, p), 4),
        }

    calibration = []
    for low in np.arange(0, 1, 0.1):
        rows = (predicted >= low) & (predicted < low + 0.1)
        if rows.any():
            said, happened = predicted[rows].mean(), won[rows].mean()
            calibration.append([round(said, 3), round(happened, 3), int(rows.sum())])

    # Whole matches from minute zero: do invented matches look like real ones?
    full = model.simulate(
        concat([model.states(m).take(np.zeros(5, dtype=np.int64)) for m in test]), rng
    )
    real = {
        "minutes": np.array([m.duration_s for m in test]) / 60,
        "kills": np.array([m.kills.sum() for m in test]),
        "objectives": np.array([m.objectives.sum() for m in test]),
        "mid_bosses": np.array([m.bosses.sum() for m in test]),
    }
    invented = {
        "minutes": (full.end_tick - 0.5) * TICK_SECONDS / 60,
        "kills": full.final.kills.sum(axis=1),
        "objectives": full.final.objectives.sum(axis=1),
        "mid_bosses": full.final.bosses.sum(axis=1),
    }

    def spread(values: np.ndarray) -> list[float]:
        return [round(float(q), 1) for q in np.percentile(values, [10, 50, 90])]

    return {
        "test_matches": len(test),
        "test_moments": len(won),
        "simulator": score(predicted),
        "direct_chance": score(at_a_glance),
        "kill_lead_only": score(from_kills),
        "calibration_said_happened_n": calibration,
        "p10_p50_p90_real_vs_simulated": {k: [spread(real[k]), spread(invented[k])] for k in real},
        "undecided_share": round(float((full.winner == -1).mean()), 4),
        "team0_win_share_from_start": round(float((full.winner == 0).mean()), 3),
    }
