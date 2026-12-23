// The page of any player: player.html?id=<account id>, made by `futures player <account id>`.
import { DATA, Trouble, accountId, attachSearch, chanceLine, forkPicture, icon, make, nameplate, panel, portrait, recordOf, showTrouble, styleWeb, turnMap } from "./page.js";
import {
  ICONS, basisText, bossRows, byDay, dayText, deathLink, partingLink, entriesText, facts, fightRows, fightsText, findingText, forkEnds, formatRate, formText, gapText, histogram, poolText, resultsText, spanText, styleText, timelineLink, trendsText, turnsText, turnText,
} from "./report.js";
import { deathText, kindsOf, KINDS } from "./deaths.js";
import { partingText, partingsText } from "./partings.js";
import { clockText } from "./timeline.js";

const SCHEMA = 18;
const ROW_TONES = ["bad", "", "good"]; // behind, level and ahead
const FIRST = 10; // matches to show before asking for more
const LATEST = 3; // matches at the top of the page
const find = (selector) => document.querySelector(selector);
const share = (value) => `${(value * 100).toFixed(2)}%`;

const GROUPS = [
  ["lane", "Lane"],
  ["fights", "Fights"],
  ["output", "Output in 10 minutes"],
];

/** One line of a scoreboard: the words, and the player's way from the rank's average. */
function boardRow(line, rank, name, pool) {
  const { size, sure } = gapText(line);
  const basis = basisText(line, pool);
  return make("li", {},
    make("div", {}, make("h4", {}, icon(ICONS[line.key]), line.label), ...(line.explained ? [make("small", { textContent: line.explained })] : [])),
    make("div", { className: "value" }, make("b", { className: `number ${line.tone}`, textContent: formatRate(line.player, line) }),
      make("small", { textContent: `${rank} ${formatRate(line.rank, line)}, everyone ${formatRate(line.everyone, line)}` })),
    forkPicture(forkEnds(line), { player: name, rank, everyone: "Everyone" }, line.tone),
    make("div", { className: "gap" }, make("b", { className: line.tone, textContent: size }), make("small", { textContent: sure }), ...(basis ? [make("small", { textContent: basis })] : [])));
}

/** How fights at low odds began. Nothing here is judged: coming to help is not a mistake. */
function entriesTable(board, rank) {
  const told = entriesText(board);
  if (!told) return [];
  const row = (tag, cells) => make("tr", {}, ...cells.map((textContent, i) => make(i ? tag : "th", { textContent })));
  return [make("div", { id: "entries" },
    make("p", { textContent: told.title }),
    make("table", {}, make("thead", {}, row("th", ["Share of all team fights", "Player", `${rank} average`])),
      make("tbody", {}, ...told.rows.map((cells) => row("td", cells)))),
    make("p", { className: "note", textContent: "Told from how players moved in the 15 seconds before. What they meant to do is not known." }))];
}

/** What the time went to, as a web and in numbers. It is no verdict, so nothing is colored. */
function showStyle({ pool, styles, style_links: links, boards, compared_with: { name } }, picked) {
  const key = picked?.hero ?? "all";
  const told = styleText(styles[key], boards[key], links, name, pool);
  find("#style h2").textContent = picked ? `Play style on ${picked.name}` : "Play style";
  find("#style-basis").textContent = told
    ? `The dashed ring is the average of ${name} players on the same hero${picked ? "" : "es"}.`
    : "At least 8 matches are needed to tell.";
  find("#style details").hidden = !told;
  find("#style-picture").replaceChildren(...(told ? [
    styleWeb(told.axes),
    make("div", {},
      make("ul", {}, ...told.axes.map((axis) => make("li", {},
        make("b", {}, icon(ICONS[axis.key]), axis.name), make("span", { textContent: axis.value }), make("small", { textContent: `${name} ${axis.usual}` }),
        make("span", { className: axis.differs ? "" : "soft", textContent: axis.size }), make("small", { textContent: axis.sure }), ...(axis.basis ? [make("small", { className: "basis", textContent: axis.basis })] : [])))),
      ...told.texts.map((textContent) => make("p", { textContent })))] : []));
}

function showBoard({ name: player, pool, boards, compared_with: { name, own, old }, matches }, picked) {
  const board = boards[picked?.hero ?? "all"];
  find("#form").hidden = Boolean(picked); // it is about all heroes together
  find("#compare h2").textContent = picked ? `${picked.name} against other ${name} players` : `Against other ${name} players`;
  const why = own ? "" : ` No rank, so ${name}, the usual one in their matches, is used.`;
  const then = old ? " The averages were corrected for the age of the matches." : "";
  find("#against").textContent = board
    ? `On the same hero${picked ? "" : "es"}. Up is better than the ${name} average and down is worse. The thin lines show how much could be luck.${why}${then}`
    : `${picked.matches} of these ${matches.length} matches were on ${picked.name}. At least 8 are needed to compare.`;
  find("#compare details").hidden = !board;
  find("#boards").replaceChildren(...(board ? GROUPS : []).map(([group, title]) =>
    make("section", {}, make("h3", { textContent: title }),
      make("ul", {}, ...board.filter((line) => line.group === group).map((line) => boardRow(line, name, player, pool))),
      ...(group === "fights" ? entriesTable(board, name) : []))));
}

/** Every card has the same shape: a picture or an icon, then the words. A hero's card leads to it. */
function findingRow({ hero, icon: sign, title, tone = "", evidence, tip }, pick) {
  const heading = make("h3", { className: tone });
  const row = make("li", {},
    hero === null ? icon(sign) : portrait(hero),
    make("div", {}, heading, make("p", { className: "soft", textContent: evidence }), ...(tip ? [make("p", { textContent: tip })] : [])));
  if (hero === null) heading.textContent = title;
  else {
    const button = make("button", { type: "button", textContent: title, title: "Show only this hero" });
    button.addEventListener("click", () => pick(hero));
    heading.append(button);
    row.append(icon("next"));
  }
  return row;
}

function showFindings(report, pick) {
  for (const tone of ["bad", "good"]) {
    const rows = report.findings[tone].map((one) => findingRow(findingText(one, report, tone), pick));
    find(`#${tone}`).append(...(rows.length ? rows : [make("li", { className: "soft", textContent: "Nothing sure yet." })]));
  }
  const { basis, changes } = trendsText(report);
  find("#lately p").textContent = basis;
  find("#lately ul").append(...changes.map((change) => findingRow({ hero: null, tip: "", ...change })));
}

function turnBars(minutes) {
  const bins = histogram(minutes);
  const most = Math.max(...bins.map(({ count }) => count));
  return bins.map(({ from, count }) => {
    const bar = make("i");
    bar.style.height = `${(count / most) * 120}px`;
    return make("li", { title: `${from}–${from + 5} min: ${count}` },
      make("span", { textContent: count || "" }), bar, make("small", { textContent: from }));
  });
}

function dayRecord(matches, day) {
  const own = byDay(matches).find(([one]) => one === day)[1];
  const won = own.filter((match) => match.won).length;
  return recordOf(won, own.length - won);
}

function matchRow(match, id, longest) {
  const { won, kills, deaths, assists } = match;
  const { change, events, tone } = turnText(match);
  return make("li", {}, make("a", { href: timelineLink(match, id) },
    portrait(match.hero), nameplate(match.hero, match.hero_name),
    make("div", {},
      make("b", { className: won ? "good" : "bad", textContent: won ? "Won" : "Lost" }), ` in ${clockText(match.duration_s)}`,
      make("small", { textContent: `${kills}/${deaths}/${assists}` }), make("small", { textContent: fightsText(match) })),
    chanceLine(match, longest),
    make("div", { className: "turn" }, make("b", { className: tone, textContent: change }), make("small", { textContent: events }))));
}

/** The way into a match, already at the top: the list of all of them is far down the page. */
function latestCard(match, id, longest, outlines) {
  const { won, hero, hero_name: name, duration_s: length } = match;
  const { change, tone } = turnText(match);
  const picture = make("img", { src: `${DATA}/heroes/${hero}-bust.webp`, alt: "", width: 280, height: 289 });
  return make("li", {}, make("a", { className: "plate", href: timelineLink(match, id) },
    turnMap(match, outlines), picture,
    make("div", {}, make("b", { className: won ? "good" : "bad", textContent: won ? "Won" : "Lost" }), ` as ${name}`,
      make("small", { textContent: `In ${clockText(length)}` })),
    icon("next"),
    chanceLine(match, longest),
    make("small", {}, match.turn ? "Turned " : "", make("span", { className: tone, textContent: change }))));
}

function showLatest({ matches, account_id: id, tick_seconds }, outlines) {
  const some = matches.slice(0, LATEST);
  const longest = Math.max(...some.map(({ chance }) => chance.length)) - 1;
  find("#latest > a").textContent = `All ${matches.length} matches`;
  find("#latest ul").replaceChildren(...some.map((match) => latestCard({ ...match, tick_seconds }, id, longest, outlines)));
}

function showProfile({ account_id: id, name, avatar, rank, matches, form, compared_with: rankUsed, updated_at: updated }, heroes) {
  const won = matches.filter((match) => match.won).length;
  document.title = `${name} · Deadlock Futures`;
  find("h1").textContent = name;
  find("#record").replaceChildren(recordOf(won, matches.length - won), ` in the last ${matches.length} matches`);
  find("#span").textContent = spanText(matches, updated);
  if (avatar) Object.assign(find("#avatar"), { src: `${DATA}/players/${id}.jpg`, hidden: false });
  if (rank) {
    find("#rank").hidden = false;
    find("#rank img").src = `${DATA}/ranks/${rank.badge}.webp`;
    find("#rank span").textContent = rank.name;
  }
  const { title, value, text, proof, tone } = formText(form, rankUsed);
  find("#form h3").replaceChildren(`${title} `, make("span", { className: tone, textContent: value }));
  find("#guess").textContent = text;
  find("#form .note").textContent = proof;
  find("#standing").hidden = !form;
  if (form) {
    find("#standing i").style.left = share(form.range[0]);
    find("#standing i").style.width = share(form.range[1] - form.range[0]);
    Object.assign(find("#standing b").style, { left: share(form.standing) });
    find("#standing").className = tone;
  }
  const backdrop = new URL(`${DATA}/heroes/${heroes[0].hero}-back.webp`, location.href);
  find("#overview").style.setProperty("--backdrop", `url("${backdrop}")`);
}

/** "At 14:20 as Paige, 21 December, match lost". */
function whenText(second, match) {
  const day = new Date(match.start_time * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "long" });
  return `At ${clockText(second)} as ${match.hero_name}, ${day}, match ${match.won ? "won" : "lost"}`;
}

function deathRow(death, match, id) {
  const { title, around, after, warning } = deathText(death);
  return make("li", {}, make("a", { href: deathLink(death, id) },
    portrait(death.killer ?? death.hero, death.killer_name ?? match.hero_name),
    make("div", {}, make("b", { textContent: title }), make("small", { textContent: whenText(death.second, match) })),
    make("span", {}, around, make("small", { textContent: warning })), make("span", { textContent: after })));
}

/** The list of deaths. Returns a function that shows only those on one hero, or all for null. */
function showDeathList({ deaths: { own, others }, matches, account_id: id }) {
  const byId = new Map(matches.map((match) => [match.match_id, match]));
  const chosen = { hero: null, kind: null, all: false };
  const kinds = find("#kinds");

  function list() {
    const onHero = own.filter(({ hero }) => chosen.hero === null || hero === chosen.hero);
    const picked = chosen.kind ? onHero.filter(KINDS[chosen.kind].holds) : onHero;
    const early = chosen.kind === "warned";
    if (early) picked.sort((one, other) => other.lead - one.lead); // the most time to act first
    const shown = chosen.all ? picked : picked.slice(0, FIRST);
    const filter = (key, name, times, text) => {
      const button = make("button", { type: "button" }, make("b", { textContent: `${name}: ${times}` }), make("small", { textContent: text }));
      button.setAttribute("aria-pressed", chosen.kind === key);
      button.addEventListener("click", () => {
        Object.assign(chosen, { kind: key, all: false });
        list();
        kinds.querySelector("[aria-pressed=true]").focus();
      });
      return button;
    };
    const played = new Set(onHero.map(({ match_id: match }) => match)).size;
    kinds.replaceChildren(filter(null, "All", onHero.length, `in ${played} match${played === 1 ? "" : "es"}`),
      ...kindsOf(onHero, others).map(({ key, name, times, text }) => filter(key, name, times, text)));
    find("#death-list").replaceChildren(...shown.map((death) => deathRow(death, byId.get(death.match_id), id)));
    find("#deaths-shown").textContent = picked.length ? `Showing ${shown.length} of ${picked.length}, ${early ? "the earliest warning" : "the newest match"} first` : "No deaths like that.";
    find("#more-deaths").hidden = shown.length === picked.length;
    find("#more-deaths").textContent = `Show all ${picked.length}`;
  }
  find("#more-deaths").addEventListener("click", () => {
    chosen.all = true;
    list();
  });
  return (hero) => {
    Object.assign(chosen, { hero, all: false });
    list();
  };
}

/** The list of partings. Returns a function like that of showDeathList. */
function showPartingList({ partings, boards, matches, account_id: id, compared_with: { name: rank } }) {
  const byId = new Map(matches.map((match) => [match.match_id, match]));
  let [picked, all] = [partings, false];
  function row(parting) {
    const match = byId.get(parting.match_id);
    const { title, who, after } = partingText(parting);
    return make("li", {}, make("a", { href: partingLink(parting, id) },
      portrait(parting.mate, parting.mate_name),
      make("div", {}, make("b", { textContent: title }), make("small", { textContent: whenText(parting.second, match) })),
      make("span", { textContent: who }), make("span", { textContent: after })));
  }
  function list() {
    const shown = all ? picked : picked.slice(0, FIRST);
    find("#parting-list").replaceChildren(...shown.map(row));
    find("#more-partings").hidden = shown.length === picked.length;
    find("#more-partings").textContent = `Show all ${picked.length}`;
  }
  find("#more-partings").addEventListener("click", () => {
    all = true;
    list();
  });
  return (hero) => {
    [picked, all] = [partings.filter((one) => hero === null || one.hero === hero), false];
    find("#partings").textContent = partingsText(picked, boards[hero ?? "all"]?.find(({ key }) => key === "parted"), rank);
    list();
  };
}

/** The hero cards and the match list. Picking a hero changes the comparison too. */
function showMatches(report, heroes) {
  const { matches, account_id: id, tick_seconds } = report;
  const longest = Math.max(...matches.map(({ chance }) => chance.length)) - 1;
  const chosen = { hero: null, result: "all", all: false };
  const pickDeaths = showDeathList(report);
  const pickPartings = showPartingList(report);

  function list() {
    const picked = matches.filter(({ hero, won }) =>
      (chosen.hero === null || hero === chosen.hero) && (chosen.result === "all" || won === (chosen.result === "won")));
    const shown = chosen.all ? picked : picked.slice(0, FIRST);
    find("#matches").replaceChildren(...byDay(shown).flatMap(([day, some]) => [
      make("h3", {}, dayText(day), dayRecord(picked, day)),
      make("ul", {}, ...some.map((match) => matchRow({ ...match, tick_seconds }, id, longest))),
    ]));
    find("#shown").textContent = picked.length ? `Showing ${shown.length} of ${picked.length}` : "No matches like that. Pick another hero or result.";
    find("#more").hidden = shown.length === picked.length;
    find("#more").textContent = `Show all ${picked.length}`;
  }

  const cards = heroes.map((one) => {
    const { label, tone, record, wins } = poolText(one);
    const button = make("button", { className: `hero ${one.label}`, type: "button" },
      panel(one.hero), make("strong", { className: tone, textContent: label }), nameplate(one.hero, one.name), recordOf(one.won, one.matches - one.won), make("small", { textContent: record }), make("small", { textContent: wins }));
    button.addEventListener("click", () => pick(chosen.hero === one.hero ? null : one.hero));
    return button;
  });
  function pick(hero) {
    chosen.hero = hero;
    cards.forEach((card, i) => card.setAttribute("aria-pressed", String(heroes[i].hero === hero)));
    const picked = heroes.find((one) => one.hero === hero);
    showBoard(report, picked);
    showStyle(report, picked);
    pickDeaths(hero);
    pickPartings(hero);
    list();
  }
  find("#heroes").className = "lineup";
  find("#heroes").append(...cards.map((card) => make("li", {}, card)));
  const results = [...document.querySelectorAll("#results-filter button")];
  for (const button of results) {
    button.addEventListener("click", () => {
      chosen.result = button.value;
      for (const one of results) one.setAttribute("aria-pressed", String(one === button));
      list();
    });
  }
  find("#more").addEventListener("click", () => {
    chosen.all = true;
    list();
  });
  pick(null);
  return pick;
}

/** Marks in the contents the section being read. */
function followContents() {
  const links = [...document.querySelectorAll("#contents li a")];
  const sections = links.map((link) => find(link.hash));
  const list = find("#contents ul");
  let clicked = false; // a clicked section stays marked, even if the page ends before it reaches the top
  function mark(current) {
    links.forEach((link, i) => {
      if (i === current) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    });
    ride();
  }
  /** Moves the rider of the zip line to the marked link. */
  function ride() {
    const { offsetLeft, offsetWidth } = list.querySelector("[aria-current]");
    list.style.setProperty("--ride", `${offsetLeft + offsetWidth / 2}px`);
    list.scrollLeft = offsetLeft - (list.clientWidth - offsetWidth) / 2;
  }
  function follow() {
    if (clicked) return;
    const atEnd = innerHeight + scrollY >= document.documentElement.scrollHeight - 2;
    const passed = sections.findLastIndex((section) => section.getBoundingClientRect().top <= 160);
    mark(atEnd ? links.length - 1 : Math.max(passed, 0));
  }
  links.forEach((link, i) => link.addEventListener("click", () => {
    clicked = true;
    mark(i);
  }));
  for (const moved of ["wheel", "touchmove", "keydown", "pointerdown"]) addEventListener(moved, () => { clicked = false; }, { passive: true });
  addEventListener("scroll", follow, { passive: true });
  follow();
  new ResizeObserver(ride).observe(list); // the links move when the logo comes into the bar
}

/** Once the overview is gone, the bar has the logo in its place, and a search. */
function attachBar() {
  const [bar, form, seek] = [find("#contents"), find("#quick"), find("#seek")];
  const input = form.querySelector("input");
  const sign = seek.querySelector(".icon");
  function search(open) {
    form.hidden = !open;
    find("#contents ul").hidden = open;
    seek.setAttribute("aria-expanded", open);
    seek.setAttribute("aria-label", open ? "Close the search" : "Find a player");
    sign.style.setProperty("--icon", `url(${DATA}/icons/${open ? "close" : "search"}.svg)`);
    if (open) input.focus({ preventScroll: true });
  }
  seek.addEventListener("click", () => search(form.hidden));
  form.addEventListener("keydown", ({ key }) => {
    if (key !== "Escape") return;
    search(false);
    seek.focus();
  });
  new IntersectionObserver(([{ isIntersecting }]) => {
    bar.classList.toggle("alone", !isIntersecting);
    if (isIntersecting && !form.hidden) search(false);
  }).observe(find("#overview"));
}

function fillTable(selector, rows) {
  find(`${selector} tbody`).append(...rows.map((cells, row) =>
    make("tr", {}, ...cells.map((textContent, i) => make(i ? "td" : "th", { textContent, className: i ? "" : ROW_TONES[row] })))));
}

/** A key number that leads to the section with more about it. */
function factCard({ label, value, text, tone, to, icon: sign, recent }) {
  const strip = recent ? [make("div", { className: "recent" }, ...recent.map((won) => make("i", { className: won ? "good" : "bad" })))] : [];
  strip[0]?.setAttribute("aria-hidden", "true");
  return make("li", {}, make("a", { href: to },
    make("h2", {}, icon(sign), label),
    make("p", { className: `number ${tone}`, textContent: value }), ...strip,
    make("small", { textContent: text })));
}

function show(report, outlines) {
  const heroes = report.pool;
  showProfile(report, heroes);
  showLatest(report, outlines);
  find("#facts").append(...facts(report).map(factCard));
  const pick = showMatches(report, heroes);
  showFindings(report, (hero) => {
    pick(hero);
    find("#compare").scrollIntoView();
  });
  find("#results").textContent = resultsText(report);
  fillTable("#odds", fightRows(report.fights));
  find("#turns").textContent = turnsText(report.turns);
  find("#minutes").append(...turnBars(report.turns.minutes));
  fillTable("#boss", bossRows(report.mid_boss));
  find("main").removeAttribute("aria-busy");
  followContents();
  attachBar();
}

async function open(id) {
  const response = await fetch(`${DATA}/players/${id}.json`, { cache: "no-cache" });
  if (response.status === 404) {
    console.info(`Make it with: uv run futures player ${id}`);
    throw new Trouble("No page for this player yet", "Pages are made one by one for now. You can look at the players that are ready.");
  }
  if (!response.ok) throw new Trouble("Could not open this player", `The server answered ${response.status}. Try again in a moment.`);
  const report = await response.json();
  if (report.schema_version !== SCHEMA) {
    console.info(`Make it again with: uv run futures player ${id}`);
    throw new Trouble("This page needs an update", "It was made with an older version of the site. It will work again when it has been remade.");
  }
  // Without the map its place on the cards stays empty, and everything else works.
  const map = await fetch(`${DATA}/map.json`).then((answer) => (answer.ok ? answer.json() : null)).catch(() => null);
  show(report, map?.outlines ?? []);
}

attachSearch();
const id = accountId(new URLSearchParams(location.search).get("id") ?? "");
const stop = (error) => {
  find("main").hidden = true;
  showTrouble(find("[role=alert]"), error);
};
if (id) open(id).catch(stop);
else stop(new Trouble("Which player?", "Type a name, an id or a profile link above, or pick a ready player."));
