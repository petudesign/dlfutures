"""The streets of the map as outlines instead of a picture.

The game's own map is a small picture with a glow around every wall, which turns to mush when
enlarged. Its shapes are clean though, so they are traced once and then drawn sharp at any size.
"""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

STREET = 96  # opacity (0-255) between the glow outside the walls and the streets
TOLERANCE = 0.7  # pixels that a corner may move when a line is straightened
SMALLEST = 12  # square pixels; anything less is a speck

# Which sides of a cell the outline crosses, by which corners are street. The corners count
# 1, 2, 4, 8 clockwise from the top left, and the sides are 0-3 clockwise from the top. Every
# line has the street on the same side, so that the pieces join end to end.
_CROSSINGS = {
    1: [(3, 0)],
    2: [(0, 1)],
    3: [(3, 1)],
    4: [(1, 2)],
    5: [(3, 0), (1, 2)],
    6: [(0, 2)],
    7: [(3, 2)],
    8: [(2, 3)],
    9: [(2, 0)],
    10: [(0, 1), (2, 3)],
    11: [(2, 1)],
    12: [(1, 3)],
    13: [(1, 0)],
    14: [(0, 3)],
}


def _straighten(points: np.ndarray) -> np.ndarray:
    """Drops the points that are on a straight line anyway (Douglas-Peucker)."""
    keep = np.zeros(len(points), bool)
    keep[[0, -1]] = True
    todo = [(0, len(points) - 1)]
    while todo:
        first, last = todo.pop()
        if last - first < 2:
            continue
        along = points[last] - points[first]
        between = points[first + 1 : last] - points[first]
        length = np.hypot(*along)
        away = (
            np.abs(along[0] * between[:, 1] - along[1] * between[:, 0]) / length
            if length
            else np.hypot(*between.T)
        )
        furthest = int(np.argmax(away))
        if away[furthest] > TOLERANCE:
            middle = first + 1 + furthest
            keep[middle] = True
            todo += [(first, middle), (middle, last)]
    return points[keep]


def _area(points: np.ndarray) -> float:
    x, y = points.T
    return abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2


def trace(opacity: np.ndarray) -> list[np.ndarray]:
    """Closed outlines, in pixels, of everything more opaque than STREET."""
    level = np.pad(opacity.astype(float), 1)
    inside = level > STREET
    corners = inside[:-1, :-1] * 1 + inside[:-1, 1:] * 2 + inside[1:, 1:] * 4 + inside[1:, :-1] * 8

    def crossing(row: int, column: int, side: int) -> tuple[tuple, tuple[float, float]]:
        """A name for the point that both neighbouring cells agree on, and where it is."""
        down = side in (1, 3)
        r, c = row + (side == 2), column + (side == 1)
        a, b = level[r, c], level[r + down, c + (not down)]
        part = (STREET - a) / (b - a)
        # The centre of the first pixel is at 0.5, and the padding moved everything by one.
        return (r, c, down), (c - 0.5 + part * (not down), r - 0.5 + part * down)

    following, places = {}, {}
    for row, column in zip(*np.nonzero((corners > 0) & (corners < 15)), strict=True):
        for start, end in _CROSSINGS[int(corners[row, column])]:
            (a, place), (b, _) = crossing(row, column, start), crossing(row, column, end)
            following[a], places[a] = b, place

    outlines = []
    while following:
        first, at = following.popitem()
        ring = [first]
        while at != first:
            ring.append(at)
            at = following.pop(at)
        points = np.array([places[name] for name in [*ring, first]])
        if _area(points) >= SMALLEST:
            # Cut at the two points furthest apart, which are corners in any case.
            start = int(np.argmax(np.hypot(*(points - points.mean(axis=0)).T)))
            points = np.vstack([points[start:-1], points[: start + 1]])
            outlines.append(_straighten(points)[:-1])
    return outlines


def outline_map(picture: bytes) -> dict:
    """{"outlines": [[[x, y], ...], ...]} as shares of the map's width. Fill them even-odd."""
    image = Image.open(io.BytesIO(picture)).convert("RGBA")
    outlines = trace(np.asarray(image)[..., 3])
    return {"outlines": [np.round(line / image.width, 5).tolist() for line in outlines]}
