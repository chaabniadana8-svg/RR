# Auteur : Dana
from enum import Enum
from typing import List, Optional

from .. import config
from ..model import (BonusType, CheckpointTile, ConveyorTile, Direction, GameState, Position,
                     Robot, RobotStatus, Rotation)
from .events import ConveyorMove, ConveyorOutcome, EventBus, EventType, GameEvent

# Résultat d'UN pas d'une case : le robot a avancé, a été bloqué, ou est tombé.
class StepResult(Enum):
    MOVED = "moved"
    BLOCKED = "blocked"
    FELL = "fell"

# Un moteur de règles travaille sur UN état de jeu. bus = None pendant les simulations de
# l'IA (personne n'écoute) ; `events` garde quand même la liste de ce qui s'est passé (lue par l'IA).
class RulesEngine:
    def __init__(self, state: GameState, bus: Optional[EventBus] = None):
        self.state = state
        self.board = state.board
        self.bus = bus
        self.events: List[GameEvent] = []
    # Joue une carte : la carte appelle move() ou rotate() (patron Commande), puis on applique
    # les effets de la case où le robot s'arrête (checkpoint, bonus).
    def execute_card(self, robot: Robot, card) -> None:
        if not robot.on_board():
            return
        card.execute(robot, self)
        if robot.on_board():
            self.apply_stop_effects(robot)
    # Cartes "Tourner" : seule la direction change ; aucun obstacle ne peut l'empêcher.
    def rotate(self, robot: Robot, rotation: Rotation) -> None:
        robot.direction = robot.direction.rotate(rotation)
        self.publish(EventType.ROTATED, robot, direction=robot.direction.name)
    # Avance de `steps` cases, une à la fois : on s'arrête au premier mur, poussée ratée ou chute.
    # Le Turbo (s'il est porté) ajoute une case à un déplacement vers l'avant.
    def move(self, robot: Robot, direction: Direction, steps: int) -> int:
        if direction == robot.direction and robot.use_bonus(BonusType.BOOST):
            steps += 1
        moved = 0
        for _ in range(steps):
            if self.try_step(robot, direction) is not StepResult.MOVED:
                break
            moved += 1
        return moved

    def try_step(self, robot: Robot, direction: Direction) -> StepResult:
        target = robot.position.step(direction)

        if not self.board.in_bounds(target):
            self.eliminate(robot, "fell off the board", "edge")
            return StepResult.FELL

        tile = self.board.tile_at(target)
        # le Saut fait atterrir le robot DERRIÈRE l'obstacle (le bonus est consommé).
        if (tile.blocks() or tile.is_hole()) and self._can_jump(robot, target, direction):
            robot.use_bonus(BonusType.JUMP)
            robot.position = target.step(direction)
            self.publish(EventType.JUMPED, robot, over=str(target), to=str(robot.position))
            self._on_cell_entered(robot)
            return StepResult.MOVED

        if tile.blocks():
            self.publish(EventType.BLOCKED, robot, at=str(target))
            return StepResult.BLOCKED
        # poussée (voir push).
        other = self.state.robot_at(target)
        if other is not None and not self.push(other, direction):
            return StepResult.BLOCKED

        robot.position = target
        self.publish(EventType.MOVED, robot, to=str(target))

        if tile.is_hole():
            self.eliminate(robot, "fell in a hole", "hole")
            return StepResult.FELL

        self._on_cell_entered(robot)
        return StepResult.MOVED
    # Le Saut n'est utilisé que si le robot l'a ET que la case d'atterrissage est sûre et libre.
    def _can_jump(self, robot: Robot, obstacle: Position, direction: Direction) -> bool:
        if not robot.has_bonus(BonusType.JUMP):
            return False
        landing = obstacle.step(direction)
        if not self.board.in_bounds(landing):
            return False
        tile = self.board.tile_at(landing)
        return not tile.blocks() and not tile.is_hole() and self.state.robot_at(landing) is None

    def push(self, robot: Robot, direction: Direction) -> bool:
        if robot.use_bonus(BonusType.SHIELD):
            self.publish(EventType.SHIELD_USED, robot)
            return False

        target = robot.position.step(direction)

        if not self.board.in_bounds(target):
            self.publish(EventType.PUSHED, robot, to="off the board")
            self.eliminate(robot, "pushed off the board", "edge")
            return True

        tile = self.board.tile_at(target)
        if tile.blocks():
            if config.PUSH_INTO_WALL_DAMAGES:
                self.damage(robot, "pushed against a wall")
            return False

        other = self.state.robot_at(target)
        if other is not None and not self.push(other, direction):
            return False

        robot.position = target
        self.publish(EventType.PUSHED, robot, to=str(target))

        if tile.is_hole():
            self.eliminate(robot, "pushed into a hole", "hole")
            return True

        self._on_cell_entered(robot)
        return True

    def activate_conveyors(self) -> None:
        # 1) Chaque robot sur un tapis prévoit sa case d'arrivée.
        plans = {}
        for robot in self.state.robots_on_board():
            tile = self.board.tile_at(robot.position)
            if isinstance(tile, ConveyorTile):
                plans[robot.id] = (robot, tile, robot.position.step(tile.direction))
        # 2) On retire les déplacements impossibles, en recommençant tant qu'on en retire
        #    (retirer un robot peut en bloquer un autre derrière lui).
        changed = True
        while changed:
            changed = False
            targets = [t for (_, _, t) in plans.values()]
            for robot_id, (robot, tile, target) in list(plans.items()):
                blocked = False
                if self.board.in_bounds(target):
                    occupant = self.state.robot_at(target)
                    head_on = (occupant is not None and occupant.id in plans
                               and plans[occupant.id][2] == robot.position)
                    blocked = (self.board.tile_at(target).blocks()
                               or targets.count(target) > 1
                               or head_on
                               or (occupant is not None and occupant.id not in plans))
                if blocked:
                    del plans[robot_id]
                    changed = True
        # 3) Tous les déplacements restants ont lieu. Par défaut, le robot se tourne dans le sens du
        #    tapis qui l'a transporté. Avec CONVEYOR_ORIENTS_ROBOT = False (règle du vrai jeu), il ne
        #    tourne que si le tapis l'amène SUR un virage (c'est alors la case d'ARRIVÉE qui compte).
        #    Un événement CONVEYED par robot (compté dans le dashboard, rejoué en glissade par l'interface).
        for robot, tile, target in plans.values():
            origin, old_direction = robot.position, robot.direction
            robot.position = target
            if config.CONVEYOR_ORIENTS_ROBOT:
                robot.direction = tile.direction
            else:
                arrival = self.board.tile_at(target) if self.board.in_bounds(target) else None
                if isinstance(arrival, ConveyorTile) and arrival.curved:
                    robot.direction = robot.direction.rotate(arrival.turn)
            if not self.board.in_bounds(target):
                outcome = ConveyorOutcome.LEFT_BOARD
            elif self.board.tile_at(target).is_hole():
                outcome = ConveyorOutcome.FELL_IN_HOLE
            else:
                outcome = ConveyorOutcome.MOVED
            move = ConveyorMove(origin, target, old_direction, robot.direction, outcome)
            self.publish(EventType.CONVEYED, robot, to=str(target), direction=robot.direction.name, move=move)
        # 4) Ensuite seulement : chutes (bord, trou) ou effets de la case d'arrivée (checkpoint, bonus).
        for robot, tile, target in plans.values():
            if not self.board.in_bounds(target):
                self.eliminate(robot, "carried off the board", "edge")
            elif self.board.tile_at(target).is_hole():
                self.eliminate(robot, "carried into a hole", "hole")
            else:
                self.apply_stop_effects(robot)
    # Appelé sur CHAQUE case traversée : valide un checkpoint en passant (config.CHECKPOINT_ON_CROSS).
    def _on_cell_entered(self, robot: Robot) -> None:
        if config.CHECKPOINT_ON_CROSS:
            self.check_checkpoint(robot)
    # Appelé sur la case où le robot S'ARRÊTE (fin de carte, fin de tapis) :
    # checkpoint, puis ramassage du bonus (une seule fois par case, mémorisé dans used_bonuses).
    # Kit K et Régénération R agissent tout de suite s'il manque des PV.
    def apply_stop_effects(self, robot: Robot) -> None:
        self.check_checkpoint(robot)
        if self.state.bonus_available(robot.position):
            tile = self.board.tile_at(robot.position)
            self.state.used_bonuses.add(robot.position)
            robot.bonuses.append(tile.bonus)
            self.publish(EventType.BONUS_PICKED, robot, bonus=tile.bonus.name)
            if tile.bonus is BonusType.REPAIR and robot.status is RobotStatus.DAMAGED:
                self._repair(robot)
            elif tile.bonus is BonusType.REGEN and robot.hp < config.MAX_HP:
                self._regenerate(robot)
    # Si la case est le PROCHAIN checkpoint du robot, il est validé (événement CHECKPOINT ->
    # chronologie du bilan, "checkpoints atteints" du dashboard).
    def check_checkpoint(self, robot: Robot) -> None:
        tile = self.board.tile_at(robot.position)
        if isinstance(tile, CheckpointTile) and robot.validate_checkpoint(tile.number):
            self.publish(EventType.CHECKPOINT, robot, number=tile.number)
            if robot.finished():
                self.publish(EventType.FINISHED, robot)
    # Dégât = -1 PV (poussé contre un mur). Le robot passe "endommagé"
    # (il ne jouera que 2 cartes). Un Kit ou une Régénération portés sont utilisés aussitôt ;
    # sinon, à 0 PV, le robot est détruit (éliminé, cause "destroyed").
    def damage(self, robot: Robot, reason: str) -> None:
        if not robot.on_board():
            return
        robot.hp -= 1
        robot.status = RobotStatus.DAMAGED
        self.publish(EventType.DAMAGED, robot, reason=reason, hp=robot.hp)
        if robot.has_bonus(BonusType.REPAIR):
            self._repair(robot)
        elif robot.has_bonus(BonusType.REGEN):
            self._regenerate(robot)
        elif robot.hp <= 0:
            self.eliminate(robot, "destroyed (no hit points left)", "destroyed")
    # Kit K : retour à tous les PV et à l'état actif.
    def _repair(self, robot: Robot) -> None:
        robot.use_bonus(BonusType.REPAIR)
        robot.hp = config.MAX_HP
        robot.status = RobotStatus.ACTIVE
        self.publish(EventType.REPAIRED, robot, hp=robot.hp)
    # Régénération R : +1 PV sans dépasser le maximum.
    def _regenerate(self, robot: Robot) -> None:
        robot.use_bonus(BonusType.REGEN)
        robot.hp = min(config.MAX_HP, robot.hp + 1)
        if robot.hp == config.MAX_HP:
            robot.status = RobotStatus.ACTIVE
        self.publish(EventType.REGENERATED, robot, hp=robot.hp)
    # Élimination définitive. `cause` ("hole", "edge", "destroyed") permet au dashboard de séparer
    # chutes dans un trou, sorties du plateau et robots détruits.
    def eliminate(self, robot: Robot, reason: str, cause: str) -> None:
        robot.status = RobotStatus.ELIMINATED
        robot.hp = 0
        self.publish(EventType.ELIMINATED, robot, reason=reason, cause=cause)
    # Une seule équipe a gagné -> victoire. Deux équipes en même temps, ou plus personne en jeu
    # -> match nul. Appelé par game.py après chaque série de cartes et en fin de tour.
    def check_victory(self) -> bool:
        if self.state.over:
            return True
        winners = [team for team in self.state.teams if team.has_won()]
        if len(winners) == 1:
            self.state.winner = winners[0]
            self.state.over = True
            self.publish(EventType.GAME_WON, None, team=winners[0].name)
        elif len(winners) > 1 or all(team.is_out() for team in self.state.teams):
            self.state.over = True
            self.publish(EventType.GAME_DRAW, None)
        return self.state.over
    # Enregistre l'événement (liste `events`, lue par l'IA) et l'envoie au bus s'il y en a un
    # (journal, bilan, statistiques du dashboard).
    def publish(self, event_type: EventType, robot: Optional[Robot], **data) -> None:
        event = GameEvent(event_type, robot.id if robot else None, data)
        self.events.append(event)
        if self.bus is not None:
            self.bus.publish(event)
