// The moments when the player and a teammate parted on the enemy's side: what to say of them, and
// the map that plays them under a match. See src/futures/parting.py for what counts.
import { createMap } from "./map.js";
import { make } from "./page.js";
import { clockText } from "./timeline.js";

const PARTS_IN = 8; // seconds, as in parting.py
const SIZE = 530; // pixels of the canvas
const SPEED = 3;

/** { title, who, after } of one parting. */
export function partingText({ mate_name: mate, left, died }, who = "This player") {
  return {
    title: `Parted from ${mate ?? "a teammate"}`,
    who: left ? `${who} left.` : "The teammate left.",
    after: died === null ? "No death in the next 40 s." : `Died ${died} s later.`,
  };
}

/** What the list says first: { summary, shown }. `line` is the scoreboard's, or undefined. */
export function partingsText(partings, line, rank) {
  if (!line) return "Too few moments to compare.";
  const deaths = partings.filter(({ died }) => died !== null).length;
  const rate = (share) => `${(share * 100).toFixed(1)}%`;
  return `Left a teammate, or was left, on the enemy side in ${rate(line.player)} of ${line.events} moments. ${rank} average on the same heroes ${rate(line.rank)}. ${deaths} of ${partings.length} ended in a death within 40 s.`;
}

/** A parting for the map: it stays wide enough to see both. */
export function sceneOf({ second, hero, mate, map }) {
  const [x, y] = map.players.find((player) => player.hero === hero).path[second - map.from_s];
  return { map, fight: { spot: [x, y], contact_s: map.to_s, first_death_s: map.to_s, last_death_s: map.to_s, there: [hero, mate], deaths: {} } };
}

/** The list of the player's partings in this match. `opened` is the second of the one to begin with, or null. */
export function showPartings(match, { me, icons, outlines, design, opened }) {
  const names = new Map(match.players.flat().map(({ hero, name }) => [hero, name]));
  const partings = match.partings.filter(({ hero }) => hero === me);
  const section = document.querySelector("#own-partings");
  if (!partings.length) return;
  section.hidden = false;
  const canvas = section.querySelector("canvas");
  canvas.width = canvas.height = SIZE;
  const draw = createMap(canvas.getContext("2d"), match, {
    area: { x: 0, y: 0, size: SIZE }, outlines, icons, teams: [design.team0, design.team1], design, scenes: partings.map(sceneOf), me, clock: false,
  });
  const output = section.querySelector("output");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let [frame, picked] = [0, 0];

  function show(at) {
    draw(at, 1, 0, picked);
    const since = Math.floor(at - partings[picked].second);
    output.textContent = since < 0 ? "Together" : since < PARTS_IN ? `${since} s later` : `${since} s later, no teammate near`;
  }

  function play(i) {
    cancelAnimationFrame(frame);
    picked = i;
    const { second, map } = partings[i];
    rows.forEach((row, at) => row.setAttribute("aria-current", at === i));
    canvas.setAttribute("aria-label", `Map of the parting at ${clockText(second)}`);
    const began = performance.now();
    const step = (now) => {
      const at = still ? second + PARTS_IN : Math.min(map.from_s + (Math.max(now - began, 0) / 1000) * SPEED, map.to_s);
      show(at);
      if (!still && at < map.to_s) frame = requestAnimationFrame(step);
    };
    step(began);
  }

  const rows = partings.map((parting, i) => {
    const { title, who, after } = partingText({ ...parting, mate_name: names.get(parting.mate) }, "You");
    const button = make("button", { type: "button" },
      make("span", { textContent: clockText(parting.second) }), make("b", { textContent: title }), make("span", { textContent: who }), make("span", { textContent: after }));
    button.addEventListener("click", () => {
      play(i);
      canvas.scrollIntoView({ block: "nearest" });
    });
    return make("li", {}, button);
  });
  section.querySelector("ol").append(...rows);
  section.querySelector("figcaption button").addEventListener("click", () => play(picked));
  const asked = partings.findIndex(({ second }) => second === opened);
  play(Math.max(asked, 0));
  if (asked >= 0) section.scrollIntoView();
}
