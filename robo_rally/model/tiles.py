# Auteur : Dana
from enum import Enum
from typing import Optional

from .direction import Direction, Rotation


class BonusType(Enum):
    SHIELD = "S"    # protects against the next push
    BOOST = "T"    # +1 cell on the next move card (Turbo)
    REPAIR = "K"    # repairs the robot
    JUMP = "J"    # allows the robot to jump over obstacles
    REGEN = "R"    # regenerates the robot's health +1 PV

# Case de base = sol normal. Chaque case répond à 2 questions posées par le moteur :
# blocks() "est-ce qu'on peut entrer ?" et is_hole() "est-ce qu'on tombe ?". Grâce à ce
# polymorphisme, le moteur n'a jamais besoin de tester le type exact de la case.
class Tile:
    def blocks(self) -> bool:
        return False

    def is_hole(self) -> bool:
        return False

    @property
    def symbol(self) -> str:
        return "."

# Sol normal : rien ne se passe (garde le comportement par défaut de Tile).
class NormalTile(Tile):
    pass

# Mur : bloque le passage. 
class WallTile(Tile):
    def blocks(self) -> bool:
        return True

    @property
    def symbol(self) -> str:
        return "#"

# Trou : un robot qui y entre est éliminé. 
class HoleTile(Tile):
    def is_hole(self) -> bool:
        return True

    @property
    def symbol(self) -> str:
        return "O"

# Tapis roulant : en fin de tour, le moteur (rules.activate_conveyors) avance le robot
# d'une case dans `direction` et le tourne dans ce sens. 
class ConveyorTile(Tile):
    def __init__(self, direction: Direction, turn: Optional[Rotation] = None):
        self.direction = direction
        self.turn = turn

    @property
    def curved(self) -> bool:
        return self.turn is not None

    @property
    def symbol(self) -> str:
        prefix = {None: "", Rotation.RIGHT: "r", Rotation.LEFT: "l"}[self.turn]
        return prefix + self.direction.arrow

# Case bonus. Le fait qu'elle soit déjà ramassée est stocké dans GameState.used_bonuses,
# pas ici : les cases ne changent jamais, le plateau peut donc être partagé entre les copies du jeu
# que fabrique l'IA (simulation) et le dashboard.
class BonusTile(Tile):
    def __init__(self, bonus: BonusType):
        self.bonus = bonus

    @property
    def symbol(self) -> str:
        return self.bonus.value

# Checkpoint 1, 2 ou 3 : les robots doivent les valider dans l'ordre (voir robot.validate_checkpoint).
class CheckpointTile(Tile):
    def __init__(self, number: int):
        if number not in (1, 2, 3):
            raise ValueError(f"checkpoint number must be 1, 2 or 3, got {number}")
        self.number = number

    @property
    def symbol(self) -> str:
        return str(self.number)

# Traduit un symbole du fichier de carte en objet case. Appelé par Board.from_text pour
# chaque symbole. L'ordre des tests compte : les bonus (lettres) avant les flèches de tapis.
def tile_from_token(token: str) -> Tile:
    if token == ".":
        return NormalTile()
    if token == "#":
        return WallTile()
    if token == "O":
        return HoleTile()
    if token in ("1", "2", "3"):
        return CheckpointTile(int(token))
    for bonus in BonusType:
        if token == bonus.value:
            return BonusTile(bonus)
    if len(token) == 1:
        return ConveyorTile(Direction.from_arrow(token))
    if len(token) == 2 and token[0] in "rl":
        turn = Rotation.RIGHT if token[0] == "r" else Rotation.LEFT
        return ConveyorTile(Direction.from_arrow(token[1]), turn)
    raise ValueError(f"unknown map token: {token!r}")
