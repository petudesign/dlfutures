// What to say about the fights of one's own match. The match is already turned so that the
// player's team is team 0 (see side.js). The odds are the team's: nobody is blamed.

import { CLOSE_CALL, VERDICTS, priceOf, priceText, verdictOf } from "./verdicts.js";

const FORK_TICKS = 4; // the two minutes that `worth` is counted over

const percent = (share) => `${Math.round(share * 100)}%`;
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

const toneOf = (margin) => (Math.abs(margin) <= CLOSE_CALL ? "even" : margin > 0 ? "good" : "bad");

/** Whether the odds were worth the risk: "good", "close" or "bad", or null if that is not known. */
export function rate({ chance, worth, home }) {
  // In one's own base there may be nowhere to go, so there was no choice to judge.
  return chance === null || !worth[0] || home === 0 ? null : verdictOf(chance - worth[0].break_even);
}

const MOVED = 10; // points: a trade that moved the match this much was not even
const RESULT = { 0: "won", 1: "lost", null: "traded" };

/** { text, tone, result }: the decision in words, its color, and "won", "lost" or "traded". */
export function verdict(fight) {
  const tone = rate(fight);
  const result = RESULT[fight.winner];
  const surprise = (tone === "good" && result === "lost") || (tone === "bad" && result === "won");
  const [before, after] = fight.match_chance;
  const uneven = result === "traded" && Math.abs(Math.round((after - before) * 100)) >= MOVED ? `, but the match got ${after > before ? "better" : "worse"}` : "";
  const words = VERDICTS[tone] ?? (fight.home === 0 ? "Defending your base" : "Fight");
  return { text: `${words}, ${result}${surprise ? " anyway" : ""}${uneven}`, tone: tone ?? "even", result };
}

export function ownPart({ there, kills, deaths }, hero) {
  if (!there.includes(hero)) return "You were elsewhere";
  return `You: ${count(kills[hero] ?? 0, "kill")}, ${count(deaths[hero] ?? 0, "death")}`;
}

/** How many took part in the end, if the fight grew after its odds were read. Otherwise "". */
function grew({ near, took_part: all }) {
  return near && all[0] + all[1] > near[0] + near[1] ? ` It grew to at least ${all[0]} against ${all[1]}.` : "";
}

/** The three steps shown while the match stands still at a fight. */
export function fightSteps(fight, hero) {
  const { chance, near, coming, items, worth: [worth], map } = fight;
  const tone = rate(fight);
  const steps = [];
  const late = near && coming[0] + coming[1] > 0 ? `, ${coming[0]} and ${coming[1]} more on the way` : "";
  const line = (share, words) => ({ path: [share], words: `Match ${percent(share)}  ${words}`, tone: toneOf(share - worth.quiet) });
  steps.push({
    // The odds themselves stay beside the words for the whole fight, see fightOdds.
    title: near ? `${near[0]} against ${near[1]} at the start${late}` : "How the fight began",
    text: near
      ? `Items ${Math.round(items[0])}k each against ${Math.round(items[1])}k.`
      : "One side was not there yet, so there are no odds.",
    tone: "even",
    seconds: [map.from_s, fight.contact_s],
    lines: worth
      ? [line(worth.won, "if you win it"), line(worth.quiet, "if little happens"), line(worth.lost, "if you lose it")]
      : [],
  });
  steps.push({
    title: tone ? `${VERDICTS[tone]}${tone === "close" ? "" : " for the team"}.` : (fight.home === 0 ? "Defending your base." : "The fight."),
    text: tone ? priceText(worth, "your") : fight.home === 0 ? "There may have been nowhere to go, so the choice is not judged." : "",
    tone: tone ?? "even",
    seconds: [fight.contact_s, map.to_s],
  });
  const [before, after] = fight.match_chance;
  const result = RESULT[fight.winner];
  steps.push({
    title: `${result[0].toUpperCase()}${result.slice(1)}: ${count(fight.fallen[1], "kill")}, ${count(fight.fallen[0], "death")}.`,
    text: `Match ${percent(before)} → ${percent(after)} a minute later. ${ownPart(fight, hero)}.${grew(fight)}`,
    tone: { won: "good", lost: "bad", traded: "even" }[result],
  });
  return steps;
}

/** The odds as the fight began, to keep on screen while it is told. Null if they are not known. */
export function fightOdds(fight) {
  if (fight.chance === null) return null;
  const [worth] = fight.worth;
  return {
    chance: fight.chance,
    needed: worth ? worth.break_even : null,
    tone: rate(fight) ?? "even",
  };
}

/** Whole numbers that add up to `total`, each as near to its share as that allows. */
function wholePoints(shares, total) {
  const exact = shares.map((share) => share * 100);
  const points = exact.map(Math.round);
  let off = total - points.reduce((sum, one) => sum + one, 0);
  while (off !== 0) {
    const step = Math.sign(off);
    // The one that rounding moved most the other way gives in. Those that did nothing stay at zero.
    const i = exact.reduce((best, one, at) => (one !== 0 && (best < 0 || step * (one - points[at]) > step * (exact[best] - points[best])) ? at : best), -1);
    if (i < 0) break;
    points[i] += step;
    off -= step;
  }
  return points;
}

/** What moved the odds of a fight away from 50%: [{ label, detail, points }], or null if there are no odds. */
export function reasons({ chance, near, coming, health, items, revives, why, match_chance: [before] }) {
  if (chance === null) return null;
  const left = health.map((bars, team) => percent(bars / near[team]));
  const points = wholePoints(why, Math.round(chance * 100) - 50);
  return [
    ["Players at the start", `${near[0]} against ${near[1]}`],
    ["Players on the way", `${coming[0]} against ${coming[1]}`],
    ["Health left", `${left[0]} against ${left[1]}`],
    ["Items each", `${items[0].toFixed(1)}k against ${items[1].toFixed(1)}k souls`],
    ["Revives from the mid boss", ["Neither team", "Enemy team", "Your team", "Both teams"][revives[0] * 2 + revives[1]]],
    ["The match so far", `${percent(before)} to win it`],
  ].map(([label, detail], i) => ({ label, detail, points: points[i] }));
}

const EARLY_SECONDS = 600;

/** How often such odds came true in fights the model had not seen: a list of sentences. */
export function trackRecord({ chance, contact_s: contact }, tested) {
  if (chance === null) return [];
  const { favourite_said_happened_n: bins, early_strong_said_happened_n: [said, held, fights], test_fights: all } = tested;
  const favourite = Math.max(chance, 1 - chance);
  const bin = bins[Math.min(Math.floor((favourite - 0.5) * 10 + 1e-9), bins.length - 1)];
  const flip = (share) => (chance < 0.5 ? 1 - share : share);
  const told = [`The odds were tested on ${all.toLocaleString("en")} newer fights that the model had not seen. In ${bin[2]} of them they were about ${percent(flip(bin[0]))}, and the side with those odds won ${percent(flip(bin[1]))}.`];
  if (contact < EARLY_SECONDS && said - held >= CLOSE_CALL) told.push(`Before minute 10 strong odds have been too strong: favourites given ${percent(said)} won ${percent(held)} of ${fights} fights.`);
  return told;
}

/**
 * Why the odds had to be what they had to be: { title, rows, text }. The rows look like those of
 * `reasons`. Null if that is not known.
 */
export function neededBecause({ chance, worth: [worth] }) {
  if (!worth) return null;
  const { gain, cost } = priceOf(worth);
  const row = (label, share, points) => ({ label, detail: `Match ${percent(worth.quiet)} → ${percent(share)}`, points });
  const uneven = gain > cost ? "A win gives more than a loss takes, so you can lose more of these fights than you win." : gain < cost ? "A loss takes more than a win gives, so you have to win more of these fights than you lose." : "A win gives as much as a loss takes.";
  const average = chance === null ? 0 : Math.round((chance * (worth.won - worth.quiet) - (1 - chance) * (worth.quiet - worth.lost)) * 100);
  const yours = average === 0 ? "changes next to nothing on average" : `${average > 0 ? "adds" : "costs"} about ${count(Math.abs(average), "point")} on average`;
  return {
    title: `Why does it need ${percent(worth.break_even)}?`,
    rows: [row("If you win the fight", worth.won, gain), row("If you lose it", worth.lost, -cost)],
    text: `${uneven} At ${percent(worth.break_even)} the wins and losses cancel out.${chance === null ? "" : ` At your ${percent(chance)} a fight like this ${yours}.`}`,
  };
}

/** Where the numbers of `neededBecause` come from. */
export function neededSource({ worth: [worth] }) {
  if (!worth) return "Too few real matches were in the same position to say what odds were needed.";
  return `From real matches at about the same time and with about the same odds. Teams won ${percent(worth.quiet)} of them when the next two minutes had at most 2 kills. This is about the team: a fight can be right for them and still cost you a death.`;
}

/** The second of "a minute later" in the last step. */
export const laterSecond = ({ last_death_s: last }, tickSeconds) => (Math.floor(last / tickSeconds) + 2) * tickSeconds;

/**
 * The tick whose match chance to show while the map plays this fight. It starts where the
 * match stands still and gets to the "a minute later" of the last step as the map stops.
 */
export function chanceTick({ contact_s: contact, last_death_s: last, map }, second, tickSeconds, end) {
  const from = Math.floor(contact / tickSeconds);
  const to = Math.max(from, Math.min(Math.floor(last / tickSeconds) + 2, end));
  const part = Math.min(Math.max((second - contact) / Math.max(map.to_s - contact, 1), 0), 1);
  return from + part * (to - from);
}

/** "2 (+1) against 3": who was there at the start, and who was on the way. */
export function sides({ near, coming }) {
  if (!near) return "";
  const side = (team) => `${near[team]}${coming[team] ? ` (+${coming[team]})` : ""}`;
  return `${side(0)} against ${side(1)}`;
}

/** The odds next to what they had to be for the risk to pay off. */
export function oddsText({ chance, worth: [worth] }) {
  if (chance === null) return "No odds";
  return `Odds ${percent(chance)}${worth ? `, needed ${percent(worth.break_even)}` : ""}`;
}

export const forkSpan = (tick) => [tick, tick + FORK_TICKS];

export function summary(fights, hero) {
  const own = fights.filter(({ there }) => there.includes(hero));
  if (!own.length) return "You were in no team fights.";
  const rated = own.map(rate);
  const of = (tone) => rated.filter((one) => one === tone).length;
  const parts = [`${of("good")} worth it`, `${of("close")} close call${of("close") === 1 ? "" : "s"}`, `${of("bad")} bad idea${of("bad") === 1 ? "" : "s"}`];
  const unknown = of(null) ? `, ${of(null)} without a verdict` : "";
  return `You were in ${own.length} of ${count(fights.length, "team fight")}: ${parts.join(", ")}${unknown}.`;
}
