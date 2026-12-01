# Auteur : Dana
from dataclasses import dataclass

from .direction import Direction


@dataclass(frozen=True)
class Position:
    x: int
    y: int
    # Case voisine dans une direction (n cases plus loin si n > 1). Ne vérifie PAS les bords :
    # c'est le moteur (rules.py) qui décide si la case existe et ce qui s'y passe.
    def step(self, direction: Direction, n: int = 1) -> "Position":
        dx, dy = direction.delta()
        return Position(self.x + dx * n, self.y + dy * n)
    # Distance de Manhattan |dx| + |dy| , sans tenir compte des obstacles.
    # Les IA utilisent le BFS (ai/pathfinding.py) ; celle-ci sert à vérifier qu'un tapis
    # déplace d'une seule case (ui/animation.py) et dans les tests.
    def manhattan(self, other: "Position") -> int:
        return abs(self.x - other.x) + abs(self.y - other.y)
    # Texte "(x,y)" affiché dans le journal, le tableau des robots et le bilan.
    def __str__(self) -> str:
        return f"({self.x},{self.y})"
