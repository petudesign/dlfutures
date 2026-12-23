# Deadlock Futures

[![Tests](https://github.com/petudesign/dlfutures/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/petudesign/dlfutures/actions/workflows/tests.yml)

Match analysis for [Deadlock](https://store.steampowered.com/app/1422450/Deadlock/), Valve's 6v6
MOBA shooter. Deadlock Futures estimates a team's odds at every point of a match and shows players where
their matches turned, which fights were worth taking, and how their play compares with others of
the same rank.

![The match timeline: the odds of winning over a tournament match, with both line-ups](docs/images/match.png)

## What it does

- **Match timeline.** The odds of winning through the match, the moment that swung it most, and what
  a won, lost or avoided fight would have meant there.
- **Fight odds.** Each team's chance of winning a fight, judged from the second it began, with the
  contribution of every factor.
- **Death review.** The risk of dying in the seconds before each death, what raised it, and, when a
  replay is available, which enemies were missing from the team's map.
- **Player report.** The last 100 matches against players of the same rank on the same heroes. Every
  difference states how certain it is.
- **Full match playback.** All 12 players on the map with live odds and items. A local video clip can
  be synchronised with it.

## How it works

| Model | Question | Method |
|---|---|---|
| Match odds | Who wins from here? | Gradient-boosted trees on kills, objectives, mid bosses, time and heroes |
| Simulator | What else could have happened? | Plays the match forward in 30-second steps, sampling each event from a learned distribution |
| Fight odds | Who wins this fight? | Logistic regression on numbers, health, items, reinforcements and match state |
| Death risk | Will this player die within 10 seconds? | Gradient-boosted trees on positions, health and combat state |

The features, training and limitations of each model are described in
[How it works](docs/how-it-works.md).

## Results

All figures come from matches played after those used for training. The Brier score is the mean
squared error of a probability, so lower is better.

| Model | Test data | Brier score | Reference |
|---|---|---|---|
| Match odds | 70,381 moments, 12,665 matches | **0.186** | 0.212, kill lead only |
| Fight odds | 5,644 fights, 1,200 matches | **0.175** | 0.250, always 50% |
| Death risk | 1,200 matches | **0.0242** | 0.0353, always the average |

Fight odds are well calibrated in public matches:

| Predicted for the favourite | 55% | 65% | 75% | 85% | 93% |
|---|---|---|---|---|---|
| Actually won | 55% | 65% | 78% | 86% | 94% |

In 639 tournament matches, which were never used for training, favourites won 3 to 6 percentage
points more often than predicted: the model is somewhat too cautious at that level.

## Limitations

- The odds do not know which abilities were ready, what a team had planned, or what a player saw.
- The match and fight models learned from high-ranked matches. They are less tested at lower ranks.
- Comparisons describe differences between players. They do not prove what caused a win or a loss.
- Reports are built from the command line. There is no hosted service or automatic update yet.

## Run it locally

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/) and, for the front-end tests, Node.js.

```bash
git clone https://github.com/petudesign/dlfutures.git
cd dlfutures
uv sync
uv run futures fetch                 # public match data
uv run futures train                 # match odds and simulator
uv run futures fights                # fight odds
uv run futures risk                  # death risk
uv run futures peers                 # what is usual at each rank
uv run futures measure               # test the odds in tournament matches
uv run futures player <account_id>   # report and match timelines of one player
uv run futures serve                 # http://localhost:8123
```

The first run downloads several thousand match recordings, about 2 GB. The public API limits how
fast they can be fetched. A player's match history has to be public.

```bash
uv run pytest
uv run ruff check .
cd web && npm test
```

## Structure

| Path | Contents |
|---|---|
| `src/futures/` | Data collection, models, evaluation and JSON export |
| `web/` | The site: HTML, CSS and JavaScript, without a framework or build step |
| `tests/`, `web/*.test.js` | Tests |
| `docs/how-it-works.md` | Technical description of the models |
| `docs/case-study/` | Decisions and experiments, including the ones that failed (in Finnish) |

Python writes versioned JSON files and the site only reads them, so it can be hosted as static files.

## Development

Built by directing AI coding agents (Claude Code). Product decisions, experiments and mistakes are
recorded in the case study.

## Data and credits

Match data comes from [deadlock-api.com](https://deadlock-api.com), and the list of tournament
matches from [dlns-stats.co.uk](https://dlns-stats.co.uk). Deadlock and its art belong to Valve. This
project is not affiliated with Valve, and the repository contains no match data or game assets apart
from screenshots.
