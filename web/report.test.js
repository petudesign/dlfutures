import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { test } from "node:test";
import { accountId, findPlayer, recordParts } from "./page.js";
import { cardTexts, ICONS, forkEnds, basisText, bossRows, byDay, entriesText, facts, fightRows, findingText, formatRate, formText, gapText, histogram, poolText, resultsText, spanText, styleText, timelineLink, trendsText, turnText } from "./report.js";

const alone = { key: "died_alone", group: "fights", unit: "percent", good: "low", player: 0.19, rank: 0.27, everyone: 0.3, gap: -0.296, events: 1320, counted: "deaths", sure: "yes", tone: "good" };

test("how large a gap is and how sure it is are said separately", () => {
  assert.deepEqual(gapText(alone), { size: "8 points less, better", sure: "Sure, 1,320 deaths" });
  const unsure = { ...alone, sure: "no", events: 9, missing: 60 };
  assert.equal(gapText(unsure).sure, "Not sure yet: about 60 more matches, 9 deaths so far");
  assert.equal(gapText({ ...unsure, missing: null }).sure, "Not sure yet, 9 deaths");
  assert.equal(gapText({ ...unsure, gap: 0.03 }).sure, "About the same, 9 deaths");
  assert.match(gapText({ ...unsure, gap: -0.049 }).sure, /^Not sure yet/, "it is shown as 5%");
  assert.equal(gapText({ ...alone, gap: 0.3, player: 0.35, tone: "bad" }).size, "8 points more, worse");
  assert.equal(gapText({ ...alone, tone: "even" }).size, "8 points less");
  assert.equal(gapText({ ...alone, gap: -0.022, player: 0.44, rank: 0.45, tone: "even" }).size, "1 point less");
  assert.equal(gapText({ ...alone, gap: -0.01, player: 0.446, rank: 0.45, tone: "even" }).size, "The same", "as the numbers beside it");
  assert.equal(gapText({ ...alone, unit: "souls", tone: "even" }).size, "30% less");
  assert.equal(gapText({ ...alone, key: "lane_lead", player: -120, rank: 30, tone: "even" }).size, "−150 souls");
});

test("a comparison goes up when it is better, whichever way that is", () => {
  const { player, everyone, fan } = forkEnds({ ...alone, gap: -0.1, margin: 0.05 });
  assert.ok(player > 0 && everyone < 0);
  assert.ok(Math.min(...fan) > 0, "luck cannot reach the average");
  assert.ok(Math.abs(fan[4] - player) < 1e-9, "the player is in the middle of it");
  const unsure = forkEnds({ ...alone, gap: -0.1, margin: 0.2 }).fan;
  assert.ok(Math.min(...unsure) < 0 && Math.max(...unsure) === 1);
  assert.ok(forkEnds({ ...alone, gap: -0.2, margin: 0, good: "high" }).player < 0);
  assert.equal(forkEnds({ ...alone, margin: 0, key: "lane_lead" }).everyone, null);
});

test("a gap tells which hero makes it and why a large one is not sure", () => {
  const pool = [{ hero: 67, name: "Paige" }];
  const help = { gap: 0.34, sure: "likely", counted: "matches", mostly: { hero: 67, matches: 12 } };
  assert.equal(basisText(help, pool), "Mostly from 12 matches on Paige. It varies a lot from match to match.");
  assert.equal(basisText({ ...help, sure: "yes", mostly: null }, pool), "");
  assert.equal(basisText({ ...help, gap: 0.1, mostly: null }, pool), "");
});

test("rates are written the way they are read", () => {
  assert.equal(formatRate(0.194, alone), "19%");
  assert.equal(formatRate(6378.4, { unit: "souls", key: "lane_souls" }), "6,378");
  assert.equal(formatRate(-310, { unit: "souls", key: "lane_lead" }), "−310");
  assert.equal(formatRate(1.848, { unit: "number", key: "deaths" }), "1.85");
});

test("a finding names its hero, its evidence, and a tip only when it goes badly", () => {
  const report = { boards: { all: [alone], 7: [{ ...alone, player: 0.4 }] }, pool: [{ hero: 7, name: "Paige" }], compared_with: { name: "Phantom" } };
  const good = findingText({ hero: null, key: "died_alone" }, report, "good");
  assert.deepEqual([good.title, good.tip], ["Dies alone less often", ""]);
  const bad = findingText({ hero: 7, key: "died_alone" }, report, "bad");
  assert.equal(bad.title, "Dies alone more often on Paige");
  assert.equal(bad.evidence, "40%. Phantom average on the same hero: 27%. Sure, 1,320 deaths.");
  assert.notEqual(bad.tip, "");
});

test("fights at bad odds are split by how the player got into them", () => {
  const line = (key, player, label) => ({ key, label, player, rank: 0.1 });
  const board = [line("bad_fights", 0.42), line("went_bad", 0.2, "Goes in"), line("helped_bad", 0.15, "Came"), line("caught_bad", 0.05, "Caught"), line("there_bad", 0.02, "There")];
  const { title, rows } = entriesText(board);
  assert.match(title, /^42% of their team fights/);
  assert.deepEqual(rows.map(([, player]) => player), ["20%", "15%", "5%", "2%"]);
  assert.equal(entriesText([]), null);
});

test("every icon that is used is one that is fetched", () => {
  const art = readFileSync(new URL("../src/futures/art.py", import.meta.url), "utf8");
  for (const name of new Set(Object.values(ICONS))) assert.ok(art.includes(`"${name}": "`), name);
});

test("a change is told with both parts and which way it went", () => {
  const report = { boards: { all: [alone] }, compared_with: { name: "Phantom" }, trends: { matches: [30, 65], changes: [] } };
  assert.match(trendsText(report).basis, /^No clear change. The last 30 matches went much like the 65/);
  assert.match(trendsText({ ...report, trends: null }).basis, /At least 60/);
  report.trends.changes = [{ key: "died_alone", tone: "good", sure: "likely", lately: { player: 0.16, rank: 0.26 }, before: { player: 0.23, rank: 0.24 } }];
  assert.deepEqual(trendsText(report).changes, [{
    title: "Dies alone less often than before", icon: "alone", tone: "good",
    evidence: "Lately 16%, Phantom average 26%. Before 23%, Phantom average 24%. Fairly sure: better.",
  }]);
});

test("a play style is only explained by what goes with it among others", () => {
  const line = (key, player, sure) => ({ key, unit: "souls", player, rank: 100, gap: player / 100 - 1, sure, events: 50, counted: "matches", tone: "even" });
  const standings = { style_farm: 0.38, style_help: 0.7, style_damage: 0.48 };
  const board = [{ ...line("souls", 90, "yes"), tone: "bad" }, line("style_help", 130, "likely"), line("damage", 97, "no")];
  const tell = (link) => styleText(standings, board, { style_farm: { style_help: link } }, "Phantom");
  assert.deepEqual(tell(0.1).axes.map(({ name, differs }) => [name, differs]), [["Damage", 0], ["Helps teammates", 1], ["Farming", -1]]);
  assert.equal(tell(0.1).axes[2].size, "10% less", "not judged here");
  assert.equal(tell(0.1).texts[0], "This player heals and shields teammates more and earns fewer souls than other Phantom players on the same heroes.");
  assert.match(tell(0.1).texts[1], /^Farming: the extra does not seem to explain it/);
  assert.match(tell(-0.3).texts[1], /^Farming: this may be a choice/);
  assert.match(styleText(standings, [board[0]], {}, "Phantom").texts[1], /nothing else here is clearly higher/);
  assert.match(styleText(standings, [board[2]], {}, "Phantom").texts[0], /Nothing here differs/);
  assert.equal(styleText(undefined, board, {}, "Phantom"), null);
});

test("the hero pool and the form are put in words", () => {
  assert.deepEqual(poolText({ label: "comfort", ever: 127, ever_won: 65, usual_won: 0.47 }), { label: "Comfort pick", tone: "", record: "127 matches ever", wins: "51% won, usual 47%" });
  assert.equal(poolText({ label: "known", ever: 57, ever_won: 34, usual_won: 0.5 }).label, "");
  const form = { standing: 0.71, range: [0.6, 0.8], verdict: "above", third: 2, third_won_later: [0.489, 0.503, 0.518], players: 1191 };
  const told = formText(form, { name: "Phantom", own: true });
  assert.deepEqual([told.title, told.value, told.tone], ["Playing above or below Phantom?", "Above Phantom", "good"]);
  assert.match(told.text, /better than 71%/);
  assert.match(told.proof, /top third won 52%.*lowest third 49%/);
  assert.equal(formText(null, { name: "Phantom" }).value, "Too few matches");
});

test("turns are counted in bins without gaps", () => {
  assert.deepEqual(histogram([1, 12, 14.9]).map(({ count }) => count), [1, 0, 2]);
  assert.deepEqual(histogram([]), []);
});

test("small counts say so, and empty ones do not divide by zero", () => {
  const none = { tries: 0, got: 0, lost: 0, usual_lost: null, enough: false };
  const rows = bossRows({ behind: { tries: 8, got: 7, lost: 8, usual_lost: 0.62, enough: false }, level: none, ahead: none });
  assert.deepEqual(rows[0].slice(1), ["8", "7", "8 (100%)", "62%, too few tries to compare"]);
  assert.equal(rows[1][3], "–");
});

test("a turn is told from the side that gained from it", () => {
  const turn = { start_tick: 65, before: 0.83, after: 0.2, kills: [5, 0], objectives: 1, mid_boss: true };
  assert.deepEqual(turnText({ turn, won: false, tick_seconds: 30 }), { change: "83% → 20% at 32:30", events: "Enemy got 5–0 in kills, mid boss, 1 objective", tone: "bad" });
  assert.equal(turnText({ turn: null }).change, "No clear turning point");
});

test("wins are green and losses red, but none is neither", () => {
  assert.deepEqual(recordParts(23, 27), [["23 won", "good"], ["27 lost", "bad"]]);
  assert.deepEqual(recordParts(0, 2), [["0 won", "soft"], ["2 lost", "bad"]]);
});

test("a timeline knows whose match it is and the way back", () => {
  const query = new URL(timelineLink({ match_id: 7, hero: 12 }, 99), "http://x/web/").searchParams;
  assert.deepEqual([query.get("match"), query.get("me"), query.get("from")], ["7", "12", "99"]);
});

test("won fights are shown next to what the odds promised", () => {
  const none = { fights: 0, won: 0, expected: 0 };
  const rows = fightRows({ behind: { fights: 10, won: 4, expected: 2.6 }, level: none, ahead: none });
  assert.deepEqual(rows[0], ["Low (under 40%)", "10", "4 (40%)", "3 (26%)"]);
  assert.equal(rows[1][2], "–");
  const text = resultsText({ fights: { a: { fights: 10, won: 4, expected: 2.6 }, b: { fights: 2, won: 1, expected: 1 } }, fights_verdict: "same" });
  assert.equal(text, "Won 5 of 12 team fights. The odds promised 4. The difference is small enough to be luck.");
});

test("the header tells when the matches were played and looked up", () => {
  const at = (...date) => new Date(...date).getTime() / 1000;
  const text = spanText([{ start_time: at(2026, 11, 22, 17) }, { start_time: at(2026, 11, 15, 20) }], at(2026, 11, 22, 18, 5));
  assert.match(text, /^Played 15\s?–\s?22 December 2026\. Updated 22 December 2026 at 18:05\.$/);
  assert.match(spanText([{ start_time: at(2026, 11, 15, 20) }], at(2026, 11, 22, 18, 5)), /^Played 15 December 2026\./);
});

test("a player is found by id, Steam id, link or name", () => {
  assert.equal(accountId(" 293022038 "), "293022038");
  assert.equal(accountId("76561198253287766"), "293022038");
  assert.equal(accountId("https://statlocker.gg/profile/293022038/matches?mode=ranked"), "293022038");
  assert.equal(accountId("https://steamcommunity.com/profiles/76561198253287766/"), "293022038");
  assert.equal(accountId("https://tracklock.gg/players/26565773"), "26565773");
  for (const wrong of ["", "0", "abc", "https://steamcommunity.com/id/someone"]) assert.equal(accountId(wrong), null);
  const players = [{ account_id: 1, name: "Anna K" }, { account_id: 2, name: "Ann" }];
  assert.equal(findPlayer("ann", players), "2");
  assert.equal(findPlayer("anna", players), "1");
  assert.equal(findPlayer("  ", players), null);
});

test("days keep their order", () => {
  const match = (hero, won, start_time) => ({ hero, hero_name: `H${hero}`, won, start_time });
  const matches = [match(1, true, 900000), match(2, false, 500000), match(2, true, 500060)];
  assert.deepEqual(byDay(matches).map(([, some]) => some.length), [1, 2]);
});

test("the key numbers only praise or blame what is clear", () => {
  const game = (won) => ({ won, kills: 4, deaths: 2, assists: 6 });
  const souls = { ...alone, key: "souls", group: "output", unit: "souls", good: "high", player: 10672, rank: 11369, gap: -0.061, tone: "bad" };
  const report = {
    matches: [game(true), game(false), game(false)], // the latest first
    boards: { all: [souls] },
    compared_with: { name: "Phantom" },
    fights: { a: { fights: 10, won: 4, expected: 5 } },
    fights_verdict: "same",
    leads: { lost: 0, once_ahead: 0, usual: 0.5 },
  };
  const [recent, kda, rate, fights, leads] = facts(report);
  assert.deepEqual([recent.label, recent.value, recent.recent], ["Last 3 matches", "1 won", [false, false, true]]);
  assert.equal(kda.value, "4.0 / 2.0 / 6.0");
  assert.match(kda.text, /5\.0 kills and assists/);
  assert.equal(rate.tone, "bad");
  assert.match(rate.text, /^Phantom average .*6% less, worse\.$/);
  assert.equal(fights.tone, "");
  assert.equal(leads.text, "No lost matches.");
  const worse = facts({ ...report, fights_verdict: "worse", fights_sure: "likely" })[3];
  assert.equal(worse.tone, "bad");
  assert.match(worse.text, /Fairly sure: worse\.$/);
  assert.equal(facts({ ...report, boards: {} }).length, 4, "too few matches to compare");
});

test("a card on the front page tells what stands out, and never claims a change that is not there", () => {
  const line = { key: "souls", unit: "souls", group: "output", player: 1070, rank: 1140, gap: -0.06, sure: "yes", good: "high", tone: "bad", events: 100, counted: "matches" };
  const insight = {
    findings: { bad: [{ hero: null, key: "souls" }], good: [] },
    boards: { all: [line] },
    pool: [],
    compared_with: { name: "Phantom" },
    trends: { matches: [30, 70], changes: [] },
    fights: { behind: { fights: 10, won: 2, expected: 3 }, level: { fights: 0, won: 0, expected: 0 }, ahead: { fights: 10, won: 6, expected: 6 } },
    fights_verdict: "same",
    fights_sure: "no",
  };
  const told = cardTexts({ insight });
  assert.deepEqual(told.map(({ title, tone }) => [title, tone]), [["Earns fewer souls", "bad"], ["Wins 40% of team fights", ""], ["Steady lately", ""]]);
  assert.equal(told[0].text, "1,070 in 10 minutes, Phantom average 1,140.");
  assert.equal(cardTexts({ insight: { ...insight, trends: null } }).at(-1).title, "Too few matches for a trend");
});
