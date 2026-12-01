# Auteur : Dana
from enum import Enum

from .board import Board
from .tiles import NormalTile

# Les 4 configurations. La valeur ("open", ...) sert de nom dans les fichiers de résultats
# (results/*.json) et pour l'option --terrain.
class Terrain(Enum):
    OPEN = "open"
    HOLES = "holes"
    WALLS = "walls"
    FULL = "full"

    @property
    def label(self) -> str:
        return _LABELS[self]
    # Les murs restent sur les terrains 3 (murs seulement) et 4 (complet).
    @property
    def keeps_walls(self) -> bool:
        return self in (Terrain.WALLS, Terrain.FULL)
    # Les trous restent sur les terrains 2 (trous seulement) et 4 (complet).
    @property
    def keeps_holes(self) -> bool:
        return self in (Terrain.HOLES, Terrain.FULL)
    # Retrouve un terrain par son nom ("walls"), son numéro ("3") ou son libellé.
    @staticmethod
    def from_name(name: str) -> "Terrain":
        for i, terrain in enumerate(Terrain, start=1):
            if name.lower() in (terrain.value, str(i), terrain.label.lower()):
                return terrain
        raise ValueError(f"unknown terrain {name!r}, choose from {[t.value for t in Terrain]}")

# Libellés anglais (l'interface PySide6 a ses propres libellés français dans qt/textes.py).
_LABELS = {
    Terrain.OPEN: "1 · No obstacles",
    Terrain.HOLES: "2 · Holes only",
    Terrain.WALLS: "3 · Walls only",
    Terrain.FULL: "4 · Full (walls + holes)",
}

# Construit un NOUVEAU plateau : on recopie la carte case par case et on remplace par du sol
# uniquement les murs (si le terrain ne les garde pas) et les trous (idem).
# Les tapis, checkpoints, bonus et cases de départ ne bougent jamais : c'est ce qui rend la
# comparaison du dashboard équitable entre les 4 terrains.
def apply_terrain(reference: Board, terrain: Terrain) -> Board:
    # Une seule case "sol" partagée : les cases ne changent jamais, on peut la réutiliser.
    floor = NormalTile()
    grid = []
    for y in range(Board.SIZE):
        row = []
        for x in range(Board.SIZE):
            tile = reference._grid[y][x]
            removed = (tile.blocks() and not terrain.keeps_walls) or (tile.is_hole() and not terrain.keeps_holes)
            row.append(floor if removed else tile)
        grid.append(row)
    # On note le terrain sur le plateau pour que stats.py sache dans quel groupe ranger la partie.
    board = Board(grid)
    board.terrain = terrain
    return board
