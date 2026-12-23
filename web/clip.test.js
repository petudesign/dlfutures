import assert from "node:assert/strict";
import { test } from "node:test";
import { leadBy, momentsOf, readClock, spanOf } from "./clip.js";

test("the clock is read the way the game shows it", () => {
  assert.deepEqual(["14:46", " 0:05 ", "1:02:03", "14:66", "14", ""].map(readClock), [886, 5, 3723, null, null, null]);
});

test("a player picks from their own kills and deaths only", () => {
  const players = [[{ hero: 1, name: "Seven" }, { hero: 3, name: "Haze" }], [{ hero: 2, name: "Paige" }]];
  const deaths = [{ second: 90, hero: 2, killer: 1 }, { second: 50, hero: 1, killer: 2 }, { second: 60, hero: 3, killer: 2 }, { second: 95, hero: 1, killer: null }];
  assert.deepEqual(momentsOf({ deaths, players }, 1).map(({ second, words }) => [second, words]), [[50, "Paige killed you"], [90, "You killed Paige"], [95, "You died"]]);
});

test("a clip may begin before the match, outlast it, or not know its length", () => {
  assert.deepEqual(spanOf(-10, 30, 1000), [0, 20]);
  assert.deepEqual(spanOf(990, 30, 1000), [990, 1000]);
  assert.deepEqual(spanOf(100, Infinity, 1000), [100, 1000]);
});

/** Enough of a <video>. Events come when the test sends them, as late as in a browser. */
function fakeVideo() {
  const video = new EventTarget();
  Object.assign(video, { currentTime: 0, duration: 40, paused: true, ended: false, play: async () => { video.paused = false; }, pause() { video.paused = true; } });
  return video;
}
const heard = () => {
  const log = [];
  return { log, play: (on) => log.push(on ? "play" : "pause"), hear: () => log.push("moved") };
};

test("the clip knows its place in the match however long it is", () => {
  const video = fakeVideo();
  const clip = leadBy(video, { offset: 860, end: 1806 }, heard());
  assert.deepEqual([859, 860, 899, 900].map(clip.covers), [false, true, true, false]);
  clip.seek(886);
  assert.equal(video.currentTime, 26);
  assert.equal(clip.second, 886);
  assert.equal(leadBy(video, { offset: -10, end: 1806 }, heard()).covers(0), true);
});

test("the clip's own buttons move the match, but our own moves are not news", async () => {
  const video = fakeVideo();
  const clock = heard();
  const clip = leadBy(video, { offset: 860, end: 1806 }, clock);
  const send = (name) => video.dispatchEvent(new Event(name));
  clip.seek(870);
  send("seeking");
  video.paused = false;
  clip.stop();
  send("pause");
  assert.deepEqual(clock.log, []);
  video.currentTime = 30;
  send("seeking");
  send("play");
  send("pause");
  assert.deepEqual(clock.log, ["moved", "play", "pause"]);
  clip.release();
  send("play");
  assert.equal(clock.log.length, 3, "a removed clip is silent");
});
