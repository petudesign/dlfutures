import assert from "node:assert/strict";
import { test } from "node:test";
import { createClock } from "./clock.js";

/** A clock whose frames the test hands out, `ms` apart. */
function handClock(options) {
  const waiting = [];
  const told = [];
  const clock = createClock({ end: 100, frame: (step) => waiting.push(step), follow: (now) => told.push(now), ...options });
  let time = 0;
  const run = (frames, ms = 50) => {
    for (let i = 0; i < frames; i++) waiting.shift()?.((time += ms));
  };
  return { clock, told, waiting, run };
}

test("the match goes on at the chosen speed", () => {
  const { clock, run } = handClock({ speed: 2 });
  clock.play(true);
  run(21); // the first frame only starts the count
  assert.ok(Math.abs(clock.second - 2) < 1e-9);
  clock.setSpeed(4);
  run(20);
  assert.ok(Math.abs(clock.second - 6) < 1e-9);
});

test("a hidden tab does not make the match jump ahead", () => {
  const { clock, run } = handClock();
  clock.play(true);
  run(1);
  run(1, 60_000);
  assert.ok(clock.second <= 0.1);
});

test("it stops at the end and starts over from there", () => {
  const { clock, told, waiting, run } = handClock();
  clock.go(500);
  assert.equal(clock.second, 100);
  clock.go(99.98);
  clock.play(true);
  run(3);
  assert.deepEqual([clock.second, clock.playing, waiting.length], [100, false, 0]);
  assert.equal(told.at(-1).playing, false, "the page hears that it stopped");
  clock.play(true);
  assert.equal(clock.second, 0);
});

test("pausing and playing at once does not make it run twice as fast", () => {
  const { clock, waiting, run } = handClock();
  clock.play(true);
  clock.play(false);
  clock.play(true);
  run(2, 0);
  assert.ok(waiting.length <= 1, `${waiting.length} loops`);
});

/** A stand-in for a clip of match seconds 10 to 20 that the test moves by hand. */
function fakeClip() {
  const clip = {
    playing: false, second: 10, log: [],
    covers: (second) => second >= 10 && second < 20,
    start(second) { clip.playing = true; clip.second = second; clip.log.push(`start ${second}`); },
    seek(second) { clip.second = second; clip.log.push(`seek ${second}`); },
    stop() { clip.playing = false; clip.log.push("stop"); },
    setSpeed: () => {},
  };
  return clip;
}

test("while the clip plays the clock only reads it, so they cannot drift apart", () => {
  const { clock, run } = handClock({ speed: 4 });
  const clip = fakeClip();
  clock.lead(clip);
  clock.go(12);
  clock.play(true);
  clip.second = 12.3; // the clip stalled while loading
  run(20);
  assert.equal(clock.second, 12.3);
});

test("the match goes on after the clip, and into it from before", () => {
  const { clock, run } = handClock();
  const clip = fakeClip();
  clock.lead(clip);
  clock.go(25);
  clock.play(true);
  run(21);
  assert.ok(Math.abs(clock.second - 26) < 1e-9);
  assert.equal(clip.playing, false);
  clock.go(9.9);
  assert.equal(clock.playing, true, "a jump does not pause");
  run(5);
  assert.equal(clip.playing, true, "the clip joins in when its part begins");
});

test("a clip that outlasts the match is not cut short", () => {
  const { clock, run } = handClock();
  const clip = { ...fakeClip(), playing: true, second: 130 };
  clock.lead(clip);
  clip.playing = true;
  clock.play(true);
  run(3);
  assert.deepEqual([clock.second, clock.playing], [100, true]);
});
