# How it works

Deadlock Futures answers four separate questions with four models. They are kept apart because each needs
different data and can be tested on its own.

```mermaid
flowchart LR
  A[Public match data] --> B[Match odds]
  A --> C[Simulator]
  R[Match recordings] --> D[Fight odds]
  B --> D
  R --> E[Death risk]
  B --> J[JSON files]
  C --> J
  D --> J
  E --> J
  J --> W[Static site]
```

## Data

| Source | Contents | Used for |
|---|---|---|
| Public data dump | Kills, objectives, mid bosses and heroes of about 50,700 high-ranked matches | Match odds, simulator |
| Match recordings | Every player's position, health and combat state each second, with items and deaths | Fight odds, death risk, reports |
| Tournament recordings | 776 Deadlock Night Shift matches | Testing only |
| Server-side replay queries | Which enemies were on a team's map | Death review, when available |

Matches are always split whole and by time: a model learns from older matches and is tested on newer
ones. Two moments of the same match never end up on both sides.

## Match odds and simulator

A match is divided into 30-second steps. The state holds the time, kills, objectives, mid bosses,
kills of the last 90 seconds, time since the last mid boss, and the strength of the heroes.

**Hero strength** is what a hero adds to the odds when everything else is equal. It is fitted with
regularised logistic regression as a level and a linear change over time, which captures heroes that
are strong early or late.

**Match odds** come directly from a gradient-boosted classifier. Each state is judged from both sides
and averaged, so the two teams' odds always add up to 100%.

**The simulator** answers "what if". For each step it draws, in this order, both teams' kills,
both teams' objectives, the mid boss and the end of the match. Each draw is conditioned on the
previous ones. Repeating this to the end of the match gives a distribution of possible futures.

| Method, the same 400 test matches | Brier score | Log loss |
|---|---|---|
| Match odds | 0.184 | 0.540 |
| Simulator, 100 runs per moment | 0.190 | 0.555 |
| Kill lead only | 0.211 | 0.612 |

In all 12,665 test matches the match odds score 0.186, and the kill lead alone 0.212.

At the start of a match only the heroes are known. The odds are then usually between 37% and 63%,
and they held in the test matches: teams given 41% won 41%, and teams given 59% won 60%.

**When a match can end.** The learned chance of a match ending was too high in its first minutes,
where endings are very rare: 3.4% of simulated matches ended within 10 minutes, against 0.2% of real
ones. The chance is therefore corrected by how often real matches end at each time, and it is zero
where none has. The middle 80% of simulated matches now last 25 to 40 minutes, and real ones 25 to 39.

The simulator is slightly less accurate than the direct model. The site therefore shows the direct
odds, and uses the simulator only for alternative courses of a match.

## Fight odds

A fight is a group of at least three deaths, close to each other in time and place. The model looks
at the second when both teams began to fight and uses nothing that happened later:

- players nearby, and players who can still arrive
- missing health
- average value of items
- mid boss revives
- the match odds at that point

Every feature is the difference between the teams, and the model has no intercept. Equal teams
therefore get exactly 50%, and swapping the teams mirrors the result.

Logistic regression was chosen because gradient-boosted trees were no better on the same features.
It also allows an exact explanation: the site shows each factor's Shapley value, and these add up to
the difference from 50%.

The model learns only from clearly decided fights: at least two more deaths on one side, after the
fifth minute. Its odds are for such fights, not for every exchange.

| Test | Fights | Brier score |
|---|---|---|
| Public matches | 5,644 | 0.175 |
| Tournament matches | 2,800 | 0.138 |

**Known weakness:** strong odds before the tenth minute are too high. They promised 84% on average,
and 81% came true. The site says so next to those fights.

### Was the fight worth taking?

Winning odds alone do not answer this. Starting from the same moment, simulated futures give the
team's match odds after a won fight, a lost fight and a quiet period. The break-even point follows
from them:

```
break-even = (quiet - lost) / (won - lost)
```

A fight is worth the risk when the odds of winning it are above the break-even point.

## Death risk

The model estimates for every second whether a player dies within the next 10 seconds. It uses the
player's health and its recent change, the distance, number and health of nearby enemies and
teammates, who is in combat, speed and location.

| Predicted | 14% | 25% | 45% | 65% | 85% |
|---|---|---|---|---|---|
| Actually died | 14% | 24% | 44% | 63% | 85% |

An alarm is raised at 25%. The causes shown are found by changing one group of features at a time
between the quiet and the risky moment.

The model knows where every enemy was, including those the player could not see. It shows that there
was a risk, not that the player should have known about it.

## Comparing players

A player is compared with others of the same rank, weighted to the same heroes. Each difference has
a size and a certainty:

| Label | Meaning |
|---|---|
| Sure | Chance alone would explain a difference this large less than once in 100 |
| Fairly sure | Less than once in 20 |
| Not sure yet | More often; an estimate of the matches still needed is shown when it is reasonable |
| About the same | A small difference that is not certain |

A report makes around twenty comparisons, so an occasional "Fairly sure" can still be a coincidence.

## What did not work

- **Rules for staying alive.** Five of six rules, such as retreating when outnumbered, reduced deaths
  by 6 to 11 percentage points but lowered the team's odds of winning by 0.4 to 0.7. The planned
  feature was not built.
- **More features for fight odds.** Of the extra facts tested, only mid boss revives clearly helped
  in both public and tournament matches.
- **A leak.** "Own objectives still standing" looked like by far the best feature, but made
  tournament predictions worse. In the public data the winner's surviving objectives were missing,
  so the feature revealed the result. The separate tournament set exposed it.
- **More matches.** Going from 150 to 2,700 training matches improved the fight model only from 0.1757
  to 0.1748. Better information matters more than more matches.

## What the models leave out

- Ability cooldowns and ultimates. The first test shows that they can be read from full replays, but
  not whether they improve the odds.
- What a player saw or heard, and what the team had agreed on.
- Causes. Players who act differently may also be in different situations.
