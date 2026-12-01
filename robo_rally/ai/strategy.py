# Auteur : Sydney
import random
from abc import ABC, abstractmethod
from typing import List, Optional

from ..model import Card, GameState, Robot


class Strategy(ABC):
    name = "strategy"
    interactive = False

    @abstractmethod
    def choose(self, state: GameState, robot: Robot, hand: List[Card], size: int) -> Optional[List[Card]]:
        pass


class RandomStrategy(Strategy):
    name = "Random"

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def choose(self, state, robot, hand, size):
        return self.rng.sample(hand, size)


class HumanStrategy(Strategy):
    name = "Human"
    interactive = True

    def choose(self, state, robot, hand, size):
        return None
