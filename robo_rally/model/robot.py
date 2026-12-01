# Auteur : Dana
from dataclasses import dataclass, field
from enum import Enum
from typing import List

from .. import config
from .direction import Direction
from .position import Position
from .tiles import BonusType
# Numéro du dernier checkpoint : next_cp = 4 veut dire "course terminée".
LAST_CHECKPOINT = 3

# Les 3 états d'un robot. DAMAGED = il lui manque des PV (il ne joue alors que 2 cartes).
class RobotStatus(Enum):
    ACTIVE = "active"
    DAMAGED = "damaged"
    ELIMINATED = "eliminated"

# @dataclass écrit automatiquement __init__ à partir des champs ci-dessous.
# id "R1_E1" = robot 1 de l'équipe 1. next_cp = prochain checkpoint à valider.
# bonuses = bonus ramassés et pas encore utilisés. program = les cartes choisies ce tour-ci.
@dataclass
class Robot:
    id: str
    team_id: int
    position: Position
    direction: Direction
    status: RobotStatus = RobotStatus.ACTIVE
    next_cp: int = 1
    bonuses: List[BonusType] = field(default_factory=list)
    program: list = field(default_factory=list)
    hp: int = config.MAX_HP
    # Un robot éliminé (trou, bord, 0 PV) reste dans la liste mais n'est plus "sur le plateau".
    def on_board(self) -> bool:
        return self.status != RobotStatus.ELIMINATED
    # Vrai quand les 3 checkpoints sont validés.
    def finished(self) -> bool:
        return self.next_cp > LAST_CHECKPOINT

    # Un checkpoint ne compte que si c'est le PROCHAIN dans l'ordre (1, puis 2, puis 3).
    # Renvoie True si on l'a validé : le moteur publie alors l'événement CHECKPOINT (journal, bilan, stats).
    def validate_checkpoint(self, number: int) -> bool:
        if number == self.next_cp:
            self.next_cp += 1
            return True
        return False
    # Les bonus sont une liste : un robot peut en porter plusieurs, même deux fois le même.
    def has_bonus(self, bonus: BonusType) -> bool:
        return bonus in self.bonuses
    # Consomme un exemplaire du bonus s'il en a un. Renvoie True si c'est le cas.
    def use_bonus(self, bonus: BonusType) -> bool:
        if bonus in self.bonuses:
            self.bonuses.remove(bonus)
            return True
        return False
    # Copie indépendante (les listes sont copiées aussi). Utilisée par GameState.clone() : l'IA
    # teste ses cartes sur une copie du jeu sans jamais toucher aux vrais robots.
    def copy(self) -> "Robot":
        return Robot(self.id, self.team_id, self.position, self.direction, self.status,
                     self.next_cp, list(self.bonuses), list(self.program), self.hp)
    # Lettre du robot : a, b pour l'équipe 1 et C, D pour l'équipe 2. Elle choisit aussi l'image
    # (robot_a_N.png, ...) dans qt/plateau.py et ui/.
    @property
    def label(self) -> str:
        number = int(self.id[1])
        letter = "ab"[number - 1] if self.team_id == 1 else "CD"[number - 1]
        return letter

# Une équipe = un numéro, un nom et ses 2 robots.
@dataclass
class Team:
    id: int
    name: str
    robots: List[Robot]
    # Plus aucun robot en jeu : cette équipe ne peut plus gagner.
    def robots_on_board(self) -> List[Robot]:
        return [r for r in self.robots if r.on_board()]

    def is_out(self) -> bool:
        return not self.robots_on_board()
    # Règle de victoire (relais) : TOUS les robots encore en jeu ont validé les 3 checkpoints.
    # Un robot éliminé ne compte plus : l'autre peut gagner seul. Appelée par rules.check_victory().
    def has_won(self) -> bool:
        alive = self.robots_on_board()
        return bool(alive) and all(r.finished() for r in alive)
