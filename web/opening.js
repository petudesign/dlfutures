// The picture that opens the front page: a real match at a fork, with the ways it could still have gone.
import { draw, make } from "./page.js";
import { clockText, favouriteColor, land, smooth } from "./timeline.js";

const PICTURE = "../data/processed/heroes/opening.webp";
const LONGEST = 34; // ticks: a few futures go on for very long and would only make the rest small
const LINES = 24;
/** Where the lines go, in the units of the picture. */
const SHAPE = { width: 600, height: 560, fork: 110, step: 14, win: 80, lose: 470, before: 4 };

const round = (n) => Math.round(n * 10) / 10;

/** A smooth curve through points [x, y], as the `d` of an SVG path. */
export function curve(points) {
  let path = `M${round(points[0][0])} ${round(points[0][1])}`;
  for (let i = 0; i + 1 < points.length; i++) {
    const [from, to] = [points[i], points[i + 1]];
    const [before, after] = [points[i - 1] ?? from, points[i + 2] ?? to];
    const handles = [0, 1].map((k) => [from[k] + (to[k] - before[k]) / 6, to[k] - (after[k] - from[k]) / 6]);
    path += `C${[handles[0][0], handles[1][0], handles[0][1], handles[1][1], ...to].map(round).join(" ")}`;
  }
  return path;
}

/**
 * The match from the winner's side: { fork, share, real, futures: [{ won, line }] }. As many futures
 * win as the odds at the fork say. The real line is smoothed in pieces, so that it is at its true
 * odds where the swing begins and ends.
 */
export function forkOf({ chance, futures, swing, winner }, count) {
  const side = (one) => (winner === 0 ? one : 1 - one);
  const [fork, end] = [swing.start_tick, swing.end_tick];
  const piece = (from, to) => smooth(chance.slice(from, to), 1);
  const real = [...piece(0, fork + 1), ...piece(fork, end + 1).slice(1), ...piece(end).slice(1)].map(side);
  const share = side(chance[fork]);
  const wins = Math.round(share * count);
  const room = { true: wins, false: count - wins };
  const lines = [];
  futures[fork].lines.forEach((line, i) => {
    const ended = futures[fork].winners[i];
    const won = ended === winner;
    if (ended < 0 || !room[won] || line.length > LONGEST) return;
    room[won] -= 1;
    const values = smooth(land(line, 8), 4).map(side);
    const last = values.length - 1;
    const gap = real[fork] - values[0]; // every future begins where the real match is
    lines.push({ won, line: values.map((value, k) => value + gap * Math.exp(-k / 6) * ((last - k) / last)) });
  });
  return { fork, share, real, futures: lines };
}

/** The thick line's colors, as on a match's own page: [[tick, color]], the color of the team ahead. */
export const leadColors = (real, winner, design) => real.map((value, tick) => [tick, favouriteColor(winner === 0 ? value : 1 - value, design)]);

function lines(match, design) {
  const shape = SHAPE;
  const { fork, real, futures } = forkOf(match, LINES);
  const at = (from) => (value, k) => [shape.fork + (from + k - fork) * shape.step, shape.win + (1 - value) * (shape.lose - shape.win)];
  const dot = ([cx, cy], r) => draw("circle", { cx: round(cx), cy: round(cy), r });
  const ways = futures.map(({ won, line }, i) => {
    const points = line.map(at(fork));
    const style = `--grow: ${400 + i * 20}ms`;
    return draw("g", { class: won ? "won" : "lost", style }, draw("path", { d: curve(points), pathLength: 1 }), dot(points.at(-1), 4));
  });
  const start = fork - shape.before;
  const past = real.slice(start, fork + 1).map(at(start));
  const after = real.slice(fork).map(at(fork));
  const [x1, x2] = [start, real.length - 1].map((tick) => at(0)(0, tick)[0]);
  const lead = draw("linearGradient", { id: "lead", gradientUnits: "userSpaceOnUse", x1, x2, y1: 0, y2: 0 },
    ...leadColors(real, match.winner, design).slice(start).map(([tick, color]) => draw("stop", { offset: (tick - start) / (real.length - 1 - start), "stop-color": color })));
  return draw("svg", { viewBox: `0 0 ${shape.width} ${shape.height}`, "aria-hidden": "true" },
    draw("defs", {}, lead),
    ...ways,
    draw("path", { class: "real past", d: curve(past), pathLength: 1 }),
    draw("path", { class: "real", d: curve(after), pathLength: 1 }),
    dot(past.at(-1), 8));
}

/** Fills the opening: one picture, the match in front of it, and how it could end. */
export function showOpening(stage, match, design) {
  const { share, fork } = forkOf(match, 0);
  const odds = (value, word, kind) => make("p", { className: `odds ${kind}` }, make("b", { className: "number", textContent: `${Math.round(value * 100)}%` }), word);
  stage.replaceChildren(
    make("img", { src: PICTURE, alt: "" }),
    lines(match, design),
    odds(share, "win", "up"), odds(1 - share, "lose", "down"),
    make("p", { className: "caption", textContent: `One real match at ${clockText(fork * match.tick_seconds)}. The thick line is what happened, in the color of the team ahead.` }));
}
