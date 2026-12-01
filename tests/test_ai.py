# Auteurs : Dana et Sydney (l'auteur de chaque classe de tests est indiqué au-dessus)
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robo_rally import config
from robo_rally.ai import OracleStrategy, Perceptron, PerceptronStrategy, RandomStrategy, make_strategy
from robo_rally.ai.oracle import Pose
from robo_rally.ai.features import FEATURES, extract
from robo_rally.ai.pathfinding import UNREACHABLE, DistanceMap
from robo_rally.ai.simulator import simulate
from robo_rally.engine import Game, RulesEngine
from robo_rally.model import (BackUpCard, BonusType, Board, ConveyorTile, Direction, GameState, MoveCard, Position,
                              RobotStatus, Rotation, Terrain, TurnCard, apply_terrain)

try:
    from .test_rules import E, N, make_game
except ImportError:
    from test_rules import E, N, make_game

LEVEL1 = Path(__file__).parent.parent / "maps" / "level1.txt"


# Auteur : Dana
class TestDistanceMap(unittest.TestCase):
    def test_walks_around_walls(self):
        state, _ = make_game({(6, 5): "1", (5, 5): "#", (11, 0): "."})
        distances = DistanceMap(state.board)
        self.assertEqual(Position(4, 5).manhattan(Position(6, 5)), 2)
        self.assertEqual(distances.distance(Position(4, 5), 1), 4)
        self.assertEqual(distances.distance(Position(6, 5), 1), 0)

    def test_walls_and_holes_are_unreachable(self):
        state, _ = make_game({(5, 5): "#", (6, 6): "O"})
        distances = DistanceMap(state.board)
        self.assertEqual(distances.distance(Position(5, 5), 1), UNREACHABLE)
        self.assertEqual(distances.distance(Position(6, 6), 1), UNREACHABLE)

    def test_remaining_counts_the_whole_race(self):
        distances = DistanceMap(Board.from_file(LEVEL1))
        start = Position(0, 0)
        self.assertEqual(distances.remaining(start, 1),
                         distances.distance(start, 1) + distances.leg[1] + distances.leg[2])
        self.assertEqual(distances.remaining(start, 4), 0)


# Auteur : Dana
class TestSimulator(unittest.TestCase):
    def test_simulation_does_not_touch_the_real_game(self):
        state, _ = make_game({(5, 5): "O"}, {"R1_E1": (3, 5, E)})
        result = simulate(state, "R1_E1", [MoveCard(3)])
        self.assertFalse(result.robot.on_board())
        self.assertTrue(state.robot_by_id("R1_E1").on_board())
        self.assertEqual(state.robot_by_id("R1_E1").position, Position(3, 5))

    def test_simulation_runs_the_conveyors(self):
        state, _ = make_game({(4, 5): ">"}, {"R1_E1": (3, 5, E)})
        result = simulate(state, "R1_E1", [MoveCard(1)])
        self.assertEqual(result.robot.position, Position(5, 5))


# Auteur : Sydney
class TestFeatures(unittest.TestCase):
    def test_feature_values(self):
        state, _ = make_game({(5, 5): "O"}, {"R1_E1": (3, 5, E)})
        distances = DistanceMap(state.board)
        dead = extract(state, simulate(state, "R1_E1", [MoveCard(3)]), distances)
        self.assertEqual(dead["eliminated"], 1.0)
        safe = extract(state, simulate(state, "R1_E1", [TurnCard(Rotation.LEFT)]), distances)
        self.assertEqual(safe["eliminated"], 0.0)
        self.assertEqual(set(safe), set(FEATURES))

    def test_danger_ahead_and_next_turn_risk(self):
        state, _ = make_game(robots={"R1_E1": (11, 5, N)})
        distances = DistanceMap(state.board)
        f = extract(state, simulate(state, "R1_E1", [TurnCard(Rotation.RIGHT)]), distances)
        self.assertEqual(f["danger_ahead"], 1.0)
        self.assertGreater(f["next_turn_risk"], 0)


# Auteur : Sydney
class TestPerceptron(unittest.TestCase):
    def test_score_follows_the_weights(self):
        p = Perceptron()
        good = [0.0] * len(FEATURES)
        bad = list(good)
        bad[FEATURES.index("eliminated")] = 1.0
        good[FEATURES.index("progress")] = 1.0
        self.assertGreater(p.score(good), p.score(bad))
        self.assertTrue(-1 < p.score(bad) < 1)

    def test_save_and_load(self):
        p = Perceptron({"progress": 2.5}, bias=0.1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "w.json"
            p.save(path)
            q = Perceptron.load(path)
        self.assertEqual(q.as_dict()["progress"], 2.5)
        self.assertEqual(q.bias, 0.1)


# Auteur : Sydney
class TestPerceptronStrategy(unittest.TestCase):
    def test_avoids_the_hole_when_it_can(self):
        state, _ = make_game({(4, 5): "O"}, {"R1_E1": (3, 5, E)})
        hand = [MoveCard(1), MoveCard(2), TurnCard(Rotation.LEFT), TurnCard(Rotation.RIGHT), BackUpCard()]
        program = PerceptronStrategy(Perceptron(), random.Random(0)).choose(state, state.robot_by_id("R1_E1"), hand, 3)
        result = simulate(state, "R1_E1", program)
        self.assertTrue(result.robot.on_board())

    def test_goes_for_the_checkpoint(self):
        state, _ = make_game({(6, 5): "1", (11, 0): "."}, {"R1_E1": (3, 5, E)})
        hand = [MoveCard(3), TurnCard(Rotation.LEFT), TurnCard(Rotation.RIGHT), BackUpCard(), TurnCard(Rotation.U_TURN)]
        program = PerceptronStrategy(Perceptron(), random.Random(0)).choose(state, state.robot_by_id("R1_E1"), hand, 3)
        self.assertEqual(simulate(state, "R1_E1", program).robot.next_cp, 2)

    def test_beats_random_play(self):
        board = Board.from_file(LEVEL1)
        wins = 0
        for seed in range(10):
            game = Game(board, {1: PerceptronStrategy(rng=random.Random(seed)),
                                2: RandomStrategy(random.Random(seed))}, seed=seed)
            state = game.play_to_end()
            wins += state.winner is not None and state.winner.id == 1
        self.assertGreaterEqual(wins, 8)

    def test_factory(self):
        self.assertIsInstance(make_strategy("ai"), PerceptronStrategy)
        with self.assertRaises(ValueError):
            make_strategy("wizard")


# Auteur : Dana
class TestOracle(unittest.TestCase):
    def choose(self, tiles, robot, hand, size=3):
        state, _ = make_game({(11, 0): ".", **tiles}, {"R1_E1": robot})
        return OracleStrategy().choose(state, state.robot_by_id("R1_E1"), hand, size)

    def test_goes_straight_to_the_checkpoint(self):
        program = self.choose({(8, 5): "1"}, (5, 5, E),
                              [TurnCard(Rotation.LEFT), MoveCard(3), MoveCard(1), BackUpCard(), MoveCard(2)])
        self.assertEqual(program[0].name, "Move 3")

    def test_turns_toward_the_path(self):
        program = self.choose({(5, 2): "1"}, (5, 5, E),
                              [MoveCard(1), TurnCard(Rotation.RIGHT), TurnCard(Rotation.LEFT), MoveCard(3), BackUpCard()])
        self.assertEqual([c.name for c in program[:2]], ["Turn Left", "Move 3"])

    def test_never_walks_into_a_hole(self):
        program = self.choose({(6, 5): "O", (9, 5): "1"}, (5, 5, E),
                              [MoveCard(1), MoveCard(2), TurnCard(Rotation.LEFT), TurnCard(Rotation.RIGHT), BackUpCard()])
        state, _ = make_game({(11, 0): ".", (6, 5): "O", (9, 5): "1"}, {"R1_E1": (5, 5, E)})
        result = simulate(state, "R1_E1", program)
        self.assertTrue(result.robot.on_board())

    def test_keeps_a_safe_card_for_the_last_slot(self):
        oracle = OracleStrategy()
        state, _ = make_game({(11, 0): ".", (5, 9): "1"}, {"R1_E1": (5, 0, N)})
        robot = state.robot_by_id("R1_E1")
        hand = [BackUpCard(), MoveCard(1), TurnCard(Rotation.LEFT)]
        dm = oracle.distances(state.board)
        self.assertFalse(oracle.leaves_a_safe_way(MoveCard(1), hand, 2, Pose(robot.position, N, 1), dm))
        program = oracle.choose(state, robot, hand, 3)
        self.assertTrue(simulate(state, "R1_E1", program).robot.on_board())

    def test_counts_the_turbo(self):
        state, _ = make_game({(11, 0): ".", (5, 0): "1"}, {"R1_E1": (5, 1, N)})
        pose, dead = OracleStrategy.walk(MoveCard(1), Pose(Position(5, 1), N, 1, boosts=1), state.board)
        self.assertTrue(dead)
        robot = state.robot_by_id("R1_E1")
        robot.bonuses.append(BonusType.BOOST)
        hand = [MoveCard(1), TurnCard(Rotation.LEFT), TurnCard(Rotation.RIGHT), MoveCard(2), BackUpCard()]
        program = OracleStrategy().choose(state, robot, hand, 3)
        self.assertTrue(simulate(state, "R1_E1", program).robot.on_board())

    def test_counts_the_jump(self):
        state, _ = make_game({(6, 5): "#"})
        pose, dead = OracleStrategy.walk(MoveCard(1), Pose(Position(5, 5), E, 1, jumps=1), state.board)
        self.assertFalse(dead)
        self.assertEqual((pose.pos, pose.jumps), (Position(7, 5), 0))

    def test_does_not_stop_on_a_conveyor_into_a_hole(self):
        tiles = {(6, 5): "v", (6, 6): "O", (9, 5): "1"}
        program = self.choose(tiles, (5, 5, E), [MoveCard(1), TurnCard(Rotation.LEFT), TurnCard(Rotation.RIGHT),
                                                 TurnCard(Rotation.U_TURN), BackUpCard()])
        state, _ = make_game({(11, 0): ".", **tiles}, {"R1_E1": (5, 5, E)})
        self.assertTrue(simulate(state, "R1_E1", program).robot.on_board())

    def test_oracle_conveyor_step_matches_the_engine(self):
        board = Board.from_file(LEVEL1)
        for orients in (True, False):
            with mock.patch.object(config, "CONVEYOR_ORIENTS_ROBOT", orients):
                for pos in board.positions():
                    if not isinstance(board.tile_at(pos), ConveyorTile):
                        continue
                    for facing in Direction:
                        state = GameState.new_game(board)
                        robot = state.robot_by_id("R1_E1")
                        for other in state.robots():
                            if other is not robot:
                                other.status = RobotStatus.ELIMINATED
                        robot.position, robot.direction = pos, facing
                        RulesEngine(state).activate_conveyors()
                        pose, dead = OracleStrategy.convey(Pose(pos, facing, 1), board)
                        where = (orients, pos, facing)
                        self.assertEqual(dead, not robot.on_board(), where)
                        if not dead:
                            self.assertEqual((pose.pos, pose.facing), (robot.position, robot.direction), where)

    def test_factory_and_per_robot_players(self):
        self.assertIsInstance(make_strategy("oracle"), OracleStrategy)
        board = Board.from_file(LEVEL1)
        players = {"R1_E1": make_strategy("ai"), "R2_E1": make_strategy("oracle"),
                   "R1_E2": make_strategy("oracle"), "R2_E2": make_strategy("random")}
        game = Game(board, players, seed=4)
        for robot in game.state.robots():
            self.assertIs(game.strategy_of(robot), players[robot.id])
        game.play_to_end()
        self.assertTrue(game.state.over)

    def test_team_players_still_work(self):
        game = Game(Board.from_file(LEVEL1), {1: make_strategy("oracle"), 2: make_strategy("random")}, seed=2)
        robot = game.state.robot_by_id("R2_E1")
        self.assertIsInstance(game.strategy_of(robot), OracleStrategy)


def play_with_a_teacher(teacher, seed=4, decisions_wanted=12):
    from robo_rally.ai import HumanStrategy
    from robo_rally.ai.human_games import decision_to_dict
    from robo_rally.ai.train import candidates
    board = apply_terrain(Board.from_file(LEVEL1), Terrain.FULL)
    game = Game(board, {1: HumanStrategy(), 2: HumanStrategy()}, seed=seed)
    distances = DistanceMap(board)
    decisions = []
    for _ in range(2000):
        if game.state.over or len(decisions) >= decisions_wanted:
            break
        for robot in game.waiting_for():
            hand = list(game.hands[robot.id])
            options = candidates(game.state, robot.id, hand, game.program_size(robot), distances)
            names = max(options, key=lambda option: teacher.weighted_sum(option[1]))[0]
            left = list(hand)
            program = [left.pop(next(i for i, c in enumerate(left) if c.name == name)) for name in names]
            decisions.append(decision_to_dict(game.state, robot.id, hand, program, seed))
            game.submit_program(robot.id, program)
        game.step()
    return decisions


# Auteur : Sydney
class TestHumanDecisions(unittest.TestCase):
    def test_a_decision_is_saved_and_rebuilt_exactly(self):
        from robo_rally.ai.human_games import load_decisions, rebuild, save_decision
        record = play_with_a_teacher(Perceptron(), decisions_wanted=6)[-1]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "decisions.jsonl"
            save_decision(record, path)
            save_decision(record, path)
            loaded = load_decisions(path)
        self.assertEqual(loaded, [record, record])
        state, robot_id, hand, program = rebuild(loaded[0], Board.from_file(LEVEL1))
        self.assertEqual(robot_id, record["robot"])
        self.assertEqual([c.name for c in hand], record["hand"])
        self.assertEqual([c.name for c in program], record["program"])
        self.assertEqual(state.turn, record["turn"])
        self.assertIs(state.board.terrain, Terrain.FULL)
        self.assertEqual(record["robots"],
                         [{"id": r.id, "team": r.team_id, "x": r.position.x, "y": r.position.y,
                           "direction": r.direction.name, "status": r.status.value, "next_cp": r.next_cp,
                           "bonuses": [b.value for b in r.bonuses], "hp": r.hp} for r in state.robots()])

    def test_no_file_means_no_decision(self):
        from robo_rally.ai.human_games import load_decisions
        self.assertEqual(load_decisions(Path(tempfile.gettempdir()) / "does_not_exist.jsonl"), [])


# Auteur : Dana
class TestRetrainingFromHumans(unittest.TestCase):
    def test_the_human_choice_is_among_the_candidates(self):
        from robo_rally.ai.train import prepare
        decisions = play_with_a_teacher(Perceptron(), decisions_wanted=4)
        for options, x_human in prepare(decisions, Board.from_file(LEVEL1)):
            self.assertIn(x_human, [x for _, x in options])

    def test_the_ai_learns_to_choose_like_the_human(self):
        from robo_rally.ai.train import agreement, imitate, prepare
        teacher = Perceptron({"progress": -1.0, "bonus": 3.0, "facing_goal": -1.0})
        examples = prepare(play_with_a_teacher(teacher, decisions_wanted=20), Board.from_file(LEVEL1))
        start = Perceptron()
        learned = imitate(examples, start, epochs=20, rate=0.1)
        self.assertGreater(agreement(learned, examples), agreement(start, examples))
        self.assertEqual(start.as_dict(), Perceptron().as_dict())

    def test_split_keeps_every_decision_once(self):
        from robo_rally.ai.train import split
        train_set, test = split(list(range(10)), test_share=0.2, seed=1)
        self.assertEqual(len(test), 2)
        self.assertEqual(sorted(train_set + test), list(range(10)))


if __name__ == "__main__":
    unittest.main()
