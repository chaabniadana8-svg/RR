# Auteur : Sydney
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Sequence, Tuple

from ..engine import ConveyorMove, ConveyorOutcome
from ..model import Direction, GameState, Position

CONVEYOR_DURATION_MS = 450
FRAME_MS = 16
ACCEL_SHARE = 0.25
TURN_STEP = 15

CellCenter = Callable[[Position], Tuple[float, float]]


def glide_progress(t: float) -> float:
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    a = ACCEL_SHARE
    top_speed = 1.0 / (1.0 - a)
    if t < a:
        return 0.5 * top_speed * t * t / a
    if t <= 1.0 - a:
        return 0.5 * top_speed * a + top_speed * (t - a)
    u = 1.0 - t
    return 1.0 - 0.5 * top_speed * u * u / a


def heading_degrees(direction: Direction) -> float:
    return 90.0 * direction.value


def turn_degrees(old: Direction, new: Direction) -> float:
    quarter = (new.value - old.value) % 4
    return {0: 0.0, 1: 90.0, 2: 180.0, 3: -90.0}[quarter]


_LETTERS = "NESW"


def sprite_key(label: str, angle: float) -> str:
    index = round((angle % 360.0) / TURN_STEP) % (360 // TURN_STEP)
    quarter, extra = divmod(index * TURN_STEP, 90)
    base = f"robot_{label}_{_LETTERS[quarter]}"
    return base if extra == 0 else f"{base}_{extra}"


def all_sprite_keys(labels: Iterable[str]) -> List[str]:
    return [sprite_key(label, i * TURN_STEP) for label in labels for i in range(360 // TURN_STEP)]


@dataclass(frozen=True)
class Glide:
    robot_id: str
    label: str
    start: Tuple[float, float]
    end: Tuple[float, float]
    start_angle: float
    turn: float
    outcome: ConveyorOutcome


@dataclass(frozen=True)
class Pose:
    robot_id: str
    x: float
    y: float
    angle: float
    sprite: str


class ConveyorAnimation:
    def __init__(self, glides: Sequence[Glide], duration_ms: int = CONVEYOR_DURATION_MS):
        self.glides = list(glides)
        self.duration_ms = duration_ms

    @property
    def robot_ids(self) -> frozenset:
        return frozenset(g.robot_id for g in self.glides)

    def pose(self, glide: Glide, share: float) -> Pose:
        angle = glide.start_angle + glide.turn * share
        return Pose(glide.robot_id,
                    glide.start[0] + (glide.end[0] - glide.start[0]) * share,
                    glide.start[1] + (glide.end[1] - glide.start[1]) * share,
                    angle, sprite_key(glide.label, angle))

    def poses(self, elapsed_ms: float) -> List[Pose]:
        share = glide_progress(elapsed_ms / self.duration_ms)
        return [self.pose(g, share) for g in self.glides]

    def final_poses(self) -> List[Pose]:
        return self.poses(self.duration_ms)


def check_moves(state: GameState, moves: Sequence[Tuple[str, ConveyorMove]]) -> bool:
    board = state.board
    seen_targets = set()
    for robot_id, move in moves:
        robot = state.robot_by_id(robot_id)
        if move.origin.manhattan(move.target) != 1:
            return False
        if robot.position != move.target or robot.direction != move.new_direction:
            return False
        if move.target in seen_targets:
            return False
        seen_targets.add(move.target)
        if board.in_bounds(move.target):
            tile = board.tile_at(move.target)
            if tile.blocks():
                return False
            expected = ConveyorOutcome.FELL_IN_HOLE if tile.is_hole() else ConveyorOutcome.MOVED
        else:
            expected = ConveyorOutcome.LEFT_BOARD
        if move.outcome is not expected or robot.on_board() != (expected is ConveyorOutcome.MOVED):
            return False
    for _, a in moves:
        for _, b in moves:
            if a is not b and a.origin == b.target and a.target == b.origin:
                return False
    return True


def build_conveyor_animation(state: GameState, moves: Sequence[Tuple[str, ConveyorMove]],
                             cell_center: CellCenter,
                             duration_ms: int = CONVEYOR_DURATION_MS) -> Optional[ConveyorAnimation]:
    if not moves or not check_moves(state, moves):
        return None
    glides = []
    for robot_id, move in moves:
        robot = state.robot_by_id(robot_id)
        glides.append(Glide(robot_id, robot.label,
                            cell_center(move.origin), cell_center(move.target),
                            heading_degrees(move.old_direction),
                            turn_degrees(move.old_direction, move.new_direction),
                            move.outcome))
    return ConveyorAnimation(glides, duration_ms)


class Animator:
    def __init__(self, after: Callable, after_cancel: Callable, clock: Callable[[], float],
                 frame_ms: int = FRAME_MS):
        self._after, self._after_cancel, self._clock = after, after_cancel, clock
        self.frame_ms = frame_ms
        self.animation: Optional[ConveyorAnimation] = None
        self._on_frame = self._on_done = None
        self._timer = None
        self._start = 0.0

    @property
    def running(self) -> bool:
        return self.animation is not None

    def start(self, animation: ConveyorAnimation, on_frame: Callable[[List[Pose]], None],
              on_done: Callable[[], None]) -> None:
        self.cancel()
        self.animation, self._on_frame, self._on_done = animation, on_frame, on_done
        self._start = self._clock()
        self._tick()

    def _tick(self) -> None:
        self._timer = None
        elapsed_ms = (self._clock() - self._start) * 1000.0
        if elapsed_ms >= self.animation.duration_ms:
            self.finish_now()
            return
        self._on_frame(self.animation.poses(elapsed_ms))
        self._timer = self._after(self.frame_ms, self._tick)

    def finish_now(self) -> None:
        if self.animation is None:
            return
        self._cancel_timer()
        on_done, self.animation, self._on_frame, self._on_done = self._on_done, None, None, None
        on_done()

    def cancel(self) -> None:
        self._cancel_timer()
        self.animation = self._on_frame = self._on_done = None

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._after_cancel(self._timer)
            self._timer = None
