# Auteur : Dana
from dataclasses import dataclass
from typing import List

from .. import config
from ..engine import GameEvent, RulesEngine
from ..model import Card, GameState, Robot

# Résultat d'une simulation : la copie du jeu après le tour, le robot copié, les événements.
@dataclass
class SimResult:
    state: GameState
    robot: Robot
    events: List[GameEvent]

# Étapes : copier le jeu -> jouer les cartes une par une (on s'arrête si le robot tombe) ->
# tapis roulants de fin de tour. Le vrai jeu n'est jamais modifié.
def simulate(state: GameState, robot_id: str, program: List[Card]) -> SimResult:
    copy = state.clone()
    engine = RulesEngine(copy)
    robot = copy.robot_by_id(robot_id)
    for card in program:
        engine.execute_card(robot, card)
        if config.CONVEYORS_AFTER_EACH_CARD:
            engine.activate_conveyors()
        if not robot.on_board():
            break
    if not config.CONVEYORS_AFTER_EACH_CARD and robot.on_board():
        engine.activate_conveyors()
    return SimResult(copy, robot, engine.events)
