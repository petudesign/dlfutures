import assert from "node:assert/strict";
import { test } from "node:test";
import {
  mapSecond,
  spread,
  stepTimes,
  clockText,
  wallAt,
  favouriteColor,
  futureLives,
  land,
  planPauses,
  playerAt,
  positionAt,
  ramp,
  smooth,
  tickDurations,
  tickStarts,
  timesOut,
  valueAt,
  withPause,
  withPauses,
} from "./timeline.js";

const design = {
  tickMs: 100,
  slowestTickMs: 1000,
  slowdownAtChange: 0.2,
  futures: 10,
  futureSmoothing: 1,
  landingTicks: 2,
  keepWithin: 0.5,
};

/** Eight ticks; the odds jump from 50% to 90% at tick 4. Every future runs far past the end. */
function match(keepUp = true) {
  const fan = {
    winners: Array.from({ length: 40 }, (_, i) => i % 2),
    lines: Array.from({ length: 40 }, () => Array(30).fill(keepUp ? 0.5 : 0.1)),
  };
  return {
    chance: [0.5, 0.5, 0.5, 0.5, 0.9, 0.9, 0.9, 0.9, 1],
    futures: Array.from({ length: 8 }, () => fan),
  };
}
const starts = tickStarts(Array(8).fill(100));
const alive = (lives, at) => lives.filter((l) => l.born <= at && l.dies > at);

test("smoothing keeps both ends and never overshoots", () => {
  const result = smooth([0, 0, 10, 10, 0, 5], 1);
  assert.equal(result[0], 0);
  assert.equal(result.at(-1), 5);
  assert.ok(Math.max(...result) <= 10 && Math.min(...result) >= 0);
});

test("time slows down around the moment the odds move", () => {
  const durations = tickDurations([0.5, 0.5, 0.5, 0.9, 0.9, 0.9, 0.9], design);
  assert.equal(durations.indexOf(Math.max(...durations)), 2);
  assert.equal(durations.at(-1), 100);
});

test("position moves forward evenly and stops at the end", () => {
  assert.equal(positionAt(0, [0, 100, 300]), 0);
  assert.equal(positionAt(200, [0, 100, 300]), 1.5);
  assert.equal(positionAt(999, [0, 100, 300]), 2);
  assert.equal(valueAt([0, 10], 0.25), 2.5);
});

test("futures stay on screen while nothing changes", () => {
  const lives = futureLives(match(), design, starts);
  assert.equal(lives.filter((l) => l.tick === 0).length, 10);
  assert.equal(lives.filter((l) => l.tick > 0 && l.tick < 4).length, 0);
});

test("exactly as many futures go out as the odds say", () => {
  const lives = futureLives(match(), design, starts);
  const losers = (at) => alive(lives, at).filter((l) => l.winner === 1).length;
  assert.equal(losers(350), 5);
  assert.equal(losers(550), 1);
  assert.equal(alive(lives, 550).length, 10);
});

test("futures go out when the real match leaves them behind", () => {
  const lives = futureLives(match(false), design, starts);
  assert.ok(lives.filter((l) => l.tick < 4).every((l) => l.dies < 500));
});

test("the line is neutral when even and takes the favourite's color", () => {
  const colors = { evenMatch: "#ffffff", team0: "#ff0000", team1: "#0000ff", fullColorAt: 0.7 };
  assert.equal(favouriteColor(0.5, colors), "#ffffff");
  assert.equal(favouriteColor(0.9, colors), "#ff0000");
  assert.equal(favouriteColor(0.1, colors), "#0000ff");
  assert.equal(favouriteColor(0.6, colors), "#ff8080");
});

test("a sudden ending becomes a curve that still ends at the result", () => {
  const landed = land([0.5, 0.5, 0.5, 0.5, 0.5, 1], 4);
  assert.equal(landed[0], 0.5);
  assert.equal(landed.at(-1), 1);
  landed.slice(1).forEach((value, i) => assert.ok(value >= landed[i]));
});

test("the pause is glided into, holds still, and loses no match time", () => {
  const at = (wall) => withPause(wall, 1000, 200, 500);
  assert.equal(at(800), 800);
  assert.equal(at(1100), 1000);
  assert.equal(at(1600), 1000);
  assert.equal(at(5000), 5000 - 700);
  for (let wall = 0; wall < 3000; wall += 5) {
    const step = at(wall + 5) - at(wall);
    assert.ok(step >= -1e-9 && step <= 5 + 1e-9, `jump at ${wall}`);
  }
});

test("ramp goes from 0 to 1", () => {
  assert.deepEqual([ramp(0, 1, 3), ramp(2, 1, 3), ramp(9, 1, 3)], [0, 0.5, 1]);
});

const player = {
  kills: [40, 90],
  deaths: [[60, 10], [65, 5], [300, 60]],
  saved: [[0, 0, 0], [180, 900, 5]],
};

test("a player's numbers only ever show what has happened", () => {
  assert.deepEqual(playerAt(player, 0), { kills: 0, deaths: 0, assists: 0, souls: 0 });
  assert.deepEqual(playerAt(player, 60), { kills: 1, deaths: 1, assists: 1, souls: 300 });
  assert.deepEqual(playerAt(player, 999), { kills: 2, deaths: 3, assists: 5, souls: 900 });
});

test("quick deaths are held long enough to see, and never flicker", () => {
  const starts = Array.from({ length: 20 }, (_, tick) => tick * 300); // 10 ms per second
  assert.deepEqual(timesOut(player, starts, 30, 400), [[600, 1050], [3000, 3600]]);
});

test("two pauses each stop the match where they should, and nothing runs backwards", () => {
  const plan = planPauses([{ at: 1000, hold: 500 }, { at: 3000, hold: 800 }], 200);
  for (const { at, shown, leave } of plan) {
    assert.equal(withPauses(shown + 1, plan, 200), at);
    assert.equal(withPauses(leave - 1, plan, 200), at);
  }
  assert.equal(withPauses(500, plan, 200), 500);
  assert.equal(withPauses(9000, plan, 200), 9000 - 500 - 800 - 2 * 200);
  for (let wall = 0, before = 0; wall < 6000; wall += 7) {
    const now = withPauses(wall, plan, 200);
    assert.ok(now >= before);
    before = now;
  }
});

test("seeking lands on the asked moment of the match", () => {
  const plan = planPauses([{ at: 1000, hold: 500 }, { at: 3000, hold: 800 }], 200);
  for (const at of [0, 400, 1500, 2500, 4000]) {
    assert.equal(withPauses(wallAt(at, plan, 200), plan, 200), at);
  }
});

test("clock text", () => {
  assert.deepEqual([0, 59.9, 1978].map(clockText), ["0:00", "0:59", "32:58"]);
});

test("steps of a pause follow each other", () => {
  assert.deepEqual(stepTimes([3, 5], (ms) => ms), [{ from: 0, to: 3 }, { from: 3, to: 8 }]);
});

test("the swing has its own pace", () => {
  const swing = { start_tick: 1, end_tick: 3 };
  const durations = tickDurations([0.5, 0.5, 0.5, 0.5, 0.5], { ...design, swingTickMs: 3000 }, swing);
  assert.deepEqual(durations, [100, 3000, 3000, 100, 100]);
});

test("labels keep their distance and their order", () => {
  assert.deepEqual(spread([30, 10, 100], 36), [46, 10, 100]);
  assert.deepEqual(spread([90, 98, 60], 30, 100), [70, 100, 40], "none goes below the picture");
  assert.deepEqual(spread([0, 2, 5], 30, 100), [0, 30, 60], "nor above it");
});

test("the map never jumps between the approach and the fight", () => {
  const approach = { from: 1000, to: 2000, seconds: [80, 100] };
  assert.equal(mapSecond(500, 60, approach), 60);
  assert.equal(mapSecond(1500, 90, approach), 90);
  assert.equal(mapSecond(2500, 90, approach), 100, "waits for the match");
  assert.equal(mapSecond(9000, 130, approach), 130);
  assert.equal(mapSecond(9000, 130, null), 130);
});
