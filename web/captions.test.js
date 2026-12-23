import assert from "node:assert/strict";
import { test } from "node:test";
import { beforeCaption, broadcastCaptions, clockCaption, lastChanceCaption, swingCaption } from "./captions.js";

const names = ["Early", "Late"];

test("the clock caption names the right team and its ending", () => {
  const clock = { late_team: 1, turn_tick: 49, growing: ["A", "B"], fading: ["C"] };
  const match = { winner: 0, tick_seconds: 30, duration_s: 2351, clock };
  const { team, steps, verdict } = clockCaption(match, names);
  assert.equal(team, 1);
  assert.equal(steps[0].title, "Around minute 25, time turns to Late");
  assert.match(steps[0].text, /A and B matter more .* C matters less\. Early must end it\./);
  assert.match(verdict, /Early did, at 39:11\.$/);
  assert.match(clockCaption({ ...match, winner: 1 }, names).verdict, /Late waited, and won at 39:11\.$/);
});

test("the last chance caption shows the odds", () => {
  const last_chance = {
    team: 1, tick: 64, kind: "mid_boss", happened: false,
    event_share: 0.3, chance_with: 0.38, chance_without: 0.05,
  };
  const { steps, verdict } = lastChanceCaption(
    { tick_seconds: 30, last_chance, chance: Array(80).fill(0.82) },
    names,
  );
  assert.equal(steps[0].title, "Late's last chance, 32:00: 18%");
  assert.match(steps[0].text, /30% likely.*With it 38%, without it 5%\./);
  assert.equal(verdict, "Their last chance never came.");
});

const swing = {
  team: 1, start_tick: 65, end_tick: 69, before: 0.17, after: 0.8,
  kills: [5, 0], objectives: [4, 0], bosses: [1, 0], undefended: 4,
};
const what_if = { quiet: [0.82, 0.8], fight_only: [0.7, 0.65] };

test("the swing is told from the losing side and splits its cost", () => {
  const { team, steps, verdict } = swingCaption({ tick_seconds: 30, swing, what_if }, names);
  assert.equal(team, 0);
  assert.equal(steps[0].title, "The biggest swing, 32:30–34:30");
  assert.equal(steps[0].text, "Early 83% → 20%  ·  Late: 5 kills to 0 + the mid boss + 4 objectives");
  assert.deepEqual(steps.slice(1, 3).map((s) => [s.lines[0].path, s.text]), [
    [what_if.quiet, "Early's match odds: 80%"],
    [what_if.fight_only, "Early's match odds: 65%"],
  ]);
  assert.equal(
    verdict,
    "Early's match odds: −15 points from the deaths, −45 from losing the mid boss and 4 objectives.",
  );
});

test("the swing's odds are the loser's whichever side lost", () => {
  const mirrored = { quiet: [0.45], fight_only: [0.65] };
  const match = { tick_seconds: 30, swing: { ...swing, team: 0, undefended: 2 }, what_if: mirrored };
  const { steps, verdict } = swingCaption(match, names);
  assert.equal(steps[1].text, "Late's match odds: 55%");
  assert.equal(verdict, "Late's match odds: −20 points from the deaths, −15 from losing the mid boss and 4 objectives.");
});

test("a swing without a fight or a follow-up has nothing to split", () => {
  const match = { tick_seconds: 30, swing, what_if: { quiet: [0.8] } };
  assert.equal(swingCaption(match, names).steps.length, 2);
  assert.equal(swingCaption(match, names).verdict, "That moment cut Early's match odds by 60 points.");
});

const fight = {
  contact_s: 1959, first_death_s: 1978, came: 0, metres_before: [146, 89], present: [5, 6],
  loser_absent: ["Warden"], loser_at_contact: 4, loser_left: 0,
};
const stakes = { won: 0.93, lost: 0.57, quiet: 0.81, break_even: 0.67, win_rate: 0.69, quiet_boss: [0.56, 0.28], lost_range: [0.27, 0.73], as_bad: 0.041 };
const odds = { near: [4, 3], coming: [0, 1], items: [32.2, 23.7], chance: 0.8 };

test("before the swing: who came, and what was at stake", () => {
  const { team, steps, live } = beforeCaption({ swing, fight, stakes }, names);
  assert.equal(team, 0);
  assert.equal(steps[0].title, "Early came to Late");
  assert.match(steps[0].text, /Early were 146 m away, Late 89 m\. 5 against 6\. Not there: Warden\./);
  assert.match(steps[1].text, /so it takes 67%\. The usual here is 69%, so it was close\.$/);
  assert.deepEqual(steps[1].lines.map(({ path }) => path[0]), [0.93, 0.81, 0.57]);
  assert.equal(steps[2].text, "81% to win the match. Next mid boss: Early 56%, Late 28%.");
  assert.match(live.text, /^19 s from .* Of the 4 Early players there, none pulled back\.$/);
  const alone = beforeCaption({ swing, fight: { ...fight, loser_at_contact: 1 }, stakes }, names);
  assert.match(alone.live.text, /Only one Early player was there at the start\.$/);
});

test("before the swing: the odds of this very fight decide the verdict", () => {
  const { steps } = beforeCaption({ swing, fight: { ...fight, odds }, stakes }, names);
  assert.equal(steps[1].title, "Early's odds in this fight: 80%");
  assert.equal(
    steps[1].text,
    "4 against 3 at the start, more on the way. Items 32k each against 24k.",
  );
  assert.match(steps[2].text, /Theirs were 80%, so yes\.$/);
  const other = { swing: { ...swing, team: 0 }, fight: { ...fight, odds }, stakes };
  assert.match(beforeCaption(other, names).steps[2].text, /Theirs were 20%, so no\.$/);
});

test("before the swing: what is not known is not said", () => {
  const vague = { ...fight, came: null, present: null, loser_absent: [], first_death_s: 1960 };
  const { steps, live } = beforeCaption({ swing: { ...swing, team: 0 }, fight: vague, stakes }, names);
  assert.equal(steps[0].title, "Both teams met on the way");
  assert.doesNotMatch(steps[0].text, /against|Not there/);
  assert.equal(live.title, "There was no time to leave");
  assert.ok(Math.abs(steps[1].lines[0].path[0] - 0.07) < 1e-9, "paths are always team 0's");
  assert.equal(beforeCaption({ swing, fight: null, stakes: null }, names), null);
});

test("before the swing: how the teams stood", () => {
  const situation = {
    second: 1959, souls: [190000, 172600], souls_at: 1800, objectives: [7, 6], bosses: [2, 0],
    big_items: [{ team: 0, hero: "Calico", item: "Boundless Spirit", seconds_before: 64 }],
  };
  const { steps } = beforeCaption({ swing, fight, stakes, situation }, names);
  assert.equal(steps[0].title, "Before the fight, 32:39");
  assert.equal(
    steps[0].text,
    "Early +17k souls at 30:00  ·  objectives 7–6  ·  mid bosses 2–0  ·  " +
      "new: Boundless Spirit on Calico, 1:04 earlier",
  );
});

test("before the swing: the map plays the approach up to where the match goes on", () => {
  const match = { swing: { ...swing, start_tick: 65 }, tick_seconds: 30, fight, stakes, fight_map: { from_s: 1944 } };
  assert.deepEqual(beforeCaption(match, names).steps[0].seconds, [1944, 1959]);
  const later = { ...match, swing: { ...swing, start_tick: 66 } };
  assert.deepEqual(beforeCaption(later, names).steps[0].seconds, [1944, 1980]);
  assert.ok(!beforeCaption({ ...match, fight_map: null }, names).steps[0].seconds);
});

test("a cost too small to be sure of is left out", () => {
  const small = { quiet: [0.45], fight_only: [0.19] };
  const { verdict } = swingCaption({ tick_seconds: 30, swing, what_if: small }, names);
  assert.equal(verdict, "Early's match odds: −26 points from the deaths.");
});

const fought = { tick_seconds: 30, swing, stakes, what_if, fight: { ...fight, odds }, fight_map: { from_s: 1944 } };

test("broadcast: a good fight that was lost", () => {
  const { before, main } = broadcastCaptions(fought, names);
  assert.deepEqual(before.steps.map(({ title }) => title), [
    "Early go in",
    "Early's odds in this fight: 80%",
    "Worth it.",
  ]);
  assert.deepEqual(before.steps[0].seconds, [1944, 1959]);
  assert.equal(before.steps[1].text, "4 against 3 at the start, more on the way. Items 32k each against 24k.");
  assert.equal(before.steps[2].text, "A win adds 12 points to their match odds and a loss costs 24, so it takes 67%.");
  assert.deepEqual(before.steps[2].lines.map(({ words, tone }) => [words, tone]), [
    ["Match 93%  if they win the fight", "good"],
    ["Match 81%  if little happens", "even"],
    ["Match 57%  if they lose, usually 27–73%", "bad"],
  ]);
  assert.equal(before.steps[2].tone, "good");
  assert.deepEqual(main.steps, [{ title: "The 20% risk came true.", text: "Early's match odds: 83% → 20%. Only about 1 in 25 lost fights costs this much." }]);
  assert.equal(main.verdict, "Early's match odds: −15 points from the deaths, −45 from losing the mid boss and 4 objectives.");
});

test("broadcast: a bad fight, and one nobody chose", () => {
  const bad = { ...fought, fight: { ...fight, came: null, odds: { ...odds, chance: 0.3 } } };
  const { before, main } = broadcastCaptions(bad, names);
  assert.deepEqual(before.steps.map(({ title }) => title), [
    "The teams run into each other",
    "Early's odds in this fight: 30%",
    "Bad idea.",
  ]);
  assert.equal(before.steps[2].tone, "bad");
  assert.equal(main.steps[0].title, "And it went the likely way.");
});

test("broadcast: no verdict without the odds of the fight, or when the choice was even", () => {
  const unknown = broadcastCaptions({ ...fought, fight }, names);
  assert.equal(unknown.before.steps[1].title, "What is at stake for Early");
  assert.equal(unknown.main.steps[0].title, "The moment that decided it.");
  const even = broadcastCaptions({ ...fought, fight: { ...fight, odds: { ...odds, chance: 0.68 } } }, names);
  assert.equal(even.before.steps[2].tone, "close");
  assert.equal(even.before.steps[2].title, "Close call.");
  assert.equal(even.main.steps[0].title, "The moment that decided it.");
  const bare = broadcastCaptions({ ...fought, fight: null, stakes: null }, names);
  assert.equal(bare.before, null);
});

test("how unusual a lost fight was, and nothing when no fight was lost", () => {
  const said = (as_bad, kills = [5, 0]) =>
    broadcastCaptions({ ...fought, swing: { ...swing, kills }, stakes: { ...stakes, as_bad } }, names).main.steps[0].text;
  assert.match(said(0.25), /About 1 in 4 lost fights costs this much\.$/);
  assert.match(said(0.002), /Fewer than 1 in 100 lost fights cost this much\.$/);
  assert.match(said(0.7), /Most lost fights cost this much\.$/);
  assert.equal(said(undefined), "Early's match odds: 83% → 20%.", "unknown when it is only simulated");
  assert.equal(said(0.25, [2, 2]), "Early's match odds: 83% → 20%.");
});
