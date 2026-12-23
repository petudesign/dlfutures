"""The most expensive items: who bought them and when, and what they are in the game's own words."""

from __future__ import annotations

import html
import re

from futures.situation import BIG_ITEM

_KIND = {
    "weapon": "Makes the gun stronger.",
    "vitality": "Makes the hero harder to kill.",
    "spirit": "Makes abilities stronger.",
}


def is_big(item: dict | None) -> bool:
    return bool(item) and item.get("type") == "upgrade" and (item.get("cost") or 0) >= BIG_ITEM


def is_sold(item: dict | None) -> bool:
    """Whether the shop has it. Some records are not items that anyone sees."""
    named = bool(item) and not item.get("name", "upgrade_").startswith("upgrade_")
    return named and item.get("type") == "upgrade" and bool(item.get("cost"))


def carried(player: dict, items: dict[int, dict]) -> list[list[int | None]]:
    """[from, to, item] of all a player ever carried. `to` is null if they kept it to the end.

    What an item is upgraded from counts as given away at that moment.
    """
    return sorted(
        (
            [one["game_time_s"], one["sold_time_s"] or None, one["item_id"]]
            for one in player["items"]
            if is_sold(items.get(one["item_id"]))
        ),
        key=lambda one: (one[0], one[2]),
    )


def big_purchases(info: dict, items: dict[int, dict]) -> list[list[int]]:
    """[second, team, hero, item] of every top-tier item in the order they were bought."""
    return sorted(
        [bought["game_time_s"], player["team"], player["hero_id"], bought["item_id"]]
        for player in info["players"]
        for bought in player["items"]
        if is_big(items.get(bought["item_id"]))
    )


def explain(item: dict) -> str:
    """The first sentence of the game's description, or what its kind of item does."""
    parts = item.get("description") or {}
    text = next((parts[k] for k in ("desc", "active", "passive") if parts.get(k)), "")
    text = re.sub(r"<svg.*?</svg>", "", text, flags=re.DOTALL)
    text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", text)))
    text = re.sub(r"\s+", " ", text).strip()
    return re.split(r"(?<=[.!])\s", text)[0] or _KIND.get(item.get("item_slot_type"), "")


def describe_items(items: dict[int, dict]) -> dict[str, dict]:
    """What the pages say about each item, by id."""
    return {
        str(i): {"name": item["name"], "cost": item["cost"], "text": explain(item)}
        for i, item in items.items()
        if is_sold(item)
    }
