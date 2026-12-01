# Auteur : Sydney
import unittest
from pathlib import Path

from robo_rally.engine import ConveyorMove, ConveyorOutcome, EventBus, EventType
from robo_rally.engine.rules import RulesEngine
from robo_rally.model import Direction, Position, RobotStatus, WallTile
from robo_rally.ui import animation as anim
from robo_rally.ui.animation import (Animator, build_conveyor_animation, check_moves,
                                     glide_progress, sprite_key, turn_degrees)

from tests.test_rules import make_game

E, W, N, S = Direction.EAST, Direction.WEST, Direction.NORTH, Direction.SOUTH
ASSETS = Path(anim.__file__).parent / "assets"


def center(pos):
    return pos.x * 48 + 24, pos.y * 48 + 24


def run_conveyors(tiles, robots):
    state, _ = make_game(tiles, robots)
    bus, moves = EventBus(), []
    bus.subscribe(lambda e: moves.append((e.robot_id, e.data["move"])), EventType.CONVEYED)
    RulesEngine(state, bus).activate_conveyors()
    return state, moves


class TestEasing(unittest.TestCase):
    def test_starts_at_zero_and_ends_at_one(self):
        self.assertEqual(glide_progress(0.0), 0.0)
        self.assertEqual(glide_progress(1.0), 1.0)
        self.assertEqual(glide_progress(-3), 0.0)
        self.assertEqual(glide_progress(7), 1.0)

    def test_never_goes_backwards(self):
        values = [glide_progress(i / 1000) for i in range(1001)]
        self.assertTrue(all(b >= a for a, b in zip(values, values[1:])))

    def test_speeds_up_cruises_then_slows_down(self):
        speed = lambda t: (glide_progress(t + 0.001) - glide_progress(t)) / 0.001
        start, middle_a, middle_b, end = speed(0.01), speed(0.4), speed(0.6), speed(0.98)
        self.assertLess(start, middle_a / 3)
        self.assertAlmostEqual(middle_a, middle_b, places=2)
        self.assertLess(end, middle_b / 3)

    def test_symmetric(self):
        for t in (0.1, 0.2, 0.35, 0.5):
            self.assertAlmostEqual(glide_progress(t) + glide_progress(1 - t), 1.0, places=9)

    def test_no_jump_where_the_phases_meet(self):
        a = anim.ACCEL_SHARE
        for t in (a, 1 - a):
            self.assertAlmostEqual(glide_progress(t - 1e-9), glide_progress(t + 1e-9), places=6)

    def test_duration_is_between_400_and_500_ms(self):
        self.assertTrue(400 <= anim.CONVEYOR_DURATION_MS <= 500)


class TestAnglesAndImages(unittest.TestCase):
    def test_turn_degrees(self):
        self.assertEqual(turn_degrees(N, E), 90)
        self.assertEqual(turn_degrees(N, W), -90)
        self.assertEqual(turn_degrees(W, N), 90)
        self.assertEqual(turn_degrees(E, E), 0)
        self.assertEqual(abs(turn_degrees(N, S)), 180)

    def test_sprite_key(self):
        self.assertEqual(sprite_key("a", 0), "robot_a_N")
        self.assertEqual(sprite_key("a", 90), "robot_a_E")
        self.assertEqual(sprite_key("C", 270), "robot_C_W")
        self.assertEqual(sprite_key("b", 30), "robot_b_N_30")
        self.assertEqual(sprite_key("D", 180 + 75), "robot_D_S_75")
        self.assertEqual(sprite_key("a", -90), "robot_a_W")
        self.assertEqual(sprite_key("a", 359.9), "robot_a_N")
        self.assertEqual(sprite_key("a", 7), "robot_a_N")
        self.assertEqual(sprite_key("a", 8), "robot_a_N_15")

    def test_every_image_the_animation_can_ask_for_exists(self):
        for key in anim.all_sprite_keys("abCD"):
            folder = ASSETS if key.count("_") == 2 else ASSETS / "turn"
            self.assertTrue((folder / f"{key}.png").exists(), key)


class TestBuildingFromRealMoves(unittest.TestCase):
    def test_straight_conveyor_slides_without_turning(self):
        state, moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, E)})
        animation = build_conveyor_animation(state, moves, center)
        glide = animation.glides[0]
        self.assertEqual((glide.start, glide.end), (center(Position(5, 5)), center(Position(6, 5))))
        self.assertEqual(glide.turn, 0)
        first, last = animation.poses(0)[0], animation.final_poses()[0]
        self.assertEqual((first.x, first.y), glide.start)
        self.assertEqual((last.x, last.y), glide.end)
        self.assertEqual(first.sprite, last.sprite)

    def test_robot_is_visible_and_moving_during_the_whole_slide(self):
        state, moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, N)})
        animation = build_conveyor_animation(state, moves, center)
        xs = [animation.poses(ms)[0].x for ms in range(0, animation.duration_ms + 1, 10)]
        self.assertTrue(all(b >= a for a, b in zip(xs, xs[1:])))
        self.assertTrue(all(center(Position(5, 5))[0] <= x <= center(Position(6, 5))[0] for x in xs))
        biggest_jump = max(b - a for a, b in zip(xs, xs[1:]))
        self.assertLess(biggest_jump, 48 * 0.15)

    def test_curved_conveyor_turns_right_while_moving(self):
        state, moves = run_conveyors({(5, 5): "rv"}, {"R1_E1": (5, 5, E)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(animation.glides[0].turn, 90)
        angles = [animation.poses(ms)[0].angle for ms in range(0, animation.duration_ms + 1, 10)]
        self.assertEqual((angles[0], angles[-1]), (90, 180))
        self.assertTrue(all(b >= a for a, b in zip(angles, angles[1:])))
        self.assertEqual(sprite_key("a", angles[-1]), "robot_a_S")
        self.assertEqual(state.robot_by_id("R1_E1").direction, S)

    def test_straight_conveyor_turns_the_robot_to_face_the_belt(self):
        state, moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, N)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(animation.glides[0].turn, 90)
        self.assertEqual((animation.poses(0)[0].sprite, animation.final_poses()[0].sprite), ("robot_a_N", "robot_a_E"))

    def test_curved_conveyor_turns_left_the_short_way(self):
        state, moves = run_conveyors({(5, 5): "l^"}, {"R1_E1": (5, 5, E)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(animation.glides[0].turn, -90)
        self.assertEqual(animation.final_poses()[0].sprite, "robot_a_N")
        self.assertEqual(sprite_key("a", animation.poses(animation.duration_ms / 2)[0].angle).count("_"), 3)

    def test_robots_carried_together_are_synchronised(self):
        tiles = {(2, 2): ">", (8, 8): "rv", (4, 6): "<"}
        state, moves = run_conveyors(tiles, {"R1_E1": (2, 2, N), "R2_E1": (8, 8, E), "R1_E2": (4, 6, S)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(len(animation.glides), 3)
        for ms in (0, 60, 150, 225, 300, 400, 450):
            shares = []
            for glide, pose in zip(animation.glides, animation.poses(ms)):
                span = glide.end[0] - glide.start[0] or glide.end[1] - glide.start[1]
                travelled = (pose.x - glide.start[0]) or (pose.y - glide.start[1])
                shares.append(travelled / span)
            self.assertAlmostEqual(max(shares), min(shares), places=9, msg=f"at {ms} ms")

    def test_robot_falling_in_a_hole_slides_onto_the_hole_then_is_eliminated(self):
        state, moves = run_conveyors({(5, 5): ">", (6, 5): "O"}, {"R1_E1": (5, 5, N)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(animation.glides[0].outcome, ConveyorOutcome.FELL_IN_HOLE)
        self.assertEqual(animation.final_poses()[0].x, center(Position(6, 5))[0])
        self.assertEqual(state.robot_by_id("R1_E1").status, RobotStatus.ELIMINATED)

    def test_robot_carried_off_the_board_slides_out_of_view(self):
        state, moves = run_conveyors({(11, 5): ">"}, {"R1_E1": (11, 5, N)})
        animation = build_conveyor_animation(state, moves, center)
        self.assertEqual(animation.glides[0].outcome, ConveyorOutcome.LEFT_BOARD)
        self.assertGreater(animation.final_poses()[0].x, 12 * 48)

    def test_nothing_to_show_when_no_robot_moved(self):
        state, moves = run_conveyors({(5, 5): ">", (6, 5): "#"}, {"R1_E1": (5, 5, N)})
        self.assertEqual(moves, [])
        self.assertIsNone(build_conveyor_animation(state, moves, center))

    def test_blocked_robots_are_not_animated(self):
        tiles = {(4, 5): ">", (5, 5): ">", (6, 5): "#"}
        state, moves = run_conveyors(tiles, {"R1_E1": (4, 5, N), "R1_E2": (5, 5, N)})
        self.assertEqual(moves, [])

    def test_robots_in_a_row_all_slide(self):
        state, moves = run_conveyors({(4, 5): ">", (5, 5): ">"}, {"R1_E1": (4, 5, N), "R1_E2": (5, 5, N)})
        self.assertEqual(len(build_conveyor_animation(state, moves, center).glides), 2)


class TestEngineFixes(unittest.TestCase):
    def test_two_conveyors_facing_each_other_do_not_swap_the_robots(self):
        state, engine = make_game({(4, 5): ">", (5, 5): "<"}, {"R1_E1": (4, 5, N), "R1_E2": (5, 5, N)})
        engine.activate_conveyors()
        self.assertEqual(state.robot_by_id("R1_E1").position, Position(4, 5))
        self.assertEqual(state.robot_by_id("R1_E2").position, Position(5, 5))
        self.assertEqual([e for e in engine.events if e.type is EventType.CONVEYED], [])

    def test_head_on_does_not_block_a_third_robot_elsewhere(self):
        tiles = {(4, 5): ">", (5, 5): "<", (8, 8): "v"}
        state, engine = make_game(tiles, {"R1_E1": (4, 5, N), "R1_E2": (5, 5, N), "R2_E1": (8, 8, N)})
        engine.activate_conveyors()
        self.assertEqual(state.robot_by_id("R2_E1").position, Position(8, 9))

    def test_conveyed_event_describes_the_move(self):
        state, engine = make_game({(5, 5): "rv"}, {"R1_E1": (5, 5, E)})
        engine.activate_conveyors()
        move = engine.events[0].data["move"]
        self.assertEqual((move.origin, move.target), (Position(5, 5), Position(5, 6)))
        self.assertEqual((move.old_direction, move.new_direction), (E, S))
        self.assertEqual(move.outcome, ConveyorOutcome.MOVED)
        self.assertEqual(engine.events[0].data["direction"], "SOUTH")


class TestCheckMoves(unittest.TestCase):
    def setUp(self):
        self.state, self.moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, E)})
        self.good = self.moves[0][1]

    def test_accepts_the_real_moves(self):
        self.assertTrue(check_moves(self.state, self.moves))

    def test_rejects_a_move_that_ends_somewhere_else_than_the_real_robot(self):
        fake = ConveyorMove(Position(5, 5), Position(6, 6), E, E)
        self.assertFalse(check_moves(self.state, [("R1_E1", fake)]))

    def test_rejects_a_wrong_final_heading(self):
        fake = ConveyorMove(self.good.origin, self.good.target, E, N)
        self.assertFalse(check_moves(self.state, [("R1_E1", fake)]))

    def test_rejects_a_jump_of_more_than_one_cell(self):
        fake = ConveyorMove(Position(4, 5), self.good.target, E, E)
        self.assertFalse(check_moves(self.state, [("R1_E1", fake)]))

    def test_rejects_two_robots_ending_on_the_same_cell(self):
        self.assertFalse(check_moves(self.state, self.moves + self.moves))

    def test_rejects_a_move_into_a_wall(self):
        state, moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, N)})
        state.board._grid[5][6] = WallTile()
        self.assertFalse(check_moves(state, moves))

    def test_rejects_an_alive_robot_reported_as_fallen(self):
        fake = ConveyorMove(self.good.origin, self.good.target, E, E, ConveyorOutcome.FELL_IN_HOLE)
        self.assertFalse(check_moves(self.state, [("R1_E1", fake)]))

    def test_rejects_two_robots_crossing_each_other(self):
        state, _ = make_game({}, {"R1_E1": (5, 5, N), "R1_E2": (4, 5, N)})
        a = ConveyorMove(Position(4, 5), Position(5, 5), N, N)
        b = ConveyorMove(Position(5, 5), Position(4, 5), N, N)
        self.assertFalse(check_moves(state, [("R1_E1", a), ("R1_E2", b)]))

    def test_a_failed_check_means_no_animation(self):
        fake = ConveyorMove(Position(5, 5), Position(6, 6), N, N)
        self.assertIsNone(build_conveyor_animation(self.state, [("R1_E1", fake)], center))


class FakeClock:
    def __init__(self):
        self.now, self.timers, self.next_id = 0.0, {}, 1

    def clock(self):
        return self.now

    def after(self, ms, callback):
        self.timers[self.next_id] = (self.now + ms / 1000.0, callback)
        self.next_id += 1
        return self.next_id - 1

    def after_cancel(self, timer_id):
        self.timers.pop(timer_id, None)

    def run(self, seconds, lag=0.0):
        end = self.now + seconds
        while self.timers:
            timer_id = min(self.timers, key=lambda k: self.timers[k][0])
            due, callback = self.timers[timer_id]
            if due > end:
                break
            del self.timers[timer_id]
            self.now = due + lag
            callback()
        self.now = max(self.now, end)


class TestAnimator(unittest.TestCase):
    def setUp(self):
        state, moves = run_conveyors({(5, 5): ">"}, {"R1_E1": (5, 5, N)})
        self.animation = build_conveyor_animation(state, moves, center)
        self.time = FakeClock()
        self.animator = Animator(self.time.after, self.time.after_cancel, self.time.clock)
        self.frames, self.done = [], []

    def start(self):
        self.animator.start(self.animation, self.frames.append, lambda: self.done.append(self.time.now))

    def test_plays_about_60_images_per_second_and_ends_once(self):
        self.start()
        self.assertTrue(self.animator.running)
        self.assertEqual(len(self.frames), 1)
        self.time.run(1.0)
        self.assertEqual(len(self.done), 1)
        self.assertFalse(self.animator.running)
        expected = self.animation.duration_ms / anim.FRAME_MS
        self.assertAlmostEqual(len(self.frames), expected, delta=3)
        self.assertAlmostEqual(self.done[0], self.animation.duration_ms / 1000, delta=0.02)

    def test_images_follow_the_clock_not_the_number_of_calls(self):
        self.start()
        self.time.run(1.0, lag=0.012)
        self.assertEqual(len(self.done), 1)
        self.assertLess(len(self.frames), self.animation.duration_ms / anim.FRAME_MS)
        self.assertAlmostEqual(self.done[0], self.animation.duration_ms / 1000, delta=0.04)

    def test_does_not_block_it_only_schedules_the_next_image(self):
        self.start()
        self.assertEqual(len(self.time.timers), 1)
        self.assertEqual(self.time.now, 0.0)

    def test_finish_now_jumps_to_the_end_once(self):
        self.start()
        self.time.run(0.1)
        self.animator.finish_now()
        self.animator.finish_now()
        self.assertEqual(len(self.done), 1)
        self.assertEqual(self.time.timers, {})
        self.time.run(1.0)
        self.assertEqual(len(self.done), 1)

    def test_cancel_stops_without_finishing(self):
        self.start()
        self.animator.cancel()
        self.time.run(1.0)
        self.assertEqual(self.done, [])
        self.assertFalse(self.animator.running)

    def test_starting_a_new_slide_replaces_the_old_one(self):
        self.start()
        self.time.run(0.1)
        second = []
        self.animator.start(self.animation, lambda poses: None, lambda: second.append(True))
        self.time.run(1.0)
        self.assertEqual(self.done, [])
        self.assertEqual(second, [True])

    def test_poses_shown_are_all_between_start_and_end(self):
        self.start()
        self.time.run(1.0)
        low, high = center(Position(5, 5))[0], center(Position(6, 5))[0]
        self.assertTrue(all(low <= frame[0].x <= high for frame in self.frames))


if __name__ == "__main__":
    unittest.main()
