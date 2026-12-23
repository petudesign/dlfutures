"""What has changed lately: the newest matches of a player against the ones before them.

Both parts are held against what is usual on the heroes played in them, so that a new hero does not
look like a new habit. The game changes too, and the averages are only from the last month, so each
part is corrected by what the other players in the same matches did.
"""

from __future__ import annotations

import numpy as np

from futures.scoreboard import (
    EVEN,
    LIKELY,
    LINES,
    SMALL,
    SURE,
    Usual,
    catch_up,
    chance_of,
    corrected,
    gap_of,
)

LATELY = 30  # matches
MIN_BEFORE = 30

Counted = tuple[int, dict[str, list[float]]]  # hero, {key: [times, out of]}


def _part(line: dict, matches: list[Counted], rank: int, usual: Usual) -> dict | None:
    counts = np.array([found[line["key"]] for _, found in matches])
    out_of, total = counts[:, 1], counts[:, 1].sum()
    if not total:
        return None
    known = np.array([usual(line["key"], hero, rank) for hero, _ in matches])
    same = float(known[:, 0] @ out_of / total)
    gap, varies = gap_of(counts, known[:, 0], line["unit"] == "percent")
    # Shares and leads are told as they are, and amounts as a part of what is usual.
    scale = 1.0 if line["unit"] == "percent" or line["key"] in EVEN else max(same, 1e-9)
    return {
        "player": same + gap,
        "rank": same,
        "off": gap / scale,
        "unsure": float(np.hypot(varies, known[:, 1] @ out_of / total)) / scale,
    }


def find_trends(
    matches: list[Counted], others: list[list[Counted]], rank: int, usual: Usual
) -> dict | None:
    """`matches` are newest first, and `others` has the other players of each. None if too few.

    {"matches": [lately, before], "changes": [...]}, the surest first, each with
    key, tone, sure   as on a scoreboard, where the tone tells if it went better or worse
    lately, before    {"player", "rank"}: the player's rate and the rank's average in each part
    """
    if len(matches) < LATELY + MIN_BEFORE:
        return None
    parts = []
    for part in (slice(None, LATELY), slice(LATELY, None)):
        around = [one for match in others[part] for one in match]
        then = corrected(usual, catch_up(around, rank, usual))
        parts.append((matches[part], then))
    changes = []
    for line in LINES:
        if not line["good"]:
            continue
        lately, before = (_part(line, played, rank, then) for played, then in parts)
        if lately is None or before is None:
            continue
        change = lately["off"] - before["off"]
        chance = chance_of(change, lately["unsure"], before["unsure"], LATELY)
        relative = change / (max(before["rank"], 1e-9) if line["unit"] == "percent" else 1)
        if chance >= 1 - LIKELY or (line["key"] != "lane_lead" and abs(relative) < SMALL):
            continue
        changes.append(
            {
                "key": line["key"],
                "tone": "good" if (change > 0) == (line["good"] == "high") else "bad",
                "sure": "yes" if chance < 1 - SURE else "likely",
                **{
                    name: {key: round(part[key], 3) for key in ("player", "rank")}
                    for name, part in (("lately", lately), ("before", before))
                },
                "_chance": chance,
            }
        )
    changes.sort(key=lambda one: one.pop("_chance"))
    return {"matches": [LATELY, len(matches) - LATELY], "changes": changes}
