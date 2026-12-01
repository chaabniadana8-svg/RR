# Auteur : Sydney
import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from robo_rally import stats
from robo_rally.ai import make_strategy
from robo_rally.engine import EventType, Game
from robo_rally.model import Board, Terrain, apply_terrain

LEVEL1 = Path(__file__).parent.parent / "maps" / "level1.txt"


class TestRecorder(unittest.TestCase):
    def test_counts_match_the_events_and_the_final_state(self):
        reference = Board.from_file(LEVEL1)
        for terrain in Terrain:
            board = apply_terrain(reference, terrain)
            players = {1: "oracle", 2: "random"}
            strategies = {t: make_strategy(k, random.Random(5 * 10 + t)) for t, k in players.items()}
            game = Game(board, strategies, seed=5)
            events = []
            game.bus.subscribe(events.append)
            recorder = stats.GameRecorder(game, {1: "oracle"})
            game.play_to_end()
            team = recorder.finish()[0]
            mine = [e for e in events if e.robot_id in ("R1_E1", "R2_E1")]
            types = Counter(e.type for e in mine)
            self.assertEqual(team.counts["checkpoints"], types[EventType.CHECKPOINT])
            self.assertEqual(team.counts["wall_bumps"], types[EventType.BLOCKED])
            self.assertEqual(team.counts["damage_taken"], types[EventType.DAMAGED])
            self.assertEqual(team.counts["falls_hole"] + team.counts["falls_edge"] + team.counts["destroyed"],
                             team.counts["robots_lost"])
            if not terrain.keeps_holes:
                self.assertEqual(team.counts["falls_hole"], 0)
            if not terrain.keeps_walls:
                self.assertEqual(team.counts["wall_bumps"], 0)
            robots = [r for r in game.state.robots() if r.team_id == 1]
            self.assertEqual(team.counts["hp_left"], sum(r.hp for r in robots))


class TestComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = Board.from_file(LEVEL1)
        cls.records = stats.run_comparison(cls.reference, [0, 1], "duel")

    def test_every_terrain_and_both_sides(self):
        self.assertEqual(len(self.records), 4 * 2 * 2)
        for terrain in Terrain:
            games = [r for r in self.records if r.terrain == terrain.value]
            sides = Counter((g.seed, t.player, t.team_id) for g in games for t in g.teams)
            for seed in (0, 1):
                for player in stats.AI_PLAYERS:
                    self.assertEqual(sides[(seed, player, 1)], 1)
                    self.assertEqual(sides[(seed, player, 2)], 1)

    def test_same_seeds_same_numbers(self):
        again = stats.run_comparison(self.reference, [0, 1], "duel")
        self.assertEqual(stats.summarize(again), stats.summarize(self.records))

    def test_duel_rates_add_up(self):
        summary = stats.summarize(self.records)
        for terrain in summary.values():
            a, o = terrain["ai"], terrain["oracle"]
            self.assertAlmostEqual(a["win_rate"], o["loss_rate"])
            self.assertAlmostEqual(a["draw_rate"], o["draw_rate"])
            self.assertAlmostEqual(a["win_rate"] + a["draw_rate"] + a["loss_rate"], 100.0)
            self.assertEqual(a["turns"], o["turns"])

    def test_save_writes_json_and_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = stats.save(self.records, [0, 1], "duel", Path(folder))
            data = json.loads(path.read_text())
            self.assertEqual(len(data["games"]), len(self.records))
            self.assertTrue(path.with_suffix(".csv").exists())

    def test_vs_random_schedule(self):
        plan = list(stats.schedule([3], "vs_random"))
        self.assertEqual([p for _, p in plan], [{1: "ai", 2: "random"}, {1: "random", 2: "ai"},
                                               {1: "oracle", 2: "random"}, {1: "random", 2: "oracle"}])

    def test_stop_keeps_the_games_already_played(self):
        calls = []
        records = stats.run_comparison(self.reference, [0, 1], "duel",
                                       progress=lambda d, t, l: calls.append(d), should_stop=lambda: len(calls) >= 3)
        self.assertEqual(len(records), 3)


if __name__ == "__main__":
    unittest.main()
