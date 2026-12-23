// The risk of dying in the seconds before a death: what to say about it, and its curve.
import { draw, make } from "./page.js";

export const ALARM = 0.25;
export const WARNED = 5; // seconds, as in deaths.py
const percent = (share) => `${Math.round(share * 100)}%`;

const CAUSES = {
  health: (from, to) => `Health fell from ${percent(from)} to ${percent(to)}.`,
  foes: (from, to) => `Enemies nearby went from ${from} to ${to}.`,
  nearest: (from, to) => `The nearest enemy came from ${from} m to ${to} m.`,
  mates: (from, to) => `Teammates nearby went from ${from} to ${to}.`,
};

/** The list's line about how early the risk rose. `lead` is null if it never passed the alarm. */
export function leadText(lead) {
  if (lead === null) return `No early warning: the risk stayed under ${percent(ALARM)}.`;
  if (lead < WARNED) return `No early warning: the risk rose only ${lead} s before.`;
  return `The risk passed ${percent(ALARM)} ${lead >= 15 ? "15 s or more" : `${lead} s`} before.`;
}

/** { title, causes } under the curve. */
export function riseText({ lead, rise, causes }) {
  if (lead === null) return { title: "No early warning", causes: `The risk never passed ${percent(ALARM)}.` };
  const [from, to] = rise;
  const title = `${lead >= 15 ? "15 s or more" : `${lead} s`} before: risk ${percent(to)}`;
  // Compared with three seconds earlier, unless it was as high already.
  const rose = to - from >= 0.05 ? `, up from ${percent(from)}` : "";
  return { title: title + rose, causes: causes.map(([what, ...change]) => CAUSES[what](...change)).join(" ") };
}

/** How often such a risk came true in matches the model had not seen. */
export function trustText({ test_matches: matches, said_happened_n: bins }) {
  const near = bins.reduce((best, bin) => (Math.abs(bin[0] - ALARM) < Math.abs(best[0] - ALARM) ? bin : best));
  return `The risk is the chance of dying within the next 10 seconds. In ${matches} newer matches that the model had not seen, players at about ${percent(near[0])} died ${percent(near[1])} of the time. Most of the time, then, a player at that risk lives.`;
}

const [WIDTH, HEIGHT, LEFT, TOP, BOTTOM] = [530, 168, 48, 12, 32];

/** Where things are on the curve's picture: seconds of the match across, risk upwards. */
export function scales({ from_s: from, to_s: to }) {
  return {
    x: (second) => LEFT + ((second - from) / (to - from)) * (WIDTH - LEFT - 12),
    y: (risk) => TOP + (1 - risk) * (HEIGHT - TOP - BOTTOM),
  };
}

/** The curve of one death. `follow` moves its cursor to a second. */
export function riskCurve({ second, risk: { curve, lead }, map }) {
  const { x, y } = scales(map);
  const first = second - curve.length;
  const points = curve.map((risk, i) => `${x(first + i).toFixed(1)},${y(risk).toFixed(1)}`);
  const picture = draw("svg", { viewBox: `0 0 ${WIDTH} ${HEIGHT}`, class: "risk", "aria-hidden": "true" });
  const line = (name, x1, y1, x2, y2) => draw("line", { class: name, x1, y1, x2, y2 });
  const label = (text, atX, atY, anchor) => draw("text", { x: atX, y: atY, "text-anchor": anchor }, text);
  const cursor = line("cursor", 0, TOP, 0, HEIGHT - BOTTOM);
  const [end, floor] = [x(second), HEIGHT - BOTTOM];
  picture.append(
    line("axis", LEFT, y(0), WIDTH - 12, y(0)),
    line("alarm", LEFT, y(ALARM), WIDTH - 12, y(ALARM)),
    ...[0, ALARM, 1].map((risk) => label(percent(risk), LEFT - 8, y(risk) + 5, "end")),
    ...[15, 10, 5].filter((ago) => ago <= curve.length).map((ago) => label(`−${ago} s`, x(second - ago), HEIGHT - 8, "middle")),
    line("died", end, TOP, end, floor),
    label("Died", end, HEIGHT - 8, "middle"),
    draw("polyline", { points: points.join(" ") }),
    cursor,
  );
  if (lead !== null) {
    const [atX, atY] = [x(second - lead), y(curve[curve.length - lead])];
    picture.append(draw("path", { class: "rose", d: `M${atX} ${atY - 8}l8 8l-8 8l-8-8z` }));
  }
  return {
    picture,
    follow: (at) => cursor.setAttribute("transform", `translate(${x(at)})`),
    riskAt: (at) => (at >= second || at < first ? null : curve[Math.min(Math.floor(at - first), curve.length - 1)]),
  };
}

/** The words that go under a curve. */
export function riskWords(risk) {
  if (!risk) return [];
  const { title, causes } = riseText(risk);
  return [make("h3", { textContent: title }), ...(causes ? [make("p", { textContent: causes })] : [])];
}
