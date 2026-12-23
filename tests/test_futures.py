import io
import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest
from PIL import Image, ImageOps

from futures.art import cut_bust, shrink
from futures.averages import EVERYONE, STATS
from futures.city import describe_city
from futures.clock import read_clock
from futures.deaths import flags, list_deaths, with_maps
from futures.demo import TOLD, build
from futures.export import export_match
from futures.fight import describe_fight, group_deaths
from futures.fight_list import _arrivals, list_fights
from futures.fight_map import trace_fight
from futures.fight_odds import FightOdds, Opening, find_fights, has_revives
from futures.form import compare, fit_form, judge_form
from futures.habits import HABITS, count_habits
from futures.heroes import HeroTable
from futures.lake import from_row
from futures.last_chance import find_last_chance
from futures.map_outline import trace
from futures.matches import from_api, split_by_time
from futures.mid_boss import find_tries
from futures.model import UNDECIDED, MatchModel
from futures.movement import Movement
from futures.parting import find_moments, list_partings
from futures.parting import with_maps as with_parting_maps
from futures.peers import Peers
from futures.player_report import (
    _best_of_loser,
    _spot_of,
    judge_pool,
    judge_results,
    own_fights,
    read_match,
    report_player,
    summarize,
    usual_numbers,
)
from futures.players import count_undefended, describe_players
from futures.purchases import big_purchases, carried, describe_items
from futures.real_fights import RealFights, count_similar
from futures.risk import NAMES, alarm_before, read_moments, trace_risk
from futures.scoreboard import (
    LINES,
    catch_up,
    compare_with_rank,
    corrected,
    pick_findings,
)
from futures.serve import serve
from futures.situation import describe_situation
from futures.stakes import weigh_fight
from futures.state import concat, replay
from futures.style import AXES, link_axes, measure_style
from futures.swing import find_swing
from futures.tournament import judge
from futures.trend import find_trends
from futures.vision import NoReplay, read_answers
from futures.walks import FINE, walk_all
from futures.what_if import replay_swing

GROWS, FADES, PLAIN = 1, 2, 3


def make_match(
    match_id=1, winner=0, duration=300, deaths=(), objectives=(), bosses=(), heroes=(PLAIN, PLAIN)
):
    """deaths: (team that died, second). objectives: (owner, id, second); id 0 is the Core."""
    return from_api(
        {
            "match_id": match_id,
            "duration_s": duration,
            "winning_team": winner,
            "players": [
                {
                    "team": team,
                    "hero_id": heroes[team] if slot == 0 else PLAIN,
                    "death_details": [
                        {"game_time_s": s} for t, s in deaths if t == team and slot == 0
                    ],
                }
                for team in (0, 1)
                for slot in range(6)
            ],
            "objectives": [
                {"team": team, "team_objective_id": i, "destroyed_time_s": s}
                for team, i, s in objectives
            ],
            "mid_boss": [{"team_claimed": t, "destroyed_time_s": s} for t, s in bosses],
        }
    )


def made_up_matches(seed):
    """The team that dies less usually wins."""
    rng = np.random.default_rng(seed)
    matches = []
    for i in range(400):
        winner = int(rng.integers(2))
        duration = int(rng.integers(300, 900))
        deaths = [
            (1 - winner if rng.random() < 0.8 else winner, int(t))
            for t in rng.integers(0, duration, 20)
        ]
        matches.append(make_match(i, winner, duration, deaths))
    return matches


@pytest.fixture(scope="module")
def model():
    return MatchModel(max_iter=30, min_samples_leaf=20).fit(made_up_matches(seed=0))


def leading(kills, n=2000):
    state = replay(make_match(), HeroTable()).take(np.zeros(n, dtype=np.int64))
    state.tick += 10
    state.kills += np.array(kills)
    return state


def test_events_are_credited_to_the_team_that_benefits():
    match = make_match(
        deaths=[(0, 31)],
        objectives=[(1, 1, 65), (1, 5, 0)],
        bosses=[(1, 95)],
    )
    assert match.kills[1].tolist() == [0, 1]
    assert match.objectives[2].tolist() == [1, 0]
    assert match.objectives.sum() == 1, "surviving objectives have time 0 and must not count"
    assert match.bosses[3].tolist() == [0, 1]


def test_core_is_not_an_event_because_it_reveals_the_winner():
    match = make_match(objectives=[(1, 0, 299)])
    assert match.objectives.sum() == 0


def test_state_never_contains_the_present_or_future():
    states = replay(make_match(deaths=[(1, 60)]), HeroTable())
    assert states.kills[2].sum() == 0
    assert states.kills[3].tolist() == [1, 0]


def test_split_holds_out_the_newest_matches():
    matches = [make_match(i) for i in range(8)]
    train, test = split_by_time(matches)
    assert [m.match_id for m in test] == [6, 7]
    assert max(m.match_id for m in train) < 6


def test_same_seed_gives_same_futures(model):
    a, b = (model.simulate(leading([3, 1], 50), np.random.default_rng(7)) for _ in range(2))
    assert np.array_equal(a.winner, b.winner)
    assert np.array_equal(a.end_tick, b.end_tick)


def test_swapping_teams_swaps_the_odds(model):
    ahead = model.simulate(leading([6, 2]), np.random.default_rng(1)).winner
    behind = model.simulate(leading([2, 6]), np.random.default_rng(2)).winner
    assert (ahead == 0).mean() == pytest.approx((behind == 1).mean(), abs=0.05)


def test_a_kill_lead_helps(model):
    ahead = model.simulate(leading([8, 1]), np.random.default_rng(1)).winner
    assert (ahead == 0).mean() > 0.7


def test_history_is_never_undone(model):
    start = leading([4, 3], 200)
    result = model.simulate(start, np.random.default_rng(3), track=np.arange(200))
    assert (result.final.kills >= [4, 3]).all()
    assert (result.end_tick > 10).all()
    decided = result.winner != UNDECIDED
    assert np.array_equal(result.chances[decided, -1], result.winner[decided] == 0)
    assert set(np.unique(result.winner)) <= {UNDECIDED, 0, 1}


def test_lake_rows_match_the_api():
    row = (1, 300, "Team0", ["Team0"] * 6 + ["Team1"] * 6, [PLAIN] * 12)
    row += ([[31]] + [[]] * 11, ["Tier1Lane1", "Core", "Titan"], ["Team1"] * 3, [65, 299, 0])
    a = from_row((*row, ["Team1"], [95]))
    b = make_match(deaths=[(0, 31)], objectives=[(1, 1, 65), (1, 0, 299)], bosses=[(1, 95)])
    for name in ("heroes", "kills", "objectives", "bosses"):
        assert np.array_equal(getattr(a, name), getattr(b, name)), name
    assert a.winner == b.winner == 0


def test_replay_agrees_with_stepping_through_the_match():
    match = make_match(
        duration=600,
        deaths=[(0, 20), (1, 95), (1, 130), (0, 400)],
        objectives=[(1, 1, 100)],
        bosses=[(1, 200)],
    )
    states = replay(match, HeroTable())
    stepped = [states.take(np.array([0]))]
    for t in range(match.ticks - 1):
        events = match.kills[[t]], match.objectives[[t]], match.bosses[[t]]
        stepped.append(stepped[-1].advance(*events))
    me = np.zeros(match.ticks, dtype=np.int64)
    assert np.array_equal(states.features(me), concat(stepped).features(me))


def test_exported_futures_end_at_a_win_for_one_team(model):
    match = make_match(deaths=[(1, 10), (1, 70), (0, 130)])
    data = export_match(model, match, {}, simulations=20, lines=5, seed=1)
    assert len(data["futures"]) == match.ticks
    assert len(data["chance"]) == match.ticks + 1
    assert data["chance"][-1] == 1, "team 0 won"
    for fan in data["futures"]:
        assert len(fan["lines"]) == 5
        assert len({line[0] for line in fan["lines"]}) == 1, "one starting point per tick"
        for winner, line in zip(fan["winners"], fan["lines"], strict=True):
            assert len(line) >= 2
            assert winner == UNDECIDED or line[-1] == 1 - winner


def test_chance_is_fair_to_both_sides(model):
    ahead, behind = model.chance(leading([6, 2], 1)), model.chance(leading([2, 6], 1))
    assert ahead[0] > 0.6
    assert ahead[0] == pytest.approx(1 - behind[0])


def test_last_chance_names_what_the_loser_needed(model):
    # Team 1 is behind and loses; in the training data only kills decide matches.
    deaths = [(1, t) for t in range(5, 200, 40)] + [(0, 100)]
    match = make_match(deaths=deaths, duration=600)
    chance = [0.5] * 6 + [0.95] * (match.ticks - 6)
    found = find_last_chance(model, match, chance, seed=1, simulations=2000, min_futures=20)
    assert (found["team"], found["tick"], found["kind"]) == (1, 5, "fights")
    assert found["chance_without"] < found["chance"] < found["chance_with"]
    assert found["happened"] is False
    assert found["route"][-1] == 0, "the route shown is one where team 1 wins"
    assert found["tick"] < found["route_event_tick"] <= found["tick"] + len(found["route"]) - 1


def test_heroes_that_win_late_get_a_late_edge():
    rng = np.random.default_rng(0)
    matches = []
    for i in range(1500):
        side, duration = int(rng.integers(2)), int(rng.integers(600, 2700))
        # The team with GROWS wins long matches and loses short ones.
        winner = side if duration > 1650 else 1 - side
        heroes = (GROWS, FADES) if side == 0 else (FADES, GROWS)
        matches.append(make_match(i, winner, duration, heroes=heroes))
    table = MatchModel(max_iter=5).fit(matches).heroes
    assert table.growth[GROWS] > table.growth[PLAIN] > table.growth[FADES]


def test_clock_turns_to_the_team_that_grows():
    table = HeroTable({GROWS: 0.0, FADES: 0.0}, {GROWS: 0.3, FADES: -0.3})
    match = make_match(duration=2400, heroes=(FADES, GROWS))
    found = read_clock(table, match, {GROWS: "Grower", FADES: "Fader"})
    assert found["late_team"] == 1
    assert found["turn_tick"] == 41, "even at minute 20, so the next tick is the first late one"
    assert (found["growing"], found["fading"]) == (["Grower"], ["Fader"])
    assert found["edge"][20] > 0 > found["edge"][70]


def test_no_clock_when_line_ups_age_alike():
    assert read_clock(HeroTable(), make_match(duration=2400), {}) is None


def test_swing_finds_the_fight_that_moved_the_odds():
    # Team 1 wins. Its fight at 180-240 s moves the odds; a quiet tick follows.
    match = make_match(
        winner=1, duration=599, deaths=[(0, 185), (0, 215), (1, 220), (0, 400)], bosses=[(1, 235)]
    )
    chance = [0.6] * 7 + [0.4] + [0.2] * 5 + [0.3] + [0.1] * (match.ticks - 14)
    found = find_swing(match, chance)
    assert (found["team"], found["start_tick"], found["end_tick"]) == (1, 6, 8)
    assert (found["before"], found["after"], found["lowest_after"]) == (0.4, 0.8, 0.7)
    assert (found["kills"], found["bosses"]) == ([2, 1], [1, 0])


def test_no_swing_when_the_odds_barely_move():
    match = make_match(duration=599)
    assert find_swing(match, [0.7] * match.ticks) is None


def test_swing_does_not_borrow_events_from_another_fight():
    # The early fight has more kills, but the late one moved the odds a little more.
    match = make_match(duration=599, deaths=[(1, s) for s in (65, 70, 75)] + [(1, 425)])
    chance = [0.4] * 3 + [0.6] + [0.4] * 11 + [0.62] * (match.ticks - 15)
    assert find_swing(match, chance)["end_tick"] == 15


def test_players_get_their_own_events_and_their_part_of_the_swing():
    def player(slot, team, souls, deaths):
        return {
            "player_slot": slot,
            "team": team,
            "hero_id": slot,
            "net_worth": souls,
            "stats": [{"time_stamp_s": 180, "net_worth": souls, "assists": 4}],
            "death_details": [
                {"game_time_s": s, "killer_player_slot": k, "death_duration_s": 9}
                for s, k in deaths
            ],
        }

    tower = 99
    info = {
        "players": [
            player(1, 0, 100, []),
            player(2, 0, 300, [(75, 7), (80, tower)]),
            player(7, 1, 200, [(59, 1), (60, 1), (119, 1), (120, 1)]),
        ]
    }
    ours, theirs = describe_players(info, {1: "One"}, {"start_tick": 2, "end_tick": 4})
    assert [p["name"] for p in ours] == ["Hero 2", "One"], "richest first"
    assert [(p["swing_kills"], p["swing_deaths"]) for p in ours + theirs] == [
        (0, 2),
        (2, 0),
        (1, 2),
    ]
    assert ours[1]["kills"] == [59, 60, 119, 120]
    assert ours[0]["deaths"] == [[75, 9], [80, 9]]
    assert ours[0]["saved"] == [[0, 0, 0], [180, 300, 4]]


def test_what_if_separates_the_fight_from_what_was_taken(model):
    # Team 0 wins a fight and takes a mid boss. In the training data only kills decide matches.
    match = make_match(duration=599, deaths=[(1, 65), (1, 70), (1, 75), (1, 95)], bosses=[(0, 100)])
    swing = {"team": 0, "start_tick": 2, "end_tick": 4}
    swing |= {"kills": [4, 0], "objectives": [0, 0], "bosses": [1, 0]}
    found = replay_swing(model, match, swing, seed=1, simulations=1000)
    assert {name: len(path) for name, path in found.items()} == {"quiet": 2, "fight_only": 2}
    assert found["quiet"][-1] == pytest.approx(0.5, abs=0.1)
    assert found["fight_only"][-1] > found["quiet"][-1] + 0.1


def test_what_if_has_no_fight_version_when_nothing_else_was_taken(model):
    match = make_match(duration=599, deaths=[(1, 65)])
    swing = {"team": 0, "start_tick": 2, "end_tick": 4}
    swing |= {"kills": [1, 0], "objectives": [0, 0], "bosses": [0, 0]}
    assert list(replay_swing(model, match, swing, seed=1, simulations=50)) == ["quiet"]


def test_undefended_counts_only_what_fell_while_the_losers_were_dead():
    def losers(dead):
        fallen = [{"game_time_s": 70, "death_duration_s": 30}]
        return [{"team": 1, "death_details": fallen if i < dead else []} for i in range(6)]

    info = {
        "objectives": [
            {"team": 1, "team_objective_id": 1, "destroyed_time_s": 65},  # all alive
            {"team": 1, "team_objective_id": 3, "destroyed_time_s": 80},
            {"team": 1, "team_objective_id": 4, "destroyed_time_s": 100},  # back again
            {"team": 0, "team_objective_id": 1, "destroyed_time_s": 80},  # the winner's own
        ],
        "mid_boss": [{"team_claimed": 0, "destroyed_time_s": 90}],
    }
    swing = {"team": 0, "start_tick": 2, "end_tick": 4}
    assert count_undefended({**info, "players": losers(4)}, swing) == 2
    assert count_undefended({**info, "players": losers(3)}, swing) == 0


def moving_match(late=0):
    """Team 1 waits at the origin. Team 0 walks there from 10000 units away and loses three.

    Every list of team 0 repeats its first sample `late` times, as the real ones run late.
    """
    seconds, first_death = 200, 100

    def walk(slot, team):
        speed = 250 if team == 0 else 0
        x = [max(0, 40 * speed - speed * max(0, s - 50)) for s in range(seconds)]
        dies = team == 0 and slot < 3
        health = [0 if dies and first_death < s < 130 else 100 for s in range(seconds)]
        combat = [1 if 88 <= s <= 105 else 0 for s in range(seconds)]
        extra = late if team == 0 else 0
        lists = {"x_pos": x, "y_pos": [0] * seconds, "health": health, "combat_type": combat}
        lists = {name: values[:1] * extra + values for name, values in lists.items()}
        box = {"x_min": 0, "x_max": 10_000, "y_min": 0, "y_max": 10_000}
        return {"player_slot": slot, **box, **lists}

    def player(slot, team):
        death = {
            "game_time_s": first_death,
            "death_duration_s": 30,
            "killer_player_slot": 6,
            "death_pos": {"x": 0, "y": 0},
            "killer_pos": {"x": 0, "y": 0},
        }
        deaths = [death] if team == 0 and slot < 3 else []
        return {"player_slot": slot, "team": team, "hero_id": slot, "death_details": deaths}

    sides = [(slot, slot // 6) for slot in range(12)]
    paths = {"x_resolution": 10_000, "y_resolution": 10_000, "paths": [walk(*s) for s in sides]}
    return {"duration_s": seconds, "players": [player(*s) for s in sides], "match_paths": paths}


@pytest.mark.parametrize("late", [0, 7])
def test_fight_tells_who_came_to_whom(late):
    swing = {"team": 1, "start_tick": 3, "end_tick": 4}
    found = describe_fight(moving_match(late), {}, swing)
    assert (found["contact_s"], found["first_death_s"]) == (88, 100)
    assert found["came"] == 0, "the losers walked in"
    assert found["metres_before"][1] == 0
    assert found["loser_left"] == 0


def test_no_fight_without_deaths_or_movement():
    swing = {"team": 1, "start_tick": 0, "end_tick": 2}
    assert describe_fight(moving_match(), {}, swing) is None
    swing = {"team": 1, "start_tick": 3, "end_tick": 4}
    assert describe_fight({**moving_match(), "match_paths": None}, {}, swing) is None


def test_stakes_rank_winning_staying_out_and_losing(model):
    match = make_match(winner=1, duration=599)
    swing = {"team": 1, "start_tick": 3, "end_tick": 7}
    found = weigh_fight(model, match, swing, seed=1, simulations=3000)
    assert found["lost"] < found["quiet"] < found["won"]
    assert 0 < found["break_even"] < 1
    assert 0 < found["win_rate"] < 1
    low, high = found["lost_range"]
    assert low < high < found["won"]


def test_real_fights_say_how_unusual_a_loss_was(model):
    matches = made_up_matches(seed=1)
    swing = {"team": 1, "start_tick": 6, "end_tick": 9, "before": 0.5, "after": 1.0}
    found = count_similar(model, matches, swing)
    assert found["lost"] < found["quiet"] < found["won"]
    assert 0 < found["break_even"] < 1
    assert found["as_bad"] < 0.1  # hardly any lost fight leaves a team with no chance at all
    low, high = found["lost_range"]
    assert low < high
    usual = count_similar(model, matches, swing | {"after": 1 - high})
    assert usual["as_bad"] == pytest.approx(0.9, abs=0.05)
    assert count_similar(model, matches[:5], swing) is None


def test_situation_knows_only_what_had_happened():
    def player(team, bought):
        return {
            "team": team,
            "hero_id": team,
            "stats": [
                {"time_stamp_s": 180, "net_worth": 2000 + team},
                {"time_stamp_s": 600, "net_worth": 9000},
            ],
            "items": [{"item_id": i, "game_time_s": s} for i, s in bought],
        }

    info = {
        "players": [player(0, [(7, 290), (7, 301), (8, 295)]), player(1, [(7, 20)])],
        "objectives": [
            {"team": 1, "team_objective_id": 1, "destroyed_time_s": 200},
            {"team": 1, "team_objective_id": 3, "destroyed_time_s": 400},
            {"team": 0, "team_objective_id": 3, "destroyed_time_s": 0},
        ],
        "mid_boss": [{"team_claimed": 1, "destroyed_time_s": 100}],
    }
    items = {7: {"name": "Big", "cost": 6400}, 8: {"name": "Small", "cost": 800}}
    found = describe_situation(info, {0: "Hero"}, items, 300)
    assert (found["souls"], found["souls_at"]) == ([2000, 2001], 180)
    assert (found["objectives"], found["bosses"]) == ([1, 0], [0, 1])
    assert [(i["hero"], i["item"], i["seconds_before"]) for i in found["big_items"]] == [
        ("Hero", "Big", 10)
    ]


@pytest.mark.parametrize("late", [0, 7])
def test_fight_map_follows_players_and_leaves_out_the_dead(late):
    fight = {"contact_s": 88, "last_death_s": 100}
    traced = trace_fight(moving_match(late), fight, until=110, radius=10_000)
    assert (traced["from_s"], traced["to_s"]) == (73, 110)
    walker, waiter = traced["players"][0], traced["players"][6]
    assert walker["path"][80 - 73] == [0.625, 0.5, 1], "2500 units from the middle at 80 s"
    assert walker["path"][102 - 73] is None
    assert waiter["path"][0] == [0.5, 0.5, 1]


def test_city_knows_when_towers_fell_and_where_players_died():
    corner = {"left_relative": 0.45, "top_relative": 0.45}
    assets = {
        "radius": 100,
        "objective_positions": {"team1_tier1_3": corner},
        "zipline_paths": [{"origin": [0, -100, 5], "P0_points": [[0, 0, 0], [50, 200, 0]]}],
    }
    death = {"game_time_s": 9, "death_pos": {"x": 100, "y": 100}}
    info = {
        "objectives": [
            {"team": 1, "team_objective_id": 3, "destroyed_time_s": 0},
            {"team": 1, "team_objective_id": 12, "destroyed_time_s": 5},
        ],
        "players": [{"team": 1, "death_details": [death]}],
        "mid_boss": [{"destroyed_time_s": 7, "team_claimed": 0}],
    }
    city = describe_city(info, assets)
    assert city["towers"] == [{"team": 1, "big": False, "x": 0.5, "y": 0.5, "gone_s": None}]
    assert city["lanes"] == [[[0.5, 1.0], [0.75, 0.0]]]
    assert city["deaths"] == [[9, 1, 1.0, 0.0]]
    assert city["bosses"] == [[7, 0]]
    assert city["fallen"] == [[5, 1, "base_guardian"]]


def test_fights_are_read_as_they_began():
    info = moving_match()
    for player in info["players"]:
        player["items"] = [
            {"item_id": 1, "game_time_s": 10, "sold_time_s": 0},
            {"item_id": 1, "game_time_s": 10, "sold_time_s": 50},
            {"item_id": 1, "game_time_s": 95, "sold_time_s": 0},  # bought after the fight began
        ]
        for death in player["death_details"]:
            death["game_time_s"] += 1000
    shift = [[0] * 1000 + path["combat_type"] for path in info["match_paths"]["paths"]]
    for path, combat in zip(info["match_paths"]["paths"], shift, strict=True):
        for name in ("x_pos", "y_pos", "health"):
            path[name] = [100 if name == "health" else path[name][0]] * 1000 + path[name]
        path["combat_type"] = combat
    info["duration_s"] += 1000
    [(opening, winner)] = find_fights(info, {1: 3000})
    assert winner == 1
    assert (opening.second, opening.near, opening.coming) == (1088, [6, 6], [0, 0])
    assert opening.items == [6.0, 6.0], "sold and later items do not count"


def test_fight_odds_are_fair_and_favour_numbers():
    rng = np.random.default_rng(0)
    fights = []
    for _ in range(400):
        near = rng.integers(1, 7, 2).tolist()
        opening = Opening(0, near, [0, 0], [float(n) for n in near], [10.0, 10.0])
        fights.append((opening, int(rng.random() > 1 / (1 + np.exp(near[1] - near[0])))))
    model = FightOdds().fit(fights)

    def chance(near):
        return model.chance([Opening(0, near, [0, 0], [float(n) for n in near], [10.0, 10.0])])[0]

    assert chance([4, 4]) == pytest.approx(0.5)
    assert chance([6, 4]) == pytest.approx(1 - chance([4, 6]))
    assert chance([6, 4]) > 0.7


def test_everyone_is_followed_through_the_whole_match():
    info = moving_match()
    for player in info["players"]:
        player["items"] = []
    movement = Movement(info)
    walks = walk_all(7, movement, radius=10_000, items={})
    assert len(walks["players"]) == 12
    fallen = next(p for p in info["players"] if p["death_details"])
    death = fallen["death_details"][0]
    walked = next(p for p in walks["players"] if p["hero"] == fallen["hero_id"])
    lists = [walked[name] for name in ("x", "y", "sure", "health")]
    assert {len(values) for values in lists} == {info["duration_s"] + 1}
    at = death["game_time_s"]
    assert walked["x"][at - 1] is not None
    assert walked["x"][at + 1] is None, "nobody is on the map while dead"
    assert all(0 <= x <= FINE for x in walked["x"] if x is not None)
    assert "seen" not in walked, "nothing is claimed without a replay"
    seen = {p["hero_id"]: "1" * 500 for p in info["players"]}
    watched = walk_all(7, movement, 10_000, {}, seen)["players"][0]
    assert len(watched["seen"]) == info["duration_s"] + 1


def boss_match(hitters=3, claimed=()):
    """Team 0's first `hitters` players hit the mid boss for 20 seconds from 10:00."""
    seconds = 900
    boxes = {"x_min": 0, "x_max": 10_000, "y_min": 0, "y_max": 10_000}
    paths = [
        {
            "player_slot": slot,
            **boxes,
            "x_pos": [0 if slot < 6 else 9000] * seconds,
            "y_pos": [0] * seconds,
            "health": [100] * seconds,
            "combat_type": [3 if slot < hitters and 600 <= s < 620 else 0 for s in range(seconds)],
        }
        for slot in range(12)
    ]
    players = [
        {
            "player_slot": slot,
            "account_id": 1000 + slot,
            "team": slot // 6,
            "hero_id": PLAIN,
            "kills": 0,
            "deaths": 0,
            "assists": 0,
            "last_hits": 100,
            "items": [],
            "assigned_lane": slot % 3,
            "stats": [
                {
                    "time_stamp_s": 540,
                    "net_worth": 5000,
                    "player_damage": 900,
                    "boss_damage": 10,
                    "kills": 0,
                    "deaths": 0,
                    "assists": 0,
                    "denies": 1,
                }
            ],
            "death_details": [],
        }
        for slot in range(12)
    ]
    return {
        "match_id": 7,
        "start_time": 5,
        "duration_s": seconds,
        "winning_team": 1,
        "players": players,
        "objectives": [],
        "mid_boss": [{"team_claimed": t, "destroyed_time_s": s} for t, s in claimed],
        "match_paths": {"x_resolution": 10_000, "y_resolution": 10_000, "paths": paths},
    }


def test_mid_boss_tries_count_also_when_they_fail():
    def tries(**options):
        info = boss_match(**options)
        return [(t["team"], t["start_s"], t["got"]) for t in find_tries(info, Movement(info))]

    assert tries() == [(0, 600, False)]
    assert tries(claimed=[(0, 622)]) == [(0, 600, True)]
    assert tries(claimed=[(1, 622)]) == [(0, 600, False)], "stolen"
    assert tries(hitters=1) == []


def test_habits_count_who_died_alone_and_first():
    info = moving_match()
    for player in info["players"]:
        player |= {"kills": 0, "assists": 0, "stats": [], "assigned_lane": 1}
    counted = count_habits(info, Movement(info), 0, [])
    assert counted["died_alone"] == [0, 1]
    assert counted["died_first"] == [1, 1]


def walk_together(parts_at=None, foe_at=None, dies_at=None):
    """Heroes 0 and 1 stand past the middle together, all others far behind their own lines.

    From `parts_at` on hero 0 walks away, and at `foe_at` an enemy comes near.
    """
    seconds = 700

    def path(slot):
        team = slot // 6
        x = [0] * seconds
        y = [3000 if slot < 2 else (-9000 if team == 0 else 9000)] * seconds
        if slot == 0 and parts_at:
            x = [600 * max(0, min(s - parts_at, 8)) for s in range(seconds)]
        if slot == 6 and foe_at:
            y = [9000 if s < foe_at else 3500 for s in range(seconds)]
        still = {"health": [100] * seconds, "combat_type": [0] * seconds}
        box = {"x_min": 0, "x_max": 10_000, "y_min": 0, "y_max": 10_000}
        return {"player_slot": slot, "x_pos": x, "y_pos": y, **still, **box}

    players = [
        {"player_slot": s, "team": s // 6, "hero_id": s, "death_details": []} for s in range(12)
    ]
    if dies_at:
        spot = {"x": 4800, "y": 3000}
        players[0]["death_details"] = [
            {
                "game_time_s": dies_at,
                "death_duration_s": 20,
                "killer_player_slot": 6,
                "death_pos": spot,
                "killer_pos": spot,
            }
        ]
    paths = {"x_resolution": 10_000, "y_resolution": 10_000, "paths": [path(s) for s in range(12)]}
    return Movement({"duration_s": seconds, "players": players, "match_paths": paths})


def test_teammates_part_when_one_walks_away_on_the_enemy_side():
    together = find_moments(walk_together())
    assert {moment["hero"] for moment in together} == {0, 1}
    assert not any(moment["parted"] for moment in together)
    assert list_partings(walk_together()) == []

    one, other = list_partings(walk_together(parts_at=601))
    assert (one["second"], one["hero"], one["mate"], one["left"], one["died"]) == (
        601,
        0,
        1,
        True,
        None,
    )
    assert (other["hero"], other["mate"], other["left"]) == (1, 0, False)

    [mapped, _] = with_parting_maps(walk_together(parts_at=601), [one, other], 11_000)
    assert (mapped["map"]["from_s"], mapped["map"]["to_s"]) == (596, 621)
    assert {player["hero"] for player in mapped["map"]["players"]} == {0, 1}


def test_a_parting_tells_of_a_death_soon_after_and_enemies_near_do_not_count():
    died = next(one for one in list_partings(walk_together(601, dies_at=620)) if one["hero"] == 0)
    assert died["died"] == 620 - 609
    assert find_moments(walk_together(foe_at=500)) == [], "an enemy was near all along"


def test_tournament_odds_are_judged_from_the_side_of_the_favourite():
    said = [np.array([0.75, 0.25]), np.array([0.75, 0.25])]
    won = [np.array([True, False]), np.array([True, True])]  # the last favourite, team 1, lost
    found = judge(said, won)
    assert found["cases"] == 4
    assert found["held"] == [[0.75, 0.75, 4]]
    assert found["brier"] == pytest.approx((3 * 0.25**2 + 0.75**2) / 4, abs=1e-4)
    low, high = found["brier_range"]
    assert low <= found["brier"] <= high


def test_a_lane_is_won_with_more_souls_than_the_enemies_on_it():
    info = moving_match()
    for slot, player in enumerate(info["players"]):
        souls = 5000 + 100 * slot
        player |= {"kills": 0, "assists": 0, "assigned_lane": slot % 3}
        player["stats"] = [{"time_stamp_s": 540, "net_worth": souls}]
    # Slot 0 meets slots 6 and 9, who have 5600 and 5900.
    counted = count_habits(info, Movement(info), 0, [])
    assert counted["lane_won"] == [0, 1]
    assert counted["lane_lead"] == [-750, 1]
    assert count_habits(info, Movement(info), 9, [])["lane_won"] == [1, 1]


def flat_usual(key, hero, rank):
    return (0.6 if rank == EVERYONE else 0.5), 0.0


def rows_of(key, times, matches):
    """Matches in which one thing happens `times` in 10 on average, and the rest 5 in 10."""
    rows = []
    for i in range(matches):
        counts = {line["key"]: [5.0 + (1 if i % 2 else -1), 10.0] for line in LINES}
        counts[key] = [times + (1.0 if i % 2 else -1.0), 10.0]
        rows.append((PLAIN, counts))
    return rows


def test_a_gap_is_only_praised_or_blamed_when_chance_cannot_explain_it():
    def line(times, matches):
        board = compare_with_rank(rows_of("died_alone", times, matches), 9, flat_usual)
        return next((one for one in board if one["key"] == "died_alone"), None)

    better = line(2, 30)
    assert (better["tone"], better["sure"], better["gap"]) == ("good", "yes", -0.6)
    assert (better["rank"], better["everyone"]) == (0.5, 0.6)
    assert line(8, 30)["tone"] == "bad"
    assert (line(5, 30)["tone"], line(5, 30)["sure"]) == ("even", "no")
    assert line(2, 3) is None, "too few matches"
    assert better["margin"] < abs(better["gap"]), "luck cannot reach the average"
    assert line(5, 30)["margin"] > abs(line(5, 30)["gap"])


def test_an_unsure_gap_tells_how_many_more_matches_it_needs():
    def line(times, matches):
        board = compare_with_rank(rows_of("died_alone", times, matches), 9, flat_usual)
        return next(one for one in board if one["key"] == "died_alone")

    now = line(5.5, 10)
    assert (now["sure"], now["missing"] % 10) == ("no", 0)
    assert line(5.5, 10 + now["missing"])["sure"] != "no", "that many were enough"
    assert line(5.5, now["missing"])["sure"] == "no", "ten fewer were not"
    assert line(5.01, 10)["missing"] is None, "too far off"
    assert line(2, 30)["missing"] is None, "sure already"


def test_few_cases_are_not_taken_for_a_sure_gap():
    # Average players, who die first in half of the lost fights, with about 22 such deaths each.
    rng = np.random.default_rng(0)
    called = 0
    for _ in range(400):
        rows = []
        for _ in range(12):
            counts = {line["key"]: [5.0, 10.0] for line in LINES}
            deaths = rng.integers(0, 5)
            counts["died_first"] = [float(rng.binomial(deaths, 0.5)), float(deaths)]
            rows.append((PLAIN, counts))
        board = compare_with_rank(rows, 9, flat_usual)
        called += next(one["sure"] for one in board if one["key"] == "died_first") == "yes"
    assert called / 400 < 0.02


def test_only_the_most_played_heroes_are_comfort_picks():
    matches = [{"hero": h, "hero_name": str(h), "won": True, "_fights": []} for h in range(1, 7)]
    # Hero 9 is a favourite that was not played lately, so only two places are left.
    career = {
        1: (60, 30),
        2: (90, 45),
        3: (120, 60),
        4: (50, 25),
        5: (8, 4),
        6: (45, 5),
        9: (200, 9),
    }
    labels = {one["hero"]: one["label"] for one in judge_pool(matches, career, {})}
    assert labels == {1: "known", 2: "comfort", 3: "comfort", 4: "known", 5: "new", 6: "struggle"}
    lost = judge_pool(matches, career | {3: (120, 30)}, {})
    assert [one["label"] for one in lost[:3]] == ["known", "comfort", "struggle"], "none moves up"


def test_a_gap_that_one_hero_makes_names_it():
    other = PLAIN + 1
    usual = rows_of("died_alone", 5, 30)
    alone = [(other, counts) for _, counts in rows_of("died_alone", 10, 12)]

    def mostly(rows):
        board = compare_with_rank(rows, 9, flat_usual)
        return next(line["mostly"] for line in board if line["key"] == "died_alone")

    assert mostly(usual + alone) == {"hero": other, "matches": 12}
    assert mostly(rows_of("died_alone", 9, 30) + alone) is None, "both heroes make it"
    assert mostly(usual[:10] + alone) is None, "it was played in most matches anyway"
    assert mostly(usual) is None


def test_coming_to_help_is_never_judged():
    board = compare_with_rank(rows_of("helped_bad", 9, 30), 9, flat_usual)
    line = next(one for one in board if one["key"] == "helped_bad")
    assert (line["sure"], line["tone"]) == ("yes", "even")
    assert pick_findings({None: board}) == {"bad": [], "good": []}


def test_averages_are_corrected_to_the_time_of_old_matches():
    # Everyone died alone in 8 of 10 deaths back then, though now it is 5 of 10.
    then = corrected(flat_usual, catch_up(rows_of("died_alone", 8, 200), 9, flat_usual))
    assert then("died_alone", PLAIN, 9)[0] == pytest.approx(0.8)
    assert then("lane_won", PLAIN, 9)[0] == 0.5
    board = compare_with_rank(rows_of("died_alone", 8, 30), 9, then)
    assert next(one for one in board if one["key"] == "died_alone")["tone"] == "even"


def test_findings_do_not_repeat_for_a_hero_what_holds_for_all():
    board = compare_with_rank(rows_of("died_alone", 8, 30), 9, flat_usual)
    calm = compare_with_rank(rows_of("died_alone", 5, 30), 9, flat_usual)
    assert pick_findings({None: board, PLAIN: board})["bad"] == [
        {"hero": None, "key": "died_alone"}
    ]
    assert pick_findings({None: calm, PLAIN: board})["bad"] == [
        {"hero": PLAIN, "key": "died_alone"}
    ]


def test_a_trend_is_the_players_own_and_not_the_games():
    def changes(lately, before, around_lately=5, matches=40):
        rows = rows_of("died_alone", lately, 30) + rows_of("died_alone", before, matches)
        others = [rows_of("died_alone", around_lately, 10)] * 30
        others += [rows_of("died_alone", 5, 10)] * matches
        return find_trends(rows, others, 9, flat_usual)

    [change] = changes(8, 5)["changes"]
    assert (change["key"], change["tone"], change["sure"]) == ("died_alone", "bad", "yes")
    assert (change["lately"]["player"], change["before"]["player"]) == (0.8, 0.5)
    assert changes(3, 5)["changes"][0]["tone"] == "good"
    assert changes(5, 5)["changes"] == []
    assert changes(8, 5, around_lately=8)["changes"] == [], "everyone in those matches did so"
    assert changes(8, 5, matches=20) is None, "too few to compare with"


def test_a_finding_that_one_hero_makes_is_only_told_of_that_hero():
    other = PLAIN + 1
    alone = [(other, counts) for _, counts in rows_of("died_alone", 10, 12)]
    everything = compare_with_rank(rows_of("died_alone", 5, 30) + alone, 9, flat_usual)
    line = next(one for one in everything if one["key"] == "died_alone")
    assert line["tone"] == "bad" and line["mostly"]["hero"] == other
    boards = {None: everything, other: compare_with_rank(alone, 9, flat_usual)}
    assert pick_findings(boards)["bad"] == [{"hero": other, "key": "died_alone"}]
    assert pick_findings({None: everything})["bad"] == [{"hero": None, "key": "died_alone"}]


def test_what_is_usual_is_counted_near_the_rank_and_weighted_for_everyone(tmp_path):
    # At rank 9 it happens half the time, at rank 3 never, and most people play at rank 3.
    rank = np.repeat([9, 3], 300)
    counts = np.zeros((600, len(HABITS), 2))
    counts[..., 1] = 10
    counts[:300, :, 0] = 5
    Peers(rank, np.full(600, 7), counts, {3: 0.9, 9: 0.1}).save(tmp_path / "peers.npz")
    peers = Peers.load(tmp_path / "peers.npz")
    assert peers.usual("died_alone", 7, 9)[0] == pytest.approx(0.5)
    assert peers.usual("died_alone", 7, 3)[0] == 0
    assert peers.usual("died_alone", 7, EVERYONE)[0] == pytest.approx(0.05)
    assert peers.usual("died_alone", 99, 9)[0] == pytest.approx(0.5), "unknown hero"


def test_style_is_a_place_among_others_on_the_same_hero():
    rng = np.random.default_rng(1)
    counts = np.ones((400, len(HABITS), 2))
    counts[..., 0] = rng.uniform(0, 100, counts.shape[:2])
    counts[200:, :, 0] += 1000  # another hero, on which everyone does much more
    peers = Peers(np.full(400, 9), np.repeat([7, 8], 200), counts, {9: 1.0})

    def style(times, factors, matches=12):
        found = {line["key"]: [50.0 + i, 1.0] for i, line in enumerate(LINES[:1])}
        found |= {key: [50.0, 1.0] for key in AXES} | {"style_help": [times, 1.0]}
        rows = [(7, found | {"style_help": [times + i, 1.0]}) for i in range(matches)]
        return measure_style(rows, 9, peers, factors)

    helper = style(84, {})
    assert helper["style_help"] == pytest.approx(0.9, abs=0.08)
    assert helper["style_damage"] == pytest.approx(0.5, abs=0.08)
    # In old matches everyone may have done twice as much, which makes the same amount usual.
    assert style(90, {"style_help": (2.0, 0.0)})["style_help"] < 0.6
    assert style(84, {}, matches=3) is None

    keys = [habit.key for habit in HABITS]
    farm, taken = keys.index("style_farm"), keys.index("style_taken")
    counts[:, taken, 0] = -counts[:, farm, 0]
    links = link_axes(peers)
    assert links["style_farm"]["style_taken"] == pytest.approx(-1)
    assert abs(links["style_farm"]["style_help"]) < 0.2, "the hero that does more is no link"


def flat_averages():
    return {str(PLAIN): {stat.key: 10.0 for stat in STATS} | {"won": 0.5, "matches": 100}}


def test_form_learns_which_numbers_go_with_later_wins():
    rng = np.random.default_rng(0)
    ratios = rng.normal(0, 0.2, (600, len(STATS) + 1))
    won = np.clip(0.5 + 0.3 * ratios[:, 0] + rng.normal(0, 0.03, 600), 0, 1)
    model = fit_form(
        {
            "ratios": ratios,
            "won": won,
            "matches": np.full(600, 40),
            "won_before": np.full((600, 1), 0.5) + rng.normal(0, 0.05, (600, 1)),
        }
    )
    assert model["evaluation"]["correlation"] > 0.8
    low, _, high = model["evaluation"]["later_wins_by_third"]
    assert low < 0.5 < high

    def played(souls):
        return [(PLAIN, {s.key: [30.0, 3.0] for s in STATS} | {"souls": [souls, 3.0]}, True)] * 30

    assert judge_form(played(45.0), flat_averages(), model)["verdict"] == "above"
    assert judge_form(played(20.0), flat_averages(), model)["verdict"] == "below"
    assert judge_form(played(45.0)[:5], flat_averages(), model) is None


def test_numbers_equal_to_the_average_compare_as_zero():
    sums = {stat.key: 100.0 for stat in STATS} | {"tens": 10.0, "matches": 8, "won": 4}
    assert np.allclose(compare({PLAIN: sums}, flat_averages()), 0)
    assert compare({12345: sums}, flat_averages()) is None


def test_player_report_is_told_from_their_side_and_names_nobody_else(model):
    usual = usual_numbers(model, [boss_match(), boss_match(claimed=[(0, 622)])])
    assert usual["matches"] == 2
    assert sum(s["tries"] for s in usual["mid_boss"].values()) == 2
    names, me = {PLAIN: "Plain"}, {"name": "Me", "avatar": False, "rank": None}
    averages = {"9": flat_averages(), EVERYONE: flat_averages()}

    def report(account):
        match = read_match(
            model,
            boss_match(),
            account,
            names,
            [],
            list_deaths(boss_match(), Movement(boss_match()), ByHealth()),
            10_000,
        )
        rank = {"rank": 9, "name": "Phantom", "own": True, "old": True}
        return report_player(
            account, me, [match], usual, rank, averages, flat_usual, {}, {PLAIN: (90, 60)}, 1234
        )

    loser, winner = report(1000), report(1006)
    assert loser["form"] is None
    assert loser["updated_at"] == 1234
    assert loser["pool"][0]["label"] == "comfort"
    assert not loser["matches"][0]["won"]
    assert winner["matches"][0]["won"]
    first, second = (r["matches"][0]["chance"] for r in (loser, winner))
    assert np.allclose(np.add(first, second), 1, atol=0.002)
    assert sum(s["tries"] for s in loser["mid_boss"].values()) == 1
    assert sum(s["tries"] for s in winner["mid_boss"].values()) == 0, "only the own team's tries"
    assert not any(s["enough"] for s in loser["mid_boss"].values())
    listed = summarize(winner)
    assert (listed["won"], listed["heroes"]) == (1, [PLAIN])
    named = [one["key"] for found in listed["insight"]["findings"].values() for one in found]
    lines = [line["key"] for board in listed["insight"]["boards"].values() for line in board]
    assert set(named) <= set(lines), "whatever is told can be told with numbers"
    text = json.dumps(loser)
    assert not any(str(1000 + slot) in text for slot in range(1, 12))


def test_the_side_cut_through_a_shoulder_is_put_at_the_edge_of_the_card():
    picture = Image.new("RGBA", (100, 100))
    picture.paste("red", (50, 40, 100, 100))
    for one in (picture, ImageOps.mirror(picture)):
        bust = cut_bust(one)
        assert bust.size == (100, 76)
        assert bust.getpixel((0, 55))[3] == 255
        assert bust.getpixel((99, 55))[3] == 0
    both = cut_bust(Image.new("RGBA", (100, 100), "red"))
    assert both.getpixel((0, 75))[3] == 255
    assert both.getpixel((99, 75))[3] == 0, "what is left of a straight side is rounded off"


def test_a_match_turned_where_most_of_them_fell():
    def fell(second, x, y):
        return {"death_details": [{"game_time_s": second, "death_pos": {"x": x, "y": y}}]}

    crowd = [fell(65, 5000, 0), fell(70, 5100, 0), fell(80, 5000, 100)]
    info = {"players": [*crowd, fell(75, -9000, 0), fell(300, -9000, 0)]}
    assert _spot_of(info, 2, 4, 10_000) == [0.75, 0.5], "neither the lone death nor a later one"
    assert _spot_of(info, 5, 6, 10_000) is None


class Even:
    """Fight odds that favour numbers a little."""

    def chance(self, openings):
        return np.array([0.5 + 0.1 * (o.near[0] - o.near[1]) for o in openings])

    def reasons(self, opening):
        return [0.0] * 5


def listed_fight():
    info = moving_match() | {"match_id": 1, "winning_team": 1}
    # Fights only count after the laning phase, so everything happens 1000 seconds later.
    for player in info["players"]:
        player["items"] = []
        for death in player["death_details"]:
            death["game_time_s"] += 1000
    for path in info["match_paths"]["paths"]:
        for name in ("x_pos", "y_pos", "health", "combat_type"):
            still = {"health": 100, "combat_type": 0}.get(name, path[name][0])
            path[name] = [still] * 1000 + path[name]
    info["duration_s"] += 1000
    chances = np.linspace(0.6, 0.2, info["duration_s"] // 30)
    return info, list_fights(info, Movement(info), chances, Even(), {}, None, 11_000)


def test_the_reasons_add_up_to_the_odds():
    rng = np.random.default_rng(3)

    def opening():
        near = rng.integers(1, 6, 2).tolist()
        coming, items = rng.integers(0, 3, 2).tolist(), rng.uniform(3, 30, 2).tolist()
        health = [n * float(rng.uniform(0.4, 1)) for n in near]
        revives = tuple(rng.integers(0, 2, 2).tolist())
        return Opening(600, near, coming, health, items, revives, float(rng.uniform(0.1, 0.9)))

    openings = [opening() for _ in range(300)]
    odds = FightOdds().fit([(o, int(o.near[0] < o.near[1])) for o in openings])
    for one in openings[:20]:
        assert sum(odds.reasons(one)) == pytest.approx(odds.chance([one])[0] - 0.5, abs=0.001)
    even = Opening(600, [3, 3], [1, 0], [3.0, 3.0], [9.0, 9.0], (1, 1), 0.5)
    players, _, health, items, revives, match = odds.reasons(even)
    assert (players, health, items, revives, match) == (0, 0, 0, 0, 0), (
        "nothing else tells the sides apart"
    )


def test_every_fight_is_listed_with_its_odds_result_and_who_was_there():
    _, [fight] = listed_fight()
    assert (fight["contact_s"], fight["first_death_s"]) == (1088, 1100)
    assert (fight["near"], fight["chance"]) == ([6, 6], 0.5)
    assert (fight["fallen"], fight["winner"]) == ([3, 0], 1)
    assert fight["there"] == list(range(12))
    assert (fight["took_part"], fight["home"]) == ([6, 6], None)
    assert set(fight["arrived"].values()) <= {"went", "helped", "caught", "there"}
    assert fight["deaths"] == {"0": 1, "1": 1, "2": 1}
    assert fight["kills"] == {"6": 3}
    before, after = fight["match_chance"]
    assert before > after
    assert fight["map"]["from_s"] < fight["contact_s"] < fight["map"]["to_s"]


def test_bad_fights_are_split_by_how_the_player_got_into_them():
    info, [fight] = listed_fight()
    for player in info["players"]:
        player |= {"kills": 0, "assists": 0, "stats": [], "assigned_lane": 1}
    movement = Movement(info)
    split = ("went_bad", "helped_bad", "caught_bad", "there_bad")
    for way in ("went", "helped", "caught", "there"):
        bad = fight | {"chance": 0.3, "arrived": fight["arrived"] | {"0": way, "6": way}}
        counted = count_habits(info, movement, 0, [bad])
        assert counted["bad_fights"] == [1, 1]
        assert [counted[key][0] for key in split] == [key.startswith(way) for key in split]
        assert count_habits(info, movement, 6, [bad])["bad_fights"] == [0, 1], "good for them"


class Walk:
    """Players on a line: where they were 15 seconds before the fight, and as it began."""

    def __init__(self, before, now):
        self.at = {85: before, 100: now}
        self.players = {slot: {"team": slot // 2} for slot in range(4)}

    def alive(self, slot, second):
        return True

    def distance(self, slot, second, place):
        return self.at[second][slot], self.at[second][slot]


def test_arrivals_tell_who_moved():
    # Slot 0 walks in, 1 comes later, and the other team is met where it stands.
    walk = Walk([2000, 5000, 100, 100], [500, 4000, 100, 100])
    told = _arrivals(walk, [0, 1, 2, 3], [0, 2, 3], 100, None)
    assert told == {0: "went", 1: "helped", 2: "caught", 3: "caught"}
    still = Walk([500, 500, 100, 100], [500, 500, 100, 100])
    assert set(_arrivals(still, [0, 1, 2, 3], [0, 1, 2, 3], 100, None).values()) == {"there"}


def test_two_fights_at_the_same_time_are_told_apart():
    here, there = (0, 0), (9000, 0)
    deaths = [(100, *here), (105, *there), (110, *here), (118, *there), (150, *here)]
    fights = [[second for second, *_ in fight] for fight in group_deaths(deaths)]
    assert fights == [[100, 110], [105, 118], [150]]


def test_deaths_tell_who_was_near_and_what_was_lost():
    info = moving_match() | {
        "objectives": [
            {"team": 0, "team_objective_id": 5, "destroyed_time_s": 120},
            {"team": 0, "team_objective_id": 7, "destroyed_time_s": 140},
            {"team": 1, "team_objective_id": 5, "destroyed_time_s": 120},
        ],
        "mid_boss": [{"team_claimed": 1, "destroyed_time_s": 110}],
    }
    movement = Movement(info)
    deaths = list_deaths(info, movement, ByHealth())
    assert [death["hero"] for death in deaths] == [0, 1, 2]
    one = deaths[0]
    assert (one["killer"], one["mates"], one["foes"], one["alone"]) == (6, 5, 6, False)
    assert one["lost"] == ["boss", "walker"], "only the own team's, and only while dead"
    assert flags(one) == {
        "warned": True,
        "alone": False,
        "outnumbered": False,
        "first": True,
        "lost": True,
        "unseen": None,
    }
    assert flags(one | {"mates": 1, "foes": 3, "lost": []})["outnumbered"]
    assert not flags(one | {"risk": one["risk"] | {"lead": 4}})["warned"]
    assert not flags(one | {"risk": None})["warned"]
    [mapped, *_] = with_maps(info, movement, deaths, 11_000)
    assert (mapped["map"]["from_s"], mapped["map"]["to_s"]) == (85, 104)
    path = next(p["path"] for p in mapped["map"]["players"] if p["hero"] == 0)
    assert path[0] and path[-1] is None


def test_deaths_tell_who_was_not_on_the_map():
    info = moving_match() | {"objectives": [], "mid_boss": []}
    movement = Movement(info)
    seen = {hero: "1" * 201 for hero in range(12)} | {7: "1" * 90 + "0" * 111}
    [one, *_] = deaths = list_deaths(info, movement, ByHealth(), seen)
    assert (one["foes"], one["hidden"]) == (6, 1), "as it was 10 seconds before"
    assert flags(one)["unseen"] and not flags(one | {"hidden": 0})["unseen"]
    [mapped, *_] = with_maps(info, movement, deaths, 11_000, seen)
    marks = {p["hero"]: p.get("seen") for p in mapped["map"]["players"]}
    assert marks[7] == "1" * 5 + "0" * 15
    assert marks[1] is None, "teammates are always known"


def replay_answers(dies_at):
    """A replay with a pause of 5 s at 50 s on the match clock. It has a row only when something
    changes, as the real ones."""
    pauses = [(0, 0), (51 * 64, 320)]

    def real(second):
        return second + (5 if second > 50 else 0)

    one, two = (9 << 14) | 100, (9 << 14) | 101
    players = [(5, 1, one, 1, 500), (real(dies_at) + 1, 1, one, 1, 0), (5, 2, two, 2, 500)]
    kinds = [b"\x01", b"\x01", b"\x23"]
    teams = [
        (at, team, [200, 202, 202], [2, 3, 3], [True, shown, True], kinds)
        for team in (2, 3)
        for at, shown in ((5, False), (real(80), True), (real(83), False))
    ]
    return pauses, players, teams


def test_vision_follows_the_match_clock_and_refuses_a_replay_that_does_not_fit():
    dead = [{"game_time_s": 90}]
    info = {
        "duration_s": 120,
        "players": [{"hero_id": 1, "death_details": dead}, {"hero_id": 2, "death_details": []}],
    }
    seen = read_answers(*replay_answers(dies_at=90), info)["seen"]
    assert [second for second, mark in enumerate(seen[2]) if mark == "1"] == [80, 81, 82]
    assert seen[1][100] == "1", "only the enemy's map counts, and hero 1 is always on it"
    with pytest.raises(NoReplay):
        read_answers(*replay_answers(dies_at=60), info)


class ByHealth:
    """A risk that is the health lost, and more with more enemies near."""

    def chance(self, features):
        health, foes = (features[:, NAMES.index(name)] for name in ("health", "foes_near"))
        return np.clip(1 - health + 0.1 * foes, 0, 1)


def test_the_risk_tells_when_it_rose_and_why():
    info = moving_match()
    slot = info["match_paths"]["paths"][0]
    slot["health"] = [100] * 93 + [60] * 8 + [0] * 28 + [100] * 71
    info["match_paths"]["paths"][6]["x_pos"] = [9000] * 60 + [0] * 140
    for foe in info["match_paths"]["paths"][7:]:
        foe["x_pos"] = [9900] * 200
        foe["y_pos"] = [9900] * 200
    traced = trace_risk(ByHealth(), info, Movement(info))
    one = traced[0, 100]
    assert len(one["curve"]) == 15
    assert one["lead"] == 7, "from the second its health fell"
    assert one["rise"] == [0.1, 0.5]
    assert one["causes"] == [["health", 1.0, 0.6]]


def test_a_short_quiet_moment_does_not_end_a_risky_spell():
    assert alarm_before(np.array([0.3, 0.1, 0.1, 0.1, 0.1, 0.3, 0.1, 0.1, 0.4])) == 5
    assert alarm_before(np.array([0.3, 0.1, 0.1, 0.1, 0.1])) is None, "it was over long before"
    assert alarm_before(np.array([0.1, 0.2])) is None


def test_the_moments_know_who_was_near():
    info = moving_match()
    slots, features, alive = read_moments(Movement(info), info["duration_s"])
    at = {name: features[:, slots.index(0), i] for i, name in enumerate(NAMES)}
    assert (at["foes_near"][50], at["foes_near"][95]) == (0, 6)
    assert at["mates_near"][95] == 5
    assert at["closing"][70] == pytest.approx(750, abs=20)
    assert not alive[110, slots.index(0)]


def test_a_lead_has_to_be_held():
    held = np.array([0.5] * 10 + [0.75] * 4 + [0.2] * 5)
    assert _best_of_loser(held, winner=1) == 0.75
    held[12] = 0.3
    assert _best_of_loser(held, winner=1) < 0.7


def test_own_fights_are_told_with_the_own_teams_odds():
    _, [fight] = listed_fight()
    fight |= {"chance": 0.3}
    assert own_fights([fight], team=0, hero=0) == [{"chance": 0.3, "won": False}]
    assert own_fights([fight], team=1, hero=6) == [{"chance": 0.7, "won": True}]
    assert own_fights([fight | {"there": [1]}], team=0, hero=0) == []


def test_results_are_judged_against_the_odds():
    def fights(won_of_four):
        return [{"chance": 0.5, "won": i < won_of_four} for i in range(4)]

    assert judge_results([fights(1), fights(1), fights(0)] * 10) == ("worse", "yes")
    assert judge_results([fights(4), fights(3), fights(3)] * 10) == ("better", "yes")
    assert judge_results([fights(1), fights(3), fights(2)] * 10) == ("same", "no")
    assert judge_results([fights(0)] * 5) == ("too few", "no")


def test_worth_of_a_fight_is_counted_from_real_matches(model):
    matches = made_up_matches(3)
    real = RealFights(model, matches)
    worth = real.worth(0.5, 6, 3)
    assert worth["lost"] < worth["quiet"] < worth["won"]
    gain, cost = worth["won"] - worth["quiet"], worth["quiet"] - worth["lost"]
    assert worth["break_even"] == pytest.approx(cost / (gain + cost), abs=0.01)
    assert RealFights(model, matches[:5]).worth(0.5, 6, 3) is None


def test_backdrops_shrink_and_keep_their_shape():
    big = io.BytesIO()
    Image.new("RGBA", (400, 200)).save(big, "PNG")
    assert Image.open(io.BytesIO(shrink(big.getvalue(), 100))).size == (100, 50)


def test_the_server_shows_the_pages_and_nothing_else(tmp_path):
    for name in ("web/index.html", "data/processed/a.json", "data/raw/b.json", ".env"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("text")
    server = serve(0, tmp_path)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def status(path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}{path}") as response:
                return response.status
        except urllib.error.HTTPError as problem:
            return problem.code

    try:
        assert [status(p) for p in ("/", "/web/", "/data/processed/a.json")] == [200] * 3
        hidden = ("/.env", "/data/raw/b.json", "/web/../.env", "/web/%2e%2e/.env", "/data/")
        assert [status(p) for p in hidden] == [404] * len(hidden)
        (tmp_path / "web/404.html").write_text("a page of its own")
        for accept, own in (("text/html,*/*", True), ("*/*", False)):
            address = f"http://127.0.0.1:{server.server_port}/web/gone/page"
            asked = urllib.request.Request(address, headers={"Accept": accept})
            with pytest.raises(urllib.error.HTTPError) as missing:
                urllib.request.urlopen(asked)
            assert missing.value.code == 404
            assert (missing.value.read() == b"a page of its own") is own
    finally:
        server.shutdown()
        server.server_close()


def test_the_map_is_traced_into_a_few_straight_lines():
    opacity = np.zeros((60, 60))
    opacity[10:50, 10:50] = 255  # a square of street
    opacity[20:30, 20:40] = 20  # with a house in it, and the glow of its wall
    opacity[2, 2] = 255  # and a speck
    streets, house = sorted(trace(opacity), key=lambda line: -np.ptp(line))
    assert np.allclose([streets.min(), streets.max()], [10, 50], atol=0.5)
    assert np.allclose([house.min(axis=0), house.max(axis=0)], [[20, 20], [40, 30]], atol=0.5)
    assert len(streets) <= 8 and len(house) <= 8


def test_streets_that_touch_at_a_corner_are_still_closed():
    opacity = np.zeros((40, 40))
    opacity[5:20, 5:20] = opacity[20:35, 20:35] = 255
    assert sum(len(line) >= 4 for line in trace(opacity)) in (1, 2)


def test_items_are_told_in_plain_words_and_only_the_dearest_as_events():
    words = 'Resets <span class="x">Cooldowns</span><br><svg a="1"><path d="M1"/></svg> now. More.'
    base = {"type": "upgrade", "cost": 6400, "name": "A", "item_slot_type": "spirit"}
    items = {
        1: base | {"description": {"desc": words}},
        2: base | {"description": {}},
        3: base | {"cost": 3200},
    }
    told = describe_items(items)
    assert told["1"]["text"] == "Resets Cooldowns now."
    assert told["2"]["text"] == "Makes abilities stronger."
    assert set(told) == {"1", "2", "3"}
    bought = [{"item_id": i, "game_time_s": 100 - i} for i in (1, 2, 3, 99)]
    info = {"players": [{"team": 1, "hero_id": 7, "items": bought}]}
    assert big_purchases(info, items) == [[98, 1, 7, 2], [99, 1, 7, 1]]


def test_what_a_player_carried_ends_when_it_is_sold_or_upgraded():
    items = {i: {"type": "upgrade", "cost": 800, "name": f"Item {i}"} for i in (1, 2)}
    items[3] = {"type": "ability", "name": "Not an item"}
    items[4] = items[1] | {"name": "upgrade_unnamed"}
    records = [(200, 0, 2), (100, 200, 1), (50, 0, 3), (60, 0, 4), (70, 0, 99)]
    bought = [{"game_time_s": at, "sold_time_s": to, "item_id": i} for at, to, i in records]
    assert carried({"items": bought}, items) == [[100, 200, 1], [200, None, 2]]


def test_revives_count_from_landing_until_they_run_out():
    bosses = [{"team_claimed": 1, "destroyed_time_s": 1000}]
    assert has_revives(bosses, 1005) == (0, 0), "the crystals are still falling"
    assert has_revives(bosses, 1100) == (0, 1)
    assert has_revives(bosses, 1181) == (0, 0)
    assert has_revives(bosses, 900) == (0, 0), "nobody knows what will happen"


def test_a_demo_holds_only_the_players_it_is_for(tmp_path):
    def put(place, text="{}"):
        (tmp_path / place).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / place).write_text(text)

    for place in ("web/404.html", "web/home.test.js", *(f"data/processed/{n}" for n in TOLD)):
        put(place)
    for folder in ("heroes", "icons", "items", "objectives", "ranks", "scenes"):
        put(f"data/processed/{folder}/a.png")
    put("web/home.js", "{ match: 5 }")
    put("data/processed/match-5.json")
    put("data/processed/model.pkl")
    put("data/processed/players/index.json", json.dumps([{"account_id": 1}, {"account_id": 2}]))
    for account, match in ((1, 10), (2, 20)):
        report = json.dumps({"matches": [{"match_id": match}]})
        put(f"data/processed/players/{account}.json", report)
        put(f"data/processed/played/{match}.json")
        put(f"data/processed/walks/{match}.json")
    archive = build(tmp_path, tmp_path / "dist/demo", [1])
    names = {
        str(p.relative_to(tmp_path / "dist/demo")) for p in (tmp_path / "dist/demo").rglob("*")
    }
    assert archive.exists()
    assert {"data/processed/played/10.json", "data/processed/walks/10.json"} <= names
    assert not any("20.json" in n or "2.json" in n or ".pkl" in n or ".test." in n for n in names)
    listed = json.loads((tmp_path / "dist/demo/data/processed/players/index.json").read_text())
    assert listed == [{"account_id": 1}]
    with pytest.raises(SystemExit):
        build(tmp_path, tmp_path / "dist/demo", [3])


def test_simulated_matches_do_not_end_before_real_ones_can():
    matches = made_up_matches(seed=0)  # none is shorter than 300 s
    model = MatchModel(max_iter=30, min_samples_leaf=20).fit(matches)
    start = concat([model.states(match).take(np.zeros(5, dtype=np.int64)) for match in matches])
    ended = model.simulate(start, np.random.default_rng(1)).end_tick - 1
    assert ended.min() >= min(match.ticks for match in matches) - 1
    real = np.median([match.ticks - 1 for match in matches])
    assert abs(np.median(ended) - real) <= 3
