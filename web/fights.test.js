import assert from "node:assert/strict";
import { test } from "node:test";
import { chanceTick, fightOdds, fightSteps, neededBecause, neededSource, oddsText, ownPart, rate, reasons, sides, summary, trackRecord, verdict } from "./fights.js";
import { fromSideOf } from "./side.js";

const worth = { won: 0.7, quiet: 0.5, lost: 0.35, break_even: 0.43 };
const mirror = { won: 0.65, quiet: 0.5, lost: 0.3, break_even: 0.57 };
const fight = {
  contact_s: 600, near: [3, 4], coming: [1, 0], health: [3, 2], items: [8.2, 11], revives: [0, 1], chance: 0.3, why: [-0.104, 0.054, 0.1, -0.2, -0.05, 0], worth: [worth, mirror],
  fallen: [4, 1], took_part: [3, 4], home: null, winner: 1, match_chance: [0.5, 0.4], there: [1, 7], kills: { 7: 2 }, deaths: { 1: 1 },
  map: { from_s: 585, to_s: 640, players: [{ team: 0, hero: 1, path: [] }] },
};
const match = {
  winner: 1, chance: [0.5, 0.2, 0], players: [[{ hero: 1 }], [{ hero: 7 }]], fights: [fight],
  futures: [{ winners: [0, -1], lines: [[0.5, 1], [0.5, 0.5]] }],
  city: { lanes: [], towers: [{ team: 0 }], deaths: [[5, 0, 0.1, 0.2]], bosses: [[9, 1]], fallen: [[9, 1, "walker"]] },
  bought: [[9, 0, 1, 5]],
  partings: [{ second: 700, hero: 1, mate: 2, map: { from_s: 695, to_s: 720, players: [{ team: 0, hero: 1, path: [] }] } }],
  deaths: [{ second: 620, hero: 1, map: { from_s: 605, to_s: 624, players: [{ team: 0, hero: 1, path: [] }] } }],
};

test("the same file tells the match from either side", () => {
  const theirs = fromSideOf(match, 7);
  assert.deepEqual(theirs.chance, [0.5, 0.8, 1]);
  assert.equal(theirs.winner, 0);
  assert.deepEqual(theirs.futures[0].winners, [1, -1]);
  assert.equal(theirs.players[0][0].hero, 7);
  const [seen] = theirs.fights;
  assert.deepEqual([seen.near, seen.fallen, seen.winner, seen.chance], [[4, 3], [1, 4], 0, 0.7]);
  assert.equal(seen.worth[0], mirror);
  assert.deepEqual([theirs.city.towers[0].team, theirs.city.deaths[0][1], theirs.city.bosses[0][1]], [1, 1, 0]);
  assert.deepEqual([theirs.city.fallen[0][1], theirs.bought[0]], [0, [9, 1, 1, 5]]);
  assert.equal(theirs.deaths[0].map.players[0].team, 1);
  assert.equal(theirs.partings[0].map.players[0].team, 1);
  assert.equal(fromSideOf({ ...match, fights: [{ ...fight, home: 1 }] }, 7).fights[0].home, 0);
  assert.equal(match.winner, 1, "the file itself is left alone");
  assert.equal(fromSideOf(match, 99), null);
});

test("a fight is rated by its odds, not by how it went", () => {
  assert.deepEqual(verdict(fight), { text: "Bad idea, lost", tone: "bad", result: "lost" });
  assert.equal(verdict({ ...fight, winner: 0 }).text, "Bad idea, won anyway");
  assert.equal(verdict({ ...fight, chance: 0.8 }).text, "Worth it, lost anyway");
  assert.equal(rate({ ...fight, chance: 0.45 }), "close");
  assert.equal(verdict({ ...fight, winner: null }).text, "Bad idea, traded, but the match got worse");
  assert.equal(verdict({ ...fight, winner: null, match_chance: [0.5, 0.45] }).text, "Bad idea, traded");
  assert.equal(verdict({ ...fight, worth: [null, null] }).text, "Fight, lost");
});

test("defending one's own base is not judged, but attacking theirs is", () => {
  const home = { ...fight, home: 0 };
  assert.equal(verdict(home).text, "Defending your base, lost");
  assert.match(fightSteps(home, 1)[1].text, /nowhere to go/);
  assert.equal(rate({ ...fight, home: 1 }), "bad");
});

test("the steps say what the odds are based on and what the fight cost", () => {
  const [odds, risk, result] = fightSteps(fight, 1);
  assert.equal(odds.title, "3 against 4 at the start, 1 and 0 more on the way");
  assert.equal(odds.text, "Items 8k each against 11k.");
  assert.deepEqual(odds.lines.map(({ tone }) => tone), ["good", "even", "bad"]);
  assert.match(risk.text, /adds 20 points .* costs 15, so 43% is enough/);
  assert.equal(result.title, "Lost: 1 kill, 4 deaths.");
  assert.match(result.text, /50% → 40% a minute later\. You: 0 kills, 1 death\.$/);
  assert.match(fightSteps({ ...fight, took_part: [6, 5] }, 1)[2].text, /It grew to at least 6 against 5\.$/);
});

test("the odds stay the same through the fight and know what was needed", () => {
  assert.deepEqual(fightOdds(fight), { chance: 0.3, needed: 0.43, tone: "bad" });
  assert.equal(fightOdds({ ...fight, worth: [null, null] }).needed, null);
  assert.equal(fightOdds({ ...fight, chance: null }), null);
});

test("the reasons add up to the odds that are shown, from either side", () => {
  const sum = (list) => list.reduce((total, { points }) => total + points, 0);
  const ours = reasons(fight);
  assert.equal(sum(ours), -20);
  assert.equal(ours[4].detail, "Enemy team");
  assert.equal(ours[5].points, 0, "what did nothing is not blamed for rounding");
  assert.deepEqual([ours[0].detail, ours[2].detail, ours[3].detail], ["3 against 4", "100% against 50%", "8.2k against 11.0k souls"]);
  const theirs = reasons(fromSideOf(match, 7).fights[0]);
  assert.equal(sum(theirs), 20);
  assert.equal(theirs[2].detail, "50% against 100%");
  assert.equal(theirs[4].detail, "Your team");
  assert.equal(reasons({ ...fight, chance: null }), null);
});

test("how often such odds came true is told for the side asked about", () => {
  const tested = { test_fights: 1711, favourite_said_happened_n: [[0.55, 0.53, 400], [0.65, 0.67, 410], [0.75, 0.77, 345], [0.85, 0.86, 358], [0.93, 0.9, 186]], early_strong_said_happened_n: [0.82, 0.76, 211] };
  const later = { ...fight, contact_s: 900 };
  assert.match(trackRecord({ ...later, chance: 0.15 }, tested)[0], /358 of them they were about 15%.* won 14%/);
  assert.match(trackRecord({ ...later, chance: 0.6 }, tested)[0], /about 65%.* won 67%/);
  assert.match(trackRecord({ ...later, chance: 1 }, tested)[0], /about 93%/);
  assert.equal(trackRecord(later, tested).length, 1);
  assert.match(trackRecord({ ...fight, contact_s: 400 }, tested)[1], /given 82% won 76%/);
  const close = { ...tested, early_strong_said_happened_n: [0.83, 0.8, 86] };
  assert.equal(trackRecord({ ...fight, contact_s: 400 }, close).length, 1, "close enough to say nothing");
});

test("the needed odds are explained by what a fight can win and lose", () => {
  assert.deepEqual(neededBecause(fight), {
    title: "Why does it need 43%?",
    rows: [
      { label: "If you win the fight", detail: "Match 50% → 70%", points: 20 },
      { label: "If you lose it", detail: "Match 50% → 35%", points: -15 },
    ],
    text: "A win gives more than a loss takes, so you can lose more of these fights than you win. At 43% the wins and losses cancel out. At your 30% a fight like this costs about 5 points on average.",
  });
  assert.match(neededBecause({ ...fight, chance: 0.9, worth: [mirror] }).text, /have to win more .* adds about 12 points/);
  assert.match(neededBecause({ ...fight, chance: 0.43 }).text, /next to nothing/);
  assert.equal(neededBecause({ worth: [null, null] }), null);
  assert.match(neededSource({ worth: [null, null] }), /Too few/);
});

test("the match chance moves from before the fight to a minute after it", () => {
  const long = { ...fight, contact_s: 610, last_death_s: 640 };
  const at = (second, end = 99) => chanceTick({ ...long, map: { from_s: 595, to_s: 650 } }, second, 30, end);
  assert.deepEqual([at(595), at(610), at(630), at(650), at(700)], [20, 20, 21.5, 23, 23]);
  assert.equal(at(650, 21), 21, "not past the end of the match");
});

test("the list shows who was coming and what odds were needed", () => {
  assert.equal(sides(fight), "3 (+1) against 4");
  assert.equal(oddsText(fight), "Odds 30%, needed 43%");
  assert.equal(oddsText({ ...fight, worth: [null, null] }), "Odds 30%");
});

test("a fight without odds still plays", () => {
  const [odds, risk] = fightSteps({ ...fight, chance: null, near: null, coming: null, items: null, worth: [null, null] }, 1);
  assert.match(odds.text, /no odds/);
  assert.deepEqual([odds.lines, risk.text], [[], ""]);
});

test("the player's own part is told apart from the team's", () => {
  assert.equal(ownPart(fight, 7), "You: 2 kills, 0 deaths");
  assert.equal(ownPart(fight, 5), "You were elsewhere");
  assert.equal(summary([fight, { ...fight, there: [] }], 1), "You were in 1 of 2 team fights: 0 worth it, 0 close calls, 1 bad idea.");
});
