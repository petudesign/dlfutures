// Pure timing and geometry, kept apart from drawing so it can be tested.

/** Gaussian smoothing that keeps the first and last value where they are. */
export function smooth(values, sigma) {
  if (sigma <= 0) return [...values];
  const last = values.length - 1;
  const reach = Math.ceil(sigma * 3);
  return values.map((_, i) => {
    // The window shrinks towards both ends, so the ends stay exact.
    const width = Math.min(reach, i, last - i);
    let sum = 0;
    let weights = 0;
    for (let d = -width; d <= width; d++) {
      const weight = Math.exp(-(d * d) / (2 * sigma * sigma));
      sum += values[i + d] * weight;
      weights += weight;
    }
    return sum / weights;
  });
}

/** Curve the last `ticks` steps into the final value, instead of jumping to it. */
export function land(values, ticks) {
  const last = values.length - 1;
  return values.map((value, i) => {
    const t = Math.min(Math.max(1 - (last - i) / ticks, 0), 1);
    return value + (values[last] - value) * t * t * (3 - 2 * t);
  });
}

/** Linear interpolation into a list, clamped at both ends. */
export function valueAt(values, position) {
  const clamped = Math.min(Math.max(position, 0), values.length - 1);
  const index = Math.min(Math.floor(clamped), Math.max(values.length - 2, 0));
  const next = values[index + 1] ?? values[index];
  return values[index] + (next - values[index]) * (clamped - index);
}

/**
 * Time per tick: quick while nothing happens, gliding down where the odds move. The swing has
 * its own pace, slow enough to follow the players on the map.
 */
export function tickDurations(chances, design, swing = null) {
  const raw = chances.map((chance, i) => {
    const change = Math.abs((chances[i + 1] ?? chance) - chance);
    const weight = Math.min(change / design.slowdownAtChange, 1) ** 2;
    return design.tickMs + (design.slowestTickMs - design.tickMs) * weight;
  });
  return smooth(raw, 1).map((ms, tick) =>
    swing && tick >= swing.start_tick && tick < swing.end_tick ? design.swingTickMs : ms,
  );
}

/** When each tick starts, plus the end of the last one. */
export function tickStarts(durations) {
  const starts = [0];
  for (const ms of durations) starts.push(starts.at(-1) + ms);
  return starts;
}

/** Match position in ticks after `elapsed` ms; 12.5 is halfway through tick 12. */
export function positionAt(elapsed, starts) {
  const last = starts.length - 1;
  if (elapsed >= starts[last]) return last;
  let tick = 0;
  while (starts[tick + 1] <= elapsed) tick++;
  return tick + (Math.max(elapsed, 0) - starts[tick]) / (starts[tick + 1] - starts[tick]);
}

/**
 * Decide which futures are on screen and when.
 *
 * A future stays for as long as the real match stays close to it. The share of each
 * team's futures always follows the simulated odds, so when the odds move, exactly
 * that many futures go out.
 */
export function futureLives(match, design, starts) {
  const real = match.chance;
  const lives = [];
  let alive = [];
  match.futures.forEach((fan, tick) => {
    const gap = (life) => Math.abs(life.line[tick - life.tick] - real[tick]);
    // Spread changes over the tick, so that they never happen all at once.
    const moment = (i, n) => starts[tick] + ((i + 0.5) / n) * (starts[tick + 1] - starts[tick]);
    const first = Math.round(real[tick] * design.futures);
    const quota = [first, design.futures - first];

    const kept = [];
    for (const team of [0, 1]) {
      const possible = alive
        .filter((life) => life.winner === team)
        .filter((life) => life.tick + life.line.length - 1 > tick + 1)
        .filter((life) => gap(life) <= design.keepWithin)
        .sort((a, b) => gap(a) - gap(b));
      kept.push(...possible.slice(0, quota[team]));
      quota[team] -= Math.min(possible.length, quota[team]);
    }
    const staying = new Set(kept);
    const leaving = alive.filter((life) => !staying.has(life));
    leaving.forEach((life, i) => (life.dies = moment(i, leaving.length)));

    const born = [];
    fan.lines.forEach((line, i) => {
      const winner = fan.winners[i];
      if (winner < 0 || quota[winner] === 0) return;
      quota[winner]--;
      born.push({ tick, line, winner, smooth: smooth(land(line, design.landingTicks), design.futureSmoothing) });
    });
    born.forEach((life, i) => (life.born = tick === 0 ? -Infinity : moment(i, born.length)));
    alive = [...kept, ...born];
    lives.push(...born);
  });
  for (const life of alive) life.dies = starts.at(-1);
  return lives;
}

/** Blend two #rrggbb colors; 0 gives the first, 1 the second. */
export function mixColors(from, to, amount) {
  const channel = (color, i) => parseInt(color.slice(1 + 2 * i, 3 + 2 * i), 16);
  const mixed = [0, 1, 2].map((i) =>
    Math.round(channel(from, i) + (channel(to, i) - channel(from, i)) * amount),
  );
  return `#${mixed.map((value) => value.toString(16).padStart(2, "0")).join("")}`;
}

/** Neutral when the match is even, and the favourite's color once its odds reach `fullColorAt`. */
export function favouriteColor(chanceOfTeam0, design) {
  const favourite = chanceOfTeam0 >= 0.5 ? design.team0 : design.team1;
  const strength = Math.abs(chanceOfTeam0 - 0.5) / (design.fullColorAt - 0.5);
  return mixColors(design.evenMatch, favourite, Math.min(strength, 1));
}

/**
 * Playback time for a wall-clock time, with a pause at `pauseAt` that is glided into and
 * out of. Speed falls evenly from 1 to 0 over `ramp`, holds, and rises back the same way.
 */
export function withPause(elapsed, pauseAt, ramp, hold) {
  const since = elapsed - (pauseAt - ramp / 2);
  if (since <= 0) return elapsed;
  if (since < ramp) return pauseAt - ramp / 2 + since - since ** 2 / (2 * ramp);
  if (since < ramp + hold) return pauseAt;
  const out = since - ramp - hold;
  return out < ramp ? pauseAt + out ** 2 / (2 * ramp) : pauseAt + out - ramp / 2;
}

/** 0 before `from`, 1 after `to`, easing in and out between them. */
export function ramp(value, from, to) {
  const t = Math.min(Math.max((value - from) / (to - from), 0), 1);
  return t * t * (3 - 2 * t);
}

/** The latest tick that must fit on screen, ignoring the longest 1% of futures. */
export function lastTick(lives, real) {
  const ends = lives.map((life) => life.tick + life.line.length - 1).sort((a, b) => a - b);
  return Math.max(ends[Math.floor(ends.length * 0.99)], real.length - 1);
}

/** Kills, deaths, assists and souls of one player at a second of the match. */
export function playerAt(player, second) {
  // Souls and assists are only known every few minutes, so what lies between is an even climb.
  const next = player.saved.findIndex(([at]) => at > second);
  const from = player.saved.at(next < 0 ? -1 : next - 1);
  const to = player.saved.at(next);
  const part = next < 0 ? 0 : (second - from[0]) / (to[0] - from[0]);
  const between = (column) => from[column] + (to[column] - from[column]) * part;
  return {
    kills: player.kills.filter((at) => at <= second).length,
    deaths: player.deaths.filter(([at]) => at <= second).length,
    assists: Math.floor(between(2)),
    souls: between(1),
  };
}

/**
 * When a player is out of the match, in playback time. A quick death still shows for
 * `minimum` ms, and deaths that then overlap become one, so that nothing flickers.
 */
export function timesOut(player, starts, tickSeconds, minimum) {
  const playback = (second) => valueAt(starts, second / tickSeconds);
  const out = [];
  for (const [second, duration] of player.deaths) {
    const from = playback(second);
    const to = Math.max(playback(second + duration), from + minimum);
    if (out.length && from <= out.at(-1)[1]) out.at(-1)[1] = Math.max(out.at(-1)[1], to);
    else out.push([from, to]);
  }
  return out;
}

/**
 * Pauses in the order they come. `at` is playback time, `shown` and `leave` are the wall-clock
 * times between which the match stands still.
 */
export function planPauses(pauses, ramp) {
  let earlier = 0;
  return pauses.map(({ at, hold }) => {
    const shown = at + earlier + ramp / 2;
    const pause = { at, hold, earlier, shown, leave: shown + hold };
    earlier += ramp + hold;
    return pause;
  });
}

/** Playback time for a wall-clock time, with every pause taken out, the latest first. */
export function withPauses(wall, plan, ramp) {
  return plan.reduceRight(
    (elapsed, { at, hold, earlier }) => withPause(elapsed, at + earlier, ramp, hold),
    wall,
  );
}

/** The wall-clock time at which playback time `at` is first shown. */
export function wallAt(at, plan, ramp) {
  const passed = plan.filter((pause) => pause.at < at);
  return at + passed.reduce((sum, { hold }) => sum + ramp + hold, 0);
}

/** 1978 → "32:58" */
export function clockText(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** When each step of a pause starts and ends, counted from the start of the pause. */
export function stepTimes(steps, lengthOf) {
  let at = 0;
  return steps.map((step) => {
    const from = at;
    at += lengthOf(step);
    return { from, to: at };
  });
}

/**
 * Move heights apart, from the top down, until every two are at least `gap` from each other. Then
 * lift those that ended below `lowest`, so that none is outside the picture.
 */
export function spread(heights, gap, lowest = Infinity) {
  const order = heights.map((_, i) => i).sort((a, b) => heights[a] - heights[b]);
  const moved = [...heights];
  order.slice(1).forEach((i, n) => (moved[i] = Math.max(moved[i], moved[order[n]] + gap)));
  order.reverse().forEach((i, n) => (moved[i] = Math.min(moved[i], lowest - n * gap)));
  return moved;
}

/**
 * The second of the match that the map shows. Before the approach that is the match clock. The
 * approach is played while the match stands still, and then the map waits for the match to catch up.
 */
export function mapSecond(wall, matchSecond, approach) {
  if (!approach || wall < approach.from) return matchSecond;
  const [first, last] = approach.seconds;
  if (wall < approach.to) return first + ((wall - approach.from) / (approach.to - approach.from)) * (last - first);
  return Math.max(last, matchSecond);
}
