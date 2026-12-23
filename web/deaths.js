// What to say about the player's own deaths, on their page and under a match, and the map that
// plays them. A death is described by what was around it: nobody is blamed.
import { createMap } from "./map.js";
import { make } from "./page.js";
import { leadText, riskCurve, riskWords, trustText, WARNED } from "./risk.js";
import { clockText } from "./timeline.js";

const percent = (share) => `${Math.round(share * 100)}%`;
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

const LOST = {
  boss: "the mid boss reward",
  patron: "the Patron's first phase",
  shrine: "a Shrine",
  walker: "a Walker",
  base_guardian: "a base Guardian",
  guardian: "a Guardian",
};

/** The kinds of deaths to look for. One death can be of many kinds. */
export const KINDS = {
  warned: { name: "Risk rose early", holds: ({ lead }) => lead >= WARNED },
  alone: { name: "Alone", holds: ({ alone }) => alone },
  outnumbered: { name: "Outnumbered", holds: ({ mates, foes }) => foes > mates + 1 },
  first: { name: "First to fall in a lost fight", holds: ({ first }) => first },
  unseen: { name: "Enemy missing from the map", holds: ({ hidden }) => hidden > 0, known: ({ hidden }) => hidden !== null },
  lost: { name: "Objective lost while dead", holds: ({ lost }) => lost.length > 0 },
};

/** "a Walker and 2 Guardians", the most important first. */
export function lostText(lost) {
  const parts = Object.keys(LOST).flatMap((kind) => {
    const times = lost.filter((one) => one === kind).length;
    if (!times) return [];
    return times === 1 ? [LOST[kind]] : [`${times} ${LOST[kind].replace(/^(a|the) /, "")}s`];
  });
  return parts.length < 2 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
}

/** Which of the `foes` near were on the team's map, to go on a sentence. `hidden` is null if not known. */
export function seenText(foes, hidden) {
  if (!foes || hidden === null) return "";
  if (foes === 1) return hidden ? ", who was not on the team's map" : ", who was on the team's map";
  if (hidden === 0) return ", all on the team's map";
  return hidden === foes ? ", none of them on the team's map" : `, ${hidden} of them not on the team's map`;
}

/** { title, around, after, warning } of one death. */
export function deathText({ killer_name: killer, mates, foes, hidden, alone, first, dead_s: dead, lost, lead }) {
  const notes = [alone && "No teammate near at the end", first && "First to fall in a lost fight"].filter(Boolean);
  return {
    title: killer ? `Killed by ${killer}` : "Not killed by a hero",
    around: `10 seconds before, ${mates + 1} against ${foes} near this place${seenText(foes, hidden)}.${notes.map((note) => ` ${note}.`).join("")}`,
    after: `Dead for ${dead} s.${lost.length ? ` The team lost ${lostText(lost)}.` : ""}`,
    warning: lead === undefined ? "" : leadText(lead),
  };
}

/** The filters: [{ key, name, times, text }], where `text` holds them against the other players. */
export function kindsOf(deaths, others) {
  return Object.entries(KINDS).map(([key, { name, holds, known = () => true }]) => {
    const times = deaths.filter(holds).length;
    const told = deaths.filter(known).length;
    const all = told === deaths.length ? "deaths" : `the ${told} deaths with a replay`;
    return { key, name, times, text: told ? `${percent(times / told)} of ${all}, others ${percent(others[key])}` : "No replay to tell it" };
  });
}

/** A death as a fight of its own, which is what the map knows how to follow. */
export const sceneOf = ({ second, hero, map }) => ({
  map,
  fight: {
    contact_s: second - 10, first_death_s: second, last_death_s: map.to_s,
    there: map.players.map((player) => player.hero), deaths: { [hero]: 1 },
  },
});

const SIZE = 530; // pixels of the canvas, as in the big picture
const SPEED = 3;

/**
 * The list of the player's deaths in this match, with a map that plays the one picked.
 * `opened` is the second of the death to begin with, or null. `tested` is how well the risk held.
 */
export function showDeaths(match, { me, icons, outlines, design, opened, tested }) {
  const names = new Map(match.players.flat().map(({ hero, name }) => [hero, name]));
  const deaths = match.deaths.filter(({ hero }) => hero === me).map((death) => ({ ...death, killer_name: names.get(death.killer), lead: death.risk?.lead }));
  const section = document.querySelector("#own-deaths");
  section.hidden = false;
  section.querySelector("p").textContent = deaths.length
    ? `You died ${count(deaths.length, "time")}. Pick one to see the 15 seconds before it.`
    : "You did not die in this match.";
  section.querySelector("div").hidden = deaths.length === 0;
  if (!deaths.length) return;

  const canvas = section.querySelector("canvas");
  canvas.width = canvas.height = SIZE;
  const context = canvas.getContext("2d");
  const draw = createMap(context, match, {
    area: { x: 0, y: 0, size: SIZE }, outlines, icons, teams: [design.team0, design.team1], design, scenes: deaths.map(sceneOf), me, clock: false,
  });
  /** A cross over everyone, since the killer often stands on the spot. The camera has it in the middle. */
  function markDeath() {
    const [middle, arm] = [SIZE / 2, 16];
    context.globalAlpha = 1;
    context.lineCap = "round";
    for (const [width, color] of [[14, design.background], [6, design.death]]) {
      context.lineWidth = width;
      context.strokeStyle = color;
      context.beginPath();
      context.moveTo(middle - arm, middle - arm);
      context.lineTo(middle + arm, middle + arm);
      context.moveTo(middle + arm, middle - arm);
      context.lineTo(middle - arm, middle + arm);
      context.stroke();
    }
    context.lineCap = "butt";
  }
  const output = section.querySelector("output");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [words, slider, picture] = ["#risk-words", "#risk input", "#risk div"].map((one) => section.querySelector(one));
  const curves = deaths.map((death) => death.risk && riskCurve(death));
  section.querySelector("#risk-trust").textContent = tested ? trustText(tested) : "";
  // Without a replay nobody knows who was seen, so every enemy is drawn the same.
  const legend = section.querySelector("#seen-note");
  let frame = 0;
  let picked = 0;

  /** The map, the curve and the words at one second. */
  function show(at) {
    const { second } = deaths[picked];
    draw(at, 1, 0, picked);
    if (at >= second) markDeath();
    const left = Math.ceil(second - at);
    const risk = curves[picked]?.riskAt(at) ?? null;
    output.textContent = left > 0 ? `${left} s before${risk === null ? "" : `, risk ${percent(risk)}`}` : "Died";
    curves[picked]?.follow(at);
    slider.value = at;
    slider.setAttribute("aria-valuetext", output.textContent);
  }

  function play(i) {
    cancelAnimationFrame(frame);
    picked = i;
    const { second, map, risk } = deaths[i];
    section.querySelector("#risk").hidden = !risk;
    if (risk) picture.replaceChildren(curves[i].picture);
    words.replaceChildren(...riskWords(risk));
    const told = map.players.some(({ seen }) => seen);
    legend.className = told ? "told" : "";
    legend.textContent = told ? "Faded with a dashed ring: not on your team's map at that moment." : "This match has no replay, so the map shows every enemy, seen or not.";
    Object.assign(slider, { min: map.from_s, max: map.to_s });
    rows.forEach((row, at) => row.setAttribute("aria-current", at === i));
    canvas.setAttribute("aria-label", `Map of the death at ${clockText(second)}`);
    const began = performance.now();
    const step = (now) => {
      const at = still ? second - 1 : Math.min(map.from_s + (Math.max(now - began, 0) / 1000) * SPEED, map.to_s);
      show(at);
      if (!still && at < map.to_s) frame = requestAnimationFrame(step);
    };
    step(began);
  }

  slider.addEventListener("input", () => {
    cancelAnimationFrame(frame);
    show(Number(slider.value));
  });

  const rows = deaths.map((death, i) => {
    const { title, around, after } = deathText(death);
    const button = make("button", { type: "button" },
      make("span", { textContent: clockText(death.second) }), make("b", { textContent: title }), make("span", { textContent: around }), make("span", { textContent: after }));
    button.addEventListener("click", () => {
      play(i);
      canvas.scrollIntoView({ block: "nearest" });
    });
    return make("li", {}, button);
  });
  section.querySelector("ol").append(...rows);
  section.querySelector("div button").addEventListener("click", () => play(picked));
  const asked = deaths.findIndex(({ second }) => second === opened);
  play(Math.max(asked, 0));
  if (asked >= 0) section.scrollIntoView();
}
