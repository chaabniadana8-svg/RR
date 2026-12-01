# Auteur : Sydney
import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from robo_rally import stats
from robo_rally.model import Board, Terrain

from tests import fake_tk

LEVEL1 = Path(__file__).parent.parent / "maps" / "level1.txt"
UI_MODULES = ("robo_rally.ui.assets", "robo_rally.ui.board_view", "robo_rally.ui.program_panel",
              "robo_rally.ui.dashboard", "robo_rally.ui.app")


class TestChartMaths(unittest.TestCase):
    def test_nice_axis_top(self):
        from robo_rally.ui.dashboard import nice_max
        self.assertEqual([nice_max(v) for v in (0, 0.3, 1, 1.4, 3, 7.2, 46, 87.5)], [1, 0.5, 1, 2, 5, 10, 50, 100])

    def test_bars_follow_the_values(self):
        from robo_rally.ui.dashboard import PAD_B, CHART_H, bar_chart_layout
        summary = {t.value: {"ai": {"win_rate": 80.0}, "oracle": {"win_rate": 20.0}} for t in Terrain}
        bars, top = bar_chart_layout(summary, "win_rate")
        self.assertEqual((len(bars), top), (8, 100))
        for bar in bars:
            self.assertEqual(bar.y1, CHART_H - PAD_B)
        ai, oracle = bars[0], bars[1]
        self.assertAlmostEqual((ai.y1 - ai.y0) / (oracle.y1 - oracle.y0), 4.0)
        self.assertLess(ai.x1, oracle.x0)


class TestDashboardWindow(unittest.TestCase):
    def setUp(self):
        tk, ttk = fake_tk.make_modules()
        patcher = mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.ttk": ttk})
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in UI_MODULES:
            sys.modules.pop(name, None)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in UI_MODULES])
        self.dashboard_module = importlib.import_module("robo_rally.ui.dashboard")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        results = mock.patch.object(stats, "RESULTS_DIR", Path(self.tmp.name))
        results.start()
        self.addCleanup(results.stop)
        self.root = tk.Tk()

    def test_runs_real_games_and_shows_their_numbers(self):
        board = Board.from_file(LEVEL1)
        window = self.dashboard_module.Dashboard(self.root, board)
        window.seeds_var.set("1")
        window.start()
        window._thread.join(timeout=120)
        self.root.run(1.0)
        self.assertEqual(len(window.records), 4 * 2)
        expected = stats.summarize(stats.run_comparison(board, [0], "duel"))
        self.assertEqual(window.summary, expected)
        rows = {row[0]: row[1:] for row in window.table.rows}
        self.assertEqual(len(rows), len(stats.METRICS))
        win = rows[stats.METRIC_LABELS["win_rate"]]
        self.assertEqual(win[0], self.dashboard_module.format_value(expected["open"]["ai"]["win_rate"]))
        bars = [i for i in window.canvas.items.values() if i["kind"] == "rectangle" and i["coords"][1] > 30]
        self.assertGreater(len(bars), 0)
        self.assertEqual(len(list(Path(self.tmp.name).glob("*.json"))), 1)
        texts = " ".join(str(i["options"].get("text", "")) for i in window.canvas.items.values()).lower()
        for word in ("best", "better", "strong", "weak", "winner"):
            self.assertNotIn(word, texts)

    def test_empty_chart_before_any_run(self):
        window = self.dashboard_module.Dashboard(self.root, Board.from_file(LEVEL1))
        texts = [i["options"].get("text") for i in window.canvas.items.values()]
        self.assertIn("No games played yet", texts)


if __name__ == "__main__":
    unittest.main()
