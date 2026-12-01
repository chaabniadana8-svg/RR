# Auteur : Dana
import unittest
from pathlib import Path

from robo_rally import config
from robo_rally.engine import EventType, Game
from robo_rally.model import (Board, BonusType, ConveyorTile, GameState, MoveCard, Position, RobotStatus, Terrain,
                              apply_terrain)
from robo_rally.ai import RandomStrategy

try:
    from .test_rules import N, make_game
except ImportError:
    from test_rules import N, make_game

LEVEL1 = Path(__file__).parent.parent / "maps" / "level1.txt"


class TestTerrains(unittest.TestCase):
    def setUp(self):
        self.reference = Board.from_file(LEVEL1)

    def test_only_walls_and_holes_change(self):
        for terrain in Terrain:
            board = apply_terrain(self.reference, terrain)
            self.assertIs(board.terrain, terrain)
            for pos in self.reference.positions():
                before, after = self.reference.tile_at(pos), board.tile_at(pos)
                if before.blocks():
                    self.assertEqual(after.blocks(), terrain.keeps_walls, (terrain, pos))
                elif before.is_hole():
                    self.assertEqual(after.is_hole(), terrain.keeps_holes, (terrain, pos))
                else:
                    self.assertIs(after, before, (terrain, pos))
                if not terrain.keeps_walls:
                    self.assertFalse(after.blocks())
                if not terrain.keeps_holes:
                    self.assertFalse(after.is_hole())

    def test_same_checkpoints_conveyors_and_start_cells(self):
        conveyors = {p: (t.direction, t.turn) for p in self.reference.positions()
                     for t in [self.reference.tile_at(p)] if isinstance(t, ConveyorTile)}
        start = [(r.id, r.position, r.direction, r.hp) for r in GameState.new_game(self.reference).robots()]
        for terrain in Terrain:
            board = apply_terrain(self.reference, terrain)
            self.assertEqual(board.checkpoints, self.reference.checkpoints)
            self.assertEqual({p: (t.direction, t.turn) for p in board.positions()
                              for t in [board.tile_at(p)] if isinstance(t, ConveyorTile)}, conveyors)
            self.assertEqual([(r.id, r.position, r.direction, r.hp) for r in GameState.new_game(board).robots()],
                             start)

    def test_full_is_the_reference_map(self):
        board = apply_terrain(self.reference, Terrain.FULL)
        self.assertEqual(board.count_tiles(), self.reference.count_tiles())

    def test_counts(self):
        counts = {t: apply_terrain(self.reference, t).count_tiles() for t in Terrain}
        self.assertEqual((counts[Terrain.OPEN]["WallTile"], counts[Terrain.OPEN]["HoleTile"]), (0, 0))
        self.assertEqual((counts[Terrain.HOLES]["WallTile"], counts[Terrain.HOLES]["HoleTile"]), (0, 10))
        self.assertEqual((counts[Terrain.WALLS]["WallTile"], counts[Terrain.WALLS]["HoleTile"]), (22, 0))
        self.assertEqual((counts[Terrain.FULL]["WallTile"], counts[Terrain.FULL]["HoleTile"]), (22, 10))

    def test_from_name(self):
        self.assertIs(Terrain.from_name("walls"), Terrain.WALLS)
        self.assertIs(Terrain.from_name("1"), Terrain.OPEN)
        with self.assertRaises(ValueError):
            Terrain.from_name("lava")

    def test_every_terrain_plays_to_the_end(self):
        for terrain in Terrain:
            game = Game(apply_terrain(self.reference, terrain), {1: RandomStrategy(), 2: RandomStrategy()}, seed=3)
            self.assertTrue(game.play_to_end().over)


class TestHitPoints(unittest.TestCase):
    def test_each_damage_costs_one_hp_and_zero_destroys(self):
        state, engine = make_game({}, {"R1_E1": (5, 5, N)})
        robot = state.robot_by_id("R1_E1")
        self.assertEqual(robot.hp, config.MAX_HP)
        for expected in range(config.MAX_HP - 1, 0, -1):
            engine.damage(robot, "test")
            self.assertEqual((robot.hp, robot.status), (expected, RobotStatus.DAMAGED))
        engine.damage(robot, "test")
        self.assertEqual((robot.hp, robot.status), (0, RobotStatus.ELIMINATED))
        self.assertEqual(engine.events[-1].data["cause"], "destroyed")

    def test_repair_kit_restores_full_hp(self):
        state, engine = make_game({}, {"R1_E1": (5, 5, N)})
        robot = state.robot_by_id("R1_E1")
        engine.damage(robot, "test")
        robot.bonuses.append(BonusType.REPAIR)
        engine.damage(robot, "test")
        self.assertEqual((robot.hp, robot.status, robot.bonuses), (config.MAX_HP, RobotStatus.ACTIVE, []))

    def test_a_fall_leaves_zero_hp_and_says_why(self):
        state, engine = make_game({(5, 4): "O"}, {"R1_E1": (5, 5, N)})
        robot = state.robot_by_id("R1_E1")
        engine.move(robot, N, 1)
        self.assertEqual((robot.status, robot.hp), (RobotStatus.ELIMINATED, 0))
        self.assertEqual(engine.events[-1].data["cause"], "hole")

    def test_hp_survive_a_clone(self):
        state, engine = make_game({}, {"R1_E1": (5, 5, N)})
        engine.damage(state.robot_by_id("R1_E1"), "test")
        self.assertEqual(state.clone().robot_by_id("R1_E1").hp, config.MAX_HP - 1)


class TestRegeneration(unittest.TestCase):
    def robot_on_regen(self, hp):
        state, engine = make_game({(5, 4): "R"}, {"R1_E1": (5, 5, N)})
        robot = state.robot_by_id("R1_E1")
        robot.hp = hp
        robot.status = RobotStatus.ACTIVE if hp == config.MAX_HP else RobotStatus.DAMAGED
        engine.execute_card(robot, MoveCard(1))
        return state, engine, robot

    def test_below_max_it_gives_one_hp_at_once(self):
        state, engine, robot = self.robot_on_regen(config.MAX_HP - 1)
        self.assertEqual((robot.hp, robot.status, robot.bonuses), (config.MAX_HP, RobotStatus.ACTIVE, []))
        self.assertIn(EventType.REGENERATED, [e.type for e in engine.events])
        self.assertIn(Position(5, 4), state.used_bonuses)

    def test_only_one_hp(self):
        state, engine, robot = self.robot_on_regen(1)
        self.assertEqual((robot.hp, robot.status), (2, RobotStatus.DAMAGED))

    def test_at_full_hp_it_is_kept_for_the_next_damage(self):
        state, engine, robot = self.robot_on_regen(config.MAX_HP)
        self.assertEqual((robot.hp, robot.bonuses), (config.MAX_HP, [BonusType.REGEN]))
        engine.damage(robot, "test")
        self.assertEqual((robot.hp, robot.status, robot.bonuses), (config.MAX_HP, RobotStatus.ACTIVE, []))

    def test_it_saves_a_robot_from_its_last_hit_point(self):
        state, engine, robot = self.robot_on_regen(config.MAX_HP)
        robot.hp = 1
        engine.damage(robot, "test")
        self.assertTrue(robot.on_board())
        self.assertEqual(robot.hp, 1)

    def test_the_map_has_two_symmetric_regeneration_cells(self):
        board = Board.from_file(LEVEL1)
        cells = [p for p in board.positions()
                 if getattr(board.tile_at(p), "bonus", None) is BonusType.REGEN]
        self.assertEqual(cells, [Position(6, 2), Position(5, 9)])
        self.assertEqual({Position(11 - p.x, 11 - p.y) for p in cells}, set(cells))


if __name__ == "__main__":
    unittest.main()
