# Auteur : Dana
import random
from typing import List, Optional

from .direction import Rotation

# Carte de base. Une carte ne déplace pas le robot elle-même : elle DIT au moteur quoi faire
# (engine.move ou engine.rotate). Ainsi les règles (murs, trous, poussées) restent dans le moteur.
class Card:
    name = "card"

    def execute(self, robot, engine) -> None:
        raise NotImplementedError

    def __repr__(self) -> str:
        return self.name

# "Avancer 1, 2 ou 3" : demande au moteur de déplacer le robot dans sa direction.
class MoveCard(Card):
    def __init__(self, steps: int):
        if steps not in (1, 2, 3):
            raise ValueError("a move card moves 1, 2 or 3 cells")
        self.steps = steps
        self.name = f"Move {steps}"

    def execute(self, robot, engine) -> None:
        engine.move(robot, robot.direction, self.steps)

# "Reculer" : une case dans la direction opposée, sans se retourner.
class BackUpCard(Card):
    name = "Back Up"

    def execute(self, robot, engine) -> None:
        engine.move(robot, robot.direction.opposite(), 1)

# "Tourner à droite / à gauche / Demi-tour" : change seulement la direction.
class TurnCard(Card):
    _NAMES = {Rotation.RIGHT: "Turn Right", Rotation.LEFT: "Turn Left", Rotation.U_TURN: "U-Turn"}

    def __init__(self, rotation: Rotation):
        self.rotation = rotation
        self.name = self._NAMES[rotation]

    def execute(self, robot, engine) -> None:
        engine.rotate(robot, self.rotation)

# Le paquet de 20 cartes de chaque robot. Changer les nombres ici change tout le jeu.
def standard_deck_cards() -> List[Card]:
    cards: List[Card] = []
    cards += [MoveCard(1) for _ in range(5)]
    cards += [MoveCard(2) for _ in range(3)]
    cards += [MoveCard(3) for _ in range(2)]
    cards += [BackUpCard() for _ in range(2)]
    cards += [TurnCard(Rotation.RIGHT) for _ in range(3)]
    cards += [TurnCard(Rotation.LEFT) for _ in range(3)]
    cards += [TurnCard(Rotation.U_TURN) for _ in range(2)]
    return cards

# Le paquet d'un robot : une pioche + une défausse. Quand la pioche est vide, on remélange la
# défausse. Le générateur aléatoire `rng` vient de la graine de la partie (engine/game.py) :
# même graine = même ordre des cartes = même partie (c'est ce qui rend le dashboard reproductible).
class Deck:
    def __init__(self, cards: Optional[List[Card]] = None, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()
        self.draw_pile: List[Card] = list(cards if cards is not None else standard_deck_cards())
        self.discard: List[Card] = []
        self.rng.shuffle(self.draw_pile)
    # Pioche n cartes (remélange la défausse si besoin).
    def draw(self, n: int) -> List[Card]:
        hand = []
        for _ in range(n):
            if not self.draw_pile:
                self._reshuffle()
                if not self.draw_pile:
                    break
            hand.append(self.draw_pile.pop())
        return hand
    # Les cartes jouées ou non choisies retournent dans la défausse.
    def discard_all(self, cards: List[Card]) -> None:
        self.discard.extend(cards)
    # La défausse devient la nouvelle pioche, mélangée.
    def _reshuffle(self) -> None:
        self.draw_pile, self.discard = self.discard, []
        self.rng.shuffle(self.draw_pile)

    def __len__(self) -> int:
        return len(self.draw_pile) + len(self.discard)
