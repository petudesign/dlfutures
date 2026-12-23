// Objectives and items: what fell and what was bought around a moment, as pictures with a few
// words, so that nobody has to know the names.

export const NAMES = {
  boss: "mid boss",
  patron: "Patron, first phase",
  walker: "Walker",
  guardian: "Guardian",
  base_guardian: "base Guardian",
  shrine: "Shrine",
};
const RECENT_SECONDS = 240;
const LATEST = 2; // a longer list explains nothing to most viewers

export const OBJECTIVES = [
  ["guardian", "Guardian", "The first defender on each lane."],
  ["walker", "Walker", "The second and bigger defender on each lane."],
  ["patron", "Patron", "The heart of a base. It has to be beaten twice, and the second time ends the match."],
  ["boss", "Mid boss", "Lives in the middle and belongs to nobody. When it dies, three crystals fall, and either team can break them. Each gives a team one revive for three minutes and tougher troopers."],
];

/** The picture of an objective that `loser` lost, or null: the game has none of a Shrine. */
export function pictureOf(kind, loser) {
  if (kind === "shrine") return null;
  if (kind === "patron") return `objectives/patron${loser}.png`;
  return `objectives/${kind === "base_guardian" ? "guardian" : kind}.png`;
}

/**
 * What `team` took after `from` and no later than `to`, the most important first:
 * [{ picture, words }]. The files number the teams their own way, so `mirrored` turns them.
 */
export function taken({ city, mirrored }, team, from, to) {
  const during = ([at]) => at > from && at <= to;
  const kinds = [
    ...city.bosses.filter((one) => during(one) && one[1] === team).map(() => "boss"),
    ...city.fallen.filter((one) => during(one) && one[1] !== team).map(([, , kind]) => kind),
  ];
  const loser = mirrored ? team : 1 - team;
  return Object.keys(NAMES)
    .map((kind) => [kind, kinds.filter((one) => one === kind).length])
    .filter(([, n]) => n > 0)
    .map(([kind, n]) => ({ picture: pictureOf(kind, loser), words: `${NAMES[kind]}${n > 1 ? ` ×${n}` : ""}` }));
}

/** The newest big items at `second`: [{ picture, words }]. `items` tells their names. */
export function newItems({ bought, players }, items, second) {
  const nameOf = (hero) => players.flat().find((player) => player.hero === hero)?.name ?? "?";
  return bought
    .filter(([at]) => at <= second && second - at <= RECENT_SECONDS)
    .slice(-LATEST)
    .reverse()
    .map(([, , hero, item]) => ({ picture: `items/${item}.webp`, words: `${items[item]?.name ?? "?"} on ${nameOf(hero)}` }));
}

/** Every big item of the match once, with who bought it: [{ picture, name, text, buyers }]. */
export function itemsOf({ bought, players }, items) {
  const nameOf = (hero) => players.flat().find((player) => player.hero === hero)?.name ?? "?";
  return [...new Set(bought.map(([, , , item]) => item))]
    .filter((item) => items[item])
    .map((item) => ({
      picture: `items/${item}.webp`,
      name: items[item].name,
      text: items[item].text,
      buyers: [...new Set(bought.filter((one) => one[3] === item).map(([, , hero]) => nameOf(hero)))],
    }))
    .sort((a, b) => b.buyers.length - a.buyers.length || a.name.localeCompare(b.name));
}
