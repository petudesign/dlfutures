// The words on screen. `steps` show one by one while the match stands still, and `verdict`
// stays on screen when the match is over.

import { clockText as time } from "./timeline.js";
import { CLOSE_CALL, VERDICTS, verdictOf } from "./verdicts.js";

const WORTH_SAYING = 3; // points; less than this is within the noise of the simulation

const percent = (share) => `${Math.round(share * 100)}%`;

// A `tone` says how a number compares with leaving things be: good, even or bad. The tone of a
// decision is its verdict: good, close or bad.
const toneOf = (difference) =>
  difference === 0 ? "even" : difference > 0 ? "good" : "bad";

// Two kinds of odds are on screen: of winning the fight and of winning the match. Every
// number says which one it is.

/** The odds of this very fight, and what they are based on. */
function fightOddsStep({ fight: { odds }, swing }, names) {
  const loser = 1 - swing.team;
  const [ours, theirs] = [loser, swing.team].map((team) => ({
    near: odds.near[team],
    items: Math.round(odds.items[team]),
  }));
  const late = odds.coming[0] + odds.coming[1] > 0 ? ", more on the way" : "";
  return {
    title: `${names[loser]}'s odds in this fight: ${percent(loser === 0 ? odds.chance : 1 - odds.chance)}`,
    text: `${ours.near} against ${theirs.near} at the start${late}. Items ${ours.items}k each against ${theirs.items}k.`,
  };
}

/** The same odds in short, to keep on screen until the fight has been told. */
const keptOdds = (name, chance, { break_even: needed }) => ({
  name,
  chance,
  needed,
  tone: verdictOf(chance - needed),
});

/** How unusual this loss was among lost fights, or null if the swing was not a lost fight. */
function priceOfLoss({ swing, stakes }) {
  if (!stakes?.as_bad || swing.kills[0] - swing.kills[1] < 2) return null;
  if (stakes.as_bad < 0.01) return "Fewer than 1 in 100 lost fights cost this much.";
  const oneIn = 1 / stakes.as_bad;
  if (oneIn < 2) return "Most lost fights cost this much.";
  // Rare shares are only known roughly.
  return oneIn < 10
    ? `About 1 in ${Math.round(oneIn)} lost fights costs this much.`
    : `Only about 1 in ${Math.round(oneIn / 5) * 5} lost fights costs this much.`;
}

/** What the swing did to the loser's odds, split between the deaths and what was lost after them. */
function costVerdict({ swing }, loserName, { quiet, afterFight, real }) {
  if (afterFight === null) return `That moment cut ${loserName}'s match odds by ${quiet - real} points.`;
  const deaths = `${loserName}'s match odds: −${quiet - afterFight} points from the deaths`;
  if (afterFight - real < WORTH_SAYING) return `${deaths}.`;
  const objectives = swing.objectives[0];
  const lost = [
    swing.bosses[0] > 0 && "the mid boss",
    objectives > 0 && `${objectives} objective${objectives === 1 ? "" : "s"}`,
  ].filter(Boolean);
  return `${deaths}, −${afterFight - real} from losing ${lost.join(" and ")}.`;
}

/**
 * Just before the swing: how the fight came about and whether it was worth taking. Null if
 * nothing is known about either. A step's `lines` are drawn as forks in the match, and its
 * `seconds` are played on the map. `news` are the newest items as pictures. `live` is said while the match plays on through the fight.
 */
export function beforeCaption(match, names, news = []) {
  const { swing, fight, stakes, situation, fight_map: map } = match;
  const loser = 1 - swing.team;
  const [loserName, winnerName] = [names[loser], names[swing.team]];
  const steps = [];
  let live = null;
  if (situation) {
    const { souls, objectives, bosses, big_items: items } = situation;
    const ahead = souls[0] >= souls[1] ? 0 : 1;
    const lead = Math.round(Math.abs(souls[0] - souls[1]) / 1000);
    const facts = [
      `${lead > 0 ? `${names[ahead]} +${lead}k souls` : "souls even"} at ${time(situation.souls_at ?? 0)}`,
      `objectives ${objectives.join("–")}`,
      `mid bosses ${bosses.join("–")}`,
    ];
    // Only the newest one: a list of purchases explains nothing to most viewers.
    if (items.length && !news.length) {
      facts.push(`new: ${items[0].item} on ${items[0].hero}, ${time(items[0].seconds_before)} earlier`);
    }
    steps.push({ ...(news.length && { pictures: news }), title: `Before the fight, ${time(situation.second)}`, text: facts.join("  ·  ") });
  }
  if (fight) {
    const [ours, theirs] = [fight.metres_before[loser], fight.metres_before[swing.team]];
    const who = [
      `15 s before contact ${loserName} were ${ours} m away, ${winnerName} ${theirs} m.`,
      fight.present && `${fight.present[loser]} against ${fight.present[swing.team]}.`,
      fight.loser_absent.length > 0 && `Not there: ${fight.loser_absent.join(", ")}.`,
    ];
    const title =
      fight.came === null
        ? "Both teams met on the way"
        : `${names[fight.came]} came to ${names[1 - fight.came]}`;
    steps.push({
      title,
      text: who.filter(Boolean).join(" "),
      seconds: map && [map.from_s, Math.max(fight.contact_s, swing.start_tick * match.tick_seconds)],
    });

    const seconds = fight.first_death_s - fight.contact_s;
    if (seconds < 3) {
      live = { title: "There was no time to leave", text: "The first death came at once." };
    } else if (fight.loser_at_contact > 0) {
      const there = fight.loser_at_contact;
      const left = fight.loser_left === 0 ? "none" : fight.loser_left;
      const what =
        there === 1
          ? `Only one ${loserName} player was there at the start.`
          : `Of the ${there} ${loserName} players there, ${left} pulled back.`;
      live = { title: "Could they have left?", text: `${seconds} s from first contact to first death. ${what}` };
    }
  }
  let odds = null;
  let win = null;
  if (stakes) {
    odds = fight?.odds;
    win = !odds ? stakes.win_rate : loser === 0 ? odds.chance : 1 - odds.chance;
    if (odds) steps.push(fightOddsStep(match, names));
    const margin = win - stakes.break_even;
    const verdict =
      Math.abs(margin) < CLOSE_CALL ? "so it was close" : margin > 0 ? "so yes" : "so no";
    const line = (share, words) => ({
      path: [loser === 0 ? share : 1 - share],
      words: `Match ${percent(share)}  ${words}`,
      tone: toneOf(share - stakes.quiet),
    });
    steps.push({
      title: "Was it worth it?",
      tone: verdictOf(margin),
      text:
        `It is worth it above ${percent(stakes.break_even)} odds in the fight. ` +
        `${odds ? "Theirs were" : "The usual here is"} ${percent(win)}, ${verdict}.`,
      lines: [
        line(stakes.won, "if they win the fight"),
        line(stakes.quiet, "if little happens"),
        {
          ...line(stakes.lost, `if they lose, usually ${stakes.lost_range.map((edge) => Math.round(edge * 100)).join("–")}%`),
          range: stakes.lost_range.map((edge) => (loser === 0 ? edge : 1 - edge)),
        },
      ],
    });
    const [ours, theirs] = stakes.quiet_boss.map(percent);
    steps.push({
      title: "What if little had happened?",
      text: `${percent(stakes.quiet)} to win the match. Next mid boss: ${loserName} ${ours}, ${winnerName} ${theirs}.`,
    });
  }
  // Said once in a step, and kept on screen from the next one on.
  const kept = odds && keptOdds(names[loser], win, stakes);
  return steps.length ? { team: loser, steps, live, odds: kept } : null;
}

/**
 * The biggest swing, told from the side that lost it. One step at a time: what happened, what
 * the odds would have been with one thing changed, and which part cost the most.
 * A step's `lines` are drawn as forks in the match. `gains` are what the winner took as pictures.
 */
export function swingCaption(match, names, gains = []) {
  const { swing, what_if: whatIf } = match;
  const loser = 1 - swing.team;
  const [winnerName, loserName] = [names[swing.team], names[loser]];
  const at = (tick) => time(tick * match.tick_seconds);
  const [kills, lost] = swing.kills;
  const [objectives] = swing.objectives;
  const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const gained = [
    kills + lost > 0 && `${count(kills, "kill")} to ${lost}`,
    !gains.length && swing.bosses[0] > 0 && "the mid boss",
    !gains.length && objectives > 0 && count(objectives, "objective"),
  ].filter(Boolean);

  const points = (chance) => Math.round(chance * 100);
  const ofLoser = (path) => points(loser === 0 ? path.at(-1) : 1 - path.at(-1));
  const real = points(1 - swing.after);
  const quiet = ofLoser(whatIf.quiet);
  const span = `${at(swing.start_tick)}–${at(swing.end_tick)}`;
  const fall = `${loserName} ${points(1 - swing.before)}% → ${real}%`;
  const steps = [
    {
      title: `The biggest swing, ${span}`,
      text: [fall, gained.length && `${winnerName}: ${gained.join(" + ")}`].filter(Boolean).join("  ·  "),
      ...(gains.length && { pictures: gains }),
    },
  ];
  const price = priceOfLoss(match);
  if (price) {
    const [low, high] = match.stakes.lost_range.map(percent);
    steps.push({ title: price, text: `Most leave ${loserName} between ${low} and ${high} to win the match.` });
  }
  const instead = {
    title: "What if nothing had happened?",
    text: `${loserName}'s match odds: ${quiet}%`,
    lines: [{ path: whatIf.quiet, words: `Match ${quiet}%  if nothing happens`, tone: "even" }],
  };
  if (!whatIf.fight_only) {
    const verdict = costVerdict(match, loserName, { quiet, afterFight: null, real });
    return { team: loser, steps: [...steps, instead], verdict };
  }

  const fight = ofLoser(whatIf.fight_only);
  const taken = objectives + swing.bosses[0];
  const helpless = swing.undefended > taken / 2;
  const verdict = costVerdict(match, loserName, { quiet, afterFight: fight, real });
  const title = "What if they had lost only the fight?";
  // A quiet minute has already been weighed before the fight.
  if (!match.stakes) steps.push(instead);
  steps.push({
    title,
    text: `${loserName}'s match odds: ${fight}%`,
    lines: [{ path: whatIf.fight_only, words: `Match ${fight}%  if they lose only the fight`, tone: toneOf(fight - quiet) }],
  });
  steps.push({ title: verdict, text: "" });
  if (helpless && fight - real >= WORTH_SAYING) {
    steps.push({
      title: "Why so much?",
      text: `${winnerName} took most of it with 2 or fewer ${loserName} players alive to stop them.`,
    });
  }
  return { team: loser, steps, verdict };
}

/**
 * The same swing for a broadcast: one line at a time, and only what a viewer needs to argue
 * about it. `before` is shown before the fight and `main` after it.
 */
export function broadcastCaptions(match, names) {
  const { swing, fight, stakes, what_if: whatIf } = match;
  const loser = 1 - swing.team;
  const [loserName, winnerName] = [names[loser], names[swing.team]];
  const ofLoser = (chance) => (loser === 0 ? chance : 1 - chance);
  const odds = fight?.odds && stakes ? ofLoser(fight.odds.chance) : null;
  const margin = odds === null ? null : odds - stakes.break_even;
  const steps = [];

  const full = beforeCaption(match, names);
  const walkIn = full?.steps.find(({ seconds }) => seconds);
  if (walkIn) {
    const came = { [loser]: `${loserName} go in`, [swing.team]: `${winnerName} go in on ${loserName}` };
    steps.push({ title: came[fight.came] ?? "The teams run into each other", text: "", seconds: walkIn.seconds });
  }
  const forks = full?.steps.find(({ lines }) => lines);
  if (forks) {
    if (margin !== null) steps.push(fightOddsStep(match, names));
    const said =
      margin === null
        ? { title: `What is at stake for ${loserName}`, text: "" }
        : {
            title: `${VERDICTS[verdictOf(margin)]}.`,
            text: `It is worth it if their odds in the fight are above ${percent(stakes.break_even)}.`,
          };
    steps.push({ ...said, tone: margin === null ? undefined : verdictOf(margin), lines: forks.lines });
  }

  const fall = `${loserName}'s match odds: ${percent(1 - swing.before)} → ${percent(1 - swing.after)}.`;
  const price = priceOfLoss(match);
  const lostFight = swing.kills[0] > swing.kills[1];
  const title =
    margin === null || !lostFight || Math.abs(margin) < CLOSE_CALL
      ? "The moment that decided it."
      : margin > 0
        ? `The ${percent(1 - odds)} risk came true.`
        : "And it went the likely way.";

  const points = (path) => Math.round(ofLoser(path.at(-1)) * 100);
  const real = Math.round((1 - swing.after) * 100);
  const quiet = points(whatIf.quiet);
  const afterFight = whatIf.fight_only ? points(whatIf.fight_only) : null;
  const verdict = costVerdict(match, loserName, { quiet, afterFight, real });
  return {
    before: steps.length ? { team: loser, steps, live: null, odds: full.odds } : null,
    main: { team: loser, steps: [{ title, text: [fall, price].filter(Boolean).join(" ") }], verdict },
  };
}

/** When the heroes' advantage changed hands. */
export function clockCaption(match, names) {
  const { late_team: late, turn_tick: turn, growing, fading } = match.clock;
  const [lateName, earlyName] = [names[late], names[1 - late]];
  const heroes = (list) => `${list.join(" and ")} ${list.length === 1 ? "matters" : "matter"}`;
  // The turn is only known to within a few minutes, so it is not shown to the second.
  const minute = Math.round((turn * match.tick_seconds) / 300) * 5;
  const title = `Around minute ${minute}, time turns to ${lateName}`;
  const lines = [];
  if (growing.length) lines.push(`${heroes(growing)} more the longer it goes.`);
  if (fading.length) lines.push(`${heroes(fading)} less. ${earlyName} must end it.`);
  const over = time(match.duration_s);
  const verdict =
    match.winner === late ? `${lateName} waited, and won at ${over}.` : `${earlyName} did, at ${over}.`;
  return { team: late, steps: [{ title, text: lines.join(" ") }], verdict: `${title}. ${verdict}` };
}

const NEEDED = {
  mid_boss: "Take the next mid boss",
  fights: "Win the next 5 minutes by 3+ kills",
  objectives: "Destroy 2 objectives in 5 minutes",
};

/** The loser's last real chance, and what usually happened when it was taken. */
export function lastChanceCaption(match, names) {
  const last = match.last_chance;
  const at = time(last.tick * match.tick_seconds);
  // The odds on screen, not the finer estimate behind the other two numbers.
  const now = last.team === 0 ? match.chance[last.tick] : 1 - match.chance[last.tick];
  const odds = `With it ${percent(last.chance_with)}, without it ${percent(last.chance_without)}`;
  return {
    team: last.team,
    steps: [
      {
        title: `${names[last.team]}'s last chance, ${at}: ${percent(now)}`,
        text: `${NEEDED[last.kind]} (${percent(last.event_share)} likely). ${odds}.`,
      },
    ],
    verdict: last.happened ? "They took their last chance, and still lost." : "Their last chance never came.",
  };
}
