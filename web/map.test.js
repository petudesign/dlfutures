import assert from "node:assert/strict";
import { test } from "node:test";
import { cameraAt, keepInside, mapViews, spotAt, isHidden } from "./map.js";

const path = [[0.5, 0.5, 1], [0.52, 0.5, 0], null, [0.9, 0.9, 1], [0.1, 0.1, 1]];
const player = { team: 0, hero: 1, path };

test("a player glides between seconds, is gone while dead, and does not slide across the map", () => {
  assert.deepEqual(spotAt(player, 100, 100.5), { x: 0.51, y: 0.5, sure: true });
  assert.equal(spotAt(player, 100, 101.2).sure, false);
  assert.equal(spotAt(player, 100, 102.5), null);
  assert.equal(spotAt(player, 100, 103.5).x, 0.9);
});

const match = {
  fight: { contact_s: 101, first_death_s: 105, last_death_s: 120 },
  fight_map: { from_s: 100, players: [{ ...player, path: [[0.5, 0.5, 1], [0.6, 0.55, 1], [0.95, 0.5, 1]] }] },
  city: { deaths: [[50, 0, 0.1, 0.1], [105, 1, 0.5, 0.5]] },
};

test("the approach shows everyone who came to the fight, and nobody far from it", () => {
  const { approach, close } = mapViews(match, 500, 6);
  assert.deepEqual([approach.x, approach.y], [0.5, 0.5], "centred on the first death of the fight");
  assert.ok(Math.abs(approach.scale - 500 / (2 * Math.hypot(0.1, 0.05) * 1.15)) < 1e-6);
  assert.equal(close.scale, 3000);
});

test("a fight that wanders stays in the picture", () => {
  const fell = (hero, x) => ({ team: 0, hero, path: [[x, 0.5, 1], null] });
  const wandering = {
    ...match,
    fight: { ...match.fight, deaths: { 1: 1, 2: 1 } },
    fight_map: { from_s: 100, players: [fell(1, 0.3), fell(2, 0.6), fell(3, 0.9)] },
  };
  const { close } = mapViews(wandering, 500, 6);
  assert.ok(Math.abs(close.x - 0.45) < 1e-9, "between those who fell, whoever else died elsewhere");
  assert.ok(0.3 * close.scale < 500, "both ends fit");
});

test("someone just outside the round window waits at its rim", () => {
  assert.deepEqual(keepInside(30, 40, 60), { x: 30, y: 40, beyond: 0 });
  assert.deepEqual(keepInside(60, 80, 50), { x: 30, y: 40, beyond: 50 });
});

test("the camera goes in on the fight and comes back out", () => {
  const views = mapViews(match, 500, 6);
  const scale = (second, open = 1) => cameraAt(views, match.fight, second, open, 8).scale;
  assert.equal(scale(100, 0), 500);
  assert.equal(scale(100), views.approach.scale);
  assert.equal(scale(115), views.close.scale);
  assert.equal(scale(140), 500);
  assert.equal(cameraAt(views, null, 100, 1, 8), views.whole);
});

test("an enemy is hidden only when the replay says so", () => {
  assert.deepEqual([10, 11.9, 12].map((at) => isHidden({ seen: "101" }, 10, at)), [false, true, false]);
  assert.equal(isHidden({}, 10, 11), false);
});
