# Auteur : Dana
from enum import Enum

# Une rotation est un nombre de quarts de tour : +1 = droite, -1 = gauche, 2 = demi-tour.
# Utilisée par les cartes "Tourner" et par les tapis courbés.
class Rotation(Enum):
    RIGHT = 1
    LEFT = -1
    U_TURN = 2

# Une direction est un nombre de 0 à 3, dans le sens des aiguilles d'une montre.
# Grâce à ces nombres, tourner revient à faire une addition modulo 4 (voir rotate).
class Direction(Enum):
    NORTH = 0
    EAST = 1
    SOUTH = 2
    WEST = 3
    # Tourner = ajouter le nombre de quarts de tour puis garder le reste de la division par 4.
    # Exemple : OUEST (3) + droite (1) = 4 -> 4 % 4 = 0 = NORD.
    def rotate(self, rotation: Rotation) -> "Direction":
        return Direction((self.value + rotation.value) % 4)
    # Raccourcis lisibles pour les rotations les plus courantes.
    def turn_right(self) -> "Direction":
        return self.rotate(Rotation.RIGHT)

    def turn_left(self) -> "Direction":
        return self.rotate(Rotation.LEFT)

    def opposite(self) -> "Direction":
        return self.rotate(Rotation.U_TURN)
    # Déplacement (dx, dy) d'une case dans cette direction. y augmente vers le SUD :
    # (0, 0) est le coin en haut à gauche, comme sur l'écran.
    def delta(self) -> tuple:
        return _DELTAS[self]
    # Flèche utilisée dans les fichiers de carte (maps/level1.txt) et l'affichage console.
    @property
    def arrow(self) -> str:
        return _ARROWS[self]
    # Opération inverse : '>' -> EST. Sert à lire les tapis roulants dans le fichier de carte.
    @staticmethod
    def from_arrow(char: str) -> "Direction":
        for direction, arrow in _ARROWS.items():
            if arrow == char:
                return direction
        raise ValueError(f"not an arrow: {char!r}")

# Tables de correspondance direction -> (dx, dy) et direction -> flèche.
_DELTAS = {
    Direction.NORTH: (0, -1),
    Direction.EAST: (1, 0),
    Direction.SOUTH: (0, 1),
    Direction.WEST: (-1, 0),
}

_ARROWS = {
    Direction.NORTH: "^",
    Direction.EAST: ">",
    Direction.SOUTH: "v",
    Direction.WEST: "<",
}
