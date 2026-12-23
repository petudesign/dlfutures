// The front page: find a player, open a ready one, or watch a match from the show.
import { DATA, attachSearch, chanceLine, make, nameplate, panel, readyPlayers, recordOf, reveal, icon } from "./page.js";
import { showOpening } from "./opening.js";
import { cardTexts } from "./report.js";
import { clockText } from "./timeline.js";
import { VERDICTS } from "./verdicts.js";

const SHOWS = [
  { match: 152324662, teams: ["Auskr", "Team Focus"] },
  { match: 151622057, teams: ["Yfp", "Cloud9"] },
];
const percent = (share) => `${Math.round(share * 100)}%`;


// Made-up odds that show what sets the verdicts apart.
const EXAMPLES = [
  { tone: "good", odds: 0.72, needed: 0.55, text: "The odds were clearly better than the risk needed. Take it again, even if you lost." },
  { tone: "close", odds: 0.52, needed: 0.55, text: "The odds were about what the risk needed. It could go either way." },
  { tone: "bad", odds: 0.31, needed: 0.55, text: "The odds were clearly worse than the risk needed. Even a win does not make it a good bet." },
];

function verdictSign({ tone, odds, needed, text }) {
  const bar = make("div", { className: "bar" }, make("i"), make("b"));
  bar.style.setProperty("--odds", percent(odds));
  bar.style.setProperty("--needed", percent(needed));
  bar.setAttribute("aria-hidden", "true");
  return make("li", { className: tone },
    make("h3", {}, make("i", { className: `sign-of ${tone}` }), VERDICTS[tone]), bar,
    make("p", { className: "soft", textContent: `Example: odds ${percent(odds)}, needed ${percent(needed)}` }),
    make("p", { textContent: text }));
}

function playerRow(player) {
  const { account_id: id, name, avatar, rank, matches, won, heroes } = player;
  return make("li", {}, make("a", { href: `player.html?id=${id}` },
    avatar ? make("img", { className: "avatar", src: `${DATA}/players/${id}.jpg`, alt: "" }) : make("span", { className: "avatar" }),
    make("strong", { textContent: name }),
    make("span", { className: "rank" },
      ...(rank ? [make("img", { src: `${DATA}/ranks/${rank.badge}.webp`, alt: "" }), rank.name] : [make("span", { className: "soft", textContent: "No rank" })])),
    make("span", { className: "record" }, recordOf(won, matches - won)),
    make("span", { className: "heroes lineup" }, ...heroes.map((hero) => make("span", {}, panel(hero), nameplate(hero)))),
    make("span", { className: "insights" }, ...cardTexts(player).map(({ title, icon: sign, tone, text }) =>
      make("span", {}, icon(sign), make("b", { className: tone }, ...(tone ? [make("i", { className: `sign-of ${tone}` })] : []), title), make("span", { textContent: text }))))));
}

async function loadMatch({ match }) {
  const response = await fetch(`${DATA}/match-${match}.json`);
  return response.ok ? response.json() : null;
}

function showRow({ match, teams }, told) {
  if (!told) return null;
  const { chance, swing, duration_s: length, winner } = told;
  const own = winner === 0 ? chance : chance.map((one) => 1 - one);
  const turn = swing && { start_tick: swing.start_tick, end_tick: swing.end_tick };
  const query = new URLSearchParams({ match, team0: teams[0], team1: teams[1] });
  const text = turn
    ? `${teams[winner]} went from ${percent(own[turn.start_tick])} to ${percent(own[turn.end_tick])} in two minutes and won at ${clockText(length)}.`
    : `${teams[winner]} won at ${clockText(length)}.`;
  return make("li", {}, make("a", { href: `match.html?${query}` },
    make("h3", { textContent: `${teams[0]} against ${teams[1]}` }), chanceLine({ chance: own, turn, won: true }), make("p", { textContent: text })));
}

/** Fills a list and shows its section, unless there is nothing to show. */
function fill(selector, rows) {
  if (!rows.length) return;
  const section = document.querySelector(selector);
  section.querySelector("ul").append(...rows);
  section.hidden = false;
}

/** How often the favourite won, by the odds it was given: rows of [odds, public, tournaments]. */
function trustRows(open, tournament) {
  return open.map(([said, happened]) => {
    const same = tournament.find(([other]) => Math.abs(other - said) < 0.05);
    return [percent(said), percent(happened), same ? percent(same[1]) : "–"];
  });
}

async function showTrust() {
  const load = async (name) => (await fetch(`${DATA}/${name}.json`)).json();
  const [fights, { public: open, followed, tournament }] = await Promise.all([load("fights"), load("measured")]);
  const count = (n) => n.toLocaleString("en-US");
  const counts = document.querySelector("#counts");
  counts.append("Built on ", make("b", { textContent: count(open) }), " public matches and tested in ", make("b", { textContent: count(tournament.matches) }), " from tournaments.");
  counts.classList.add("arrived");
  document.querySelector("#trust tbody").append(...trustRows(fights.favourite_said_happened_n, tournament.fight.held).map(([odds, ...won]) =>
    make("tr", {}, make("th", { textContent: odds }), ...won.map((textContent) => make("td", { textContent })))));
  document.querySelector("#trust .note").textContent = `${count(fights.test_fights)} team fights from ${count(fights.test_matches)} public matches the model had not learned from, and ${count(tournament.fight.cases)} from ${count(tournament.fight.matches)} tournament matches. It never learned from a tournament. Its favourites win there a little more often than it says.`;
  document.querySelector("#sources").textContent = `${count(open)} public matches, most of them from high ranks. In ${count(followed)} of them every player was followed second by second, from all ranks. The odds were also tested in ${count(tournament.matches)} tournament matches from Deadlock Night Shift.`;
  document.querySelector("#trust").hidden = false;
}

attachSearch();
const trust = showTrust().catch((error) => console.info("No numbers on how the odds held:", error));
const shows = Promise.all(SHOWS.map(loadMatch));
const design = fetch("design.json").then((response) => response.json());
Promise.all([shows, design]).then(([[first], colors]) => first && showOpening(document.querySelector("#fork"), first, colors));
document.querySelector("#verdicts ul").append(...EXAMPLES.map(verdictSign));
reveal(document.querySelectorAll("#verdicts > .page, #verdicts li, #ready, #shows > .page, #trust > .page, #faq"));
const players = await readyPlayers();
fill("#ready", players.map(playerRow));
const matches = await shows;
fill("#shows", SHOWS.map((show, i) => showRow(show, matches[i])).filter(Boolean));
await trust;
// The browser looked for the section before there was one.
if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: "instant" });
