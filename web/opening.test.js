import assert from "node:assert/strict";
import { test } from "node:test";
import { curve, forkOf, leadColors } from "./opening.js";

// Team 1 wins. At tick 2 it had 25% and at tick 4 75%.
const match = {
  winner: 1,
  swing: { start_tick: 2, end_tick: 4 },
  chance: [0.5, 0.6, 0.75, 0.5, 0.25, 0.1, 0],
  futures: { 2: { winners: [0, 1, 0, -1, 0, 1, 0], lines: Array.from({ length: 7 }, (_, i) => [0.75, 0.6, i % 2 ? 0 : 1]) } },
};

test("the futures win as often as the odds at the fork say", () => {
  const { share, futures } = forkOf(match, 4);
  assert.equal(share, 0.25);
  assert.deepEqual(futures.map(({ won }) => won), [false, true, false, false]);
});

test("the real line is at its true odds where the swing begins and ends", () => {
  const { real } = forkOf(match, 4);
  assert.equal(real.length, match.chance.length);
  assert.ok(Math.abs(real[2] - 0.25) < 0.001 && Math.abs(real[4] - 0.75) < 0.001, String(real));
});

test("every future begins where the real match is", () => {
  const { real, futures } = forkOf(match, 4);
  for (const { line } of futures) assert.ok(Math.abs(line[0] - real[2]) < 1e-9);
});

test("a curve goes through all of its points", () => {
  assert.equal(curve([[0, 0], [6, 12]]), "M0 0C1 2 5 10 6 12");
});

test("the thick line has the color of the team ahead, whoever wins", () => {
  const design = { evenMatch: "#ffffff", team0: "#ff0000", team1: "#0000ff", fullColorAt: 0.8 };
  assert.deepEqual(leadColors([0.1, 0.5, 0.9], 1, design), [[0, "#ff0000"], [1, "#ffffff"], [2, "#0000ff"]]);
  assert.deepEqual(leadColors([0.9], 0, design), [[0, "#ff0000"]]);
});
