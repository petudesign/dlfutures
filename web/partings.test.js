import assert from "node:assert/strict";
import { test } from "node:test";
import { mapViews } from "./map.js";
import { partingText, partingsText, sceneOf } from "./partings.js";

const parting = { second: 900, hero: 1, mate: 2, mate_name: "Haze", left: true, died: 12 };

test("a parting tells who moved away and what came of it", () => {
  assert.deepEqual(partingText(parting, "You"), { title: "Parted from Haze", who: "You left.", after: "Died 12 s later." });
  const other = partingText({ ...parting, left: false, died: null });
  assert.deepEqual([other.who, other.after], ["The teammate left.", "No death in the next 40 s."]);
});

test("the partings are held against the rank", () => {
  const text = partingsText([parting, { ...parting, died: null }], { events: 40, player: 0.05, rank: 0.083 }, "Phantom");
  assert.equal(text, "Left a teammate, or was left, on the enemy side in 5.0% of 40 moments. Phantom average on the same heroes 8.3%. 1 of 2 ended in a death within 40 s.");
  assert.equal(partingsText([], undefined, "Phantom"), "Too few moments to compare.");
});

test("the map of a parting follows the player, also when nobody died", () => {
  const path = Array(26).fill([0.3, 0.7, 1]);
  const map = { from_s: 895, to_s: 920, players: [{ hero: 1, path }, { hero: 2, path: Array(26).fill([0.35, 0.7, 1]) }] };
  const scene = sceneOf({ ...parting, map });
  const { approach } = mapViews({ ...scene, fight_map: map, city: { deaths: [] } }, 530, 5);
  assert.deepEqual([approach.x, approach.y], [0.3, 0.7]);
});
