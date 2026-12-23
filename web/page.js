// What every page needs: elements, the chance line and finding a player.
import { clockText, spread } from "./timeline.js";

export const DATA = "../data/processed";
const SVG = "http://www.w3.org/2000/svg";
const STEAM_BASE = 76561197960265728n; // a Steam id is this plus the account id

/** An element with properties and children. Text is never read as HTML: names come from strangers. */
export function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

/** The same for a part of an SVG picture. */
export function draw(tag, attributes, ...children) {
  const element = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

/** Wins and losses as [text, tone]: wins are always green and losses red, and none is neither. */
export const recordParts = (won, lost) => [[`${won} won`, won ? "good" : "soft"], [`${lost} lost`, lost ? "bad" : "soft"]];

export function recordOf(won, lost) {
  const [wins, losses] = recordParts(won, lost).map(([textContent, className]) => make("b", { textContent, className }));
  return make("span", {}, wins, " ", losses);
}

/** One of the game's icons (see SIGNS in art.py). It only repeats what the words beside it say. */
export function icon(name) {
  const sign = make("i", { className: "icon" });
  sign.style.setProperty("--icon", `url(${DATA}/icons/${name}.svg)`);
  return sign;
}

/** A hero inside a card. */
export const portrait = (hero, alt = "") => make("span", { className: "face" }, make("img", { src: `${DATA}/heroes/${hero}-card.webp`, alt, loading: "lazy", width: 280, height: 380 }));

/** A hero's name as the game letters it. Without a name it only repeats words or a picture beside it. */
export function nameplate(hero, name = "") {
  const plate = make("span", { className: "nameplate" });
  if (name) {
    plate.role = "img";
    plate.ariaLabel = plate.title = name;
  } else plate.ariaHidden = "true";
  plate.style.setProperty("--name", `url(${DATA}/heroes/${hero}-name.svg)`);
  return plate;
}

/** A hero in a slanted panel: several side by side make a lineup. See frames.css. */
export const panel = (hero) => {
  const picture = () => make("img", { src: `${DATA}/heroes/${hero}-card.webp`, alt: "", loading: "lazy", width: 280, height: 380 });
  return make("span", { className: "panel" }, make("span", { className: "spill" }, picture()), make("span", { className: "pane" }, picture()));
};

const CENTRE = { x: 200, y: 160 };
const RADIUS = 112;
const [INNER, OUTER] = [0.2, 0.8]; // averages of many matches stay well inside 0 and 1

/** A web of the places of a player among others, 0.5 being the middle. More is further out. */
export function styleWeb(axes) {
  const at = (i, standing) => {
    const far = (RADIUS * (Math.min(Math.max(standing, INNER), OUTER) - INNER)) / (OUTER - INNER);
    const angle = (i / axes.length) * 2 * Math.PI - Math.PI / 2;
    return [CENTRE.x + far * Math.cos(angle), CENTRE.y + far * Math.sin(angle)];
  };
  const ring = (standing) => axes.map((_, i) => at(i, standing).map((v) => v.toFixed(1)).join(",")).join(" ");
  const svg = draw("svg", { class: "web", viewBox: "0 0 400 328", "aria-hidden": "true" });
  axes.forEach((_, i) => {
    const [x2, y2] = at(i, OUTER);
    svg.append(draw("line", { x1: CENTRE.x, y1: CENTRE.y, x2, y2 }));
  });
  svg.append(draw("polygon", { points: ring(OUTER) }), draw("polygon", { points: ring(0.5), class: "usual" }),
    draw("polygon", { points: axes.map(({ standing }, i) => at(i, standing).join(",")).join(" "), class: "own" }));
  axes.forEach(({ name, standing, differs }, i) => {
    const [cx, cy] = at(i, standing);
    svg.append(draw("circle", { cx, cy, r: differs ? 6 : 3 }));
    const [x, y] = at(i, OUTER);
    const side = Math.abs(x - CENTRE.x) < 1 ? "middle" : x > CENTRE.x ? "start" : "end";
    svg.append(draw("text", { x: x + { middle: 0, start: 8, end: -8 }[side], y: y + (side === "middle" ? (y < CENTRE.y ? -12 : 24) : 4), "text-anchor": side }, name));
  });
  return svg;
}

const FORK = { height: 112, room: 44, label: 20 }; // pixels: how far up or down the lines go, and what a name needs

/** The product's own picture, small: ways that part from one point. `ends` are from forkEnds, −1 to 1. */
export function forkPicture({ player, fan, everyone }, names, tone) {
  const middle = FORK.height / 2;
  const at = (end) => middle - end * FORK.room;
  const way = (end, name) => draw("path", { d: `M0 ${middle}H16C56 ${middle} 48 ${at(end)} 100 ${at(end)}`, class: name });
  const shown = [["player", player], ["rank", 0], ...(everyone === null ? [] : [["everyone", everyone]])];
  const heights = shown.map(([, end]) => at(end));
  const moved = spread(heights, FORK.label, FORK.height - FORK.label / 2);
  // Names that make room for each other do so evenly up and down.
  const up = Math.min(moved.reduce((sum, height, i) => sum + height - heights[i], 0) / moved.length, Math.min(...moved) - FORK.label / 2);
  const tip = make("i");
  tip.style.top = `${at(player)}px`;
  return make("div", { className: `fork ${tone}`, ariaHidden: "true" },
    make("div", {}, draw("svg", { viewBox: `0 0 100 ${FORK.height}`, preserveAspectRatio: "none" },
      ...fan.map((end) => way(end, "way")), way(0, "rank"), ...(everyone === null ? [] : [way(everyone, "everyone")]), way(player, "player")), tip),
    make("div", {}, ...shown.map(([key], i) => {
      const label = make("small", { className: key, textContent: names[key] });
      label.style.top = `${moved[i] - up}px`;
      return label;
    })));
}

/** The part of the map where the match turned, with a mark there. Without a turn it is the middle. */
export function turnMap({ turn, won, tick_seconds: seconds }, outlines) {
  const spot = turn?.spot;
  const width = (line) => Math.max(...line.map(([at]) => at)) - Math.min(...line.map(([at]) => at));
  const [edge = [], ...houses] = [...outlines].sort((one, other) => width(other) - width(one)); // the widest goes around the city
  const path = [edge, ...houses].filter((line) => line.length).map((line) => `M${line.map((point) => point.join(" ")).join("L")}Z`);
  const streets = draw("svg", { viewBox: "0 0 1 1", "aria-hidden": "true" },
    draw("path", { d: path[0] ?? "", class: "houses" }), draw("path", { d: path.join(""), "fill-rule": "evenodd" }));
  const [x, y] = spot ?? [0.5, 0.5];
  streets.style.setProperty("--x", x);
  streets.style.setProperty("--y", y);
  const mark = make("b", { className: won ? "good" : "bad", ariaHidden: "true" }, make("i"), clockText((turn?.start_tick ?? 0) * seconds));
  return make("span", { className: "turn-map" }, streets, ...(spot ? [mark] : []));
}

/** The chance through one match. `turn` colors the two minutes that moved it the most. */
export function chanceLine({ chance, turn, won }, longest = chance.length - 1) {
  const svg = draw("svg", { class: "line", viewBox: `0 0 ${longest} 1`, preserveAspectRatio: "none", "aria-hidden": "true" });
  if (turn) {
    const width = turn.end_tick - turn.start_tick;
    svg.append(draw("rect", { x: turn.start_tick, y: 0, width, height: 1, class: won ? "good" : "bad" }));
  }
  svg.append(
    draw("line", { x1: 0, x2: chance.length - 1, y1: 0.5, y2: 0.5 }),
    draw("polyline", { points: chance.map((value, tick) => `${tick},${1 - value}`).join(" ") }));
  return svg;
}

/** The account id in what someone typed: an id, a Steam id, or a link to a profile. Null if none. */
export function accountId(typed) {
  const text = typed.trim();
  const digits = /^\d+$/.test(text) ? text : text.match(/\/(?:profiles?|players?)\/(\d+)/)?.[1];
  if (!digits) return null;
  const id = BigInt(digits);
  if (id > STEAM_BASE) return String(id - STEAM_BASE);
  return id > 0n && id < 2n ** 32n ? String(id) : null;
}

/** What to say when a page cannot be shown: `title` in a few words and `text` that tells what to do. */
export class Trouble extends Error {
  constructor(title, text) {
    super(text);
    this.title = title;
  }
}

/** Shows trouble big, in place of the page. `back` is a link to offer first: { href, text }. */
export function showTrouble(alert, error, back = { href: "./#ready", text: "See ready players" }) {
  if (!(error instanceof Trouble)) console.error(error);
  const { title = "Something went wrong", message } = error;
  alert.replaceChildren(make("section", { className: "trouble" },
    make("div", {}, make("h1", { textContent: title }), make("p", { textContent: message }),
      make("div", { className: "ways" }, make("a", { className: "button primary", href: back.href, textContent: back.text }), make("a", { className: "button", href: "./", textContent: "Go to the front page" }))),
    make("img", { src: `${DATA}/scenes/solomon-loses.webp`, alt: "", width: 280, height: 380 })));
}

/** Names of ready players are found too, whole or in part. */
export function findPlayer(typed, players) {
  const id = accountId(typed);
  if (id) return id;
  const name = typed.trim().toLowerCase();
  if (!name) return null;
  const names = players.map((player) => ({ player, own: player.name.toLowerCase() }));
  const found = names.find(({ own }) => own === name) ?? names.find(({ own }) => own.includes(name));
  return found ? String(found.player.account_id) : null;
}

export async function readyPlayers() {
  const response = await fetch(`${DATA}/players/index.json`, { cache: "no-cache" });
  return response.ok ? response.json() : [];
}

/** Makes the page's search form work. */
export function attachSearch() {
  document.querySelectorAll(".find").forEach(attachTo);
}

function attachTo(form) {
  const input = form.querySelector("input");
  input.addEventListener("input", () => input.setCustomValidity(""));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const id = findPlayer(input.value, await readyPlayers().catch(() => []));
    if (id) location.href = `player.html?id=${id}`;
    else {
      input.setCustomValidity("No ready player has that name. Paste a Steam, Statlocker or Tracklock profile link instead.");
      input.reportValidity();
    }
  });
}

/** Lets each element come in once, when it is scrolled to. */
export function reveal(elements) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const watcher = new IntersectionObserver((seen) => {
    for (const { target, isIntersecting, boundingClientRect: { top } } of seen) {
      if (!isIntersecting && top >= 0) continue;
      target.classList.replace("waiting", "arrived");
      watcher.unobserve(target);
    }
  }, { rootMargin: "0px 0px -8% 0px" });
  for (const element of elements) {
    element.classList.add("waiting");
    watcher.observe(element);
  }
}
