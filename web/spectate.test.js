import assert from "node:assert/strict";
import { test } from "node:test";
import { backIn, carriedAt, eventsOf, fightAt, fightFrom, latest, unpack } from "./spectate.js";

const walks = { players: [{ team: 0, hero: 1, x: [5000, null, 2500], y: [1000, null, 0], sure: "101", health: [100, 0, 90] }] };

test("places are unpacked for the map, and turned to the side of the one watching", () => {
  const [player] = unpack(walks, true);
  assert.deepEqual(player.path, [[0.5, 0.1, 1], null, [0.25, 0, 1]]);
  assert.deepEqual([player.team, player.hero, player.health[2]], [1, 1, 90]);
  assert.equal(unpack(walks, false)[0].team, 0);
});

const match = {
  mirrored: false,
  players: [[{ hero: 1, name: "Seven" }], [{ hero: 2, name: "Paige" }]],
  deaths: [{ second: 50, hero: 2, killer: 1 }, { second: 30, hero: 1, killer: null }],
  city: { fallen: [[40, 1, "patron"], [60, 0, "walker"]], bosses: [[70, 1]] },
  bought: [[20, 0, 1, 7], [21, 0, 1, 8]],
};
const items = { 7: { name: "Capacitor" }, 8: { name: "upgrade_unknown" } };

test("everything that happened is told in order, on the side it was good for", () => {
  assert.deepEqual(eventsOf(match, items).map(({ at, team, words }) => [at, team, words]), [
    [20, 0, "Seven bought Capacitor"],
    [30, 1, "Seven died"],
    [40, 0, "Took the Patron, first phase"],
    [50, 0, "Seven killed Paige"],
    [60, 1, "Took a Walker"],
    [70, 1, "Took the mid boss"],
  ]);
});

test("only the newest of a team are shown, and nothing from the future", () => {
  assert.deepEqual(latest(eventsOf(match, items), 0, 45, 1).map(({ at }) => at), [40]);
});

test("a fight is on from just before it began until a while after the last death", () => {
  const fights = [{ contact_s: 100, last_death_s: 120 }, { contact_s: 125, last_death_s: 140 }];
  assert.deepEqual([89, 90, 110, 121, 160].map((at) => fightAt(fights, at)), [-1, 0, 0, 1, -1]);
});

test("the buttons go from fight to fight without getting stuck", () => {
  const fights = [{ contact_s: 100 }, { contact_s: 200 }];
  assert.equal(fightFrom(fights, 0, 1), 90);
  assert.equal(fightFrom(fights, 90, 1), 190);
  assert.equal(fightFrom(fights, 191, -1), 90, "just after a start means the one before");
  assert.equal(fightFrom(fights, 190, 1), null);
});

test("the dead count down to their return", () => {
  const player = { deaths: [[100, 20]] };
  assert.deepEqual([99, 100, 110.5, 120].map((at) => backIn(player, at)), [0, 20, 10, 0]);
});

test("an upgraded or sold item is gone from that second on", () => {
  const carried = [[100, 200, 1], [150, null, 3], [200, null, 2]];
  assert.deepEqual([99, 199, 200].map((at) => carriedAt(carried, at)), [[], [1, 3], [3, 2]]);
});
