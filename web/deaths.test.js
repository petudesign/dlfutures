import assert from "node:assert/strict";
import { test } from "node:test";
import { deathText, kindsOf, lostText, sceneOf, seenText } from "./deaths.js";
import { mapViews } from "./map.js";

const death = { second: 700, hero: 1, killer_name: "Haze", alone: true, mates: 0, foes: 2, hidden: 1, first: false, dead_s: 34, lost: ["guardian", "boss", "guardian"], lead: 7 };

test("what the team lost is told in order of importance", () => {
  assert.equal(lostText(death.lost), "the mid boss reward and 2 Guardians");
  assert.equal(lostText(["shrine", "patron", "walker"]), "the Patron's first phase, a Shrine and a Walker");
  assert.equal(lostText(["boss", "boss"]), "2 mid boss rewards");
});

test("a death is told by what was around it", () => {
  assert.deepEqual(deathText(death), {
    title: "Killed by Haze",
    around: "10 seconds before, 1 against 2 near this place, 1 of them not on the team's map. No teammate near at the end.",
    after: "Dead for 34 s. The team lost the mid boss reward and 2 Guardians.",
    warning: "The risk passed 25% 7 s before.",
  });
  const plain = deathText({ ...death, killer_name: undefined, alone: false, lost: [] });
  assert.deepEqual([plain.title, plain.after], ["Not killed by a hero", "Dead for 34 s."]);
});

test("one death can be of many kinds, and each is held against the others", () => {
  const kinds = kindsOf([death, { ...death, alone: false, mates: 1, lost: [], hidden: null }], { warned: 0.5, alone: 0.25, outnumbered: 0.4, first: 0.1, lost: 0.3, unseen: 0.6 });
  assert.deepEqual(kinds.map(({ times }) => times), [2, 1, 1, 0, 1, 1]);
  assert.equal(kinds[4].text, "100% of the 1 deaths with a replay, others 60%", "the unknown is not counted");
  assert.equal(kinds[1].text, "50% of deaths, others 25%");
});

test("who was on the map is told, and never guessed", () => {
  assert.deepEqual([[1, 1], [1, 0], [3, 0], [3, 3], [3, 2]].map((one) => seenText(...one)), [
    ", who was not on the team's map", ", who was on the team's map", ", all on the team's map", ", none of them on the team's map", ", 2 of them not on the team's map",
  ]);
  assert.deepEqual([seenText(2, null), seenText(0, 0)], ["", ""]);
});

test("the map follows a death to where it happened", () => {
  const path = [[0.4, 0.5, 1], [0.45, 0.5, 1], [0.5, 0.5, 1], null];
  const scene = sceneOf({ ...death, map: { from_s: 698, to_s: 701, players: [{ team: 0, hero: 1, path }] } });
  const { close } = mapViews({ ...scene, fight_map: scene.map, city: { deaths: [] } }, 530, 5);
  assert.deepEqual([close.x, close.y], [0.5, 0.5]);
});
