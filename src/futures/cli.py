"""futures fetch | train | fights | risk | peers | evaluate | match | player | serve"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from futures import api, art, demo, lake, parting, recordings, tournament, vision
from futures.averages import RANKS, fetch_averages, rank_shares
from futures.city import describe_city
from futures.deaths import list_deaths, with_maps
from futures.evaluate import evaluate
from futures.export import PLAYED_VERSION, export_match, export_played, simulate_match
from futures.fight import describe_fight
from futures.fight_list import list_fights
from futures.fight_map import trace_fight
from futures.fight_odds import FightOdds, collect_fights, evaluate_fights, judge_fight
from futures.form import collect, fit_form
from futures.habits import HABITS, count_habits
from futures.map_outline import outline_map
from futures.matches import TICK_SECONDS, Match, from_api, split_by_time
from futures.model import MatchModel
from futures.movement import Movement
from futures.peers import Peers
from futures.player_report import (
    SCHEMA_VERSION,
    read_match,
    report_player,
    summarize,
    usual_numbers,
)
from futures.players import count_undefended, describe_players
from futures.purchases import big_purchases, carried, describe_items
from futures.real_fights import RealFights, count_similar
from futures.risk import learn_risk
from futures.scoreboard import usual_from
from futures.serve import serve
from futures.situation import describe_situation
from futures.walks import WALKS_VERSION, walk_all

RAW = Path("data/raw/lake")
RECORDINGS = Path("data/raw/recordings")
VISION = Path("data/raw/vision")
PLAYED = Path("data/raw/played")  # matches of the players that were asked for
TOURNAMENT = Path("data/raw/tournament")
PEER_RECORDINGS = Path("data/raw/peers")  # a folder for each rank
OUT = Path("data/processed")
AVERAGES = OUT / "averages.json"
PEERS = OUT / "peers.npz"
FORM = OUT / "form.json"
MODEL = OUT / "model.pkl"
FIGHTS = OUT / "fights.pkl"
RISK = OUT / "risk.pkl"
RISK_TESTED = OUT / "risk.json"  # how well it held, for the match page
FIGHTS_TESTED = OUT / "fights.json"  # how well those odds held, for the match page
USUAL = OUT / "usual.json"
PLAYERS = OUT / "players"
MEASURED = OUT / "measured.json"  # how many matches there are and how the odds held in tournaments
RANK_PICTURES = OUT / "ranks"
TIMELINES = OUT / "played"
WALKS = OUT / "walks"
OLD_DAYS = 45  # the averages are of the last month, and the game changes
MIDDLE_RANK = 6  # when nobody in the matches has one
# One thread each: processes that all try to use every core slow each other down badly.
WORKERS = max(1, (os.cpu_count() or 4) - 4)
OBJECTIVES = OUT / "objectives"
ITEMS = OUT / "items"
SCENES = OUT / "scenes"
SIGNS = OUT / "icons"
ICONS = OUT / "heroes"  # Valve's art, like the map: fetched when needed, never committed
MAP = OUT / "map.json"


@cache
def _data() -> tuple[list[Match], list[Match]]:
    return split_by_time(lake.load(RAW))


def train() -> None:
    matches, _ = _data()
    OUT.mkdir(parents=True, exist_ok=True)
    MODEL.write_bytes(pickle.dumps(MatchModel().fit(matches)))
    USUAL.unlink(missing_ok=True)  # it was counted with the old model
    print(f"trained on {len(matches)} matches")


def _model() -> MatchModel:
    # Only ever our own file: unpickling someone else's model would run their code.
    return pickle.loads(MODEL.read_bytes())


def _items() -> dict[int, dict]:
    return {item["id"]: item for item in api.get("assets/items")}


def _save_things(items: dict[int, dict], purchases: list[list[int]]) -> None:
    """Pictures and explanations of the objectives and of the items that were bought."""
    art.save_objectives(OBJECTIVES)
    art.save_items(ITEMS, [items[i] for i in {item for *_, item in purchases}])
    (OUT / "items.json").write_text(json.dumps(describe_items(items), separators=(",", ":")))


def _costs(items: dict[int, dict]) -> dict[int, int]:
    return {i: item.get("cost") or 0 for i, item in items.items() if item["type"] == "upgrade"}


def learn_fights(matches: int) -> None:
    """Learn from recordings the match model has not seen, and report on the newest third."""
    _, held_out = _data()
    picked = [held_out[i * len(held_out) // matches] for i in range(matches)]
    recordings.fetch(RECORDINGS, [match.match_id for match in picked])
    fights = collect_fights(_model(), recordings.paths(RECORDINGS), _costs(_items()))
    evaluation = evaluate_fights(fights)
    print(json.dumps(evaluation, indent=1))
    FIGHTS_TESTED.write_text(json.dumps(evaluation))
    FIGHTS.write_bytes(pickle.dumps(FightOdds().fit([f for match in fights for f in match])))


def learn_death_risk() -> None:
    saved = recordings.paths(RECORDINGS)
    if not saved:
        sys.exit("Run `futures fights` first: the risk is learned from its matches.")
    risk, evaluation = learn_risk(saved, WORKERS)
    print(json.dumps(evaluation, indent=1))
    RISK_TESTED.write_text(json.dumps(evaluation))
    RISK.write_bytes(pickle.dumps(risk))


def measure() -> None:
    """Count every match that is used, and test the odds in tournament matches."""
    recordings.fetch(TOURNAMENT, tournament.list_ids())
    found, ids = tournament.evaluate(TOURNAMENT, _model(), _fight_odds(), _item_costs())
    public = {match.match_id for part in _data() for match in part}
    folders = [RECORDINGS, PLAYED, *(PEER_RECORDINGS / str(rank) for rank in RANKS)]
    followed = {int(p.name.split(".")[0]) for folder in folders for p in recordings.paths(folder)}
    counts = {"public": len((public | followed) - ids), "followed": len(followed - ids)}
    MEASURED.write_text(json.dumps(counts | {"tournament": found}))
    print(MEASURED.read_text())


def _count_peers(path: Path) -> list[tuple[int, list[list[float]]]]:
    """In a process of its own: (hero, [times, out of] by habit) of everyone in one match."""
    info = recordings.read(path)
    if not info.get("match_paths") or info.get("not_scored") or len(info["players"]) != 12:
        return []
    model, movement, match = _model(), Movement(info), from_api(info)
    chances = model.chance(model.states(match))
    fights = list_fights(info, movement, chances, _fight_odds(), _item_costs(), None, 1.0)
    found = []
    for slot, player in movement.players.items():
        counts = count_habits(info, movement, slot, fights)
        found.append((player["hero_id"], [counts[habit.key] for habit in HABITS]))
    return found


@cache
def _fight_odds() -> FightOdds:
    return pickle.loads(FIGHTS.read_bytes())


@cache
def _item_costs() -> dict[int, int]:
    return _costs(_items())


def _learn_form(folders: dict[int, list[Path]], averages: dict) -> dict:
    # Players of all ranks, about the same number from each.
    accounts = {
        player["account_id"]
        for paths in folders.values()
        for path in paths[:25]
        for player in recordings.read(path)["players"]
        if player["account_id"]
    }
    model = fit_form(collect(sorted(accounts), averages))
    FORM.write_text(json.dumps(model))
    return model


def _save_peers(folders: dict[int, list[Path]], averages: dict) -> None:
    saved = [(rank, path) for rank, paths in folders.items() for path in paths]
    with ProcessPoolExecutor(WORKERS, initializer=threadpool_limits, initargs=(1,)) as pool:
        counted = list(pool.map(_count_peers, [path for _, path in saved], chunksize=8))
    rows = [(r, *one) for (r, _), found in zip(saved, counted, strict=True) for one in found]
    ranks, heroes, counts = (np.array(column) for column in zip(*rows, strict=True))
    present = set(ranks.tolist())
    shares = {rank: part for rank, part in rank_shares(averages).items() if rank in present}
    Peers(ranks, heroes, counts, shares).save(PEERS)
    print(f"{len(rows)} players in {len(saved)} matches")


def learn_peers(matches: int) -> None:
    """What is usual at each rank, and what doing better than that is worth."""
    averages = fetch_averages()
    AVERAGES.write_text(json.dumps(averages, separators=(",", ":")))
    now, week = int(time.time()), 7 * 86_400
    for rank in RANKS:
        folder = PEER_RECORDINGS / str(rank)
        if len(recordings.paths(folder)) >= matches * 0.9:
            continue
        spans = [(now - (back + 1) * week, now - back * week) for back in range(4)]
        ids = [i for span in spans for i in api.matches_at(rank, *span, matches // 4)]
        recordings.fetch(folder, ids)
    folders = {rank: recordings.paths(PEER_RECORDINGS / str(rank)) for rank in RANKS}
    _save_peers(folders, averages)
    model = _learn_form(folders, averages)
    print(json.dumps(model["evaluation"], indent=1))


def _index_players() -> None:
    """List every report, so that the front page knows whom it can show."""
    reports = [json.loads(path.read_text()) for path in PLAYERS.glob("[0-9]*.json")]
    current = [summarize(r) for r in reports if r["schema_version"] == SCHEMA_VERSION]
    current.sort(key=lambda player: -player["last_match"])
    (PLAYERS / "index.json").write_text(json.dumps(current, separators=(",", ":")))


def replay_match(match_id: int, simulations: int, lines: int) -> None:
    """Simulate a real match from every tick and save it for the animation."""
    info = api.get(f"matches/{match_id}/metadata")["match_info"]
    match = from_api(info)
    heroes = {hero["id"]: hero for hero in api.get("assets/heroes")}
    names = {hero_id: hero["name"] for hero_id, hero in heroes.items()}
    path = OUT / f"match-{match_id}.json"
    model = _model()
    exported = export_match(model, match, names, simulations, lines, seed=match_id)
    exported["players"] = describe_players(info, names, exported["swing"])
    exported["fight"] = exported["fight_map"] = exported["situation"] = None
    city = api.get("assets/map")
    exported["city"] = describe_city(info, city)
    items = _items()
    exported["bought"] = big_purchases(info, items)
    _save_things(items, exported["bought"])
    MAP.write_text(json.dumps(outline_map(api.download(city["images"]["mid"]))))
    if exported["swing"]:
        # Only matches the model was not trained on, and never the one being shown.
        unseen = [other for other in _data()[1] if other.match_id != match_id]
        real = count_similar(model, unseen, exported["swing"])
        if exported["stakes"] and real:
            exported["stakes"] |= real
        began, ended = (exported["swing"][k] * TICK_SECONDS for k in ("start_tick", "end_tick"))
        fight = exported["fight"] = describe_fight(info, names, exported["swing"])
        if fight:
            began = fight["contact_s"]
            exported["fight_map"] = trace_fight(info, fight, ended, city["radius"])
            # Without the fight model (`futures fights`) the rest still works.
            odds = pickle.loads(FIGHTS.read_bytes()) if FIGHTS.exists() else None
            # The stakes are weighed at the start of the swing. If the fight began much later, the
            # match had changed by then and the two must not be compared.
            same_moment = (
                abs(fight["contact_s"] // TICK_SECONDS - exported["swing"]["start_tick"]) <= 1
            )
            fight["odds"] = None
            if odds and same_moment:
                fight["odds"] = judge_fight(odds, model, info, _costs(items), fight)
        exported["situation"] = describe_situation(info, names, items, began)
        exported["swing"]["undefended"] = count_undefended(info, exported["swing"])
    art.save_heroes(
        ICONS, [heroes[hero_id] for hero_id in match.heroes.ravel() if hero_id in heroes]
    )
    path.write_text(json.dumps(exported, separators=(",", ":")))
    print(path)


def _usual() -> dict:
    """What is usual in public matches, counted once from the recordings of `futures fights`."""
    if not USUAL.exists():
        saved = recordings.paths(RECORDINGS)
        if not saved:
            sys.exit("Run `futures fights` first: players are compared with its matches.")
        USUAL.write_text(json.dumps(usual_numbers(_model(), map(recordings.read, saved))))
    return json.loads(USUAL.read_text())


def _futures_of(match_id: int) -> list[dict]:
    """In a process of its own, since simulating is what takes the time."""
    path = TIMELINES / f"{match_id}.json"
    if path.exists() and path.stat().st_mtime > MODEL.stat().st_mtime:
        return json.loads(path.read_text())["futures"]  # the same model would give the same ones
    match = from_api(recordings.read(PLAYED / f"{match_id}.json.gz"))
    return simulate_match(_model(), match, simulations=60, lines=60, seed=match_id)[1]


def _is_newest(path: Path, version: int, sources: list[Path]) -> bool:
    """Whether a file was made by this version of the code, and after everything it is made from."""
    made_from = max((source.stat().st_mtime for source in sources if source.exists()), default=0)
    if not path.exists() or path.stat().st_mtime < made_from:
        return False
    with path.open() as file:  # the version comes first, and the rest is long
        return file.read(40).startswith(f'{{"schema_version":{version},')


def _save_walks(match_id: int, radius: float, items: dict[int, dict]) -> None:
    """How everyone moved and what they carried. No model matters here, so it is made only once."""
    path = WALKS / f"{match_id}.json"
    if _is_newest(path, WALKS_VERSION, [VISION / f"{match_id}.json"]):
        return
    movement = Movement(recordings.read(PLAYED / f"{match_id}.json.gz"))
    walks = walk_all(match_id, movement, radius, items, vision.read(VISION, match_id))
    path.write_text(json.dumps(walks, separators=(",", ":")))


def _has_timeline(match_id: int) -> bool:
    """Whether the match has one that was made with the models of today."""
    sources = [MODEL, FIGHTS, RISK, VISION / f"{match_id}.json"]
    return _is_newest(TIMELINES / f"{match_id}.json", PLAYED_VERSION, sources)


def learn_vision(account_id: int, count: int) -> None:
    """Fetch who was on whose map in the player's matches. It takes minutes a match, so it is on
    its own: `futures player` uses what has been fetched and does without the rest."""
    try:
        match_ids = api.latest_matches(account_id, count)
    except api.NoMatches as problem:
        sys.exit(str(problem))
    recordings.fetch(PLAYED, match_ids)
    saved = [path for i in match_ids if (path := PLAYED / f"{i}.json.gz").exists()]
    infos = [info for path in saved if (info := recordings.read(path)).get("match_paths")]
    vision.fetch(VISION, infos)
    known = sum(vision.read(VISION, info["match_id"]) is not None for info in infos)
    print(f"{VISION}: known for {known} of {len(infos)} matches")


def report(account_id: int, count: int) -> None:
    """Save what web/player.html shows about one player, and a timeline of each match."""
    if not FIGHTS.exists():
        sys.exit("Run `futures fights` first: it teaches the odds of fights.")
    if not (AVERAGES.exists() and PEERS.exists() and FORM.exists()):
        sys.exit("Run `futures peers` first: it counts what is usual at each rank.")
    peers = Peers.load(PEERS)
    if peers.counts.shape[1] != len(HABITS):
        sys.exit("The habits have changed. Run `futures peers` again to count what is usual.")
    updated_at = int(time.time())
    try:
        match_ids = api.latest_matches(account_id, count)
    except api.NoMatches as problem:
        sys.exit(str(problem))
    recordings.fetch(PLAYED, match_ids)
    saved = [path for i in match_ids if (path := PLAYED / f"{i}.json.gz").exists()]
    infos = [info for path in saved if (info := recordings.read(path)).get("match_paths")]
    if not infos:
        sys.exit(f"None of the {len(match_ids)} matches could be fetched.")
    heroes = {hero["id"]: hero for hero in api.get("assets/heroes")}
    names = {hero_id: hero["name"] for hero_id, hero in heroes.items()}
    if not RISK.exists():
        sys.exit("Run `futures risk` first: the deaths are told with it.")
    risk = pickle.loads(RISK.read_bytes())
    model, odds, items = _model(), pickle.loads(FIGHTS.read_bytes()), _items()
    costs = _costs(items)
    _save_things(items, [bought for info in infos for bought in big_purchases(info, items)])
    worn = {item for info in infos for one in info["players"] for *_, item in carried(one, items)}
    art.save_small_items(ITEMS, [items[i] for i in worn])
    city, real = api.get("assets/map"), RealFights(model, _data()[1])
    usual, steam = _usual(), api.steam_profile(account_id)
    for folder in (PLAYERS, TIMELINES, WALKS):
        folder.mkdir(parents=True, exist_ok=True)
    art.save_heroes(
        ICONS, [heroes[p["hero_id"]] for i in infos for p in i["players"] if p["hero_id"] in heroes]
    )
    MAP.write_text(json.dumps(outline_map(api.download(city["images"]["mid"]))))

    art.save_signs(SIGNS)
    art.save_opening(ICONS)
    art.save_scenes(SCENES)

    matches = []
    with ProcessPoolExecutor(WORKERS, initializer=threadpool_limits, initargs=(1,)) as pool:
        todo = {i["match_id"] for i in infos if not _has_timeline(i["match_id"])}
        simulated = {match_id: pool.submit(_futures_of, match_id) for match_id in todo}
        walked = [pool.submit(_save_walks, i["match_id"], city["radius"], items) for i in infos]
        for info in infos:
            match, movement = from_api(info), Movement(info)
            chances = model.chance(model.states(match))
            fights = list_fights(info, movement, chances, odds, costs, real, city["radius"])
            seen = vision.read(VISION, match.match_id)
            deaths = list_deaths(info, movement, risk, seen)
            matches.append(
                read_match(model, info, account_id, names, fights, deaths, city["radius"])
            )
            if match.match_id not in todo:
                continue
            maps = with_maps(info, movement, deaths, city["radius"], seen)
            timeline = export_played(
                match,
                chances,
                simulated.pop(match.match_id).result(),
                fights,
                maps,
                parting.with_maps(movement, parting.list_partings(movement), city["radius"]),
            )
            timeline["players"] = describe_players(info, names, None)
            timeline["city"] = describe_city(info, city)
            timeline["bought"] = big_purchases(info, items)
            path = TIMELINES / f"{match.match_id}.json"
            path.write_text(json.dumps(timeline, separators=(",", ":")))

    for one in walked:
        one.result()  # a failure there should not pass unnoticed
    badge = api.rank_badge(account_id)
    profile = {
        "name": steam["personaname"] if steam else f"Player {account_id}",
        "avatar": art.save_avatar(PLAYERS / f"{account_id}.jpg", steam),
        "rank": art.save_rank(RANK_PICTURES, badge),
    }
    others = {p["account_id"] for info in infos for p in info["players"]} - {account_id, 0}
    rank = badge // 10 or api.usual_rank(sorted(others)) or MIDDLE_RANK
    averages = json.loads(AVERAGES.read_text())
    played = sorted(info["start_time"] for info in infos)[len(infos) // 2]
    old = time.time() - played > OLD_DAYS * 86_400
    exported = report_player(
        account_id,
        profile,
        matches,
        usual,
        {"rank": rank, "name": art.rank_name(rank), "own": badge > 0, "old": old},
        averages,
        usual_from(averages, peers),
        json.loads(FORM.read_text()),
        api.career(account_id),
        updated_at,
        peers,
    )
    for hero in summarize(exported)["heroes"]:
        if hero in heroes:
            art.save_backdrop(ICONS, heroes[hero])
    path = PLAYERS / f"{account_id}.json"
    path.write_text(json.dumps(exported, separators=(",", ":")))
    _index_players()
    print(f"{path}: {len(matches)} of {len(match_ids)} matches, {len(todo)} new timelines")


def main() -> None:
    parser = argparse.ArgumentParser(prog="futures", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch").add_argument("--days", type=int, default=17)
    commands.add_parser("train")
    commands.add_parser("risk")
    commands.add_parser("measure")
    commands.add_parser("evaluate").add_argument("--matches", type=int, default=300)
    commands.add_parser("fights").add_argument("--matches", type=int, default=3600)
    commands.add_parser("peers").add_argument("--matches", type=int, default=180, help="per rank")
    one = commands.add_parser("match")
    one.add_argument("match_id", type=int)
    one.add_argument("--simulations", type=int, default=1000)
    one.add_argument("--lines", type=int, default=200, help="futures to draw per tick")
    player = commands.add_parser("player")
    player.add_argument("account_id", type=int)
    player.add_argument("--matches", type=int, default=100)
    sight = commands.add_parser("vision")
    sight.add_argument("account_id", type=int)
    sight.add_argument("--matches", type=int, default=100)
    commands.add_parser("demo").add_argument("account_ids", type=int, nargs="+")
    commands.add_parser("serve").add_argument("--port", type=int, default=8123)
    args = parser.parse_args()

    if args.command == "fetch":
        lake.fetch(RAW, args.days)
    elif args.command == "train":
        train()
    elif args.command == "fights":
        learn_fights(args.matches)
    elif args.command == "risk":
        learn_death_risk()
    elif args.command == "measure":
        measure()
    elif args.command == "peers":
        learn_peers(args.matches)
    elif args.command == "evaluate":
        known, held_out = _data()
        picked = held_out[:: max(1, len(held_out) // args.matches)][: args.matches]
        print(json.dumps(evaluate(_model(), known, picked), indent=1))
    elif args.command == "player":
        report(args.account_id, args.matches)
    elif args.command == "vision":
        learn_vision(args.account_id, args.matches)
    elif args.command == "demo":
        print(demo.build(Path("."), Path("dist/demo"), args.account_ids))
    elif args.command == "serve":
        print(f"http://localhost:{args.port}/web/")
        serve(args.port).serve_forever()
    else:
        replay_match(args.match_id, args.simulations, args.lines)
