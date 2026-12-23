// What the numbers of a player report mean, in words. No drawing here.
import { clockText } from "./timeline.js";

const percent = (share) => `${Math.round(share * 100)}%`;

const count = (value) => Math.round(value).toLocaleString("en-US");
const signed = (value) => `${value < 0 ? "−" : "+"}${count(Math.abs(value))}`;

/** A rate of a scoreboard line as people read it. */
export function formatRate(value, { unit, key }) {
  if (unit === "percent") return percent(value);
  if (key === "lane_lead") return signed(value);
  return unit === "souls" ? count(value) : value.toFixed(value < 10 ? 2 : 1);
}

/** Under 5% as it is shown, so that "5% less" is never called the same. */
const isSmall = (gap) => Math.round(Math.abs(gap) * 100) < 5;

/** An unsure gap is either too small to matter or needs more matches. */
function sureText({ gap, sure, missing }) {
  if (sure !== "no") return { yes: "Sure", likely: "Fairly sure" }[sure];
  if (isSmall(gap)) return "About the same";
  return missing ? `Not sure yet: about ${missing} more matches` : "Not sure yet";
}

const LARGE = 0.2;

/** Why a gap is as sure as it is, and which hero makes it, or "". `pool` names the heroes. */
export function basisText({ gap, sure, counted, mostly }, pool) {
  const parts = [];
  if (mostly) parts.push(`Mostly from ${mostly.matches} match${mostly.matches === 1 ? "" : "es"} on ${pool.find((one) => one.hero === mostly.hero).name}.`);
  // A gap this large would be sure by now if every match were like the others.
  if (counted === "matches" && sure !== "yes" && Math.abs(gap) >= LARGE) parts.push("It varies a lot from match to match.");
  return parts.join(" ");
}

/** Two percentages differ by points, as in the numbers shown: "2% less" than 45% would not be 44%. */
function pointsBetween(player, rank) {
  const points = Math.round(player * 100) - Math.round(rank * 100);
  if (points === 0) return "The same";
  return `${Math.abs(points)} point${Math.abs(points) === 1 ? "" : "s"} ${points < 0 ? "less" : "more"}`;
}

/** How large the gap to the rank is, and how sure it is. They are different things. */
export function gapText(line) {
  const { key, unit, gap, player, rank, events, counted, tone } = line;
  const size = Math.round(Math.abs(gap) * 100);
  const direction = player < rank ? "less" : "more";
  const text = key === "lane_lead" ? `${signed(player - rank)} souls` : unit === "percent" ? pointsBetween(player, rank) : size === 0 ? "The same" : `${size}% ${direction}`;
  const judged = { good: ", better", bad: ", worse" }[tone] ?? "";
  return { size: `${text}${judged}`, sure: `${sureText(line)}, ${count(events)} ${counted}${line.sure === "no" && line.missing && !isSmall(gap) ? " so far" : ""}` };
}

/**
 * The axes of the play style, clockwise from the top: [key, short name, less, more, line]. The
 * numbers are those of a scoreboard line, so that the same thing has the same number everywhere.
 */
const STYLE = [
  ["style_damage", "Damage", "does less damage to heroes", "does more damage to heroes", "damage"],
  ["kill_share", "Joins kills", "takes part in fewer kills", "takes part in more kills"],
  ["style_help", "Helps teammates", "heals and shields teammates less", "heals and shields teammates more"],
  ["style_taken", "Takes damage", "takes less damage", "takes more damage"],
  ["style_objectives", "Objectives", "does less damage to objectives", "does more damage to objectives", "objectives"],
  ["style_farm", "Farming", "earns fewer souls", "earns more souls", "souls"],
];
const TRADES = -0.1; // a link at least this strong is a sign that one takes from the other
const SHORT = new Set(["style_damage", "kill_share", "style_objectives", "style_farm"]); // what someone may ask the reason for

const listed = (items) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`);
const sentence = (text) => `${text[0].toUpperCase()}${text.slice(1)}.`;

/**
 * What the player spends a match on: { axes, texts }, or null with too few matches. An axis is
 * { name, standing, value, usual, size, sure, basis, differs }, where 0.5 is the middle of their rank.
 */
export function styleText(standings, board, links, name, pool) {
  if (!standings || !board) return null;
  const axes = STYLE.flatMap(([key, label, less, more, from = key]) => {
    const line = board.find((one) => one.key === from);
    if (!line || standings[key] === undefined) return [];
    const { size, sure } = gapText({ ...line, tone: "even" }); // a style is not judged
    const differs = line.sure === "no" ? 0 : Math.sign(line.player - line.rank);
    return [{ key, name: label, standing: standings[key], value: formatRate(line.player, line), usual: formatRate(line.rank, line), size, sure: sure.split(",")[0], basis: basisText(line, pool), differs, words: differs < 0 ? less : more }];
  });
  const more = axes.filter(({ differs }) => differs > 0);
  const missing = axes.filter(({ key, differs }) => differs < 0 && SHORT.has(key));
  if (!axes.some(({ differs }) => differs)) return { axes, texts: [`Nothing here differs clearly from other ${name} players.`] };
  const texts = [sentence(`this player ${listed(axes.filter(({ differs }) => differs).map(({ words }) => words))} than other ${name} players on the same heroes`)];
  for (const low of missing) {
    const [traded, not] = [true, false].map((want) => more.filter(({ key }) => (links[low.key]?.[key] ?? 0) <= TRADES === want));
    if (traded.length) texts.push(`${low.name}: this may be a choice. Among others too, one who ${listed(traded.map(({ words }) => words))} usually ${low.words}.`);
    else if (not.length) texts.push(`${low.name}: the extra does not seem to explain it. Among others, one who ${listed(not.map(({ words }) => words))} is no more likely to fall behind here.`);
    else texts.push(`${low.name}: nothing else here is clearly higher, so no trade-off shows that would explain it.`);
  }
  return { axes, texts };
}

const FULL = 0.2; // a gap this large, or larger, goes all the way up or down
const WAYS = 9; // lines in the fan of what luck could have given

const PARTS = ["went_bad", "helped_bad", "caught_bad", "there_bad"];

/** How the player got into fights at low odds: { title, rows }, the rows as [way, player, usual]. */
export function entriesText(board) {
  const of = (key) => board.find((line) => line.key === key);
  const all = of("bad_fights");
  if (!all) return null;
  const rows = PARTS.map(of).map((line) => [line.key === "went_bad" ? "Moved in before it began" : line.label, percent(line.player), percent(line.rank)]);
  return { title: `${percent(all.player)} of their team fights were at low odds. How they got into them:`, rows };
}

const rise = (gap, good) => Math.max(-1, Math.min(1, (good === "high" ? gap : -gap) / FULL));

/**
 * Where the lines of a comparison end, from −1 to 1, when they all leave from the rank's average.
 * Up is always better, whichever way that is. `fan` holds the ends luck could have given, evenly
 * spaced, and `everyone` is null where it cannot be on the same scale.
 */
export function forkEnds({ key, gap, margin, everyone, rank, good }) {
  const comparable = key !== "lane_lead" && rank;
  return {
    player: rise(gap, good),
    fan: Array.from({ length: WAYS }, (_, i) => rise(gap + margin * ((2 * i) / (WAYS - 1) - 1), good)),
    everyone: comparable ? rise((everyone - rank) / Math.abs(rank), good) : null,
  };
}

const LANE = "Watch the first 9 minutes of a lost lane: which souls were missed, and why.";
// For each line: what it is called when there is more or less of it, and what to look at then.
const SAID = {
  souls: ["Earns more souls", "Earns fewer souls", "Look for quiet minutes with no lane or camp to farm."],
  damage: ["Does more damage to heroes", "Does less damage to heroes", "Look at fights where abilities or ammo were left unused."],
  kills: ["Gets more kills", "Gets fewer kills", "Fine for a support. For a carry, look at who finishes the fights."],
  assists: ["Gets more assists", "Gets fewer assists", "Look at fights nearby that were left alone."],
  deaths: ["Dies more often", "Dies less often", "In the list of deaths below, begin with those where the risk rose early."],
  objectives: ["Does more damage to objectives", "Does less damage to objectives", "After a won fight, look at what was left standing."],
  last_hits: ["Takes more last hits", "Takes fewer last hits", "Look at waves that died to towers."],
  denies: ["Denies more souls", "Denies fewer souls", "When an enemy trooper is about to die, get ready to shoot the soul that flies up. Secure your own first."],
  lane_won: ["Wins the lane more often", "Wins the lane less often", LANE],
  lane_lead: ["Leaves the lane further ahead", "Leaves the lane further behind", LANE],
  lane_souls: ["Has more souls after the lane", "Has fewer souls after the lane", LANE],
  lane_deaths: ["Dies more in the lane", "Dies less in the lane", "Look at health and the missing enemies before each early death."],
  went_bad: ["Goes into more fights at low odds", "Goes into fewer fights at low odds", "Before going in, count who is near and alive on both sides, and ask what the fight is for. Coming to help later is not counted here."],
  died_alone: ["Dies alone more often", "Dies alone less often", "Alone on a lane is fine while you know where the enemies are. When several are missing, push the wave and leave."],
  died_first: ["Dies first more often in lost fights", "Dies first less often in lost fights", "Normal for a hero who goes in first. For others, look at whether the team was close enough to follow."],
  parted: ["Parts from teammates more on the enemy side", "Stays with teammates on the enemy side", "Before leaving a teammate there, ask what is worth going alone for."],
  kill_share: ["Takes part in more kills", "Takes part in fewer kills", "Look at where this hero was when the team fought."],
};

/** The icon of each scoreboard line and play style axis, by art.SIGNS. */
export const ICONS = {
  souls: "souls", damage: "damage", kills: "kill", assists: "team", deaths: "death", objectives: "objective", last_hits: "secured", denies: "denied",
  lane_won: "lane", lane_lead: "lane", lane_souls: "souls", lane_deaths: "death",
  went_bad: "fight", died_alone: "alone", died_first: "death", parted: "team", kill_share: "team",
  style_damage: "damage", style_help: "heal", style_taken: "health", style_objectives: "objective", style_farm: "souls",
};

/** One finding in words: { hero, icon, title, evidence, tip }. A tip is only for what goes badly. */
export function findingText({ hero, key }, { boards, pool, compared_with: { name } }, tone) {
  const line = boards[hero ?? "all"].find((one) => one.key === key);
  const [more, less, tip] = SAID[key];
  const on = hero === null ? "" : ` on ${pool.find((one) => one.hero === hero).name}`;
  const basis = basisText(line, pool);
  const usual = `${name} average${on && " on the same hero"}`;
  return {
    hero,
    icon: ICONS[key],
    title: `${line.player > line.rank ? more : less}${on}`,
    evidence: `${formatRate(line.player, line)}${line.group === "output" ? " in 10 minutes" : ""}. ${usual}: ${formatRate(line.rank, line)}. ${gapText(line).sure}.${basis && ` ${basis}`}`,
    tip: tone === "bad" ? tip : "",
  };
}

/**
 * What a player's card on the front page tells: [{ icon, title, text, tone }]. `insight` is the part of a
 * report that the index keeps, so that nothing has to be opened to see it.
 */
export function cardTexts({ insight }) {
  const { findings, boards, compared_with: { name }, trends, fights, fights_verdict: judged, fights_sure: sure } = insight;
  const found = (tone) => findings[tone].slice(0, 1).map((one) => {
    const line = boards[one.hero ?? "all"].find(({ key }) => key === one.key);
    const { title, icon } = findingText(one, insight, tone);
    return { title, icon, tone, text: `${formatRate(line.player, line)}${line.group === "output" ? " in 10 minutes" : ""}, ${name} average ${formatRate(line.rank, line)}.` };
  });
  const total = (key) => Object.values(fights).reduce((sum, row) => sum + row[key], 0);
  const team = total("fights") && {
    title: `Wins ${percent(total("won") / total("fights"))} of team fights`,
    icon: "fight",
    tone: { better: "good", worse: "bad" }[judged] ?? "",
    text: `The odds promised ${percent(total("expected") / total("fights"))}. ${judgedText({ fights_verdict: judged, fights_sure: sure })}`,
  };
  const { basis, changes } = trendsText(insight);
  const lately = changes.length
    ? { ...changes[0], title: changes[0].title.replace(" than before", " lately"), text: `In the last ${trends.matches[0]} matches.` }
    : { title: trends ? "Steady lately" : "Too few matches for a trend", icon: "graph", tone: "", text: basis.replace("No clear change. ", "") };
  return [...found("good"), ...found("bad"), ...(team ? [team] : []), lately].map(({ title, icon, tone, text }) => ({ title, icon, tone, text }));
}

/** What has changed lately: { basis, changes: [{ icon, title, tone, evidence }] }. */
export function trendsText({ trends, boards, compared_with: { name } }) {
  if (!trends) return { basis: "At least 60 matches are needed to tell what has changed.", changes: [] };
  const [lately, before] = trends.matches;
  if (!trends.changes.length) return { basis: `No clear change. The last ${lately} matches went much like the ${before} before them.`, changes: [] };
  return {
    basis: `The last ${lately} matches against the ${before} before them. About one player in four would see a change here by luck alone.`,
    changes: trends.changes.map((change) => {
      const line = boards.all.find((one) => one.key === change.key);
      const [more, less] = SAID[change.key];
      const rose = (change.tone === "good") === (line.good === "high");
      const told = ({ player, rank }) => `${formatRate(player, line)}, ${name} average ${formatRate(rank, line)}`;
      return {
        title: `${rose ? more : less} than before`,
        icon: ICONS[change.key],
        tone: change.tone,
        evidence: `Lately ${told(change.lately)}. Before ${told(change.before)}. ${sureText(change)}: ${change.tone === "good" ? "better" : "worse"}.`,
      };
    }),
  };
}

const POOL = {
  comfort: { text: "Comfort pick", tone: "" },
  known: { text: "", tone: "" },
  struggle: { text: "Wins less", tone: "bad" },
  new: { text: "Still new", tone: "soft" },
};

/** What a hero card says: { label, tone, record, wins }. */
export function poolText({ label, ever, ever_won: won, usual_won: usual }) {
  return {
    label: POOL[label].text,
    tone: POOL[label].tone,
    record: `${count(ever)} match${ever === 1 ? "" : "es"} ever`,
    wins: `${percent(won / ever)} won, usual ${percent(usual)}`,
  };
}

const FORM = {
  above: { value: (rank) => `Above ${rank}`, tone: "good" },
  level: { value: () => "No clear difference", tone: "" },
  below: { value: (rank) => `Below ${rank}`, tone: "bad" },
};

/** How the player does for their rank: { title, value, text, proof, tone }. */
export function formText(form, { name, own }) {
  const title = own ? `Playing above or below ${name}?` : `Playing above or below ${name}, the usual rank in these matches?`;
  if (!form) return { title, value: "Too few matches", text: "", proof: "", tone: "" };
  const { value, tone } = FORM[form.verdict];
  const [lowest, , top] = form.third_won_later;
  return {
    title,
    value: value(name),
    text: `Best guess: better than ${percent(form.standing)} of ${name} players. Likely between ${percent(form.range[0])} and ${percent(form.range[1])}.`,
    proof: `A rough estimate. Among ${count(form.players)} tested players, the top third won ${percent(top)} of their next matches and the lowest third ${percent(lowest)}.`,
    tone,
  };
}

export function turnsText({ lost, fight, mid_boss: boss, objectives }) {
  if (!lost) return "No lost match had a clear turning point.";
  return `The two minutes that cost the most in ${lost} losses had a lost fight ${fight} times, the mid boss reward to the enemy ${boss} times and at least two lost objectives ${objectives} times. The bars show the minute.`;
}

/** Counts of `minutes` in bins of `width`: [{ from, count }], from zero and without gaps. */
export function histogram(minutes, width = 5) {
  if (!minutes.length) return [];
  const bins = Array.from({ length: Math.floor(Math.max(...minutes) / width) + 1 }, (_, i) => ({
    from: i * width,
    count: 0,
  }));
  for (const minute of minutes) bins[Math.floor(minute / width)].count += 1;
  return bins;
}

const NAMES = { behind: "Behind (under 40%)", level: "Level (40–60%)", ahead: "Ahead (over 60%)" };

/** One table row per situation. */
export function bossRows(boss) {
  return Object.entries(NAMES).map(([key, name]) => {
    const { tries, got, lost, usual_lost: usual, enough } = boss[key];
    return [
      name,
      String(tries),
      String(got),
      tries ? `${lost} (${percent(lost / tries)})` : "–",
      usual === null ? "–" : `${percent(usual)}${enough ? "" : ", too few tries to compare"}`,
    ];
  });
}

/** The two minutes that moved a match the most: { change, events, tone }. */
export function turnText({ turn, won, tick_seconds: seconds }) {
  if (!turn) return { change: "No clear turning point", events: "", tone: "" };
  const [kills, lost] = turn.kills;
  const took = [`${kills}–${lost} in kills`, turn.mid_boss && "mid boss", turn.objectives > 0 && `${turn.objectives} objective${turn.objectives === 1 ? "" : "s"}`].filter(Boolean);
  return {
    change: `${percent(turn.before)} → ${percent(turn.after)} at ${clockText(turn.start_tick * seconds)}`,
    events: `${won ? "Won" : "Enemy got"} ${took.join(", ")}`,
    tone: turn.after > turn.before ? "good" : "bad",
  };
}

/** The timeline of one match, told from the player's side. */
export const timelineLink = ({ match_id: match, hero: me }, from) => `match.html?${new URLSearchParams({ match, me, from })}`;

/** The same page, opened at one death. */
export const deathLink = (death, from) => `${timelineLink(death, from)}&death=${death.second}`;
export const partingLink = (parting, from) => `${timelineLink(parting, from)}&parting=${parting.second}`;

const ODDS = { behind: "Low (under 40%)", level: "Even (40–60%)", ahead: "High (over 60%)" };

/** One table row per kind of odds: how many fights were won, against how many the odds promised. */
export function fightRows(fights) {
  return Object.entries(ODDS).map(([key, name]) => {
    const { fights: all, won, expected } = fights[key];
    return [name, String(all), all ? `${won} (${percent(won / all)})` : "–", all ? `${Math.round(expected)} (${percent(expected / all)})` : "–"];
  });
}

/** Whether the fights went better or worse than their odds, in the words used everywhere else. */
function judgedText({ fights_verdict: judged, fights_sure: sure }) {
  if (judged === "too few") return "That is too few fights to tell.";
  if (judged === "same") return "The difference is small enough to be luck.";
  return `${sureText({ sure })}: ${judged}.`;
}

export function resultsText({ fights, fights_verdict, fights_sure }) {
  const total = (key) => Object.values(fights).reduce((sum, row) => sum + row[key], 0);
  return `Won ${total("won")} of ${total("fights")} team fights. The odds promised ${Math.round(total("expected"))}. ${judgedText({ fights_verdict, fights_sure })}`;
}

export function fightsText({ fights, low_odds: low }) {
  return `${fights} fight${fights === 1 ? "" : "s"}, ${low} at low odds`;
}

const dayOf = (seconds) => new Date(seconds * 1000).toDateString();

/** Matches in the order they came, by local day: [[day, matches]]. */
export const byDay = (matches) => [...Map.groupBy(matches, ({ start_time: at }) => dayOf(at))];

export const dayText = (day) => new Date(day).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });

/** When the matches were played and looked up, in the reader's own time. */
export function spanText(matches, updated) {
  const dates = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric" });
  const starts = matches.map(({ start_time: at }) => at * 1000);
  const time = new Date(updated * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  return `Played ${dates.formatRange(Math.min(...starts), Math.max(...starts))}. Updated ${dates.format(updated * 1000)} at ${time}.`;
}

const RECENT = 10;

/** One number of the comparison, as a fact about all heroes together. */
function comparedFact(board, key, label, name) {
  const line = board?.find((one) => one.key === key);
  if (!line) return [];
  return [{ label, value: formatRate(line.player, line), text: `${name} average ${formatRate(line.rank, line)}. ${gapText(line).size}.`, tone: line.tone, to: "#compare", icon: ICONS[key] }];
}

/**
 * What to know first: [{ label, value, text, tone, to, icon }], where `to` is the section that says more.
 * The first one also has `recent`, whether each of the latest matches was won, the latest one last.
 */
export function facts({ matches, boards, compared_with: { name }, fights, fights_verdict: judged, fights_sure: sure, leads }) {
  const total = (key) => Object.values(fights).reduce((sum, row) => sum + row[key], 0);
  const mean = (key) => matches.reduce((sum, match) => sum + match[key], 0) / matches.length;
  const [kills, deaths, assists] = ["kills", "deaths", "assists"].map(mean);
  const tones = { better: "good", worse: "bad" };
  const recent = matches.slice(0, RECENT).map(({ won }) => won).reverse();
  return [
    { label: `Last ${recent.length} matches`, value: `${recent.filter(Boolean).length} won`, text: "Wins up, losses down. The latest is on the right.", tone: "", to: "#played", icon: "matches", recent },
    { label: "Kills, deaths and assists", value: [kills, deaths, assists].map((one) => one.toFixed(1)).join(" / "), text: `${((kills + assists) / Math.max(deaths, 1)).toFixed(1)} kills and assists for each death.`, tone: "", to: "#played", icon: "death" },
    ...comparedFact(boards.all, "souls", "Souls in 10 minutes", name),
    ...comparedFact(boards.all, "lane_won", "Lanes won", name),
    {
      label: "Team fights won",
      value: `${total("won")} of ${total("fights")}`,
      text: `The odds promised ${Math.round(total("expected"))}. ${judgedText({ fights_verdict: judged, fights_sure: sure })}`,
      tone: tones[judged] ?? "",
      to: "#fights",
      icon: "fight",
    },
    {
      label: "Losses after a clear lead",
      value: `${leads.once_ahead} of ${leads.lost}`,
      text: leads.lost ? `${percent(leads.once_ahead / leads.lost)} of losses, usual in high-rank matches ${percent(leads.usual)}. Clear: 70% to win for two minutes.` : "No lost matches.",
      tone: "",
      to: "#turning",
      icon: "graph",
    },
  ];
}
