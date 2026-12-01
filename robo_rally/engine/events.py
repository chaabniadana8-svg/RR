# Auteur : Dana
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional

from ..model import Direction, Position

# La liste de tout ce qui peut arriver. Le texte sert à l'affichage anglais (console) ;
# l'interface PySide6 traduit en français dans qt/textes.py (texte_evenement).
class EventType(Enum):
    TURN_STARTED = "turn started"
    PROGRAMMED = "locked in its program"
    CARD_PLAYED = "plays"
    CONVEYORS = "conveyors run"
    MOVED = "moved"
    ROTATED = "rotated"
    BLOCKED = "blocked by a wall"
    JUMPED = "jumped"
    PUSHED = "pushed"
    CONVEYED = "carried by a conveyor"
    ELIMINATED = "eliminated"
    DAMAGED = "damaged"
    REPAIRED = "repaired"
    REGENERATED = "regenerated 1 hit point"
    BONUS_PICKED = "picked up a bonus"
    SHIELD_USED = "blocked a push with its shield"
    CHECKPOINT = "validated a checkpoint"
    FINISHED = "finished the race"
    GAME_WON = "won the game"
    GAME_DRAW = "draw"

# Ce qui arrive à un robot transporté par un tapis (sert à l'animation de glissade).
class ConveyorOutcome(Enum):
    MOVED = "moved"                  # it now stands on the next cell
    FELL_IN_HOLE = "fell in a hole"  # the next cell is a hole: it is eliminated
    LEFT_BOARD = "left the board"    # the next cell is outside the board: it is eliminated

# Détail d'un déplacement par tapis : case de départ, d'arrivée, direction avant/après.
# L'interface Tkinter rejoue ce mouvement en glissade (ui/animation.py).
@dataclass(frozen=True)
class ConveyorMove:
    origin: Position
    target: Position
    old_direction: Direction
    new_direction: Direction
    outcome: ConveyorOutcome = ConveyorOutcome.MOVED

    def __str__(self) -> str:
        return f"{self.origin} -> {self.target}"

# Un événement = un type + l'identifiant du robot concerné + des données (ex. cause="hole").
@dataclass
class GameEvent:
    type: EventType
    robot_id: Optional[str] = None
    data: dict = field(default_factory=dict)

    def __str__(self) -> str:
        who = self.robot_id or ""
        extra = ", ".join(f"{k}={v}" for k, v in self.data.items())
        text = f"{who} {self.type.value}".strip()
        return text + (f" ({extra})" if extra else "")

# Un "auditeur" est simplement une fonction qui reçoit un événement.
Listener = Callable[[GameEvent], None]

# Le bus : chaque auditeur s'abonne (à un type précis ou à tout) ; publish() appelle
# tous les auditeurs concernés, dans l'ordre d'abonnement.
class EventBus:
    def __init__(self):
        self._listeners: Dict[Optional[EventType], List[Listener]] = {}
    # event_type=None -> l'auditeur reçoit TOUS les événements (cas du journal et des stats).
    def subscribe(self, listener: Listener, event_type: Optional[EventType] = None) -> None:
        self._listeners.setdefault(event_type, []).append(listener)
    # Appelé par le moteur (rules.publish) à chaque fois que quelque chose se passe.
    def publish(self, event: GameEvent) -> None:
        for listener in self._listeners.get(event.type, []) + self._listeners.get(None, []):
            listener(event)
