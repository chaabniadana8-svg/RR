# Auteur : Dana
import random
from typing import NamedTuple, Optional, Tuple

from .. import config
from ..model import (BackUpCard, BonusType, Board, Card, ConveyorTile, Direction, MoveCard, Position,
                     TurnCard)
from .pathfinding import UNREACHABLE, DistanceMap
from .strategy import Strategy
# Coût énorme donné à une carte mortelle : elle passe toujours en dernier dans le classement.
DEAD = 10_000       

# Ce que l'Oracle suit pendant qu'il "marche" : position, direction, prochain checkpoint,
# Turbos et Sauts encore disponibles. NamedTuple = n-uplet non modifiable avec des noms.
class Pose(NamedTuple):
    pos: Position
    facing: Direction
    next_cp: int
    boosts: int = 0
    jumps: int = 0


class OracleStrategy(Strategy):
    name = "Oracle"

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()
        self._distances = None
    # Plus courts chemins calculés une fois par plateau (comme pour le Perceptron).
    def distances(self, board: Board) -> DistanceMap:
        if self._distances is None or self._distances.board is not board:
            self._distances = DistanceMap(board)
        return self._distances
    # Construit le programme case par case (slot = 1re, 2e, 3e carte).
    def choose(self, state, robot, hand, size):
        dm = self.distances(state.board)
        pose = Pose(robot.position, robot.direction, robot.next_cp,
                    robot.bonuses.count(BonusType.BOOST), robot.bonuses.count(BonusType.JUMP))
        remaining, program = list(hand), []
        for slot in range(size):
            last = slot == size - 1
            # Les cartes restantes, de la meilleure à la pire selon cost().
            ranked = sorted(remaining, key=lambda card: self.cost(card, pose, dm, last))
            # On garde la meilleure carte qui laisse encore une façon sûre de remplir les cases suivantes.
            best = next((card for card in ranked
                         if self.leaves_a_safe_way(card, remaining, size - slot - 1, pose, dm)),
                        ranked[0])
            # On "joue" la carte sur la carte du plateau pour préparer le choix suivant.
            pose, _ = self.walk(best, pose, dm.board)
            program.append(best)
            remaining.remove(best)
        return program
    # Vrai si jouer `card` ne tue pas le robot ET si un ordre des autres cartes permet de remplir
    # les cases suivantes sans tomber (tapis de fin de tour compris). Fonction récursive.
    def leaves_a_safe_way(self, card, remaining, slots_after, pose: Pose, dm: DistanceMap) -> bool:
        pose, dead = self.walk(card, pose, dm.board)
        if dead:
            return False
        if slots_after == 0:
            return not self.convey(pose, dm.board)[1]
        others = list(remaining)
        others.remove(card)
        return any(self.leaves_a_safe_way(other, others, slots_after - 1, pose, dm)
                   for other in others)
    # Coût d'une carte = cases encore à parcourir + quarts de tour nécessaires pour faire face au
    # chemin. Pour la dernière carte, on applique d'abord le tapis de fin de tour.
    def cost(self, card: Card, pose: Pose, dm: DistanceMap, last: bool = False) -> int:
        pose, dead = self.walk(card, pose, dm.board)
        if not dead and last:
            pose, dead = self.convey(pose, dm.board)
        if dead:
            return DEAD
        if pose.next_cp > 3:
            return 0
        return dm.remaining(pose.pos, pose.next_cp) + self.turns_needed(pose, dm)
    # Où la carte emmène le robot sur un plateau VIDE (sans les autres robots) :
    # renvoie (nouvelle pose, mort ?). Mur = arrêt, trou ou bord = mort, checkpoint = validé.
    @staticmethod
    def walk(card: Card, pose: Pose, board: Board) -> Tuple[Pose, bool]:
        if isinstance(card, TurnCard):
            return pose._replace(facing=pose.facing.rotate(card.rotation)), False
        if isinstance(card, MoveCard):
            direction, steps = pose.facing, card.steps
            if pose.boosts:
                steps += 1
                pose = pose._replace(boosts=pose.boosts - 1)
        elif isinstance(card, BackUpCard):
            direction, steps = pose.facing.opposite(), 1
        else:
            return pose, False
        pos, next_cp, jumps = pose.pos, pose.next_cp, pose.jumps
        # Pas à pas, avec les mêmes cas que rules.try_step (Saut, trou, mur, checkpoint).
        for _ in range(steps):
            nxt = pos.step(direction)
            if not board.in_bounds(nxt):
                return pose._replace(pos=nxt), True
            tile = board.tile_at(nxt)
            if (tile.blocks() or tile.is_hole()) and jumps and OracleStrategy._safe(nxt.step(direction), board):
                jumps -= 1
                nxt = nxt.step(direction)
                tile = board.tile_at(nxt)
            elif tile.is_hole():
                return pose._replace(pos=nxt), True
            elif tile.blocks():
                break
            pos = nxt
            if getattr(tile, "number", None) == next_cp:
                next_cp += 1
        return pose._replace(pos=pos, next_cp=next_cp, jumps=jumps), False
    # Le pas de tapis de fin de tour, s'il y a un tapis sous le robot (même règle que le moteur :
    # une case, puis le robot regarde dans le sens du tapis , il ne tourne que s'il arrive SUR un virage).
    @staticmethod
    def convey(pose: Pose, board: Board) -> Tuple[Pose, bool]:
        tile = board.tile_at(pose.pos)
        if not isinstance(tile, ConveyorTile):
            return pose, False
        target = pose.pos.step(tile.direction)
        if not board.in_bounds(target) or board.tile_at(target).is_hole():
            return pose._replace(pos=target), True
        if board.tile_at(target).blocks():
            return pose, False
        if config.CONVEYOR_ORIENTS_ROBOT:
            facing = tile.direction
        else:
            arrival = board.tile_at(target)
            curve = isinstance(arrival, ConveyorTile) and arrival.curved
            facing = pose.facing.rotate(arrival.turn) if curve else pose.facing
        next_cp = pose.next_cp + (getattr(board.tile_at(target), "number", None) == pose.next_cp)
        return pose._replace(pos=target, facing=facing, next_cp=next_cp), False
    # Case d'atterrissage d'un Saut : sur le plateau, ni mur ni trou.
    @staticmethod
    def _safe(pos: Position, board: Board) -> bool:
        return board.in_bounds(pos) and not board.tile_at(pos).blocks() and not board.tile_at(pos).is_hole()
    # 0 si le robot regarde déjà vers le chemin, 1 s'il doit tourner à gauche ou à droite, 2 pour
    # un demi-tour.
    @staticmethod
    def turns_needed(pose: Pose, dm: DistanceMap) -> int:
        here = dm.distance(pose.pos, pose.next_cp)
        best = None
        for direction in Direction:
            d = dm.distance(pose.pos.step(direction), pose.next_cp)
            if d < here and d != UNREACHABLE and (best is None or d < best[0]):
                best = (d, direction)
        if best is None:
            return 0
        diff = (best[1].value - pose.facing.value) % 4
        return {0: 0, 1: 1, 2: 2, 3: 1}[diff]
