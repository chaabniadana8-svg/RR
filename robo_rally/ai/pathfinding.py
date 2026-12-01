# Auteur : Dana
from collections import deque
from typing import Dict, List

from ..model import Board, Direction, Position

# Valeur donnée aux cases qu'on ne peut pas atteindre (murs, trous, zones fermées).
UNREACHABLE = 99

# dist[n][y][x] = nombre de pas pour aller de (x, y) au checkpoint n.
# leg[n] = longueur du trajet du checkpoint n au checkpoint n+1.

class DistanceMap:
    def __init__(self, board: Board):
        self.board = board
        self.dist: Dict[int, List[List[int]]] = {n: self._bfs(pos) for n, pos in board.checkpoints.items()}
        self.leg = {n: self.distance(board.checkpoints[n], n + 1) for n in (1, 2)}
    # Parcours en largeur PARTANT du checkpoint : on visite les cases par "vagues" (distance 1,
    # puis 2, ...). La file (deque) garantit que chaque case reçoit la plus petite distance.
    # On ne traverse ni mur ni trou.
    def _bfs(self, start: Position) -> List[List[int]]:
        size = self.board.SIZE
        dist = [[UNREACHABLE] * size for _ in range(size)]
        dist[start.y][start.x] = 0
        queue = deque([start])
        while queue:
            pos = queue.popleft()
            for direction in Direction:
                nxt = pos.step(direction)
                if not self.board.in_bounds(nxt) or dist[nxt.y][nxt.x] != UNREACHABLE:
                    continue
                tile = self.board.tile_at(nxt)
                if tile.blocks() or tile.is_hole():
                    continue
                dist[nxt.y][nxt.x] = dist[pos.y][pos.x] + 1
                queue.append(nxt)
        return dist
    # Distance d'une case au checkpoint (UNREACHABLE hors du plateau).
    def distance(self, pos: Position, checkpoint: int) -> int:
        if not self.board.in_bounds(pos):
            return UNREACHABLE
        return self.dist[checkpoint][pos.y][pos.x]
    # Ce qu'il reste de TOUTE la course : jusqu'au prochain checkpoint, puis de checkpoint en
    # checkpoint jusqu'au 3e. C'est la mesure de progression des deux IA.
    def remaining(self, pos: Position, next_cp: int) -> int:
        if next_cp > 3:
            return 0
        return self.distance(pos, next_cp) + sum(self.leg[n] for n in range(next_cp, 3))
