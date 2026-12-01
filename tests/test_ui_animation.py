# Auteur : Sydney
import ast
import importlib
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robo_rally.engine.game import DrawPhase, EndOfTurnPhase
from robo_rally.model import Direction, Position, RobotStatus
from robo_rally.ui import animation as anim

from tests import fake_tk

E, W, N, S = Direction.EAST, Direction.WEST, Direction.NORTH, Direction.SOUTH
UI_MODULES = ("robo_rally.ui.assets", "robo_rally.ui.board_view", "robo_rally.ui.program_panel", "robo_rally.ui.app")

BOARD = """
.  .  .  .  .  .  .  .  .  .  .  1
.  .  .  .  .  .  .  .  .  .  .  2
.  .  .  .  .  .  .  rv .  .  .  3
.  .  .  >  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  .  .  >
.  .  .  .  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  >  O  .
.  .  .  .  .  .  .  .  .  .  .  .
.  .  .  .  .  .  .  .  .  .  .  .
"""


class UITestCase(unittest.TestCase):
    def setUp(self):
        tk, ttk = fake_tk.make_modules()
        patcher = mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": ttk})
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in UI_MODULES:
            sys.modules.pop(name, None)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in UI_MODULES])
        self.app_module = importlib.import_module("robo_rally.ui.app")
        clock = mock.patch.object(self.app_module.time, "perf_counter", fake_tk.virtual_now)
        clock.start()
        self.addCleanup(clock.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.map_path = Path(self.tmp.name) / "test_map.txt"
        self.map_path.write_text(BOARD)

    def make_app(self):
        app = self.app_module.RoboRallyApp(str(self.map_path))
        for var in app.robot_vars.values():
            var.set("Random")
        app.new_game()
        return app

    def put_robots_on_conveyors(self, app):
        for robot_id, (x, y, d) in {"R1_E1": (3, 3, N), "R2_E1": (7, 2, E), "R1_E2": (9, 9, N),
                                    "R2_E2": (11, 5, W)}.items():
            robot = app.game.state.robot_by_id(robot_id)
            robot.position, robot.direction = Position(x, y), d
        app.game.phase = EndOfTurnPhase()
        app.update_table()

    def glides(self, app):
        return app.board_view.images("glide")

    def static_robot_images(self, app):
        return [i for i in app.board_view.images() if (i["options"]["image"].name or "").startswith("robot_")
                and "glide" not in i["tags"]]


class TestSlideOnScreen(UITestCase):
    def setUp(self):
        super().setUp()
        self.app = self.make_app()
        self.put_robots_on_conveyors(self.app)
        self.view = self.app.board_view

    def start_slide(self):
        self.app.step_once()
        self.view.log[:] = []

    def sample(self, step_ms=16):
        frames = []
        while self.app.animator.running:
            frames.append(self.snapshot())
            self.redraws_during_slide = self.view.count_calls("delete", "all")
            self.app.run(step_ms / 1000)
        return frames

    def snapshot(self):
        items = self.view.items
        return {rid: (items[item]["coords"][0], items[item]["coords"][1], self.view.assets.sprite(
                    self.view._glide_sprites[rid]).name) for rid, item in self.view._glide_items.items()}

    def test_rules_run_at_once_but_the_picture_waits(self):
        self.start_slide()
        state = self.app.game.state
        self.assertEqual(state.robot_by_id("R1_E1").position, Position(4, 3))
        self.assertTrue(self.app.animator.running)
        self.assertEqual(len(self.glides(self.app)), 4)
        self.assertEqual(self.static_robot_images(self.app), [])

    def test_slide_starts_at_the_centre_of_the_old_cell(self):
        self.start_slide()
        x, y, _ = self.snapshot()["R1_E1"]
        self.assertEqual((x, y), self.view.cell_center(Position(3, 3)))

    def test_table_keeps_old_positions_until_the_slide_ends(self):
        self.start_slide()
        table = {row[0]: row[1] for row in self.app.table.rows}
        self.assertEqual(table["R1_E1"], "(3,3)")
        self.app.run(1.0)
        table = {row[0]: row[1] for row in self.app.table.rows}
        self.assertEqual(table["R1_E1"], "(4,3)")
        self.assertEqual(table["R1_E2"], "-")

    def test_smooth_no_teleport_no_blinking(self):
        self.start_slide()
        frames = self.sample()
        self.assertGreater(len(frames), 20)
        for rid in ("R1_E1", "R2_E1", "R1_E2", "R2_E2"):
            self.assertTrue(all(rid in f for f in frames), f"{rid} must be visible in every image")
            xs = [f[rid][0] for f in frames]
            ys = [f[rid][1] for f in frames]
            steps = [abs(q - p) for p, q in zip(xs, xs[1:])] + [abs(q - p) for p, q in zip(ys, ys[1:])]
            self.assertLess(max(steps), 4.0, f"{rid} jumps")
        self.assertEqual(self.redraws_during_slide, 0)
        self.assertEqual(self.view.count_calls("delete", "all"), 1)
        self.assertGreater(self.view.count_calls("coords"), 20)

    def test_duration_is_about_450_ms_of_virtual_time(self):
        self.start_slide()
        started = self.app.now
        while self.app.animator.running:
            self.app.run(0.016)
        self.assertAlmostEqual(self.app.now - started, 0.45, delta=0.03)

    def test_curved_belt_rotates_the_robot_progressively(self):
        self.start_slide()
        sprites = [f["R2_E1"][2] for f in self.sample()]
        self.assertEqual(sprites[0], "robot_b_E")
        self.assertTrue(any(re.fullmatch(r"robot_b_[NESW]_\d+", s) for s in sprites))
        angles = [self._angle(s) for s in sprites]
        self.assertTrue(all(b >= a for a, b in zip(angles, angles[1:])))
        self.assertEqual(self.app.game.state.robot_by_id("R2_E1").direction, S)
        self.assertIn("robot_b_S", [i["options"]["image"].name for i in self.static_robot_images(self.app)])

    @staticmethod
    def _angle(sprite):
        _, _, letter, *extra = sprite.split("_")
        return 90 * "NESW".index(letter) + (int(extra[0]) if extra else 0)

    def test_straight_belt_turns_the_robot_to_face_it(self):
        self.start_slide()
        sprites = [f["R1_E1"][2] for f in self.sample()]
        self.assertEqual((sprites[0], sprites[-1]), ("robot_a_N", "robot_a_E"))
        self.assertEqual(self.app.game.state.robot_by_id("R1_E1").direction, E)

    def test_all_robots_move_on_the_same_clock(self):
        self.start_slide()
        frames = self.sample()
        straight, hole = ("R1_E1", (3, 3), (4, 3)), ("R1_E2", (9, 9), (10, 9))
        shares = []
        for frame in frames:
            for rid, a, b in (straight, hole):
                (x0, _), (x1, _) = self.view.cell_center(Position(*a)), self.view.cell_center(Position(*b))
                shares.append((rid, round((frame[rid][0] - x0) / (x1 - x0), 6)))
        by_frame = [(shares[i][1], shares[i + 1][1]) for i in range(0, len(shares), 2)]
        self.assertTrue(all(a == b for a, b in by_frame))

    def test_ends_on_real_positions_with_real_sprites(self):
        self.start_slide()
        self.app.run(1.0)
        self.assertFalse(self.app.animator.running)
        self.assertEqual(self.glides(self.app), [])
        shown = {i["options"]["image"].name: i["coords"] for i in self.static_robot_images(self.app)}
        ox, oy = self.view.cell_origin(Position(4, 3))
        self.assertEqual(shown["robot_a_E"], [ox, oy])
        ox, oy = self.view.cell_origin(Position(7, 3))
        self.assertEqual(shown["robot_b_S"], [ox, oy])
        self.assertEqual(len(shown), 2)

    def test_last_slide_image_equals_the_final_drawing(self):
        self.start_slide()
        frames = self.sample()
        last = frames[-1]["R1_E1"]
        self.app.run(1.0)
        final = [i for i in self.static_robot_images(self.app) if i["options"]["image"].name == "robot_a_E"][0]
        ox, oy = self.view.cell_origin(Position(4, 3))
        self.assertAlmostEqual(last[0] - 24, ox, delta=4)
        self.assertEqual(final["coords"], [ox, oy])

    def test_robot_in_the_hole_is_eliminated_and_gone_after_the_slide(self):
        self.start_slide()
        frames = self.sample()
        hx, _ = self.view.cell_center(Position(10, 9))
        self.assertGreater(frames[-1]["R1_E2"][0], hx - 6)
        self.assertEqual(self.app.game.state.robot_by_id("R1_E2").status, RobotStatus.ELIMINATED)
        self.assertNotIn("robot_C_N", [i["options"]["image"].name for i in self.static_robot_images(self.app)])

    def test_robot_leaving_the_board_slides_out_of_view(self):
        self.start_slide()
        frames = self.sample()
        self.assertGreater(frames[-1]["R2_E2"][0], self.view.cell_origin(Position(11, 5))[0] + 48)

    def test_next_step_runs_after_the_slide(self):
        self.start_slide()
        self.app.run(1.0)
        self.assertIsInstance(self.app.game.phase, DrawPhase)

    def test_window_is_not_blocked(self):
        self.start_slide()
        self.assertEqual(self.app.now, 0.0)
        self.assertEqual(len(self.app.timers), 1)

    def test_auto_mode_waits_for_the_slide(self):
        self.start_slide()
        phase = self.app.game.phase
        self.app.running = True
        self.app._tick()
        self.assertIs(self.app.game.phase, phase)
        self.app.run(0.2)
        self.assertIs(self.app.game.phase, phase)
        self.app.run(1.0)
        self.assertIsNot(self.app.game.phase, phase)
        self.app.stop()

    def test_clicking_step_during_a_slide_ends_it_and_continues(self):
        self.start_slide()
        self.app.run(0.1)
        self.app.step_once()
        self.assertFalse(self.app.animator.running)
        self.assertEqual(self.glides(self.app), [])
        self.assertEqual(len(self.static_robot_images(self.app)), 2)
        self.assertEqual(self.app.game.state.turn, 2)

    def test_new_game_during_a_slide_cancels_it(self):
        self.start_slide()
        self.app.run(0.1)
        self.app.new_game()
        self.assertFalse(self.app.animator.running)
        self.assertEqual(self.glides(self.app), [])
        self.app.run(1.0)
        self.assertEqual(self.glides(self.app), [])

    def test_redrawing_in_the_middle_of_a_slide_keeps_robots_sliding_not_duplicated(self):
        self.start_slide()
        self.app.run(0.15)
        self.app.draw_board()
        self.assertEqual(len(self.glides(self.app)), 4)
        self.assertEqual(self.static_robot_images(self.app), [])

    def test_slide_over_the_victory_banner_keeps_the_banner_on_top(self):
        self.start_slide()
        self.app.game.state.over = True
        self.app.draw_board()
        self.app.run(0.1)
        self.assertGreaterEqual(self.view.count_calls("tag_raise", "overlay"), 2)


class TestNoSlideWhenNothingMoves(UITestCase):
    def test_no_animation_without_conveyor_move(self):
        app = self.make_app()
        app.game.phase = EndOfTurnPhase()
        for robot in app.game.state.robots():
            robot.position = Position(0, 11 - int(robot.id[1]) - 3 * (robot.team_id - 1))
        app.step_once()
        self.assertFalse(app.animator.running)
        self.assertEqual(app.board_view.images("glide"), [])

    def test_blocked_robot_does_not_slide(self):
        app = self.make_app()
        app.game.phase = EndOfTurnPhase()
        r1, r2, r3, r4 = app.game.state.robots()
        for robot, cell in ((r1, (3, 3)), (r2, (4, 3)), (r3, (0, 10)), (r4, (1, 10))):
            robot.position = Position(*cell)
        app.step_once()
        self.assertFalse(app.animator.running)
        self.assertEqual(r1.position, Position(3, 3))


class TestWholeGames(UITestCase):
    def play(self, seed, kinds):
        self.map_path = Path(__file__).resolve().parent.parent / "maps" / "level1.txt"
        app = self.app_module.RoboRallyApp(str(self.map_path))
        for var, kind in zip(app.robot_vars.values(), kinds):
            var.set(kind)
        app.seed_var.set(str(seed))
        app.new_game()
        app.speed.set(20)
        slides = 0
        app.toggle_run()
        for _ in range(20000):
            if not app.running:
                break
            was_sliding = app.animator.running
            app.run(0.016)
            if was_sliding and not app.animator.running:
                slides += 1
                shown = sorted((i["coords"][0], i["coords"][1]) for i in app.board_view.images()
                               if (i["options"]["image"].name or "").startswith("robot_"))
                real = sorted(app.board_view.cell_origin(r.position) for r in app.game.state.robots_on_board())
                self.assertEqual(shown, real)
                self.assertEqual(app.board_view.images("glide"), [])
        self.assertTrue(app.game.state.over, f"seed {seed} did not finish")
        return slides

    def test_games_finish_and_every_slide_ends_on_the_real_board(self):
        total = sum(self.play(seed, ("Random", "Random", "Oracle", "Random")) for seed in (1, 2, 3, 4))
        self.assertGreater(total, 0)


class TestSourceRules(unittest.TestCase):
    def test_rules_and_ai_know_nothing_about_the_window(self):
        root = Path(anim.__file__).parent.parent
        for folder in ("model", "engine", "ai"):
            for path in (root / folder).glob("*.py"):
                text = path.read_text()
                self.assertNotIn("import tkinter", text, path.name)
                self.assertNotIn("from tkinter", text, path.name)
                self.assertNotIn("ui.", text.replace("ui.py", ""), path.name)

    def test_ui_code_never_sleeps(self):
        for path in Path(anim.__file__).parent.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                name = getattr(getattr(node, "func", None), "attr", None) or getattr(getattr(node, "func", None), "id", None)
                self.assertNotEqual(name, "sleep", f"{path.name}: use after(), never sleep()")

    def test_animation_module_does_not_import_tkinter(self):
        self.assertNotIn("tkinter", Path(anim.__file__).read_text().replace('"tkinter"', ""))


if __name__ == "__main__":
    unittest.main()
