# Auteur : Sydney
import math
import queue
import threading
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Dict, List, Optional

from .. import stats
from ..model import Board, Terrain

SERIES = [("ai", "#257de0"), ("oracle", "#f47230")]
TEXT, TEXT_2, GRID, SURFACE = "#191919", "#666666", "#e4e4e4", "#ffffff"
CHART_W, CHART_H = 720, 300
PAD_L, PAD_R, PAD_T, PAD_B = 48, 16, 34, 46


@dataclass(frozen=True)
class Bar:
    terrain: str
    player: str
    value: float
    x0: float
    y0: float
    x1: float
    y1: float


def nice_max(value: float) -> float:
    if value <= 0:
        return 1.0
    power = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        if step * power >= value:
            return step * power
    return 10 * power


def bar_chart_layout(summary: Dict, metric: str, width: float = CHART_W, height: float = CHART_H):
    terrains = [t for t in Terrain if t.value in summary]
    values = [summary[t.value][p][metric] for t in terrains for p, _ in SERIES if p in summary[t.value]]
    top = nice_max(max(values, default=0.0))
    plot_w, plot_h = width - PAD_L - PAD_R, height - PAD_T - PAD_B
    group_w = plot_w / max(len(terrains), 1)
    bar_w = min(56.0, group_w * 0.3)
    bars = []
    for i, terrain in enumerate(terrains):
        centre = PAD_L + group_w * (i + 0.5)
        for j, (player, _) in enumerate(SERIES):
            if player not in summary[terrain.value]:
                continue
            value = summary[terrain.value][player][metric]
            x0 = centre - bar_w - 1 + j * (bar_w + 2)
            y1 = PAD_T + plot_h
            y0 = y1 - plot_h * (value / top)
            bars.append(Bar(terrain.value, player, value, x0, y0, x0 + bar_w, y1))
    return bars, top


def format_value(value: float) -> str:
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.2f}"


class Dashboard(tk.Toplevel):
    def __init__(self, master, reference: Board):
        super().__init__(master)
        self.title("Robo Rally - Dashboard: Perceptron vs Oracle")
        self.reference = reference
        self.summary: Dict = {}
        self.records: List = []
        self._queue: "queue.Queue" = queue.Queue()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._poll_id = None
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Games").grid(row=0, column=0, sticky="w")
        self.matchup_var = tk.StringVar(value=stats.MATCHUPS["duel"])
        ttk.Combobox(top, textvariable=self.matchup_var, values=list(stats.MATCHUPS.values()),
                     state="readonly", width=20).grid(row=0, column=1, padx=(4, 12))
        ttk.Label(top, text="Seeds").grid(row=0, column=2, sticky="w")
        self.seeds_var = tk.StringVar(value="10")
        ttk.Entry(top, textvariable=self.seeds_var, width=5).grid(row=0, column=3, padx=(4, 12))
        ttk.Label(top, text="First seed").grid(row=0, column=4, sticky="w")
        self.first_seed_var = tk.StringVar(value="0")
        ttk.Entry(top, textvariable=self.first_seed_var, width=6).grid(row=0, column=5, padx=(4, 12))
        self.run_button = ttk.Button(top, text="Run", command=self.start)
        self.run_button.grid(row=0, column=6)
        self.stop_button = ttk.Button(top, text="Stop", command=self.stop)
        self.stop_button.grid(row=0, column=7, padx=(4, 0))
        self.progress_var = tk.StringVar(value="Press Run: the games are played by the real engine.")
        ttk.Label(top, textvariable=self.progress_var).grid(row=1, column=0, columnspan=8, sticky="w", pady=(6, 0))
        self.progress = ttk.Progressbar(top, length=CHART_W, maximum=1)
        self.progress.grid(row=2, column=0, columnspan=8, sticky="we", pady=(4, 0))

        chart = ttk.Frame(self, padding=(8, 0, 8, 8))
        chart.pack(fill="x")
        ttk.Label(chart, text="Metric").pack(side="top", anchor="w")
        self.metric_var = tk.StringVar(value=stats.METRIC_LABELS["win_rate"])
        metric_box = ttk.Combobox(chart, textvariable=self.metric_var, state="readonly", width=34,
                                  values=[label for key, label in stats.METRICS if key != "games"])
        metric_box.pack(side="top", anchor="w", pady=(2, 6))
        metric_box.bind("<<ComboboxSelected>>", lambda e: self.draw_chart())
        self.canvas = tk.Canvas(chart, width=CHART_W, height=CHART_H, bg=SURFACE, highlightthickness=0)
        self.canvas.pack(side="top")

        table = ttk.Frame(self, padding=(8, 0, 8, 8))
        table.pack(fill="both", expand=True)
        columns = ["metric"] + [f"{t.value}_{p}" for t in Terrain for p, _ in SERIES]
        self.table = ttk.Treeview(table, columns=columns, show="headings", height=len(stats.METRICS))
        self.table.heading("metric", text="Metric (per game, per team)")
        self.table.column("metric", width=210, anchor="w")
        for t in Terrain:
            for p, _ in SERIES:
                self.table.heading(f"{t.value}_{p}", text=f"{t.label.split(' · ')[0]} {stats.AI_PLAYERS[p]}")
                self.table.column(f"{t.value}_{p}", width=80, anchor="e")
        self.table.pack(fill="both", expand=True)
        self.saved_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.saved_var, padding=(8, 0, 8, 8)).pack(anchor="w")
        self.draw_chart()

    def settings(self):
        count = int(self.seeds_var.get()) if self.seeds_var.get().strip().isdigit() else 10
        first = int(self.first_seed_var.get()) if self.first_seed_var.get().strip().isdigit() else 0
        matchup = next(k for k, v in stats.MATCHUPS.items() if v == self.matchup_var.get())
        return list(range(first, first + max(1, count))), matchup

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            return
        seeds, matchup = self.settings()
        self._stop.clear()
        self.progress_var.set("Starting...")
        self.saved_var.set("")
        self._thread = threading.Thread(target=self._work, args=(seeds, matchup), daemon=True)
        self._thread.start()
        self._poll()

    def _work(self, seeds, matchup):
        try:
            records = stats.run_comparison(
                self.reference, seeds, matchup,
                progress=lambda done, total, label: self._queue.put(("progress", done, total, label)),
                should_stop=self._stop.is_set)
            self._queue.put(("done", records, seeds, matchup))
        except Exception as error:
            self._queue.put(("error", repr(error)))

    def _poll(self):
        self._poll_id = None
        finished = False
        while True:
            try:
                message = self._queue.get_nowait()
            except queue.Empty:
                break
            if message[0] == "progress":
                _, done, total, label = message
                self.progress.config(maximum=total, value=done)
                self.progress_var.set(f"Playing real games: {done} / {total}   ({label})")
            elif message[0] == "done":
                self.show_results(*message[1:])
                finished = True
            elif message[0] == "error":
                self.progress_var.set(f"Error: {message[1]}")
                finished = True
        if not finished:
            self._poll_id = self.after(100, self._poll)

    def show_results(self, records, seeds, matchup):
        self.records = records
        self.summary = stats.summarize(records)
        stopped = " (stopped early)" if self._stop.is_set() else ""
        self.progress_var.set(f"{len(records)} real games played{stopped} - {stats.MATCHUPS[matchup]}, "
                              f"seeds {seeds[0]}..{seeds[-1]}")
        if records:
            path = stats.save(records, seeds, matchup)
            self.saved_var.set(f"Saved: {path}  (+ .csv)")
        self.fill_table()
        self.draw_chart()

    def stop(self):
        self._stop.set()

    def close(self):
        self._stop.set()
        if self._poll_id is not None:
            self.after_cancel(self._poll_id)
        self.destroy()

    def metric_key(self) -> str:
        return next(k for k, label in stats.METRICS if label == self.metric_var.get())

    def fill_table(self):
        self.table.delete(*self.table.get_children())
        for key, label in stats.METRICS:
            row = [label]
            for t in Terrain:
                for p, _ in SERIES:
                    value = self.summary.get(t.value, {}).get(p, {}).get(key)
                    row.append("-" if value is None else format_value(value))
            self.table.insert("", "end", values=row)

    def draw_chart(self):
        c = self.canvas
        c.delete("all")
        metric = self.metric_key()
        c.create_text(PAD_L, 14, text=stats.METRIC_LABELS[metric], anchor="w", fill=TEXT,
                      font=("Segoe UI", 10, "bold"))
        legend_x = CHART_W - PAD_R
        for player, colour in reversed(SERIES):
            name = stats.AI_PLAYERS[player]
            c.create_text(legend_x, 14, text=name, anchor="e", fill=TEXT, font=("Segoe UI", 9))
            legend_x -= 7 * len(name) + 6
            c.create_rectangle(legend_x - 10, 9, legend_x, 19, fill=colour, outline="")
            legend_x -= 22
        if not self.summary:
            c.create_text(CHART_W / 2, CHART_H / 2, text="No games played yet", fill=TEXT_2,
                          font=("Segoe UI", 10))
            return
        bars, top = bar_chart_layout(self.summary, metric)
        base = CHART_H - PAD_B
        for i in range(5):
            value = top * i / 4
            y = base - (CHART_H - PAD_T - PAD_B) * i / 4
            c.create_line(PAD_L, y, CHART_W - PAD_R, y, fill=GRID)
            c.create_text(PAD_L - 6, y, text=format_value(value), anchor="e", fill=TEXT_2, font=("Segoe UI", 8))
        colours = dict(SERIES)
        for bar in bars:
            if bar.y1 - bar.y0 > 0.5:
                c.create_rectangle(bar.x0, bar.y0, bar.x1, bar.y1, fill=colours[bar.player], outline="")
            c.create_text((bar.x0 + bar.x1) / 2, bar.y0 - 8, text=format_value(bar.value), fill=TEXT,
                          font=("Segoe UI", 8))
        group_w = (CHART_W - PAD_L - PAD_R) / max(len(self.summary), 1)
        for i, terrain in enumerate(t for t in Terrain if t.value in self.summary):
            c.create_text(PAD_L + group_w * (i + 0.5), base + 16, text=terrain.label, fill=TEXT,
                          font=("Segoe UI", 9))
