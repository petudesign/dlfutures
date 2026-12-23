"""Pictures for the pages: heroes, ranks and Steam avatars.

They belong to Valve or to the players, so they are fetched when needed and never committed.
"""

from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from futures import api

FAINT = 24  # alpha, of 255
SOLID = 128
ROUNDING = 0.2  # share of a bust's width, if its whole right side is cut
BUST = 0.76  # share of a portrait, from the top
BACKDROP_WIDTH = 1280  # the originals are several megabytes


SMALL_ITEM_WIDTH = 64


def _keep(path: Path, url: str) -> None:
    if not path.exists():
        path.write_bytes(api.download(url))


def cut_bust(picture: Image.Image) -> Image.Image:
    """The head and shoulders, to stand at the left edge of a card.

    Many pictures are cut straight at a side, through a shoulder. The card's edge hides that on the
    left, so the picture is mirrored if its right side is cut more. What is still cut on the right
    is rounded inwards, like the foot of a sculpted bust.
    """
    picture = picture.convert("RGBA")
    bust = picture.crop((0, 0, picture.width, round(picture.height * BUST)))
    solid = np.asarray(bust)[..., 3] > SOLID
    left, right = solid[:, 2].sum(), solid[:, -3].sum()  # the outermost pixels are often soft
    if right > left:
        bust, solid = ImageOps.mirror(bust), solid[:, ::-1]
    if not solid[:, -3].any():
        return bust
    pixels = np.array(bust)
    height, width = solid.shape
    down = np.clip((np.arange(height) - np.argmax(solid[:, -3])) / height, 0, None)
    edge = width * (1 - ROUNDING * np.sqrt(down))
    inside = np.clip(edge[:, None] - np.arange(width), 0, 1)  # soft over one pixel
    pixels[..., 3] = (pixels[..., 3] * inside).astype(np.uint8)
    return Image.fromarray(pixels)


def save_heroes(folder: Path, heroes: list[dict]) -> None:
    """<id>.png is the small icon, <id>-card.webp the portrait, <id>-bust.webp its upper part
    and <id>-name.svg the name as the game letters it."""
    folder.mkdir(parents=True, exist_ok=True)
    for hero in heroes:
        images = hero["images"]
        _keep(folder / f"{hero['id']}.png", images["icon_image_small"])
        if card := images.get("icon_hero_card_webp"):
            portrait, bust = (folder / f"{hero['id']}-{kind}.webp" for kind in ("card", "bust"))
            _keep(portrait, card)
            if not bust.exists():
                cut_bust(Image.open(portrait)).save(bust, "WEBP", quality=90)
        if name := images.get("name_image"):
            _keep(folder / f"{hero['id']}-name.svg", name)


_OBJECTIVES = "https://assets-bucket.deadlock-api.com/assets-api-res/images"
OBJECTIVES = {
    "guardian": "npcs/tier_1_boss.png",
    "walker": "npcs/tier_2_boss.png",
    "patron0": "npcs/patron_hiddenking.png",
    "patron1": "npcs/patron_archmother.png",
    # The game has no portrait of the mid boss, only the sign of what it leaves behind.
    "boss": "shop/images/getting_started/map_rejuv.png",
}


def save_opening(folder: Path) -> None:
    """The moon over the city, for the front page. The left third of the original is empty."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "opening.webp"
    if path.exists():
        return
    whole = Image.open(
        io.BytesIO(api.download(f"{_OBJECTIVES}/heroes/backgrounds/familiar_bg.webp"))
    )
    left = round(whole.width * 0.305)
    part = io.BytesIO()
    whole.crop((left, 0, whole.width, whole.height)).save(part, "PNG")
    path.write_bytes(shrink(part.getvalue(), BACKDROP_WIDTH))


_MENU = "https://assets-bucket.deadlock-api.com/assets-api-res/images"


def save_scenes(folder: Path) -> None:
    """The city behind the front page, the sign of the zip line, and Solomon, the chess player who
    checks the odds."""
    folder.mkdir(parents=True, exist_ok=True)
    _keep(folder / "zipline.png", f"{_MENU}/hud/zipline_icon.png")
    for name, place, width in (
        ("skyline", "main_menu/graphic_cityscape.png", 2920),
        ("street", "main_menu/background_nyc_cityscape_bw.png", 1920),
    ):
        if not (folder / f"{name}.webp").exists():
            picture = shrink(api.download(f"{_MENU}/{place}"), width)
            (folder / f"{name}.webp").write_bytes(picture)
    _keep(folder / "solomon-loses.webp", f"{_MENU}/heroes/chessmaster_card_critical.webp")
    if not (folder / "solomon.webp").exists():
        whole = Image.open(
            io.BytesIO(api.download(f"{_MENU}/heroes/chessmaster_card_gloat.png"))
        ).convert("RGBA")
        # The picture has a faint square behind him, which shows on a light page.
        whole.putalpha(whole.getchannel("A").point(lambda alpha: alpha if alpha > FAINT else 0))
        whole.save(folder / "solomon.webp", "WEBP", quality=85)


def save_objectives(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, place in OBJECTIVES.items():
        _keep(folder / f"{name}.png", f"{_OBJECTIVES}/{place}")


_SIGNS = "https://assets-bucket.deadlock-api.com/assets-api-res/icons"
SIGNS = {
    "search": "control_icons/24px/search.svg",
    "close": "icons/icon_x.svg",
    "next": "icons/arrow.svg",
    "matches": "icons/icon_calendar.svg",
    "graph": "icons/icon_speed_graph.svg",
    "souls": "hud/icons/icon_soul.svg",
    "secured": "minimap/unsecured_souls.svg",
    "denied": "hud/ping/ping_icon_defend.svg",
    "damage": "icons/properties/damage_bullet.svg",
    "kill": "icons/properties/damage_weapon.svg",
    "death": "icons/properties/death.svg",
    "team": "icons/icon_team.svg",
    "alone": "icons/icon_player.svg",
    "heal": "icons/properties/heal.svg",
    "health": "icons/properties/health.svg",
    "objective": "minimap/objective_icon_t2.svg",
    "lane": "icons/icon_lanes.svg",
    "fight": "icons/properties/melee.svg",
}


def save_signs(folder: Path) -> None:
    """The game's own icons. The pages use only their shape and give them a color."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, place in SIGNS.items():
        _keep(folder / f"{name}.svg", f"{_SIGNS}/{place}")


def save_items(folder: Path, items: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for item in items:
        if url := item.get("shop_image_webp"):
            _keep(folder / f"{item['id']}.webp", url)


def save_small_items(folder: Path, items: list[dict]) -> None:
    """<id>-small.webp of each, for a row of many."""
    folder.mkdir(parents=True, exist_ok=True)

    def save(item: dict) -> None:
        path, url = folder / f"{item['id']}-small.webp", item.get("shop_image_webp")
        if url and not path.exists():
            path.write_bytes(shrink(api.download(url), SMALL_ITEM_WIDTH))

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, items))


def shrink(picture: bytes, width: int) -> bytes:
    image = Image.open(io.BytesIO(picture))
    image.thumbnail((width, image.height))
    small = io.BytesIO()
    image.save(small, "WEBP", quality=80)
    return small.getvalue()


def save_backdrop(folder: Path, hero: dict) -> None:
    path, url = folder / f"{hero['id']}-back.webp", hero["images"].get("background_image_webp")
    if url and not path.exists():
        path.write_bytes(shrink(api.download(url), BACKDROP_WIDTH))


def rank_name(tier: int) -> str:
    return next(r["name"] for r in api.get("assets/ranks") if r["tier"] == tier)


def save_rank(folder: Path, badge: int) -> dict | None:
    """The rank's name and picture (<badge>.webp), or None for a player without one."""
    tier, step = divmod(badge, 10)
    rank = next((r for r in api.get("assets/ranks") if r["tier"] == tier), None) if tier else None
    if rank is None:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    images = rank["images"]
    _keep(folder / f"{badge}.webp", images.get(f"large_subrank{step}_webp") or images["large_webp"])
    return {"badge": badge, "name": f"{rank['name']} {step}"}


def save_avatar(path: Path, profile: dict | None) -> bool:
    """Always fetched again, since players change theirs."""
    if not profile or not profile.get("avatarfull"):
        return False
    path.write_bytes(api.download(profile["avatarfull"]))
    return True
