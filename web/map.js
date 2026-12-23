// The map beside the match: towers, deaths and mid bosses all along, players during the fight.
import { clockText, mixColors, ramp } from "./timeline.js";

const NEARBY = 0.2; // share of the map around the fight that counts as close to it
const AROUND = 0.1; // share of the map to leave around those who fell

/** Where a player is at `second`, or null while dead. */
export function spotAt(player, fromSecond, second) {
  const at = Math.max(0, second - fromSecond);
  const here = player.path[Math.floor(at)];
  const next = player.path[Math.floor(at) + 1];
  if (!here) return null;
  const [x, y, sure] = here;
  // A jump across the map is a respawn or a correction, not a walk.
  if (!next || Math.hypot(next[0] - x, next[1] - y) > 0.08) return { x, y, sure: sure === 1 };
  const part = at % 1;
  return { x: x + (next[0] - x) * part, y: y + (next[1] - y) * part, sure: sure === 1 };
}

/** Whether the other team did not have this player on its map. False too if it is not known. */
export const isHidden = ({ seen }, fromSecond, second) => seen?.[Math.max(0, Math.floor(second - fromSecond))] === "0";

const between = (from, to, part) => from + (to - from) * part;
const mixViews = (from, to, part) => ({
  x: between(from.x, to.x, part),
  y: between(from.y, to.y, part),
  scale: between(from.scale, to.scale, part),
});

/** Where the players who died in this fight were last seen alive. */
function fallenAt(fight, map) {
  return map.players
    .filter(({ hero }) => fight.deaths?.[hero])
    .flatMap(({ path }) => path.filter((spot, i) => spot && i + 1 < path.length && !path[i + 1]));
}

/** Three views through a round window `size` pixels wide. `scale` is the width of the whole map in pixels. */
export function mapViews(match, size, closeUp) {
  const whole = { x: 0.5, y: 0.5, scale: size };
  const { fight, fight_map: map, city } = match;
  if (!map || !fight) return { whole, approach: whole, close: whole };
  // A fight can wander, so the close view holds everyone who fell in it.
  const fallen = fallenAt(fight, map);
  const spots = fight.spot ? [fight.spot] : fallen.length ? fallen : [city.deaths.find(([at]) => at >= fight.first_death_s).slice(2)];
  const [left, right] = [Math.min(...spots.map(([at]) => at)), Math.max(...spots.map(([at]) => at))];
  const [top, bottom] = [Math.min(...spots.map(([, at]) => at)), Math.max(...spots.map(([, at]) => at))];
  const [x, y] = [(left + right) / 2, (top + bottom) / 2];
  // The map is seen through a round window, so what counts is the distance from its middle.
  const from = ([atX, atY]) => Math.hypot(atX - x, atY - y);
  const wide = 2 * Math.max(...spots.map(from)) + AROUND;
  const close = { x, y, scale: Math.min(size * closeUp, size / wide) };
  const seen = map.players
    .flatMap(({ path }) => path.slice(0, fight.first_death_s - map.from_s))
    .filter((spot) => spot && from(spot) < NEARBY);
  const reach = Math.max(AROUND / 2, ...seen.map(from));
  const approach = { x, y, scale: Math.min(size / (2 * reach * 1.15), close.scale) };
  return { whole, approach, close };
}

/**
 * Where to draw someone at (x, y) from the middle of a round window: on its rim if they are
 * outside, and `beyond` says how many pixels outside.
 */
export function keepInside(x, y, radius) {
  const distance = Math.hypot(x, y);
  if (distance <= radius) return { x, y, beyond: 0 };
  return { x: (x * radius) / distance, y: (y * radius) / distance, beyond: distance - radius };
}

/** From the whole map to the approach, in on the fight, and out again when it is over. */
export function cameraAt(views, fight, second, open, zoomSeconds) {
  if (!fight || open <= 0) return views.whole;
  const met = ramp(second, fight.contact_s, fight.contact_s + zoomSeconds);
  const over = ramp(second, fight.last_death_s + 2, fight.last_death_s + 2 + zoomSeconds);
  const near = mixViews(views.approach, views.close, met);
  return mixViews(views.whole, near, open * (1 - over));
}

/** The shape of every marker, as on the game's own map. */
export function diamond(context, x, y, size) {
  context.beginPath();
  context.moveTo(x, y - size);
  context.lineTo(x + size, y);
  context.lineTo(x, y + size);
  context.lineTo(x - size, y);
  context.closePath();
}

/** One path through all `lines`, whose points are shares of the map's width. */
function pathOf(lines, closed) {
  const path = new Path2D();
  for (const line of lines) {
    line.forEach(([x, y], i) => (i ? path.lineTo(x, y) : path.moveTo(x, y)));
    if (closed) path.closePath();
  }
  return path;
}

/**
 * Draws the ground: streets, houses and lanes. They are lines and not a picture, so they stay
 * sharp however close the camera is.
 */
function createGround(context, outlines, city, teams, design) {
  const streets = outlines && pathOf(outlines, true);
  // The same outlines without the outermost one: what is left are the houses in the city.
  const width = (line) => Math.max(...line.map(([x]) => x)) - Math.min(...line.map(([x]) => x));
  const edge = outlines && outlines.reduce((widest, line) => (width(line) > width(widest) ? line : widest));
  const inside = outlines && pathOf([edge], true);
  const lanes = pathOf(city.lanes, false);
  // Each half leans towards the color of the team that lives there.
  const homes = context.createLinearGradient(0, 0, 0, 1);
  homes.addColorStop(0, mixColors(design.mapStreet, teams[1], design.mapHomeTint));
  homes.addColorStop(0.5, design.mapStreet);
  homes.addColorStop(1, mixColors(design.mapStreet, teams[0], design.mapHomeTint));
  // A lane belongs to each team up to the middle.
  const owners = context.createLinearGradient(0, 0, 0, 1);
  for (const [at, team] of [[0, 1], [0.48, 1], [0.52, 0], [1, 0]]) owners.addColorStop(at, teams[team]);

  /** `corner` is where the map's own corner is on screen, and `scale` its width there. */
  return function draw([left, top], scale, size) {
    const zoom = Math.sqrt(scale / size); // lines get thicker up close, but less than the city grows
    context.save();
    context.translate(left, top);
    context.scale(scale, scale);
    context.lineJoin = context.lineCap = "round";
    if (streets) {
      context.fillStyle = design.mapHouse;
      context.fill(inside);
      context.fillStyle = homes;
      context.fill(streets, "evenodd");
      context.strokeStyle = design.mapEdge;
      context.lineWidth = (design.mapEdgeWidth * zoom) / scale;
      context.stroke(streets);
    }
    context.globalAlpha = design.mapLaneOpacity;
    context.strokeStyle = owners;
    context.lineWidth = (design.mapLaneWidth * zoom) / scale;
    context.stroke(lanes);
    context.restore();
  };
}

/**
 * `scenes` are the fights that can be shown: [{ fight, map }], where `map` says where everyone was.
 * Both are null if there is none. `me` is the hero to mark, if any.
 */
export function createMap(context, match, { area, outlines, icons, teams, design, scenes, me = null, clock = true }) {
  const { city } = match;
  const drawGround = createGround(context, outlines, city, match.mirrored ? [...teams].reverse() : teams, design);
  const ready = scenes.map((scene) => ({
    ...scene,
    views: mapViews({ city, fight: scene.fight, fight_map: scene.map }, area.size, design.mapCloseUp),
  }));
  let { fight, map, views } = ready[0];
  let view = views.whole;
  const middle = { x: area.x + area.size / 2, y: area.y + area.size / 2, radius: area.size / 2 };
  const place = (x, y) => [
    area.x + area.size / 2 + (x - view.x) * view.scale,
    area.y + area.size / 2 + (y - view.y) * view.scale,
  ];

  function drawTower({ team, big, x, y, gone_s: gone }, second) {
    const fallen = gone !== null && second >= gone;
    const size = design.mapTowerSize * (big ? 1.5 : 1);
    const [cx, cy] = place(x, y);
    context.globalAlpha = fallen ? 0.3 : 1;
    diamond(context, cx, cy, size);
    context.fillStyle = context.strokeStyle = teams[team];
    context.lineWidth = 2;
    if (fallen) {
      context.stroke();
      return;
    }
    context.fill();
    if (!big) return;
    diamond(context, cx, cy, size * 0.45);
    context.fillStyle = design.mapDisc;
    context.fill();
  }

  function drawDeath([at, team, x, y], second, ended) {
    if (second < at) return;
    const fresh = 1 - ramp(second - at, design.mapDeathSeconds * 0.5, design.mapDeathSeconds);
    const alpha = Math.max(fresh, ended * 0.55);
    if (alpha <= 0) return;
    const size = design.mapDeathSize;
    const [cx, cy] = place(x, y);
    context.globalAlpha = alpha;
    context.strokeStyle = teams[team];
    context.lineWidth = 4;
    context.beginPath();
    context.moveTo(cx - size, cy - size);
    context.lineTo(cx + size, cy + size);
    context.moveTo(cx + size, cy - size);
    context.lineTo(cx - size, cy + size);
    context.stroke();
  }

  /** Where the mid boss lives. */
  function drawMiddle() {
    context.globalAlpha = 1;
    diamond(context, ...place(0.5, 0.5), design.mapTowerSize * 1.3);
    context.strokeStyle = design.mapBoss;
    context.lineWidth = 4;
    context.stroke();
  }

  /** The middle of the map lights up for the team that just took the mid boss. */
  function drawBoss([at, team], second) {
    if (second < at) return;
    const age = (second - at) / design.mapDeathSeconds;
    if (age >= 1) return;
    context.globalAlpha = 1 - age;
    context.strokeStyle = teams[team];
    context.lineWidth = 5;
    context.beginPath();
    context.arc(...place(0.5, 0.5), 14 + 26 * age, 0, 2 * Math.PI);
    context.stroke();
  }

  function drawTrail(player, second) {
    context.strokeStyle = teams[player.team];
    context.lineWidth = design.mapTrailWidth;
    context.beginPath();
    let previous = null;
    for (let at = Math.max(map.from_s, second - design.mapTrailSeconds); at <= second; at += 0.25) {
      const spot = spotAt(player, map.from_s, at);
      const jumped = !previous || !spot || Math.hypot(spot.x - previous.x, spot.y - previous.y) > 0.04;
      if (spot) context[jumped ? "moveTo" : "lineTo"](...place(spot.x, spot.y));
      previous = spot;
    }
    context.stroke();
  }

  function drawPlayer(player, second, alpha) {
    const spot = spotAt(player, map.from_s, second);
    if (!spot) return;
    const radius = design.mapIconSize / 2;
    let [x, y] = place(spot.x, spot.y);
    let near = 1;
    if (fight?.there?.includes(player.hero)) {
      // Whoever was in the fight waits at the rim when just outside, and fades with distance.
      const held = keepInside(x - middle.x, y - middle.y, middle.radius - radius - 14);
      [x, y] = [middle.x + held.x, middle.y + held.y];
      near = 1 - ramp(held.beyond, radius, area.size / 2);
    }
    const hidden = isHidden(player, map.from_s, second);
    const shown = alpha * near * (spot.sure ? 1 : design.mapUnsure) * (hidden ? design.mapHidden : 1);
    if (shown <= 0) return;
    context.globalAlpha = shown * 0.5;
    drawTrail(player, second);
    context.globalAlpha = shown;
    context.fillStyle = design.background;
    context.beginPath();
    context.arc(x, y, radius, 0, 2 * Math.PI);
    context.fill();
    const icon = icons.get(player.hero);
    if (icon) context.drawImage(icon, x - radius * 0.8, y - radius * 0.8, radius * 1.6, radius * 1.6);
    context.strokeStyle = teams[player.team];
    context.lineWidth = 3;
    if (hidden) context.setLineDash([5, 5]);
    const health = player.health?.[Math.floor(second - map.from_s)];
    if (health !== undefined) {
      // The rim is as long as the health that is left.
      context.globalAlpha = shown * 0.25;
      context.stroke();
      context.globalAlpha = shown;
      context.beginPath();
      context.arc(x, y, radius, -Math.PI / 2, (health / 50 - 0.5) * Math.PI);
    }
    context.stroke();
    context.setLineDash([]);
    if (player.hero !== me) return;
    context.strokeStyle = design.evenMatch;
    context.lineWidth = 4;
    context.beginPath();
    context.arc(x, y, radius + 5, 0, 2 * Math.PI);
    context.stroke();
  }

  /**
   * `open` is how far the fight has taken over the map (0–1), and `ended` whether the match is done.
   * `camera` is a view of the page's own choice instead of the one that follows the fights.
   */
  return function draw(second, open, ended, scene = 0, camera = null) {
    ({ fight, map, views } = ready[scene]);
    view = camera ?? cameraAt(views, map && fight, second, open, design.mapZoomSeconds);
    context.save();
    context.beginPath();
    context.arc(middle.x, middle.y, middle.radius, 0, 2 * Math.PI);
    context.clip();
    context.globalAlpha = 1;
    context.fillStyle = design.mapDisc;
    context.fillRect(area.x, area.y, area.size, area.size);
    drawGround(place(0, 0), view.scale, area.size);
    for (const tower of city.towers) drawTower(tower, second);
    drawMiddle();
    for (const boss of city.bosses) drawBoss(boss, second);
    for (const death of city.deaths) drawDeath(death, second, ended);
    // The player themself last, so that nobody hides them.
    if (map && open > 0) for (const player of [...map.players].sort((a, b) => (a.hero === me) - (b.hero === me))) drawPlayer(player, second, open);
    context.restore();

    // The window itself never moves, only what is seen through it.
    drawRim(context, middle, design);

    context.globalAlpha = clock ? open : 0;
    context.textAlign = "right";
    context.textBaseline = "middle";
    context.fillStyle = design.evenMatch;
    context.font = `bold ${design.teamNameSize}px ${design.font}`;
    context.fillText(clockText(second), area.x + area.size, area.y + 24);
  };
}

/** The window's rim, like the dial over an elevator door. */
function drawRim(context, { x, y, radius }, { mapBrass: brass, background }) {
  const ring = (at, width, color) => {
    context.beginPath();
    context.arc(x, y, at, 0, 2 * Math.PI);
    context.lineWidth = width;
    context.strokeStyle = color;
    context.stroke();
  };
  context.save();
  context.globalAlpha = 1;
  context.lineCap = "butt";
  context.lineJoin = "miter";
  ring(radius - 5, 10, background);
  ring(radius - 1.5, 3, brass);
  ring(radius - 9.5, 1, brass);
  context.translate(x, y);
  context.fillStyle = background;
  for (let mark = 0; mark < 48; mark++) {
    context.beginPath();
    if (mark % 12) {
      context.moveTo(0, 3 - radius);
      context.lineTo(0, 7 - radius);
    } else {
      // A key at each quarter, with the same steps as the doors.
      for (const [side, down] of [[-16, 2], [-16, 6], [-10, 6], [-10, 10], [-5, 10], [-5, 14], [5, 14], [5, 10], [10, 10], [10, 6], [16, 6], [16, 2]]) context.lineTo(side, down - radius);
      context.fill();
    }
    context.lineWidth = 1.5;
    context.strokeStyle = brass;
    context.stroke();
    context.rotate(Math.PI / 24);
  }
  context.restore();
}
