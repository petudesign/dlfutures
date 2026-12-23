// Draws one match. All looks come from design.json.
// URL: ?match=<id>&team0=<name>&team1=<name>
//      &cut=short  the story of the biggest swing in about 25 seconds
//      &obs      for broadcast: the short cut without controls, plays once and stays on its end
//      &me=<hero id>  one of a player's own matches, told from their side, every fight explained
//      &from=<account id>  whose page to link back to
//      &fight=<n>  plays that fight of theirs, the first being 0
//      &death=<second>  opens at that death of the player
//      &at=<ms>  opens paused at that moment
import { attachControls } from "./controls.js";
import { beforeCaption, broadcastCaptions, clockCaption, lastChanceCaption, swingCaption } from "./captions.js";
import { chanceTick, fightOdds, fightSteps, forkSpan, laterSecond, neededBecause, neededSource, oddsText, ownPart, rate, reasons, sides, summary, trackRecord, verdict } from "./fights.js";
import { createMap, diamond } from "./map.js";
import { showDeaths } from "./deaths.js";
import { showPartings } from "./partings.js";
import { load, loadIcons, loadMap, nameMatch } from "./load.js";
import { fromSideOf } from "./side.js";
import { Trouble, make, showTrouble } from "./page.js";
import { itemsOf, newItems, OBJECTIVES, taken } from "./things.js";
import {
  clockText,
  favouriteColor,
  futureLives,
  land,
  lastTick,
  planPauses,
  playerAt,
  positionAt,
  ramp,
  mapSecond,
  smooth,
  spread,
  stepTimes,
  tickDurations,
  tickStarts,
  timesOut,
  valueAt,
  wallAt,
  withPauses,
} from "./timeline.js";

const WIDTH = 1920;
const params = new URLSearchParams(location.search);
const short = params.get("cut") === "short" || (params.has("obs") && params.get("cut") !== "full");
const me = params.has("me") ? Number(params.get("me")) : null;
const names = me === null ? [params.get("team0") ?? "Team 1", params.get("team1") ?? "Team 2"] : ["Your team", "Enemy team"];

/** Pictures of objectives and items by their place, for those that can be shown. */
async function loadThings(match) {
  const objectives = ["boss", "guardian", "walker", "patron0", "patron1"].map((name) => `objectives/${name}.png`);
  const places = new Set([...objectives, ...match.bought.map(([, , , item]) => `items/${item}.webp`)]);
  const things = new Map();
  await Promise.all([...places].map(async (place) => {
    const response = await fetch(`../data/processed/${place}`).catch(() => null);
    if (response?.ok) things.set(place, await createImageBitmap(await response.blob()));
  }));
  return things;
}

/** Under the match: what the pictures are, for those who do not know the game by heart. */
function explainThings(match, items) {
  const card = ({ picture, name, text, buyers }) => {
    const make = (tag, props) => Object.assign(document.createElement(tag), props);
    const words = make("div", {});
    words.append(make("h3", { textContent: name }), make("p", { textContent: text }));
    if (buyers) words.append(make("small", { textContent: `Bought by ${buyers.join(", ")}` }));
    const one = make("li", {});
    one.append(make("img", { src: `../data/processed/${picture}`, alt: "", loading: "lazy", width: 80, height: 80 }), words);
    return one;
  };
  const place = (kind) => `objectives/${kind === "patron" ? "patron1" : kind}.png`;
  document.querySelector("#objectives").append(...OBJECTIVES.map(([kind, name, text]) => card({ picture: place(kind), name, text })));
  const bought = itemsOf(match, items);
  document.querySelector("#items").append(...bought.map(card));
  document.querySelector("#bought").hidden = bought.length === 0;
  document.querySelector("#things").hidden = false;
}

/** The fights in words under the picture. Picking one plays it. */
function listFights(stories, plan) {
  const section = document.querySelector("#own");
  section.hidden = false;
  section.querySelector("p").textContent = `${summary(stories.map(({ fight }) => fight), me)} Judged for the whole team by the odds as it began, not by how it went. (+1) is a player on the way.`;
  const percent = (share) => `${Math.round(share * 100)}%`;
  const rows = stories.map(({ name, fight }) => {
    const row = document.createElement("li");
    const button = document.createElement("button");
    const { text, tone } = verdict(fight);
    const [before, after] = fight.match_chance.map(percent);
    const cells = [
      [name],
      [text, rate(fight) ? tone : ""],
      [oddsText(fight)],
      [sides(fight)],
      [`Match ${before} → ${after}`],
      [ownPart(fight, me)],
    ];
    for (const [words, className = ""] of cells) button.append(Object.assign(document.createElement("span"), { textContent: words, className }));
    if (rate(fight)) button.children[1].prepend(make("i", { className: `sign-of ${tone}` }));
    if (!fight.there.includes(me)) button.className = "elsewhere";
    row.append(button);
    return row;
  });
  section.querySelector("ol").append(...rows);
  return {
    follow(wall) {
      rows.forEach((row, i) => row.setAttribute("aria-current", wall >= plan[i].shown - 300 && wall < plan[i].leave));
    },
    onPick(play) {
      rows.forEach((row, i) => row.firstChild.addEventListener("click", () => play(plan[i].shown)));
    },
  };
}

/** Under the picture: what the odds of the fight being told, or of the latest one, are based on. */
function explainOdds(stories, plan, tested) {
  const section = document.querySelector("#why");
  const needed = document.querySelector("#needed");
  const info = document.querySelector("#info");
  const percent = (share) => `${Math.round(share * 100)}%`;
  let shown = null;

  function reasonRow({ label, detail, points }) {
    const bar = make("i", { className: points < 0 ? "bad" : "good" });
    bar.style.left = `${50 + Math.min(points, 0)}%`;
    bar.style.width = `${Math.abs(points)}%`;
    const track = make("div", { className: "push" }, bar);
    track.setAttribute("aria-hidden", "true");
    const signed = points === 0 ? "0" : `${points < 0 ? "−" : "+"}${Math.abs(points)}`;
    return make("li", {}, make("b", { textContent: label }), make("span", { textContent: detail }), track, make("b", { className: `points ${points < 0 ? "bad" : points > 0 ? "good" : "soft"}`, textContent: signed }));
  }

  function show({ name, fight }, coming) {
    const found = reasons(fight);
    section.querySelector("h2").textContent = found ? `${coming ? "The first fight: why" : "Why"} ${percent(fight.chance)} at ${name}?` : `No odds at ${name}`;
    section.querySelector("p").textContent = found
      ? "An even fight is 50%. Each thing below, as it was when the fight began, moves your team's odds by this many points."
      : "One side was not there yet when the fight began, so there was nothing to compare.";
    section.querySelector(":scope > ol").replaceChildren(...(found ?? []).map(reasonRow));
    section.querySelector(":scope > div").hidden = !found;
    document.querySelector("#tested").replaceChildren(...trackRecord(fight, tested).map((textContent) => make("p", { textContent })));
    const because = neededBecause(fight);
    needed.hidden = !because;
    if (because) {
      needed.querySelector("h3").textContent = because.title;
      needed.querySelector("ol").replaceChildren(...because.rows.map(reasonRow));
      needed.querySelector("p").textContent = because.text;
    }
    document.querySelector("#source").textContent = neededSource(fight);
  }

  section.hidden = false;
  return {
    follow(wall) {
      const passed = plan.findLastIndex((pause) => wall >= pause.shown - 300);
      const latest = Math.max(passed, 0);
      if (passed !== shown) show(stories[latest], (shown = passed) < 0);
      info.hidden = !(wall >= plan[latest].shown && wall < plan[latest].leave && stories[latest].fight.chance !== null);
    },
    onAsk(pause) {
      info.addEventListener("click", () => {
        pause();
        section.scrollIntoView();
      });
    },
  };
}

function start(canvas, match, looks, icons, outlines, things, items, tested) {
  const design = { ...looks, ...(short && looks.short), ...(me !== null && looks.own) };
  if (params.has("obs")) design.marginSide = design.marginSideBroadcast;
  canvas.width = WIDTH;
  canvas.height = design.height;
  const context = canvas.getContext("2d");
  const teams = [design.team0, design.team1];
  const starts = tickStarts(tickDurations(match.chance, design, match.swing).slice(0, -1));
  const total = starts.at(-1);
  const real = smooth(match.chance, design.realSmoothing);
  const lives = futureLives(match, design, starts);
  const ticks = lastTick(lives, real);
  // The match on the left, the map on the right, one line of words under both.
  const mapArea = { x: WIDTH - design.marginSide - design.mapSize, y: design.marginTop / 2, size: design.mapSize };
  const right = mapArea.x - design.marginSide;
  const x = (tick) => design.marginSide + (tick / ticks) * (right - design.marginSide);
  // From the top: team 0's players, the match, team 1's players.
  const rows = [design.marginTop, design.height - design.footer - design.iconSize];
  const [ceiling, floor] = [rows[0] + design.iconSize + design.rowGap, rows[1] - design.rowGap];
  // Height is the chance of winning: team 0 wins at the top edge, team 1 at the bottom.
  const y = (chance) => ceiling + (1 - chance) * (floor - ceiling);

  // The real line is colored by who was ahead at each moment, not by who won in the end.
  const realColor = context.createLinearGradient(x(0), 0, x(real.length - 1), 0);
  real.forEach((chance, tick) => {
    realColor.addColorStop(tick / (real.length - 1), favouriteColor(chance, design));
  });

  // The match stands still up to three times: before its biggest swing, after it, and at the
  // loser's last chance. Without a swing the first two give way to when time changed sides.
  const { swing } = match;
  const brief = short && swing ? broadcastCaptions(match, names) : null;
  const clock = brief ? null : match.clock;
  const turn = swing ? null : clock?.turn_tick;
  const news = match.situation ? newItems(match, items, match.situation.second) : [];
  const gains = swing
    ? taken(match, swing.team, swing.start_tick * match.tick_seconds, swing.end_tick * match.tick_seconds)
    : [];
  const before = brief ? brief.before : swing && beforeCaption(match, names, news);
  const main = swing
    ? { name: "Biggest swing", tick: swing.end_tick, ...(brief ? brief.main : swingCaption(match, names, gains)) }
    : turn && { name: "Time turns", tick: turn, ...clockCaption(match, names) };
  const last = !brief && match.last_chance?.tick > (main?.tick ?? 0) ? match.last_chance : null;
  const fights = me === null ? null : match.fights;
  /** The steps of a fight with pictures: new items as it began, and what each team took of it. */
  function withThings(fight) {
    const [opening, risk, result] = fightSteps(fight, me);
    const fell = [0, 1].flatMap((team) => {
      const list = taken(match, team, fight.contact_s, laterSecond(fight, match.tick_seconds));
      return list.length ? [{ words: `${names[team]} took`, quiet: true }, ...list] : [];
    });
    const fresh = newItems(match, items, fight.contact_s);
    if (fresh.length) fresh.unshift({ words: "New", quiet: true });
    return [{ ...opening, pictures: fresh }, risk, { ...result, pictures: fell }];
  }
  const told = fights
    ? fights.map((fight) => ({
        name: clockText(fight.contact_s),
        tick: Math.floor(fight.contact_s / match.tick_seconds),
        fight,
        steps: withThings(fight),
      }))
    : [
    before && { name: "Before the swing", tick: swing.start_tick, ...before },
    main,
    last && { name: "Last chance", tick: last.tick, stepMs: design.lastChanceMs, ...lastChanceCaption(match, names) },
  ];
  const stories = told
    .filter(Boolean)
    .map((story) => {
      const times = stepTimes(story.steps, ({ title, text, seconds, pictures = [] }) => {
        const played = seconds ? ((seconds[1] - seconds[0]) / design.mapSpeed) * 1000 : 0;
        const letters = title.length + text.length + pictures.reduce((sum, { words }) => sum + words.length, 0);
        const read = letters * design.readMsPerLetter;
        return Math.max(played, read, story.stepMs ?? design.stepMs);
      });
      return { ...story, times, hold: times.at(-1).to };
    });
  const plan = planPauses(
    stories.map(({ tick, hold }) => ({ at: starts[tick], hold })),
    design.pauseRampMs,
  );
  const finish = total + stories.reduce((sum, { hold }) => sum + design.pauseRampMs + hold, 0);
  const route = last && smooth(land(last.route, design.landingTicks), design.futureSmoothing);
  if (last) route[0] = real[last.tick];

  /** `drawn` is how much of the route is visible (0–1), `alpha` how strongly. */
  function drawRoute(drawn, alpha) {
    if (alpha <= 0) return;
    const tip = drawn * (route.length - 1);
    context.globalAlpha = alpha;
    context.strokeStyle = context.fillStyle = teams[last.team];
    context.lineWidth = design.routeWidth;
    context.beginPath();
    for (let i = 0; i < tip; i++) context.lineTo(x(last.tick + i), y(route[i]));
    context.lineTo(x(last.tick + tip), y(valueAt(route, tip)));
    context.stroke();

    // The dot lands when the route gets there, so the cause is seen before the result.
    const event = last.route_event_tick - last.tick;
    const arrived = ramp(tip, event - 0.5, event + 1);
    context.globalAlpha = alpha * arrived;
    diamond(context, x(last.tick + event), y(valueAt(route, event)), design.routeDotSize);
    context.fill();
  }

  // Under the players, each with air around it: the minutes, then the words in two lines.
  const axisLine = rows[1] + design.iconSize + design.axisGap;
  const axisText = axisLine + design.axisLabelGap;
  const captionTitle = axisText + design.captionGap;
  const captionText = captionTitle + design.captionLineGap;

  /** Beside the words: the odds in the fight being told, on a scale that also shows what was needed. */
  function drawOdds({ name = "To win this fight", chance, needed, tone }, alpha) {
    if (alpha <= 0) return;
    const { marginSide: left, oddsWidth: width, oddsBarHeight: height } = design;
    const percent = (share) => `${Math.round(share * 100)}%`;
    const number = captionTitle + design.oddsLineGap;
    const bar = number + design.oddsBarGap;
    context.globalAlpha = alpha;
    context.textAlign = "left";
    context.textBaseline = "middle";
    context.font = `${design.teamNameSize}px ${design.font}`;
    context.fillStyle = design.evenMatch;
    context.fillText(name, left, captionTitle - 4, width);
    context.fillStyle = design[tone];
    context.font = `${design.oddsSize}px ${design.titleFont}`;
    context.fillText(percent(chance), left, number);
    context.fillStyle = design.thingBack;
    context.fillRect(left, bar, width, height);
    context.fillStyle = design[tone];
    context.fillRect(left, bar, width * chance, height);
    if (needed === null) return;
    // The mark, and the words that explain it: whether the bar gets there does not depend on color.
    context.fillStyle = design.evenMatch;
    context.fillRect(left + width * needed - 2, bar - 6, 4, height + 12);
    context.font = `${design.oddsNeededSize}px ${design.font}`;
    context.textAlign = "right";
    context.fillText(`needs ${percent(needed)}`, left + width, number + design.oddsSize * 0.12);
  }

  /** The words stand well apart from the odds when those have the first column. */
  function drawCaption(alpha, title, text, color, beside = false, pictures = []) {
    if (alpha <= 0) return;
    context.globalAlpha = alpha;
    context.textAlign = "left";
    context.textBaseline = "middle";
    context.font = `${design.captionSize}px ${design.titleFont}`;
    context.fillStyle = color;
    const left = design.marginSide + (beside ? design.captionIndent : 0);
    const room = WIDTH - design.marginSide - left;
    context.fillText(title, left, captionTitle, room);
    if (!text && !pictures.length) return;
    context.font = `${design.captionTextSize}px ${design.font}`;
    context.fillStyle = design.evenMatch;
    context.fillText(text, left, captionText, room);
    drawThings(pictures, alpha, text ? left + context.measureText(text).width + design.thingGap : left, left + room);
  }

  /** Pictures with their names after the words. Those that do not fit are left out. */
  function drawThings(pictures, alpha, from, end) {
    const size = design.thingSize;
    let at = from;
    for (const { picture, words, quiet } of pictures) {
      const image = things.get(picture);
      const width = (image ? size + 12 : 0) + context.measureText(words).width;
      if (at + width > end) return;
      if (image) {
        const share = Math.min(size / image.width, size / image.height);
        const [wide, high] = [image.width * share, image.height * share];
        context.globalAlpha = alpha;
        context.fillStyle = design.thingBack;
        context.fillRect(at, captionText - size / 2, size, size);
        context.drawImage(image, at + (size - wide) / 2, captionText - high / 2, wide, high);
      }
      context.globalAlpha = quiet ? alpha * 0.65 : alpha;
      context.fillStyle = design.evenMatch;
      context.fillText(words, at + width - context.measureText(words).width, captionText);
      at += width + (quiet ? 16 : design.thingGap);
    }
  }

  /** The words of one pause, each step fading into the next. */
  function drawSteps(story, { shown }, wall) {
    story.steps.forEach(({ title, text, tone, pictures }, i) => {
      const [from, to] = [shown + story.times[i].from, shown + story.times[i].to];
      const alpha = ramp(wall, from - 100, from + 200) * (1 - ramp(wall, to - 300, to - 100));
      drawCaption(alpha, title, text, tone ? design[tone] : teams[story.team], beside, pictures);
    });
  }

  /** A dashed line that parts from the real one at the start of the swing. */
  function drawFork({ path, words, range }, [from, to], label, color, drawn, alpha) {
    if (drawn <= 0 || alpha <= 0) return;
    const points = [real[from], ...path];
    const tip = drawn * (points.length - 1);
    const at = (i) => x(from + (i / path.length) * (to - from));
    context.strokeStyle = context.fillStyle = color;
    if (range) {
      // One number is only the average: the wedge is where most of these futures end up.
      context.globalAlpha = alpha * design.rangeOpacity * drawn;
      context.beginPath();
      context.moveTo(x(from), y(real[from]));
      for (const edge of range) context.lineTo(x(to), y(edge));
      context.fill();
    }
    context.globalAlpha = alpha;
    context.lineWidth = design.routeWidth;
    context.setLineDash([design.branchDash, design.branchDash]);
    context.beginPath();
    for (let i = 0; i < tip; i++) context.lineTo(at(i), y(points[i]));
    context.lineTo(at(tip), y(valueAt(points, tip)));
    context.stroke();
    context.setLineDash([]);

    context.globalAlpha = alpha * ramp(drawn, 0.8, 1);
    diamond(context, x(to), y(path.at(-1)), design.routeDotSize);
    context.fill();
    context.font = `bold ${design.branchTextSize}px ${design.font}`;
    context.textAlign = "left";
    context.textBaseline = "middle";
    context.fillText(words, x(to) + 32, label, right - x(to) - 32);
  }

  /** The forks of one pause appear with their step. Those of the swing stay until the end. */
  function drawForks(story, { shown, leave }, wall, ended) {
    const alpha = Math.max(1 - ramp(wall, leave - 400, leave), swing && story === stories.at(mainAt) ? ended : 0);
    const span = swing ? [swing.start_tick, swing.end_tick] : forkSpan(story.tick);
    story.steps.forEach(({ lines = [] }, i) => {
      const from = shown + story.times[i].from;
      const drawn = ramp(wall, from, from + design.branchDrawMs);
      const labels = spread(lines.map(({ path }) => y(path.at(-1))), design.branchTextSize * 1.4, floor);
      lines.forEach((line, j) => drawFork(line, span, labels[j], design[line.tone], drawn, alpha));
    });
  }
  const mainAt = before ? 1 : 0;
  // In one's own matches every fight has the column; elsewhere only a swing whose odds are known.
  const beside = Boolean(fights || before?.odds);
  // Elsewhere a step of its own introduces the odds, and they stay from the next one, the forks, on.
  const oddsFrom = before?.odds ? before.steps.findIndex(({ lines }) => lines) : -1;

  function drawKeptOdds(wall, focuses) {
    if (fights) {
      stories.forEach(({ fight }, i) => focuses[i] > 0 && fightOdds(fight) && drawOdds(fightOdds(fight), focuses[i]));
    } else if (before?.odds) {
      const from = plan[0].shown + stories[0].times[oddsFrom].from;
      const { leave } = plan[mainAt];
      const name = `${before.odds.name}, fight`;
      drawOdds({ ...before.odds, name }, ramp(wall, from - 100, from + 200) * (1 - ramp(wall, leave - 400, leave)));
    }
  }

  const scenes = fights?.length
    ? fights.map((fight) => ({ fight, map: fight.map }))
    : [{ fight: match.fight ?? null, map: match.fight_map ?? null }];
  const drawMap = createMap(context, match, { area: mapArea, outlines, icons, teams, design, scenes, me, clock: params.has("obs") });
  const walkIn = before ? before.steps.findIndex(({ seconds }) => seconds) : -1;
  // What the map plays while the match stands still: the approach, or a whole fight in two parts.
  const approach = walkIn >= 0 && {
    from: plan[0].shown + stories[0].times[walkIn].from,
    to: plan[0].shown + stories[0].times[walkIn].to,
    seconds: before.steps[walkIn].seconds,
  };
  const matchSecond = (wall) =>
    Math.min(positionAt(withPauses(wall, plan, design.pauseRampMs), starts) * match.tick_seconds, match.duration_s);
  const played = fights
    ? stories.flatMap(({ steps, times }, scene) =>
        steps.flatMap(({ seconds }, i) =>
          seconds ? [{ from: plan[scene].shown + times[i].from, to: plan[scene].shown + times[i].to, seconds, scene }] : [],
        ),
      )
    : approach
      ? [{ ...approach, scene: 0 }]
      : [];
  const playedLast = (wall) => played.findLast(({ from }) => from <= wall);
  const shownSecond = (wall) => mapSecond(wall, matchSecond(wall), playedLast(wall));

  /** How far the fight has taken over the map: from the approach until the swing is summed up. */
  function openness(wall) {
    if (fights) {
      return Math.max(
        0,
        ...plan.map(({ shown, leave }) =>
          ramp(wall, shown, shown + design.mapFadeMs) * (1 - ramp(wall, leave, leave + design.mapFadeMs)),
        ),
      );
    }
    if (!approach) return 0;
    const closes = plan[mainAt].shown;
    return ramp(wall, approach.from, approach.from + design.mapFadeMs) * (1 - ramp(wall, closes, closes + design.mapFadeMs));
  }

  /** What is said while the match plays through the fight, between the first two pauses. */
  function liveness(wall) {
    if (!before?.live) return 0;
    const [from, to] = [plan[0].leave + design.pauseRampMs / 2, plan[mainAt].shown - design.pauseRampMs];
    return ramp(wall, from, from + 300) * (1 - ramp(wall, to - 300, to));
  }

  /** Minutes under the match, and where the match is now. */
  function drawAxis(now, focus) {
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillStyle = design.evenMatch;
    const second = Math.min(now * match.tick_seconds, match.duration_s);
    const here = Math.max(x(now), design.marginSide + design.axisTextSize);
    context.font = `${design.axisTextSize}px ${design.font}`;
    // The other minutes step back while something is explained.
    context.globalAlpha = 0.6 * (1 - focus * (1 - design.axisWhileExplaining));
    for (let at = 0; at <= match.duration_s; at += design.axisMinutes * 60) {
      const mark = Math.max(x(at / match.tick_seconds), design.marginSide + design.axisTextSize);
      if (Math.abs(mark - here) > design.axisTextSize * 3.5) context.fillText(clockText(at), mark, axisText);
    }
    context.globalAlpha = 1;
    context.font = `bold ${design.axisTextSize}px ${design.font}`;
    context.fillText(clockText(second), here, axisText);
  }

  // The strip under the match: whose heroes would win an even match at that minute.
  const strip = clock && context.createLinearGradient(x(0), 0, x(clock.edge.length - 1), 0);
  clock?.edge.forEach((points, tick) => {
    const scale = { ...design, fullColorAt: 0.5 + design.clockFullColorAt / 100 };
    const color = favouriteColor(0.5 + points / 100, scale);
    strip.addColorStop(tick / (clock.edge.length - 1), color);
  });

  /** The strip fills as the match plays; `focus` marks the moment time changed sides. */
  function drawClock(now, focus) {
    if (!clock) return;
    const line = axisLine - design.clockHeight / 2;
    context.globalAlpha = 1;
    context.fillStyle = strip;
    context.fillRect(x(0), line, x(now) - x(0), design.clockHeight);
    context.globalAlpha = 1 - focus; // makes way for the caption
    context.font = `${design.clockTextSize}px ${design.font}`;
    context.textAlign = "left";
    context.textBaseline = "middle";
    context.fillStyle = design.evenMatch;
    context.fillText("whose heroes time favours", design.marginSide, captionTitle);
    if (!turn || focus <= 0) return;
    context.globalAlpha = focus * 0.6;
    context.fillStyle = teams[clock.late_team];
    context.fillRect(x(turn) - 1, y(1), 2, line - y(1));
  }

  /** Light behind the stretch of the match that the swing covers. */
  function drawSwing(alpha) {
    if (!swing || alpha <= 0) return;
    context.globalAlpha = alpha * design.swingOpacity;
    context.fillStyle = teams[swing.team];
    const from = x(swing.start_tick);
    context.fillRect(from, y(1), x(swing.end_tick) - from, y(0) - y(1));
  }

  function drawFuture(life, now, elapsed, dim) {
    const appeared = (elapsed - life.born) / design.appearMs;
    const gone = (elapsed - life.dies) / design.disappearMs;
    if (appeared <= 0 || gone >= 1) return;
    const end = life.tick + life.smooth.length - 1;
    if (end <= now) return;

    // Every future starts from where the match really is and bends back to its own path.
    const gap = valueAt(real, now) - valueAt(life.smooth, now - life.tick);
    const point = (tick) => {
      // The bend is gone by the end, so every future still lands exactly on an edge.
      const pull = Math.exp(-(tick - now) / design.bendTicks) * ((end - tick) / (end - now));
      return y(valueAt(life.smooth, tick - life.tick) + gap * pull);
    };
    // A handful of stray lines only says "not impossible", so they fade as the odds run out.
    const odds = life.winner === 0 ? valueAt(real, now) : 1 - valueAt(real, now);
    const worthShowing = ramp(odds, design.hiddenBelow, design.fadeBelow);
    context.globalAlpha =
      design.futureOpacity * Math.min(appeared, 1) * (1 - Math.max(gone, 0)) * worthShowing * dim;
    context.strokeStyle = context.fillStyle = teams[life.winner];
    context.beginPath();
    context.moveTo(x(now), point(now));
    for (let tick = Math.floor(now) + 1; tick <= end; tick++) context.lineTo(x(tick), point(tick));
    context.stroke();
    context.beginPath();
    context.arc(x(end), point(end), design.endDotSize, 0, 2 * Math.PI);
    context.fill();
  }

  function drawBadge(cx, cy, text, color) {
    context.fillStyle = color;
    context.beginPath();
    context.arc(cx, cy, design.iconBadgeSize / 2 + 2, 0, 2 * Math.PI);
    context.fill();
    context.font = `bold ${design.iconBadgeSize}px ${design.font}`;
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillStyle = design.background;
    context.fillText(text, cx, cy + 1);
  }

  const playersFrom = design.marginSide + design.teamColumn;
  const playerWidth = (right - playersFrom) / 6;
  const out = match.players.map((team) =>
    team.map((player) => timesOut(player, starts, match.tick_seconds, design.deadMinimumMs)),
  );

  /** 1 while the player is dead, 0 while alive, fading in between. */
  function deadness(times, elapsed) {
    const fade = design.deadFadeMs;
    const shades = times.map(
      ([from, to]) => ramp(elapsed, from, from + fade) * (1 - ramp(elapsed, to - fade, to)),
    );
    return Math.max(0, ...shades);
  }

  /**
   * Both line-ups with their kills, deaths, assists and souls so far. The dead go dark until they are
   * back. While the swing is explained, those who had no part in it step back instead.
   */
  function drawPlayers(now, elapsed, focus, fight) {
    // [kills, deaths] in the fight or swing being explained, and whether the player was in it.
    const partOf = ({ hero, swing_kills: kills, swing_deaths: deaths }) =>
      fight
        ? { killed: fight.kills[hero] ?? 0, died: fight.deaths[hero] ?? 0, involved: fight.there.includes(hero) }
        : { killed: kills, died: deaths, involved: kills + deaths > 0 };
    const { iconSize: size, iconBadgeSize: badge, playerTextSize: text } = design;
    match.players.forEach((players, team) => {
      players.forEach((player, i) => {
        const [from, top] = [playersFrom + i * playerWidth, rows[team]];
        const { kills, deaths, assists, souls } = playerAt(player, now * match.tick_seconds);
        const alive = 1 - deadness(out[team][i], elapsed) * (1 - design.iconDead);
        const { killed, died, involved } = partOf(player);
        const explained = involved ? 1 : design.iconUninvolved;
        context.globalAlpha = alive + (explained - alive) * focus;
        const icon = icons.get(player.hero);
        if (icon) context.drawImage(icon, from, top, size, size);
        if (player.hero === me) {
          context.strokeStyle = design.evenMatch;
          context.lineWidth = 3;
          context.strokeRect(from - 3, top - 3, size + 6, size + 6);
        }

        const beside = from + size + 12;
        context.textAlign = "left";
        context.textBaseline = "middle";
        context.font = `bold ${text}px ${design.font}`;
        context.fillStyle = design.evenMatch;
        context.fillText(`${kills}/${deaths}/${assists}`, beside, top + size * 0.3);
        context.font = `${text}px ${design.font}`;
        context.fillStyle = teams[team];
        context.fillText(`${Math.round(souls / 1000)}k`, beside, top + size * 0.72);

        if (focus <= 0) return;
        context.globalAlpha = focus;
        const low = top + size - badge / 2;
        if (killed > 0) drawBadge(from + size - badge / 2, low, killed, teams[team]);
        if (died > 0) drawBadge(from + badge / 2, low, "✕", design.death);
      });
    });
  }

  /** Each team's name sits at the edge where that team wins. */
  function drawTeams(chance) {
    context.globalAlpha = 1;
    context.textAlign = "left";
    context.textBaseline = "middle";
    const first = Math.round(chance * 100); // rounded once, so that the two add up to 100
    [first, 100 - first].forEach((share, team) => {
      context.fillStyle = teams[team];
      const room = design.teamColumn - 20; // longer names are squeezed to fit
      context.font = `${design.teamNameSize}px ${design.font}`;
      const [name, odds] = [rows[team] + design.iconSize * 0.22, rows[team] + design.iconSize * 0.7];
      context.fillText(names[team], design.marginSide, name, room);
      context.font = `${design.teamChanceSize}px ${design.titleFont}`;
      const number = `${share}%`;
      context.fillText(number, design.marginSide, odds, room);
      const after = design.marginSide + context.measureText(number).width + 10;
      context.font = `${design.playerTextSize}px ${design.font}`;
      context.fillText("to win", after, odds + design.teamChanceSize * 0.14);
    });
  }

  /** The sign of a verdict: up, level or down, as in base.css. A diamond for a fight without one. */
  function sign(tone, cx, cy, r) {
    const shapes = {
      good: [[0, -r], [r, r * 0.8], [-r, r * 0.8]],
      close: [[-r, -r * 0.4], [r, -r * 0.4], [r, r * 0.4], [-r, r * 0.4]],
      bad: [[-r, -r * 0.8], [r, -r * 0.8], [0, r]],
    };
    if (!shapes[tone]) return diamond(context, cx, cy, r);
    context.beginPath();
    for (const [dx, dy] of shapes[tone]) context.lineTo(cx + dx, cy + dy);
    context.closePath();
  }

  /** Every fight under the match: its verdict's sign and color, filled if the player was there. */
  function drawFightMarks(current, focus) {
    context.lineWidth = 3;
    stories.forEach(({ fight }, i) => {
      context.fillStyle = context.strokeStyle = design[verdict(fight).tone];
      context.globalAlpha = i === current ? 1 : 1 - focus * (1 - design.axisWhileExplaining);
      sign(rate(fight), x(fight.contact_s / match.tick_seconds), axisLine, i === current ? 15 : 10);
      if (fight.there.includes(me)) context.fill();
      else context.stroke();
    });
  }

  function drawFrame(wall) {
    const elapsed = withPauses(wall, plan, design.pauseRampMs);
    const focuses = plan.map(
      ({ shown, leave }) => ramp(wall, shown - 300, shown) * (1 - ramp(wall, leave - 400, leave)),
    );
    const focus = Math.max(0, ...focuses);
    const onSwing = swing ? focuses[mainAt] : 0;
    const ended = ramp(wall, finish, finish + design.disappearMs);
    const now = positionAt(elapsed, starts);
    context.globalAlpha = 1;
    context.fillStyle = design.background;
    context.fillRect(0, 0, WIDTH, design.height);

    drawSwing(Math.max(onSwing, ended));
    context.lineJoin = context.lineCap = "round";
    context.lineWidth = design.futureLineWidth;
    for (const life of lives) drawFuture(life, now, elapsed, 1 - focus * design.pauseDim);

    context.globalAlpha = 1;
    context.strokeStyle = realColor;
    context.lineWidth = design.realLineWidth;
    context.beginPath();
    for (let tick = 0; tick < now; tick++) context.lineTo(x(tick), y(real[tick]));
    context.lineTo(x(now), y(valueAt(real, now)));
    context.stroke();

    if (fights) stories.forEach((story, i) => plan[i].leave > wall && drawForks(story, plan[i], wall, 0));
    if (swing) stories.slice(0, mainAt + 1).forEach((story, i) => drawForks(story, plan[i], wall, ended * 0.5));
    if (last) {
      const { shown } = plan.at(-1);
      const drawn = ended > 0 ? 1 : ramp(wall, shown, shown + design.routeDrawMs);
      drawRoute(drawn, Math.max(focuses.at(-1), ended * 0.5));
    }
    const live = liveness(wall);
    drawKeptOdds(wall, focuses);
    drawClock(now, Math.max(focus, live, ended));
    drawAxis(now, Math.max(focus, live));
    stories.forEach((story, i) => drawSteps(story, plan[i], wall));
    if (live > 0) drawCaption(live, before.live.title, before.live.text, teams[before.team], beside);
    if (stories.length) {
      const closing = fights ? summary(fights, me) : stories.map((story) => story.verdict).filter(Boolean).join(" ");
      drawCaption(ended, closing, "", design.evenMatch);
    }
    // While the map plays a fight the match line stands still, but the odds follow the fight.
    const telling = playedLast(wall);
    const ahead = fights && telling
      ? chanceTick(fights[telling.scene], shownSecond(wall), match.tick_seconds, match.chance.length - 1)
      : 0;
    drawTeams(valueAt(match.chance, Math.max(now, ahead))); // unsmoothed, so it agrees with the captions
    const current = fights ? focuses.findIndex((one) => one > 0) : -1;
    if (fights) drawFightMarks(current, focus);
    drawPlayers(now, elapsed, fights ? focus : swing ? Math.max(onSwing, ended) : 0, fights?.[Math.max(current, 0)]);
    drawMap(shownSecond(wall), openness(wall), ended, playedLast(wall)?.scene ?? 0);
  }

  const end = finish + design.disappearMs;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const position = (event) => (event.offsetX / canvas.clientWidth) * WIDTH;
  const list = fights && listFights(stories, plan);
  const why = fights?.length && tested && !params.has("obs") ? explainOdds(stories, plan, tested) : null;
  // The button stands beside the odds in the picture, whatever size the picture has.
  const info = document.querySelector("#info");
  info.style.left = `${((design.marginSide + design.oddsWidth) / WIDTH) * 100}%`;
  info.style.top = `${((captionTitle - 4) / design.height) * 100}%`;
  const follow = (wall) => {
    list?.follow(wall);
    why?.follow(wall);
  };
  const asked = fights && params.has("fight") ? plan[Number(params.get("fight"))]?.shown : undefined;
  const controls = attachControls({
    canvas,
    end,
    draw: drawFrame,
    from: asked !== undefined ? asked : params.get("at") === null ? (still ? end : 0) : Math.min(Number(params.get("at")), end),
    paused: params.get("at") !== null || (still && asked === undefined),
    broadcast: params.has("obs"),
    moved: follow,
    stops: fights ? [] : [
      ...stories.map(({ name }, i) => ({ name, wall: plan[i].shown + 400 })),
      ...(approach ? [{ name: "The fight", wall: approach.from + design.mapFadeMs }] : []),
    ].sort((a, b) => a.wall - b.wall),
    describe: (wall) => `${clockText(shownSecond(wall))} / ${clockText(match.duration_s)}`,
    // The match only fills part of the width, so a click past its end goes to the end.
    seek: (event) => {
      const share = (position(event) - design.marginSide) / (right - design.marginSide);
      const tick = Math.min(Math.max(share * ticks, 0), starts.length - 1);
      return wallAt(valueAt(starts, tick), plan, design.pauseRampMs);
    },
  });
  follow(asked ?? Number(params.get("at") ?? 0));
  why?.onAsk(() => controls?.play(false));
  list?.onPick((at) => {
    controls?.go(at);
    controls?.play(true);
    canvas.scrollIntoView({ block: "nearest" });
  });
}

document.documentElement.classList.toggle("obs", params.has("obs"));
if (/^\d+$/.test(params.get("from") ?? "")) {
  Object.assign(document.querySelector("#back"), { href: `player.html?id=${params.get("from")}`, hidden: false });
}

try {
  const id = params.get("match");
  if (!/^\d+$/.test(id ?? "")) throw new Trouble("Which match?", "The address does not say which match to show.");
  const [match, design, items, tested, risk] = await Promise.all([
    load(`../data/processed/${me === null ? `match-${id}` : `played/${id}`}.json`, new Trouble("No page for this match yet", "Pages are made one by one for now. You can look at the matches that are ready.")),
    load("design.json"),
    load("../data/processed/items.json"),
    load("../data/processed/fights.json").catch(() => null), // only explains the odds
    load("../data/processed/risk.json").catch(() => null), // and this the risk
  ]);
  if (match.schema_version !== (me === null ? 15 : 7)) throw new Trouble("This match needs an update", "It was made with an older version of the site. It will work again when it has been remade.");
  const seen = me === null ? match : fromSideOf(match, me);
  if (!seen) throw new Trouble("Not in this match", "The hero in the address did not play this match.");
  nameMatch(seen, me, names);
  if (me !== null) {
    const modes = document.querySelector("#modes");
    modes.querySelector("a").href = `watch.html?${new URLSearchParams([...params].filter(([key]) => ["match", "me", "from"].includes(key)))}`;
    modes.hidden = false;
  }
  // A canvas does not wait for its fonts.
  await Promise.all([`24px ${design.font}`, `bold 24px ${design.font}`, `40px ${design.titleFont}`].map((font) => document.fonts.load(font)));
  const [icons, outlines] = [await loadIcons(match), await loadMap()];
  document.querySelector("main").removeAttribute("aria-busy");
  start(document.querySelector("canvas"), seen, design, icons, outlines, await loadThings(match), items, tested);
  if (!params.has("obs")) {
    explainThings(seen, items);
    const asked = (name) => (params.has(name) ? Number(params.get(name)) : null);
    const own = { me, icons, outlines, design: { ...design, ...design.own } };
    if (me !== null) {
      showPartings(seen, { ...own, opened: asked("parting") });
      showDeaths(seen, { ...own, opened: asked("death"), tested: risk });
    }
  }
} catch (error) {
  document.querySelector("main").hidden = true;
  const from = params.get("from");
  showTrouble(document.querySelector("[role=alert]"), error, /^\d+$/.test(from ?? "") ? { href: `player.html?id=${from}`, text: "All matches of this player" } : { href: "./#shows", text: "See tournament matches" });
}
