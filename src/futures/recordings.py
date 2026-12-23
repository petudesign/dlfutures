"""Full recordings of a sample of public matches: the only place with every player's position."""

from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

URL = "https://api.deadlock-api.com/v1/matches/{}/metadata?disable_steam=true"
PER_SECOND = 6  # the API allows ten


def fetch(folder: Path, match_ids: list[int]) -> int:
    """Save the recordings that are not saved yet. Returns how many there are in all."""
    folder.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()

    def save(job: tuple[int, int]) -> None:
        turn, match_id = job
        time.sleep(max(0.0, began + turn / PER_SECOND - time.monotonic()))
        headers = {"User-Agent": "futures/0.1", "Accept-Encoding": "gzip"}
        try:
            with urllib.request.urlopen(
                urllib.request.Request(URL.format(match_id), headers=headers), timeout=60
            ) as response:
                body = response.read()
                packed = response.headers.get("Content-Encoding") == "gzip"
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"{match_id}: {error}")
            return
        partial = folder / f"{match_id}.partial"
        partial.write_bytes(body if packed else gzip.compress(body))
        partial.rename(folder / f"{match_id}.json.gz")

    missing = [i for i in match_ids if not (folder / f"{i}.json.gz").exists()]
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(save, enumerate(missing)))
    return len(list(folder.glob("*.json.gz")))


def paths(folder: Path) -> list[Path]:
    """Saved recordings, oldest first."""
    return sorted(folder.glob("*.json.gz"), key=lambda path: int(path.name.split(".")[0]))


def read(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()))["match_info"]
