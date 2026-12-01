# Auteur : Sydney
import csv
import json
import random
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional

from .ai import make_strategy
from .engine import EventType, Game
from .model import Board, Terrain, apply_terrain

AI_PLAYERS = {"ai": "Perceptron", "oracle": "Oracle"}
MATCHUPS = {"duel": "Perceptron vs Oracle", "vs_random": "Each AI vs Random"}
RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"

METRICS = [
    ("games", "Games played"),
    ("win_rate", "Win rate (%)"),
    ("draw_rate", "Draw rate (%)"),
    ("loss_rate", "Loss rate (%)"),
    ("turns", "Turns per game"),
    ("checkpoints", "Checkpoints reached / game"),
    ("finished", "Robots that finished / game"),
    ("falls_hole", "Falls in a hole / game"),
    ("falls_edge", "Falls off the board / game"),
    ("destroyed", "Destroyed (0 HP) / game"),
    ("robots_lost", "Robots lost / game"),
    ("wall_bumps", "Wall collisions / game"),
    ("damage_taken", "Damage taken (HP lost) / game"),
    ("hp_left", "HP left at the end / game"),
    ("pushed", "Times pushed / game"),
    ("repairs", "Repairs / game"),
    ("regens", "Regenerations (+1 HP) / game"),
    ("bonuses", "Bonuses picked / game"),
    ("jumps", "Jumps / game"),
    ("conveyed", "Conveyor moves / game"),
]
METRIC_LABELS = dict(METRICS)
COUNTED = [key for key, _ in METRICS if key not in ("games", "win_rate", "draw_rate", "loss_rate", "turns")]


@dataclass
class TeamRecord:
    player: str
    team_id: int
    result: str = "draw"
    counts: Dict[str, int] = field(default_factory=lambda: dict.fromkeys(COUNTED, 0))


@dataclass
class GameRecord:
    terrain: str
    matchup: str
    seed: int
    turns: int
    winner_team: Optional[int]
    teams: List[TeamRecord]


class GameRecorder:
    def __init__(self, game: Game, players: Dict[int, str]):
        self.game = game
        self.records = {team_id: TeamRecord(player, team_id) for team_id, player in players.items()}
        game.bus.subscribe(self.on_event)

    def _count(self, robot_id: Optional[str], key: str, n: int = 1) -> None:
        if robot_id is None:
            return
        record = self.records.get(self.game.state.robot_by_id(robot_id).team_id)
        if record is not None:
            record.counts[key] += n

    def on_event(self, event) -> None:
        t = event.type
        if t is EventType.ELIMINATED:
            cause = event.data.get("cause")
            self._count(event.robot_id, {"hole": "falls_hole", "edge": "falls_edge",
                                         "destroyed": "destroyed"}[cause])
        elif t is EventType.BLOCKED:
            self._count(event.robot_id, "wall_bumps")
        elif t is EventType.DAMAGED:
            self._count(event.robot_id, "damage_taken")
        elif t is EventType.PUSHED:
            self._count(event.robot_id, "pushed")
        elif t is EventType.REPAIRED:
            self._count(event.robot_id, "repairs")
        elif t is EventType.REGENERATED:
            self._count(event.robot_id, "regens")
        elif t is EventType.BONUS_PICKED:
            self._count(event.robot_id, "bonuses")
        elif t is EventType.JUMPED:
            self._count(event.robot_id, "jumps")
        elif t is EventType.CONVEYED:
            self._count(event.robot_id, "conveyed")

    def finish(self) -> List[TeamRecord]:
        state = self.game.state
        for record in self.records.values():
            robots = [r for r in state.robots() if r.team_id == record.team_id]
            record.counts["checkpoints"] = sum(r.next_cp - 1 for r in robots)
            record.counts["finished"] = sum(1 for r in robots if r.finished() and r.on_board())
            record.counts["robots_lost"] = sum(1 for r in robots if not r.on_board())
            record.counts["hp_left"] = sum(r.hp for r in robots)
            if state.winner is not None:
                record.result = "win" if state.winner.id == record.team_id else "loss"
        return list(self.records.values())


def play_game(board: Board, players: Dict[int, str], seed: int, matchup: str) -> GameRecord:
    strategies = {team_id: make_strategy(kind, random.Random(seed * 10 + team_id))
                  for team_id, kind in players.items()}
    game = Game(board, strategies, seed=seed)
    recorder = GameRecorder(game, {t: k for t, k in players.items() if k in AI_PLAYERS})
    game.play_to_end()
    state = game.state
    return GameRecord(board.terrain.value if board.terrain else "custom", matchup, seed, state.turn,
                      state.winner.id if state.winner else None, recorder.finish())


def schedule(seeds: Iterable[int], matchup: str):
    for seed in seeds:
        if matchup == "duel":
            yield seed, {1: "ai", 2: "oracle"}
            yield seed, {1: "oracle", 2: "ai"}
        elif matchup == "vs_random":
            for player in AI_PLAYERS:
                yield seed, {1: player, 2: "random"}
                yield seed, {1: "random", 2: player}
        else:
            raise ValueError(f"unknown matchup {matchup!r}, choose from {list(MATCHUPS)}")


def run_comparison(reference: Board, seeds: List[int], matchup: str = "duel",
                   terrains: Iterable[Terrain] = tuple(Terrain),
                   progress: Optional[Callable[[int, int, str], None]] = None,
                   should_stop: Optional[Callable[[], bool]] = None) -> List[GameRecord]:
    terrains = list(terrains)
    plan = list(schedule(seeds, matchup))
    total, done, records = len(plan) * len(terrains), 0, []
    for terrain in terrains:
        board = apply_terrain(reference, terrain)
        for seed, players in plan:
            if should_stop is not None and should_stop():
                return records
            records.append(play_game(board, players, seed, matchup))
            done += 1
            if progress is not None:
                progress(done, total, terrain.label)
    return records


def summarize(records: List[GameRecord]) -> Dict[str, Dict[str, Dict[str, float]]]:
    grouped: Dict[str, Dict[str, list]] = {}
    for game in records:
        for team in game.teams:
            grouped.setdefault(game.terrain, {}).setdefault(team.player, []).append((game, team))
    summary = {}
    for terrain, by_player in grouped.items():
        summary[terrain] = {}
        for player, rows in by_player.items():
            n = len(rows)
            values = {"games": n,
                      "win_rate": 100.0 * sum(t.result == "win" for _, t in rows) / n,
                      "draw_rate": 100.0 * sum(t.result == "draw" for _, t in rows) / n,
                      "loss_rate": 100.0 * sum(t.result == "loss" for _, t in rows) / n,
                      "turns": sum(g.turns for g, _ in rows) / n}
            for key in COUNTED:
                values[key] = sum(t.counts[key] for _, t in rows) / n
            summary[terrain][player] = values
    return summary


def save(records: List[GameRecord], seeds: List[int], matchup: str, folder: Optional[Path] = None) -> Path:
    folder = Path(folder) if folder is not None else RESULTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = folder / f"comparison_{matchup}_{stamp}"
    data = {"matchup": matchup, "seeds": seeds, "games": [asdict(r) for r in records],
            "summary": summarize(records)}
    base.with_suffix(".json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with base.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["terrain", "player"] + [label for _, label in METRICS])
        for terrain, by_player in data["summary"].items():
            for player, values in by_player.items():
                writer.writerow([terrain, AI_PLAYERS[player]] + [round(values[k], 3) for k, _ in METRICS])
    return base.with_suffix(".json")


def format_table(summary) -> str:
    lines = []
    for terrain in Terrain:
        if terrain.value not in summary:
            continue
        by_player = summary[terrain.value]
        players = [p for p in AI_PLAYERS if p in by_player]
        lines.append(f"\n{terrain.label}")
        lines.append("  " + "".ljust(32) + "".join(AI_PLAYERS[p].rjust(12) for p in players))
        for key, label in METRICS:
            lines.append("  " + label.ljust(32) + "".join(f"{by_player[p][key]:12.2f}" for p in players))
    return "\n".join(lines)
