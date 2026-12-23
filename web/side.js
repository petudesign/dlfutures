// One match file serves all twelve players. This turns it to the side of the one who is looking.

const other = (team) => (team === null ? null : 1 - team);

const turned = (map) => ({ ...map, players: map.players.map((player) => ({ ...player, team: other(player.team) })) });

/** The same match with `hero`'s team as team 0, or null if that hero was not in it. */
export function fromSideOf(match, hero) {
  const team = match.players.findIndex((players) => players.some((player) => player.hero === hero));
  if (team < 0) return null;
  if (team === 0) return { ...match, mirrored: false };
  const flip = (chance) => 1 - chance;
  const swap = ([a, b]) => [b, a];
  const { city } = match;
  return {
    ...match,
    mirrored: true,
    winner: other(match.winner),
    chance: match.chance.map(flip),
    futures: match.futures.map(({ winners, lines }) => ({
      winners: winners.map((winner) => (winner < 0 ? winner : other(winner))), // -1 is undecided
      lines: lines.map((line) => line.map(flip)),
    })),
    players: swap(match.players),
    city: {
      ...city,
      towers: city.towers.map((tower) => ({ ...tower, team: other(tower.team) })),
      deaths: city.deaths.map(([at, side, x, y]) => [at, other(side), x, y]),
      bosses: city.bosses.map(([at, side]) => [at, other(side)]),
      fallen: city.fallen.map(([at, side, kind]) => [at, other(side), kind]),
    },
    bought: match.bought.map(([at, side, ...rest]) => [at, other(side), ...rest]),
    deaths: match.deaths.map((death) => ({ ...death, map: turned(death.map) })),
    partings: match.partings.map((parting) => ({ ...parting, map: turned(parting.map) })),
    fights: match.fights.map((fight) => ({
      ...fight,
      near: fight.near && swap(fight.near),
      coming: fight.coming && swap(fight.coming),
      items: fight.items && swap(fight.items),
      health: fight.health && swap(fight.health),
      revives: fight.revives && swap(fight.revives),
      why: fight.why && fight.why.map((moved) => -moved),
      chance: fight.chance === null ? null : flip(fight.chance),
      worth: swap(fight.worth),
      fallen: swap(fight.fallen),
      took_part: swap(fight.took_part),
      home: other(fight.home),
      winner: other(fight.winner),
      match_chance: fight.match_chance.map(flip),
      map: turned(fight.map),
    })),
  };
}
