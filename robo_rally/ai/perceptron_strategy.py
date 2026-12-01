# Auteur : Sydney
import random
from itertools import permutations
from typing import Optional

from .features import as_vector, extract
from .pathfinding import DistanceMap
from .perceptron import Perceptron
from .simulator import simulate
from .strategy import Strategy


class PerceptronStrategy(Strategy):
    name = "Perceptron AI"

    def __init__(self, perceptron: Optional[Perceptron] = None, rng: Optional[random.Random] = None):
        self.perceptron = perceptron or Perceptron.load()
        self.rng = rng or random.Random()
        self._distances = None

    def distances(self, board) -> DistanceMap:
        if self._distances is None or self._distances.board is not board:
            self._distances = DistanceMap(board)
        return self._distances

    def choose(self, state, robot, hand, size):
        distances = self.distances(state.board)
        best, best_score, seen = None, None, set()
        for program in permutations(hand, size):
            names = tuple(card.name for card in program)
            if names in seen:
                continue
            seen.add(names)
            result = simulate(state, robot.id, list(program))
            score = self.perceptron.score(as_vector(extract(state, result, distances)))
            score += self.rng.random() * 1e-6
            if best_score is None or score > best_score:
                best, best_score = list(program), score
        return best
