"""What a player spends a match on, next to others of the same rank on the same heroes.

Each match is placed among theirs on every axis: 0.5 is in the middle, and 0.8 means that 80% of
them did less of it. The places are then averaged. All axes have the same scale, so none is
stretched to make a player look special, and more is not said to be better.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import rankdata

from futures.peers import Peers
from futures.scoreboard import MIN_MATCHES

# As in scoreboard.LINES. The share of kills has another name among the habits.
AXES = ["style_damage", "kill_share", "style_help", "style_taken", "style_objectives", "style_farm"]
_HABIT = {"kill_share": "kills"}
MIN_PEERS = 30


def _place(rate: float, others: np.ndarray) -> float:
    """The share of `others` that is below `rate`, with ties counted as half."""
    return float(((others < rate).sum() + (others == rate).sum() / 2) / len(others))


def measure_style(
    matches: list[tuple[int, dict[str, list[float]]]],
    rank: int,
    peers: Peers,
    factors: dict[str, tuple[float, float]],
) -> dict[str, float] | None:
    """{axis: average place}, or None with too few matches. `factors` are from catch_up.

    How sure a difference is, is told by the line of the same name on the scoreboard.
    """
    if len(matches) < MIN_MATCHES:
        return None
    style = {}
    for key in AXES:
        factor = factors.get(key, (1.0, 0.0))[0] or 1.0
        places = []
        for hero, counts in matches:
            times, out_of = counts[key]
            others = peers.rates(_HABIT.get(key, key), hero, rank)
            if out_of and len(others) >= MIN_PEERS:
                places.append(_place(times / out_of / factor, others))
        if len(places) < MIN_MATCHES:
            continue
        style[key] = round(float(np.mean(places)), 3)
    return style


def link_axes(peers: Peers) -> dict[str, dict[str, float]]:
    """How the axes go together in one match, among everyone counted: {axis: {axis: correlation}}.

    Below zero, more of one goes with less of the other. Players are only compared with those on
    the same hero and rank, so what heroes are made for does not show here.
    """
    group = peers.hero * 100 + peers.rank
    places = np.full((len(group), len(AXES)), np.nan)
    for one in np.unique(group):
        rows = np.flatnonzero(group == one)
        if len(rows) < MIN_PEERS:
            continue
        for column, key in enumerate(AXES):
            places[rows, column] = rankdata(peers.of(_HABIT.get(key, key))[rows]) / len(rows)
    places = places[~np.isnan(places).any(axis=1)]
    if len(places) < MIN_PEERS:
        return {}
    links = np.corrcoef(places.T).round(2).tolist()
    return {
        key: {other: link for other, link in zip(AXES, row, strict=True) if other != key}
        for key, row in zip(AXES, links, strict=True)
    }
