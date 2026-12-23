// What both pages of a match load, and how they name it.
import { DATA, nameplate } from "./page.js";
import { clockText } from "./timeline.js";

/** `missing` is the error if there is no such file. */
export async function load(url, missing) {
  const response = await fetch(url);
  if (response.status === 404 && missing) throw missing;
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
}

/** Hero pictures by hero id. A missing one is left out, so the match still plays. */
export async function loadIcons(match) {
  const icons = new Map();
  // One at a time: a dozen requests at once can overwhelm a small local server.
  for (const { hero } of match.players.flat()) {
    try {
      const response = await fetch(`${DATA}/heroes/${hero}.png`);
      // A bitmap is ready to draw at once; an <img> may still be decoding on the first frame.
      if (response.ok) icons.set(hero, await createImageBitmap(await response.blob()));
    } catch (error) {
      console.warn(`no picture for hero ${hero}:`, error);
    }
  }
  return icons;
}

/** The outlines of the streets, or null: positions still make sense on black. */
export async function loadMap() {
  const response = await fetch(`${DATA}/map.json`);
  return response.ok ? (await response.json()).outlines : null;
}

/** What the page is about, in its heading and its title. */
export function nameMatch(match, me, names) {
  const own = match.players[0].find(({ hero }) => hero === me);
  const text = own
    ? `${match.winner === 0 ? "Won" : "Lost"} as ${own.name} in ${clockText(match.duration_s)}`
    : `${names[0]} against ${names[1]}`;
  const heading = document.querySelector("h1");
  if (own) heading.replaceChildren(...text.split(own.name).flatMap((words, i) => (i ? [nameplate(own.hero, own.name), words] : [words])));
  else heading.textContent = text;
  document.title = `${text} · Deadlock Futures`;
}
