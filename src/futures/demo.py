"""A folder and a zip of the finished pages for a few players, ready for any host of plain files.

Only what is listed here goes in, so that no model, raw recording or other player's report does.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

TOLD = ("items.json", "fights.json", "risk.json", "map.json", "measured.json")
PICTURES = ("heroes", "icons", "items", "objectives", "ranks", "scenes")
MOST_FILES = 1000  # that Cloudflare Pages takes when a folder is dragged there
LARGEST = 25 * 2**20
HEADERS = "/*\n  X-Robots-Tag: noindex, nofollow\n  Referrer-Policy: no-referrer\n"


def build(root: Path, target: Path, accounts: list[int]) -> Path:
    """Returns the zip. `root` is the project, and `target` is replaced."""
    web, data = root / "web", root / "data/processed"
    listed = json.loads((data / "players/index.json").read_text())
    shown = [player for player in listed if player["account_id"] in accounts]
    if missing := set(accounts) - {player["account_id"] for player in shown}:
        raise SystemExit(f"No report of this version for {sorted(missing)}")

    pages = [p for p in web.rglob("*") if p.is_file() and ".test." not in p.name]
    files = [p for p in pages if p.name != "package.json" and "node_modules" not in p.parts]
    files += [data / name for name in TOLD]
    files += [p for folder in PICTURES for p in (data / folder).iterdir()]
    shows = re.findall(r"match: (\d+)", (web / "home.js").read_text())
    files += [data / f"match-{match}.json" for match in shows]
    for account in accounts:
        files += (data / "players").glob(f"{account}.*")
        report = json.loads((data / f"players/{account}.json").read_text())
        for match in report["matches"]:
            files += [data / f"{kind}/{match['match_id']}.json" for kind in ("played", "walks")]
    files = sorted(set(files))

    shutil.rmtree(target, ignore_errors=True)
    for source in files:
        copy = target / source.relative_to(root)
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, copy)
    (target / "data/processed/players/index.json").write_text(json.dumps(shown))
    shutil.copyfile(web / "404.html", target / "404.html")
    (target / "_redirects").write_text("/ /web/ 302\n")
    (target / "_headers").write_text(HEADERS)
    (target / "robots.txt").write_text("User-agent: *\nDisallow: /\n")

    made = [p for p in target.rglob("*") if p.is_file()]
    if len(made) > MOST_FILES or max(p.stat().st_size for p in made) > LARGEST:
        raise SystemExit(f"{len(made)} files, or one of them is too large to be dragged there")
    return Path(shutil.make_archive(str(target), "zip", target))
