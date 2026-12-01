# Auteur : Dana
from dataclasses import dataclass, field
from typing import List, Optional, Set

from .board import Board
from .tiles import BonusTile
from .direction import Direction
from .position import Position
from .robot import Robot, Team

START_POSITIONS = {
    1: [(Position(0, 0), Direction.EAST), (Position(0, 1), Direction.EAST)],
    2: [(Position(11, 11), Direction.WEST), (Position(11, 10), Direction.WEST)],
}

# over = la partie est finie ; winner = l'équipe gagnante (None si match nul ou en cours).
@dataclass
class GameState:
    board: Board
    teams: List[Team]
    turn: int = 0
    winner: Optional[Team] = None
    over: bool = False
    used_bonuses: Set[Position] = field(default_factory=set)
    # Crée l'état de départ : 2 équipes de 2 robots, placés sur leurs cases de départ.
    @classmethod
    def new_game(cls, board: Board) -> "GameState":
        teams = []
        for team_id, starts in START_POSITIONS.items():
            robots = [
                Robot(id=f"R{i}_E{team_id}", team_id=team_id, position=pos, direction=facing)
                for i, (pos, facing) in enumerate(starts, start=1)
            ]
            teams.append(Team(id=team_id, name=f"Team {team_id}", robots=robots))
        return cls(board=board, teams=teams)
    # Les 4 robots dans l'ordre R1_E1, R2_E1, R1_E2, R2_E2 (même ordre que les tableaux de l'interface).
    def robots(self) -> List[Robot]:
        return [r for team in self.teams for r in team.robots]
    # Seulement les robots encore en jeu.
    def robots_on_board(self) -> List[Robot]:
        return [r for r in self.robots() if r.on_board()]
    # Le robot sur une case, ou None. Sert aux poussées et aux tapis.
    def robot_at(self, pos: Position) -> Optional[Robot]:
        for robot in self.robots_on_board():
            if robot.position == pos:
                return robot
        return None
    # Retrouve un robot par son identifiant (les événements ne contiennent que l'identifiant).
    def robot_by_id(self, robot_id: str) -> Robot:
        for robot in self.robots():
            if robot.id == robot_id:
                return robot
        raise KeyError(robot_id)
    # Vrai si la case est un bonus qui n'a pas encore été ramassé.
    def bonus_available(self, pos: Position) -> bool:
        return isinstance(self.board.tile_at(pos), BonusTile) and pos not in self.used_bonuses
    # Copie bon marché du jeu pour l'IA : les robots sont copiés, le plateau est partagé (il ne
    # change jamais). Le Perceptron fait des centaines de copies par tour (ai/simulator.py).
    def clone(self) -> "GameState":
        teams = [Team(t.id, t.name, [r.copy() for r in t.robots]) for t in self.teams]
        winner = next((t for t in teams if self.winner and t.id == self.winner.id), None)
        return GameState(self.board, teams, self.turn, winner, self.over, set(self.used_bonuses))
    # Dessin du plateau en texte pour le mode console (python main.py --console).
    def render(self) -> str:
        lines = ["    " + " ".join(f"{x:<2}" for x in range(Board.SIZE))]
        for y in range(Board.SIZE):
            cells = []
            for x in range(Board.SIZE):
                pos = Position(x, y)
                robot = self.robot_at(pos)
                if robot:
                    text = robot.label + robot.direction.arrow
                elif pos in self.used_bonuses:
                    text = "."
                else:
                    text = self.board.tile_at(pos).symbol
                cells.append(f"{text:<2}")
            lines.append(f"{y:>2}  " + " ".join(cells).rstrip())
        for robot in self.robots():
            status = robot.status.value if not robot.finished() else "finished"
            lines.append(
                f"  {robot.label} = {robot.id} at {robot.position} facing {robot.direction.name.lower()}, "
                f"next CP {min(robot.next_cp, 3) if not robot.finished() else '-'}, {status}"
                + (f", bonuses {[b.name for b in robot.bonuses]}" if robot.bonuses else "")
            )
        return "\n".join(lines)
