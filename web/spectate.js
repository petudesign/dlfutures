// What there is to tell while a match is watched. Nothing here draws.
import { NAMES, pictureOf } from "./things.js";

const FINE = 10_000; // the places in the file are whole numbers
export const LEAD = 10; // seconds to show before a fight that was picked
const AFTER = 12; // seconds a fight stays told after its last death

/** The players of a walks file as map.js wants them. `mirrored` turns the teams as in side.js. */
export function unpack({ players }, mirrored) {
  return players.map(({ x, y, sure, team, ...player }) => ({
    ...player,
    team: mirrored ? 1 - team : team,
    path: x.map((at, i) => (at === null ? null : [at / FINE, y[i] / FINE, Number(sure[i])])),
  }));
}

/**
 * All that happened, in order: { at, team, words, picture, hero }. `team` is the one it was good for,
 * and `hero` is whose picture to show, if it was not a thing.
 */
export function eventsOf(match, items) {
  const { deaths, city, bought, players, mirrored } = match;
  const teamOf = (hero) => players.findIndex((team) => team.some((player) => player.hero === hero));
  const nameOf = (hero) => players.flat().find((player) => player.hero === hero)?.name;
  return [
    ...deaths.map(({ second: at, hero, killer }) => {
      const team = 1 - teamOf(hero);
      const by = teamOf(killer) === team ? killer : null; // it can also be a tower or a trooper
      return { at, team, hero: by ?? hero, words: by === null ? `${nameOf(hero)} died` : `${nameOf(by)} killed ${nameOf(hero)}` };
    }),
    ...city.fallen.map(([at, loser, kind]) => ({ at, team: 1 - loser, words: `Took a ${NAMES[kind]}`.replace("a Patron", "the Patron"), picture: pictureOf(kind, mirrored ? 1 - loser : loser) })),
    ...city.bosses.map(([at, team]) => ({ at, team, words: "Took the mid boss", picture: pictureOf("boss") })),
    ...bought
      .filter(([, , , item]) => items[item] && !items[item].name.startsWith("upgrade_")) // some have no name yet
      .map(([at, team, hero, item]) => ({ at, team, words: `${nameOf(hero)} bought ${items[item].name}`, picture: `items/${item}.webp` })),
  ].sort((a, b) => a.at - b.at);
}

/** The newest `count` of `team`'s events at `second`, the newest first. */
export const latest = (events, team, second, count) => events.filter((one) => one.team === team && one.at <= second).slice(-count).reverse();

/** The index of the fight that is on at `second`, or −1. The later one if two overlap. */
export const fightAt = (fights, second) => fights.findLastIndex(({ contact_s: from, last_death_s: to }) => second >= from - LEAD && second <= to + AFTER);

/** The items a player carries at `second`, the oldest first. */
export const carriedAt = (carried, second) => carried.filter(([from, to]) => from <= second && (to === null || to > second)).map(([, , item]) => item);

/** Seconds until a dead player is back, or 0. */
export function backIn({ deaths }, second) {
  const death = deaths.find(([at, away]) => second >= at && second < at + away);
  return death ? Math.ceil(death[0] + death[1] - second) : 0;
}

/** Where to jump for the next fight, or for the one before. Null if there is none. */
export function fightFrom(fights, second, step) {
  const starts = fights.map(({ contact_s: at }) => Math.max(at - LEAD, 0));
  // Going back a moment after a start means the fight before it, not the same one again.
  const found = step > 0 ? starts.find((at) => at > second + 1) : starts.findLast((at) => at < second - 5);
  return found ?? null;
}
