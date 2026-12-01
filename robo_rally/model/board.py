# Auteur : Dana
from collections import Counter
from pathlib import Path
from typing import Dict, List

from .position import Position
from .tiles import CheckpointTile, Tile, tile_from_token


class Board:
    SIZE = 12
    # grid[y][x] = la case. On vérifie la taille, on repère les 3 checkpoints une fois pour toutes.
    # `terrain` est rempli par model/terrain.py (OPEN, HOLES, WALLS ou FULL) : stats.py s'en sert pour
    # ranger les résultats par terrain dans le dashboard.
    def __init__(self, grid: List[List[Tile]]):
        if len(grid) != self.SIZE or any(len(row) != self.SIZE for row in grid):
            raise ValueError(f"board must be {self.SIZE} x {self.SIZE}")
        self._grid = grid
        self.checkpoints: Dict[int, Position] = self._find_checkpoints()
        self.terrain = None
    # Construit le plateau à partir du texte de la carte : une ligne par rangée, symboles séparés
    # par des espaces, lignes commençant par ';' ignorées (commentaires / légende).
    @classmethod
    def from_text(cls, text: str) -> "Board":
        rows = []
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith(";"):
                continue
            rows.append([tile_from_token(token) for token in line.split()])
        return cls(rows)
    # Lit le fichier puis délègue à from_text.
    @classmethod
    def from_file(cls, path) -> "Board":
        return cls.from_text(Path(path).read_text(encoding="utf-8"))
    # La position est-elle dans le plateau 12 x 12 ? (x et y entre 0 et 11)
    # Ne lit pas la grille, seulement les coordonnées. Utilisée par tile_at, et par les règles
    # (try_step, push, activate_conveyors dans engine/rules.py) : si la case visée est hors
    # du plateau, le robot est éliminé.
    def in_bounds(self, pos: Position) -> bool:
        return 0 <= pos.x < self.SIZE and 0 <= pos.y < self.SIZE
    # La case à une position. Hors du plateau -> erreur 
    # si la case visée est hors du plateau, le robot est éliminé, 
    # sinon ils appellent tile_at pour savoir quelle case il rejoint.
    def tile_at(self, pos: Position) -> Tile:
        if not self.in_bounds(pos):
            raise IndexError(f"{pos} is outside the board")
        return self._grid[pos.y][pos.x]
    # Parcourt les 144 positions
    def positions(self):
        for y in range(self.SIZE):
            for x in range(self.SIZE):
                yield Position(x, y)
    # Combien de cases de chaque type
    def count_tiles(self) -> Counter:
        return Counter(type(self.tile_at(p)).__name__ for p in self.positions())
    # Trouve les checkpoints et vérifie qu'il y a exactement 1, 2 et 3, chacun une seule fois.
    def _find_checkpoints(self) -> Dict[int, Position]:
        found = {}
        for pos in self.positions():
            tile = self.tile_at(pos)
            if isinstance(tile, CheckpointTile):
                if tile.number in found:
                    raise ValueError(f"checkpoint {tile.number} appears twice")
                found[tile.number] = pos
        if sorted(found) != [1, 2, 3]:
            raise ValueError(f"board needs checkpoints 1, 2 and 3, found {sorted(found)}")
        return found
