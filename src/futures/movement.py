"""Where every player was, second by second, on the match clock.

The API's `match_paths` has one sample a second, but each player's list also holds a few extra
samples, so it slowly runs late. Deaths and kills tell how late it is at those moments: health
drops to zero one sample after a death, and the killer's position is recorded.
"""

from __future__ import annotations

import numpy as np

PLAYER_COMBAT = 1  # `combat_type` while fighting other players
NEUTRAL_COMBAT = 3  # and while fighting neutral camps or the mid boss
METRE = 39.4  # game units
SAME_PLACE = 150  # units
SETTLED_SECONDS = 60


class Movement:
    def __init__(self, info: dict) -> None:
        paths = info["match_paths"]
        self.duration = info["duration_s"]
        self.bosses = info.get("mid_boss") or []
        self.players = {player["player_slot"]: player for player in info["players"]}
        self._xy, self._health, self._combat = {}, {}, {}
        for path in paths["paths"]:
            slot = path["player_slot"]
            x, y = (
                path[f"{axis}_min"]
                + np.array(path[f"{axis}_pos"])
                / paths[f"{axis}_resolution"]
                * (path[f"{axis}_max"] - path[f"{axis}_min"])
                for axis in "xy"
            )
            self._xy[slot] = np.column_stack([x, y])
            self._health[slot] = np.array(path["health"])
            self._combat[slot] = np.array(path["combat_type"])
        self._late = {slot: self._from_deaths(slot, info["duration_s"]) for slot in self._xy}
        self._refine_with_kills()

    def _from_deaths(self, slot: int, duration: int) -> dict[int, int]:
        """How many samples late the list is, at the seconds where that is known."""
        health = self._health[slot]
        fell = np.flatnonzero((health[1:] == 0) & (health[:-1] > 0))
        late = {0: 0}
        for second in sorted(d["game_time_s"] for d in self.players[slot]["death_details"]):
            known = max(late.values())
            possible = fell[(fell - second >= known - 1) & (fell - second <= known + 60)]
            if len(possible):
                late[second] = max(known, int(possible[0] - second))
        late[duration] = max(*late.values(), len(health) - duration - 1)
        return late

    def _refine_with_kills(self) -> None:
        for player in self.players.values():
            for death in player["death_details"]:
                killer, second = death["killer_player_slot"], death["game_time_s"]
                if killer not in self._late:
                    continue
                low, high = self._bounds(killer, second)
                spot = np.array([death["killer_pos"]["x"], death["killer_pos"]["y"]])
                shifts = np.arange(low, high + 1)
                away = np.linalg.norm(
                    self._sample(self._xy, killer, second + shifts) - spot, axis=1
                )
                # Someone who stood still fits many shifts, which says nothing.
                if away.min() < SAME_PLACE and (away < 2 * SAME_PLACE).sum() <= 6:
                    self._late[killer][second] = int(shifts[away.argmin()])

    def _bounds(self, slot: int, second: int) -> tuple[int, int]:
        late = self._late[slot]
        low = max(shift for at, shift in late.items() if at <= second)
        return low, max(low, min(shift for at, shift in late.items() if at >= second))

    @staticmethod
    def _sample(values: dict, slot: int, index: np.ndarray) -> np.ndarray:
        return values[slot][np.minimum(index, len(values[slot]) - 1)]

    def _shifts(self, slot: int, second: int) -> range:
        """Every shift that is possible at this second. Usually there is only one."""
        # A list seldom slips in the last moments before a known one, so that shift holds.
        soon = [at for at in self._late[slot] if 0 <= at - second <= SETTLED_SECONDS]
        low, high = self._bounds(slot, min(soon, default=min(second, max(self._late[slot]))))
        return range(low, low + 1) if soon else range(low, high + 1)

    def distance(self, slot: int, second: int, place: np.ndarray) -> tuple[float, float]:
        """Shortest and longest possible distance to `place`."""
        index = second + np.array(self._shifts(slot, second))
        away = np.linalg.norm(self._sample(self._xy, slot, index) - place, axis=1)
        return float(away.min()), float(away.max())

    def position(self, slot: int, second: int) -> tuple[np.ndarray, float]:
        """The middle one of the possible positions, and how far the others are from it."""
        shifts = self._shifts(slot, second)
        spots = self._sample(self._xy, slot, second + np.array(shifts))
        middle = spots[len(shifts) // 2]
        return middle, float(np.linalg.norm(spots - middle, axis=1).max())

    def health(self, slot: int, second: int) -> float:
        """Share of full health, 0 to 1."""
        shifts = self._shifts(slot, second)
        return float(self._sample(self._health, slot, second + shifts[len(shifts) // 2])) / 100

    def timeline(self, slot: int, seconds: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Position, combat type and health at every second, with the likeliest shift for each."""
        known = sorted(self._late[slot])
        at = np.arange(seconds)
        late = np.interp(at, known, [self._late[slot][second] for second in known])
        index = at + late.round().astype(int)
        return tuple(self._sample(v, slot, index) for v in (self._xy, self._combat, self._health))

    def alive(self, slot: int, second: int) -> bool:
        deaths = self.players[slot]["death_details"]
        return not any(
            d["game_time_s"] < second < d["game_time_s"] + d["death_duration_s"] for d in deaths
        )

    def fighting(self, slot: int, second: int) -> bool:
        """Whether the player surely fought another player."""
        index = second + np.array(self._shifts(slot, second))
        return bool((self._sample(self._combat, slot, index) == PLAYER_COMBAT).all())
