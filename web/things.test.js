import assert from "node:assert/strict";
import { test } from "node:test";
import { itemsOf, newItems, taken } from "./things.js";

const match = {
  mirrored: false,
  players: [[{ hero: 1, name: "Paige" }], [{ hero: 2, name: "Lash" }]],
  city: {
    bosses: [[100, 0], [500, 1]],
    fallen: [[90, 1, "walker"], [110, 1, "guardian"], [120, 1, "guardian"], [125, 1, "shrine"], [130, 0, "patron"]],
  },
  bought: [[10, 0, 1, 7], [200, 1, 2, 8], [210, 0, 1, 9], [220, 1, 2, 7]],
};
const items = { 7: { name: "Leech", text: "Heals." }, 8: { name: "Frenzy", text: "" }, 9: { name: "Refresher", text: "" } };

test("only what a team took in time is listed, the most important first", () => {
  assert.deepEqual(taken(match, 0, 90, 130), [
    { picture: "objectives/boss.png", words: "mid boss" },
    { picture: "objectives/guardian.png", words: "Guardian ×2" },
    { picture: null, words: "Shrine" },
  ]);
  assert.deepEqual(taken(match, 1, 90, 130), [{ picture: "objectives/patron0.png", words: "Patron, first phase" }]);
});

test("a patron keeps its own face when the match is seen from the other side", () => {
  const city = { bosses: [], fallen: [[130, 1, "patron"]] };
  assert.equal(taken({ city, mirrored: true }, 0, 0, 200)[0].picture, "objectives/patron0.png");
});

test("the two newest items are shown with their hero, and old ones are not news", () => {
  assert.deepEqual(newItems(match, items, 215).map(({ words }) => words), ["Refresher on Paige", "Frenzy on Lash"]);
  assert.deepEqual(newItems(match, items, 900), []);
});

test("each item is explained once, with everyone who bought it", () => {
  const [first, ...rest] = itemsOf(match, items);
  assert.deepEqual([first.name, first.buyers], ["Leech", ["Paige", "Lash"]]);
  assert.deepEqual(rest.map(({ name }) => name), ["Frenzy", "Refresher"]);
});
