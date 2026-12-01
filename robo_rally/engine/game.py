# Auteur : Dana
import random
from typing import Dict, List, Optional

from .. import config
from ..model import Board, Card, Deck, GameState, Robot, RobotStatus
from .events import EventBus, EventType
from .rules import RulesEngine

# Une partie : l'état, le moteur de règles, les joueurs (strategies), les paquets de cartes.
class Game:
    # `seed` (la graine) fixe tout le hasard : mélange des paquets et tirage de l'équipe qui joue
    # en premier. Même graine = même partie : le dashboard rejoue ainsi exactement les mêmes parties.
    def __init__(self, board: Board, strategies: Dict[int, object], seed: Optional[int] = None,
                 bus: Optional[EventBus] = None):
        self.rng = random.Random(seed)
        self.state = GameState.new_game(board)
        self.bus = bus or EventBus()
        self.engine = RulesEngine(self.state, self.bus)
        self.strategies = strategies
        self.decks = {r.id: Deck(rng=random.Random(self.rng.random())) for r in self.state.robots()}
        self.hands: Dict[str, List[Card]] = {}
        self.phase: Phase = DrawPhase()
        self.first_team: Optional[int] = None
    # Exécute la phase en cours UNE fois. Renvoie False si rien ne peut avancer :
    # partie finie, ou on attend qu'un humain choisisse ses cartes.
    def step(self) -> bool:
        if self.state.over:
            return False
        before = self.phase
        self.phase = self.phase.run(self)
        stuck = self.phase is before and isinstance(before, ProgrammingPhase)
        return not stuck
    # Avance jusqu'au début du tour suivant (bouton "Tour complet").
    def play_turn(self) -> None:
        while self.step():
            if isinstance(self.phase, DrawPhase):
                break
    # Joue toute la partie d'un coup (dashboard, console, entraînement).
    def play_to_end(self) -> GameState:
        while self.step():
            pass
        return self.state
    # Le joueur d'un robot : son joueur propre s'il en a un, sinon celui de son équipe.
    def strategy_of(self, robot: Robot):
        if robot.id in self.strategies:
            return self.strategies[robot.id]
        return self.strategies[robot.team_id]
    # 3 cartes, ou 2 si le robot est endommagé.
    def program_size(self, robot: Robot) -> int:
        return config.DAMAGED_PROGRAM_SIZE if robot.status is RobotStatus.DAMAGED else config.PROGRAM_SIZE
    # Les robots humains qui n'ont pas encore choisi leurs cartes (la fenêtre affiche alors
    # le panneau "Vos cartes").
    def waiting_for(self) -> List[Robot]:
        if not isinstance(self.phase, ProgrammingPhase):
            return []
        return [r for r in self.state.robots_on_board()
                if not r.program and r.id in self.hands and self.strategy_of(r).interactive]
    # Appelé par la fenêtre quand l'humain clique sur "Valider le programme". On vérifie que les
    # cartes viennent bien de sa main.
    def submit_program(self, robot_id: str, cards: List[Card]) -> None:
        robot = self.state.robot_by_id(robot_id)
        hand = self.hands[robot_id]
        if len(cards) != self.program_size(robot) or any(cards.count(c) > hand.count(c) for c in cards):
            raise ValueError(f"{robot_id} must choose {self.program_size(robot)} cards from its hand")
        self._lock_program(robot, cards)
    # Enregistre le programme du robot et publie l'événement PROGRAMMED.
    def _lock_program(self, robot: Robot, cards: List[Card]) -> None:
        robot.program = list(cards)
        self.engine.publish(EventType.PROGRAMMED, robot, cards=", ".join(c.name for c in cards))
    # Ordre de jeu d'une série de cartes : les équipes alternent (A1, B1, A2, B2) ; l'équipe qui
    # commence est tirée au sort à chaque tour (avec la graine, donc reproductible).
    def play_order(self) -> List[Robot]:
        if self.first_team is None:
            self.first_team = self.rng.choice([1, 2])
        first = next(t for t in self.state.teams if t.id == self.first_team)
        second = next(t for t in self.state.teams if t.id != self.first_team)
        order = []
        for a, b in zip(first.robots, second.robots):
            order += [a, b]
        return order

# Patron État : chaque phase fait son travail dans run() et renvoie la phase suivante.
class Phase:
    name = "phase"

    def run(self, game: Game) -> "Phase":
        raise NotImplementedError

# 1) Distribution : nouveau tour, 5 cartes piochées pour chaque robot en jeu.
class DrawPhase(Phase):
    name = "Draw"

    def run(self, game):
        game.state.turn += 1
        game.first_team = None
        game.engine.publish(EventType.TURN_STARTED, None, turn=game.state.turn)
        game.hands = {}
        for robot in game.state.robots_on_board():
            robot.program = []
            game.hands[robot.id] = game.decks[robot.id].draw(config.HAND_SIZE)
        return ProgrammingPhase()

# 2) Programmation : chaque joueur choisit ses cartes. Les IA répondent tout de suite ;
# un humain répond None tant qu'il n'a pas cliqué -> on RESTE dans cette phase.
# On ne passe aux cartes que quand TOUS les robots ont un programme (règle de Robo Rally).
class ProgrammingPhase(Phase):
    name = "Programming"

    def run(self, game):
        waiting = False
        for robot in game.state.robots_on_board():
            if not robot.program:
                cards = game.strategy_of(robot).choose(game.state, robot, game.hands[robot.id],
                                                       game.program_size(robot))
                if cards is None:
                    waiting = True
                else:
                    game._lock_program(robot, cards)
        if waiting:
            return self
        for robot in game.state.robots_on_board():
            leftover = list(game.hands[robot.id])
            for card in robot.program:
                leftover.remove(card)
            game.decks[robot.id].discard_all(leftover)
        return CardPhase(register=0, order=game.play_order())

# 3) Cartes : une carte par pas. Série 1 pour tous les robots (dans l'ordre play_order),
# puis série 2, puis série 3. Après chaque série : victoire ?
class CardPhase(Phase):
    name = "Cards"

    def __init__(self, register: int, order: List[Robot], index: int = 0):
        self.register, self.order, self.index = register, order, index

    def run(self, game):
        robot = self.order[self.index]
        if robot.on_board() and self.register < len(robot.program):
            card = robot.program[self.register]
            game.engine.publish(EventType.CARD_PLAYED, robot, card=card.name, register=self.register + 1)
            game.engine.execute_card(robot, card)

        if self.index + 1 < len(self.order):
            return CardPhase(self.register, self.order, self.index + 1)
        # every robot has played this register
        if config.CONVEYORS_AFTER_EACH_CARD:
            game.engine.publish(EventType.CONVEYORS, None)
            game.engine.activate_conveyors()
        if game.engine.check_victory():
            return GameOverPhase()
        if self.register + 1 < config.PROGRAM_SIZE:
            return CardPhase(self.register + 1, self.order)
        return EndOfTurnPhase()

# 4) Fin du tour : tapis roulants, puis défausse des cartes jouées,
# puis victoire ou limite de tours (config.MAX_TURNS -> match nul).
class EndOfTurnPhase(Phase):
    name = "End of turn"

    def run(self, game):
        if not config.CONVEYORS_AFTER_EACH_CARD:
            game.engine.publish(EventType.CONVEYORS, None)
            game.engine.activate_conveyors()
        for robot in game.state.robots():
            game.decks[robot.id].discard_all(robot.program)
            robot.program = []
        if game.engine.check_victory():
            return GameOverPhase()
        if game.state.turn >= config.MAX_TURNS:
            game.state.over = True
            game.engine.publish(EventType.GAME_DRAW, None, reason="turn limit")
            return GameOverPhase()
        return DrawPhase()

# Partie terminée : la phase reste la même, plus rien ne se passe.
class GameOverPhase(Phase):
    name = "Game over"

    def run(self, game):
        return self
