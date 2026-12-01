# Auteur : Sydney
import json
from pathlib import Path
from typing import Dict, List, Tuple

from ..model import (BackUpCard, Board, BonusType, Card, Direction, GameState, MoveCard, Position, Robot,
                     RobotStatus, Rotation, Team, Terrain, TurnCard, apply_terrain)

DECISIONS_FILE = Path(__file__).resolve().parents[2] / "results" / "human_decisions.jsonl"

CARDS = {"Move 1": lambda: MoveCard(1), "Move 2": lambda: MoveCard(2), "Move 3": lambda: MoveCard(3),
         "Back Up": BackUpCard, "Turn Right": lambda: TurnCard(Rotation.RIGHT),
         "Turn Left": lambda: TurnCard(Rotation.LEFT), "U-Turn": lambda: TurnCard(Rotation.U_TURN)}


def card_from_name(name: str) -> Card:
    return CARDS[name]()


def decision_to_dict(state: GameState, robot_id: str, hand: List[Card], program: List[Card],
                     seed: int) -> Dict:
    terrain = state.board.terrain or Terrain.FULL
    return {
        "seed": seed,
        "terrain": terrain.value,
        "turn": state.turn,
        "robot": robot_id,
        "hand": [card.name for card in hand],
        "program": [card.name for card in program],
        "used_bonuses": [[p.x, p.y] for p in sorted(state.used_bonuses, key=lambda p: (p.x, p.y))],
        "robots": [{"id": r.id, "team": r.team_id, "x": r.position.x, "y": r.position.y,
                    "direction": r.direction.name, "status": r.status.value, "next_cp": r.next_cp,
                    "bonuses": [b.value for b in r.bonuses], "hp": r.hp} for r in state.robots()],
    }


def save_decision(record: Dict, path=DECISIONS_FILE) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def load_decisions(path=DECISIONS_FILE) -> List[Dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rebuild(record: Dict, reference: Board) -> Tuple[GameState, str, List[Card], List[Card]]:
    board = apply_terrain(reference, Terrain(record["terrain"]))
    teams = []
    for team_id in (1, 2):
        robots = [Robot(r["id"], r["team"], Position(r["x"], r["y"]), Direction[r["direction"]],
                        RobotStatus(r["status"]), r["next_cp"], [BonusType(b) for b in r["bonuses"]], [], r["hp"])
                  for r in record["robots"] if r["team"] == team_id]
        teams.append(Team(team_id, f"Team {team_id}", robots))
    state = GameState(board, teams, record["turn"], used_bonuses={Position(x, y) for x, y in record["used_bonuses"]})
    hand = [card_from_name(name) for name in record["hand"]]
    program = [card_from_name(name) for name in record["program"]]
    return state, record["robot"], hand, program
