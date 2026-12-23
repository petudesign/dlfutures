# Deadlock as it is now

Checked 23 December 2026 against game build 6947 (22 December 2026). Kept by the `deadlock-expert`
agent. Every fact has a source key and the date of that source; the links are at the end.

**How far to trust a line**
- `V-date` is Valve's own patch note. `API` is the game's data files.
- `OWN` was measured from 2,212 public high-rank matches that this project has saved (14–21 December 2026).
- `HB` is Deadlock Handbook, a third-party guide that names the patch each page was checked on. Its
  advice is an experienced author's opinion. The authors' ranks were not found.
- **NEW** marks what changed since the end of September 2026.

## Newest updates

| Date | What changed for this project |
|---|---|
| 22 Dec **NEW** | The Broker gives free items for a few days: one of three at 7, 14, 21 and 28 min (tiers 1 to 4), in four slots of their own. Standard and Ranked. V-12-22 |
| 19 Dec | Street Brawl only. V-12-19 |
| 30 Nov **NEW** | Rejuvenator crystals land after 6.5 s. The trailing team no longer gets resists at the Rift. V-11-30 |
| 29 Nov **NEW** | The mid boss's roar depends on the soul lead. Those near an objective share 40% of its bounty (was 25%). Troopers hurt objectives more from 10 min on. Rich players wait longer to respawn. V-11-29 |
| 26 Nov **NEW** | Less base health, comeback souls −5%, weaker but harder hitting mid boss, crystal bounty shared by the team. V-11-26 |
| 5 Nov **NEW** | Ranked Beta Season 2, until 11 March 2027. V-11-05 |
| 30 Oct **NEW** | The Rejuvenator became three crystals. The boss pays half of what it did, and its pit is larger. V-10-30 |
| 29 Sep **NEW** | City Never Sleeps: the map's new look, named lanes and districts. Six heroes followed in October. V-09-29 |
| 30 Jun | The Urn and the Unstable Rift became two separate objectives. V-06-30 |

## Map and lanes
- Three lanes: York (yellow), Broadway (blue, the middle one), Greenwich (green). API 12-22
- Players start two to a lane, so a lane is 2 against 2. HB-lane 10-26
- Four districts lie between the lanes: Theater, Chinatown, Haunted Lot, Plaza. V-CNS 09-29
- One metre is 39.37 game units. The map is 21,504 units (546 m) across. API 12-22
- A Patron is 4,560 to 7,520 units from its own Walkers. API 12-22

## Laning phase
- No event ends it. **The game's own statistics end it at 540 s, 9:00**: two settings say so
  (`citadel_play_stats_laning_end_time`, `citadel_match_details_lane_stats_time`). API 12-22
- Guides place the end at 10:00–12:00, when the Urn, the Rift and weak Guardians pull people away. HB-lane 10-26
- Guardians fall early in high-rank matches: the first at 6.6 min (median), and before 9:00 in 97% of
  matches. The first Walker falls at 14.2 min (median). OWN, newest 400 matches

## Souls
- A trooper is worth 100 souls + 2 a minute. V-06-30
- Half of that flies up as an orb that is shot to secure or to deny. V-06-30. It floats for about a
  second. HB-lane 10-26
- The other half falls to the ground and is picked up by walking near it. V-2025-11-21. The enemy
  cannot take it. A hero must be within 42 m for a trooper to drop its orb. V-11-26
- Two on a wave get 54% each, three get 36% each. API 12-22
- Souls from camps, crates and Sinner's Sacrifice are "haunted" (unsecured) for a while and drop at
  death. HB-macro 11-17. They secure up to 75% faster for a player who is behind. V-11-26
- A kill pays 200 souls early and up to 2,200 at 40 min. V-06-30. The first kill of each player adds
  175. V-11-26
- Comeback rules: a team that is behind earns more from kills and other sources, and part of it goes to
  its two poorest players. V-10-30, V-11-26

## Objectives, in order
Guardian → Walker → base Guardians → both Shrines → Patron, first phase → Patron, second phase.

| Objective | Bounty for the team | Notes |
|---|---|---|
| Guardian | 1,375 | One on each lane |
| Walker | 3,675 | Opens an item slot for the whole team. V-2025-11-21 |
| Base Guardians | 1,000 | One pair is enough to open the Shrines. V-05-22 |
| Shrine | 2,000 | Its fall makes that lane's troopers stronger. V-03-06 |
| Patron | 0 | Cannot be hurt until both Shrines are gone. HB-patron 10-06 |

Bounties: API 12-22. None of these come back once destroyed.

- **The Patron falls twice.** The first phase does not end the match. Afterwards it is an orb in a pit,
  and two defenders in the pit make it immune. HB-patron 10-06
- `team_objective_id` 9 in the match data is the first phase and 0 is the end. After a first phase fell,
  the match went on for 97 s (median, 250 matches). In 148 of 2,332 cases (6%) its owner still won. OWN
- Objectives take far less damage without troopers beside them. HB-late 11-17

## Mid boss and Rejuvenator
- The boss is there **from the start** since 22 May 2026. V-05-22
- It comes back 7 min after the first kill, 6 after the second, then 5. HB-mid 11-30. The shortest gaps
  seen fit: 426, 367 and 308 s. OWN
- Health 12,500 + 250 a minute. V-11-26. Bounty 1,500 + 25 a minute. V-10-30
- Two small permanent buffs for each player of the team that kills it. V-2025-11-21
- **Three crystals** land around the pit. One heavy melee breaks one. **Either team can take each.** V-10-30, HB-mid 11-30
- Each crystal is one revive for the team, good for 3 minutes: the player gets up again on the spot
  after about 3 s. The enemy gets no souls for that kill. HB-mid 11-30, API (180 s)
- It also makes the team's troopers tougher. API 12-22. It has **not** raised heroes' health, fire rate
  or damage since 21 November 2025. V-2025-11-21
- The roar tells everyone at 30% health when even, at 10% when the attackers are 15% behind, at 60% when
  they are 15% ahead. V-11-29
- The claimer is not the killer in 14% of kills (631 of 4,394). OWN. In a wider sample 8.6%. HB-late 11-17
- Not found: how the data names one claimer when the teams split the three crystals.

## Urn and Unstable Rift
- **Soul Urn**: from 10:00, every 5 min. Carried across the map. Pays its runner 250 + 70 a minute and 4
  permanent buffs. It loses its value from 45 s after pickup. V-06-30
- **Unstable Rift**: a zone to hold on a side lane's bridge. First at 11:00 give or take a minute, then
  about every 7 min. V-06-30, HB-rift 11-30. Pays the whole team and sends strong troopers down the lane.
- Neither is in the site's data model.

## Respawn times
- 8 s at 5 min, 38 s at 20 min (V-06-30, V-09-16), 70 s at 30 min, 85 s at 40 min, never over 90 s (HB-late 11-17).
- Median of real deaths: 8 s before 5 min, 26 s at 10–15, 50 s at 20–25, 75 s at 30–35 min. OWN
- From 10 min on, a player richer than the enemy average waits longer. V-11-29
- So the price of a death grows about tenfold during a match.

## Ranked and ranks
- Initiate, Seeker, Acolyte, Sentinel, Mystic, Ritualist, Emissary, Oracle, Phantom, Ascendant, Eternus.
  Six steps in each. Obscurus is a player without a rank. V-07-30, API 12-22
- Ranked is a mode of its own since 30 July 2026, for one or two players together. V-07-30
- Ranks were redistributed and reset by about one badge on 5 November 2026, so a rank from before that is
  not the same as now. V-11-05

## Heroes and shop
- 44 playable heroes. API 12-22. Added in 2026: Rem, Graves, Silver, Venator, Celeste, Apollo
  (January–February), Rat King, Baba, Solomon, Deadman Danny, Violet, Nurse Harrow (October). V
- Item tiers cost 800, 1,600, 3,200 and 6,400 souls. A fifth tier of 9,999 is in the data; where it can be
  bought in a normal match was not confirmed. API 12-22
- Weapon, Vitality and Spirit items. Spending in one of them gives growing bonuses. V-2025-05-08
- 9 item slots, and one more for each Walker destroyed, up to 12. V-2025-11-21

## What experienced players advise now
- **Join a fight?** Only if you get there in time, your hero can do something, you are not carrying a lot
  of unsecured souls, and it is over something that matters. Otherwise push a wave. HB-fight 11-23
- **Back off?** Leave a fight that is clearly lost. Do not start an even one and then abandon it: half a
  team leaving gets the other half killed. HB-fight 11-23
- **Outnumbered at the Rift**: take something elsewhere instead. HB-rift 11-30
- **A teammate is already caught**: do not run in. Use the time on the other side of the map. HB-late 11-17
- **After kills**: one gives room to push, two an objective, three or more the mid boss or the base. HB-late 11-17
- **Mid boss**: after a won fight with 2 or more enemies dead, or just before a push into the base. Not
  when the enemy is whole and near. When contesting, send one player to each crystal. HB-mid 11-30
- **Split push**: works when it draws more enemies than were sent, the rest do not fight meanwhile, the
  pusher can get away and the team knows. HB-late 11-17. So being alone is often the plan.
- **Group up**: spread out early to farm, together late, and before every objective after 40 min. HB-macro, HB-late 11-17
- **Trading a death**: no measured rule was found. Guides accept it more easily when the lanes are pushed
  and no mid boss is coming. HB-late 11-17

## Not verified
- The Deadlock wiki and Valve's forum refuse automated reading, so they were not used.
- Nobody of a known high rank has checked this file. No dated advice by a named Eternus player was found.
- How the Broker's free items look in the match data.

## Sources
Valve, on Steam news of app 1422450 (base: `https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/`):
[V-12-22](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1852363463753014) ·
[V-12-19](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1852363463743392) ·
[V-11-30](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1850460852999375) ·
[V-11-29](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1850460852997301) ·
[V-11-26](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1850460852986472) ·
[V-11-05](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1848664643342973) ·
[V-10-30](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1847920302240420) ·
[V-09-29](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1844751498235383) ·
[V-09-16](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1844115010490072) ·
[V-07-30](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1839676055886206) ·
[V-06-30](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1836506165563227) ·
[V-05-22](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1833334318572828) ·
[V-03-06](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1826362059925616) ·
[V-2025-11-21](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1816849002015766) ·
[V-2025-05-08](https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/1799088287841594) ·
[V-CNS](https://www.playdeadlock.com/cityneversleeps)

API: `https://api.deadlock-api.com/v1/assets/` + `convars`, `generic-data`, `map`, `npc-units`, `heroes`, `ranks`, `steam-info`

Deadlock Handbook (the date above is when the page was last updated):
[HB-mid](https://deadlockhandbook.com/map/mid-boss/) ·
[HB-late](https://deadlockhandbook.com/strategy/late-game/) ·
[HB-lane](https://deadlockhandbook.com/strategy/laning-phase/) ·
[HB-fight](https://deadlockhandbook.com/strategy/team-fighting/) ·
[HB-macro](https://deadlockhandbook.com/strategy/macro/) ·
[HB-patron](https://deadlockhandbook.com/map/patron/) ·
[HB-rift](https://deadlockhandbook.com/map/unstable-rift/)
