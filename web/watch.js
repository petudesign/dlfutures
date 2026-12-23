// A whole match on the map, from start to end, that never stops by itself.
// URL: ?match=<id>&me=<hero id>  whose side it is seen from
//      &from=<account id>  whose page to link back to
//      &t=<second>  where to begin
import { attachClip } from "./clip-panel.js";
import { createClock } from "./clock.js";
import { oddsText, rate, sides, verdict } from "./fights.js";
import { load, loadIcons, loadMap, nameMatch } from "./load.js";
import { createMap } from "./map.js";
import { DATA, Trouble, draw, make, showTrouble } from "./page.js";
import { fromSideOf } from "./side.js";
import { LEAD, backIn, carriedAt, eventsOf, fightAt, fightFrom, latest, unpack } from "./spectate.js";
import { clockText, favouriteColor, playerAt, valueAt } from "./timeline.js";

const SIZE = 1000; // the map's own units
const SPEEDS = [1, 2, 4, 8];
const START_SPEED = 4;
const SKIP = 10; // seconds, for the arrow keys
const CLOSER = 2.6; // how much closer the map is when it follows someone
const GLIDE = 250; // ms for the camera to do most of its way
const EVENTS = 2; // on each side
const ICON = { most: 38, least: 24 }; // pixels on screen

const params = new URLSearchParams(location.search);
const find = (selector) => document.querySelector(selector);
const percent = (share) => `${Math.round(share * 100)}%`;
const me = Number(params.get("me"));

/** The chance through the match: a dim line for all of it, and a bright one up to now. */
function drawCurve(match, design) {
  const ticks = match.chance.length - 1;
  const point = (tick) => `${tick},${1 - match.chance[tick]}`;
  const line = (name, ...parts) => draw("svg", { class: name, viewBox: `0 0 ${ticks} 1`, preserveAspectRatio: "none", "aria-hidden": "true" }, ...parts);
  const all = match.chance.map((_, tick) => point(tick)).join(" ");
  // A piece for each step: a gradient would be lost whenever the line has been out of sight.
  const pieces = match.chance.slice(1).map((chance, tick) => draw("polyline", { points: `${point(tick)} ${point(tick + 1)}`, stroke: favouriteColor(chance, design) }));
  const passed = line("passed", ...pieces);
  const cursor = make("i");
  find("#curve").replaceChildren(line("all", draw("line", { x1: 0, x2: ticks, y1: 0.5, y2: 0.5 }), draw("polyline", { points: all })), passed, cursor);
  return (share) => {
    passed.style.clipPath = `inset(-8px ${(1 - share) * 100}% -8px -8px)`;
    cursor.style.left = `${share * 100}%`;
  };
}

/** A row of small pictures that only changes when the player buys or sells something. */
function showItems(row, worn, items) {
  if (row.wears === worn.join()) return;
  const before = new Set(row.wears.split(","));
  row.wears = worn.join();
  row.worn.replaceChildren(...worn.map((item) => make("img", {
    src: `${DATA}/items/${item}-small.webp`, alt: "", title: items[item]?.name ?? "", className: before.has(String(item)) ? "" : "new", width: 24, height: 24,
  })));
}

function showSide(section, team, match, events, pick) {
  const rows = match.players[team].map((player) => {
    const [score, back, worn] = [make("b"), make("small"), make("div", { className: "worn" })];
    const button = make("button", { type: "button", title: `Follow ${player.name}` },
      make("img", { src: `${DATA}/heroes/${player.hero}.png`, alt: "", width: 40, height: 40 }),
      make("span", {}, player.hero === me ? `${player.name} (you)` : player.name), score, back, worn);
    button.addEventListener("click", () => pick(player.hero));
    return { player, button, score, back, worn, carried: match.carried.get(player.hero), wears: "" };
  });
  section.querySelector(".lineup-list").append(...rows.map(({ button }) => make("li", {}, button)));
  const list = section.querySelector(".events");
  let shown = null;
  return (second, chance, followed) => {
    section.querySelector(".number").textContent = percent(chance);
    for (const row of rows) {
      const { player, button, score, back } = row;
      const { kills, deaths, assists, souls } = playerAt(player, second);
      const away = backIn(player, second);
      score.textContent = `${kills}/${deaths}/${assists}`;
      back.textContent = away ? `Back in ${away} s` : `${(souls / 1000).toFixed(1)}k souls`;
      button.classList.toggle("dead", away > 0);
      button.setAttribute("aria-pressed", player.hero === followed);
      showItems(row, carriedAt(row.carried, second), match.items);
    }
    const now = latest(events, team, second, EVENTS);
    if (now[0] === shown) return; // the list only changes when something happens
    shown = now[0];
    list.replaceChildren(...now.map(({ at, words, picture, hero }) => make("li", {},
      picture === null ? "" : make("img", { src: `${DATA}/${picture ?? `heroes/${hero}.png`}`, alt: "", width: 32, height: 32 }),
      make("span", { textContent: words }), make("small", { textContent: clockText(at) }))));
  };
}

function start(match, walks, design, icons, outlines) {
  const canvas = find("canvas");
  const context = canvas.getContext("2d");
  const looks = { ...design, mapDeathSeconds: 40, mapHidden: 0.7, mapUnsure: 0.7 }; // here everyone is worth seeing
  const everyone = { from_s: 0, to_s: match.duration_s, players: unpack(walks, match.mirrored) };
  const drawMap = createMap(context, match, {
    area: { x: 0, y: 0, size: SIZE }, outlines, icons, teams: [design.team0, design.team1], design: looks,
    scenes: [{ fight: null, map: everyone }], me, clock: false,
  });
  const whole = { x: 0.5, y: 0.5, scale: SIZE };
  let camera = whole;
  let followed = null;
  let drawnAt = 0;

  const events = eventsOf(match, match.items);
  const pick = (hero) => {
    followed = followed === hero ? null : hero;
    clock.go(clock.second);
  };
  const [own, enemy] = [...document.querySelectorAll(".side")].map((section, team) => showSide(section, team, match, events, pick));
  const moveCurve = drawCurve(match, design);
  const [slider, play, now] = [find("#line input"), find("#play"), find("#now")];
  slider.max = match.duration_s;

  const explained = new URLSearchParams([...params].filter(([key]) => ["match", "me", "from"].includes(key)));
  find("#explained").href = `match.html?${explained}`;
  const marks = match.fights.map((fight) => {
    const { text, tone } = verdict(fight);
    const judged = rate(fight) ? `, ${text.split(",")[0].toLowerCase()}` : "";
    const mark = make("button", { type: "button", title: `Team fight at ${clockText(fight.contact_s)}${judged}` },
      make("i", { className: rate(fight) ? `sign-of ${tone}` : "plain" }));
    mark.setAttribute("aria-label", mark.title);
    mark.style.left = percentOf(fight.contact_s);
    mark.addEventListener("click", () => clock.go(fight.contact_s - LEAD));
    return mark;
  });
  function percentOf(second) {
    return `${(second / match.duration_s) * 100}%`;
  }
  const fallen = match.players[0].concat(match.players[1]).find(({ hero }) => hero === me).deaths.map(([at]) => {
    const cross = make("i", { className: "died", title: `You died at ${clockText(at)}` });
    cross.style.left = percentOf(at);
    return cross;
  });
  find("#marks").append(...fallen, ...marks);

  /** One quiet line about the fight that is on. The reasons are a click away. */
  let told = -2;
  function tellFight(second) {
    const at = fightAt(match.fights, second);
    if (at === told) return;
    told = at;
    marks.forEach((mark, i) => mark.setAttribute("aria-current", i === at));
    if (at < 0) return now.replaceChildren();
    const fight = match.fights[at];
    const { text, tone } = verdict(fight); // "Bad idea, traded": how it went is for the map to show
    now.replaceChildren(make("b", { textContent: `Team fight, ${sides(fight)}` }), ` ${oddsText(fight)} `,
      ...(rate(fight) ? [make("b", { className: tone }, make("i", { className: `sign-of ${tone}` }), text.split(",")[0])] : []), " ",
      make("a", { href: `match.html?${explained}&fight=${at}`, textContent: "Why?" }));
  }

  function fit() {
    const width = canvas.clientWidth;
    if (!width) return;
    canvas.width = canvas.height = Math.round(width * Math.min(devicePixelRatio, 2));
    looks.mapIconSize = (Math.min(ICON.most, Math.max(ICON.least, width / 17)) * SIZE) / width;
    clock.go(clock.second);
  }

  /** Where the camera should be. It stays where someone fell until they are back. */
  function aim(second) {
    if (followed === null) return whole;
    const { path } = everyone.players.find(({ hero }) => hero === followed);
    const spot = path.slice(0, Math.floor(second) + 1).findLast(Boolean) ?? [0.5, 0.5];
    return { x: spot[0], y: spot[1], scale: SIZE * CLOSER };
  }

  function drawField(second) {
    const time = performance.now();
    const goal = aim(second);
    const part = 1 - Math.exp(-(time - drawnAt) / GLIDE);
    drawnAt = time;
    camera = Object.fromEntries(Object.keys(goal).map((key) => [key, camera[key] + (goal[key] - camera[key]) * part]));
    context.setTransform(canvas.width / SIZE, 0, 0, canvas.width / SIZE, 0, 0);
    context.clearRect(0, 0, SIZE, SIZE);
    drawMap(second, 1, 0, 0, camera);
    return Math.abs(goal.scale - camera.scale) + Math.hypot(goal.x - camera.x, goal.y - camera.y) * SIZE > 1;
  }

  let settling = false;
  /** While the match stands still, the camera still finishes its way. */
  function settle() {
    settling = !clock.playing && drawField(clock.second);
    if (settling) requestAnimationFrame(settle);
  }

  const clock = createClock({
    end: match.duration_s,
    speed: START_SPEED,
    follow({ second, playing }) {
      const moving = drawField(second);
      if (moving && !playing && !settling) {
        settling = true;
        requestAnimationFrame(settle);
      }
      const chance = Math.round(valueAt(match.chance, Math.min(second / match.tick_seconds, match.chance.length - 1)) * 100) / 100;
      own(second, chance, followed);
      enemy(second, 1 - chance, followed);
      moveCurve(second / match.duration_s);
      tellFight(second);
      const time = `${clockText(second)} / ${clockText(match.duration_s)}`;
      find("#field output").textContent = time;
      slider.value = second;
      slider.setAttribute("aria-valuetext", time);
      play.textContent = playing ? "Pause" : "Play";
      find("#whole").hidden = followed === null;
    },
  });

  const speeds = SPEEDS.map((speed) => {
    const button = make("button", { type: "button", textContent: `${speed}×` });
    button.setAttribute("aria-pressed", speed === START_SPEED);
    button.addEventListener("click", () => setSpeed(speed));
    return button;
  });
  function setSpeed(to) {
    clock.setSpeed(to);
    speeds.forEach((one, i) => one.setAttribute("aria-pressed", SPEEDS[i] === to));
  }
  find("#speeds").append(...speeds);
  attachClip({ match, me, clock, setSpeed });
  play.addEventListener("click", () => clock.play(!clock.playing));
  slider.addEventListener("input", () => clock.go(Number(slider.value)));
  const jump = (step) => {
    const to = fightFrom(match.fights, clock.second, step);
    if (to !== null) clock.go(to);
  };
  find("#before").addEventListener("click", () => jump(-1));
  find("#after").addEventListener("click", () => jump(1));
  find("#whole").addEventListener("click", () => pick(followed));
  addEventListener("keydown", (event) => {
    // The clip has keys of its own, and in a field they write.
    if (["VIDEO", "INPUT"].includes(event.target.tagName) && event.target !== slider) return;
    if (find("#watch").dataset.clip === "syncing") return;
    const step = { ArrowLeft: -SKIP, ArrowRight: SKIP }[event.key];
    if (step) clock.go(clock.second + step);
    // On a button or a link the space bar already does something.
    else if (event.key === " " && !["BUTTON", "A"].includes(event.target.tagName)) clock.play(!clock.playing);
    else return;
    event.preventDefault();
  });
  fit();
  new ResizeObserver(fit).observe(canvas);
  clock.go(Number(params.get("t") ?? 0));
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches && !params.has("t")) clock.play(true);
}

const from = params.get("from");
const back = /^\d+$/.test(from ?? "") ? { href: `player.html?id=${from}` } : null;
if (back) Object.assign(find("#back"), { ...back, hidden: false });

try {
  const id = params.get("match");
  if (!/^\d+$/.test(id ?? "")) throw new Trouble("Which match?", "The address does not say which match to watch.");
  const missing = new Trouble("This match cannot be watched yet", "How everyone moved has not been fetched for it.");
  const [match, walks, design, items] = await Promise.all([
    load(`${DATA}/played/${id}.json`, missing), load(`${DATA}/walks/${id}.json`, missing), load("design.json"), load(`${DATA}/items.json`),
  ]);
  if (match.schema_version !== 7 || walks.schema_version !== 2) throw new Trouble("This match needs an update", "It was made with an older version of the site. It will work again when it has been remade.");
  const seen = fromSideOf(match, me);
  if (!seen) throw new Trouble("Not in this match", "The hero in the address did not play this match.");
  nameMatch(seen, me, []);
  const [icons, outlines] = [await loadIcons(match), await loadMap()];
  find("main").removeAttribute("aria-busy");
  const carried = new Map(walks.players.map((player) => [player.hero, player.carried]));
  start({ ...seen, items, carried }, walks, { ...design, ...design.own }, icons, outlines);
} catch (error) {
  find("main").hidden = true;
  showTrouble(find("[role=alert]"), error, back ? { ...back, text: "All matches of this player" } : { href: "./#ready", text: "Players" });
}
