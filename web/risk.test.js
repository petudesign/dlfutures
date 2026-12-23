import assert from "node:assert/strict";
import { test } from "node:test";
import { leadText, riseText, scales, trustText } from "./risk.js";

test("the words tell how early the risk rose, or that it did not", () => {
  assert.equal(leadText(7), "The risk passed 25% 7 s before.");
  assert.equal(leadText(15), "The risk passed 25% 15 s or more before.");
  assert.equal(leadText(3), "No early warning: the risk rose only 3 s before.");
  assert.equal(leadText(null), "No early warning: the risk stayed under 25%.");
});

test("the rise is told with what changed", () => {
  const risk = { lead: 7, rise: [0.08, 0.46], causes: [["foes", 1, 2], ["health", 0.8, 0.4]] };
  assert.deepEqual(riseText(risk), {
    title: "7 s before: risk 46%, up from 8%",
    causes: "Enemies nearby went from 1 to 2. Health fell from 80% to 40%.",
  });
  assert.equal(riseText({ ...risk, rise: [0.44, 0.46], causes: [] }).title, "7 s before: risk 46%");
  assert.equal(riseText({ lead: null, rise: null, causes: [] }).title, "No early warning");
});

test("the test result nearest to the alarm is the one that is told", () => {
  const tested = { test_matches: 300, said_happened_n: [[0.01, 0.01, 9], [0.245, 0.235, 9], [0.35, 0.3, 9]] };
  assert.match(trustText(tested), /300 newer matches.*at about 25% died 24% of the time/);
});

test("the curve and the map share their time", () => {
  const { x, y } = scales({ from_s: 100, to_s: 119 });
  assert.ok(x(100) < x(115) && x(115) < x(119));
  assert.ok(y(1) < y(0.25) && y(0.25) < y(0));
});
