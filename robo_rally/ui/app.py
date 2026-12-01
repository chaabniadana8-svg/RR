# Auteur : Sydney
import random
import time
import tkinter as tk
from tkinter import ttk

from ..ai import make_strategy
from ..ai.simulator import simulate
from ..engine import EventType, Game
from .. import config
from ..model import Board, Terrain, apply_terrain
from .animation import Animator, build_conveyor_animation
from .assets import Assets
from .board_view import BoardView
from .program_panel import ProgramPanel

PLAYER_TYPES = {"Perceptron AI": "ai", "Oracle": "oracle", "Random": "random", "Human": "human"}
LOGGED = {EventType.TURN_STARTED, EventType.CARD_PLAYED, EventType.PUSHED, EventType.ELIMINATED,
          EventType.CHECKPOINT, EventType.FINISHED, EventType.BONUS_PICKED, EventType.SHIELD_USED,
          EventType.JUMPED, EventType.DAMAGED, EventType.REPAIRED, EventType.REGENERATED, EventType.CONVEYORS,
          EventType.GAME_WON, EventType.GAME_DRAW}
TERRAINS = {terrain.label: terrain for terrain in Terrain}


class RoboRallyApp(tk.Tk):
    def __init__(self, map_path: str):
        super().__init__()
        self.title("Robo Rally - mini version")
        self.resizable(False, False)
        self.reference = Board.from_file(map_path)
        self.board = apply_terrain(self.reference, Terrain.FULL)
        self.dashboard = None
        self.assets = Assets()
        self.game = None
        self.running = False
        self.after_id = None
        self.ghost = None
        self.animator = Animator(self.after, self.after_cancel, time.perf_counter)
        self.conveyor_moves = []

        self.board_view = BoardView(self, self.assets)
        self.board_view.grid(row=0, column=0, padx=10, pady=10, sticky="n")
        side = ttk.Frame(self, padding=(0, 10, 10, 10))
        side.grid(row=0, column=1, sticky="ns")
        self._build_setup(side)
        self._build_controls(side)
        self.turn_label = ttk.Label(side, text="", font=("Segoe UI", 10, "bold"))
        self.turn_label.pack(anchor="w", pady=(8, 0))
        self.program_panel = ProgramPanel(side, self.on_program_change, self.on_program_confirm)
        self.tabs = ttk.Notebook(side)
        self.tabs.pack(fill="both", expand=True, pady=(8, 0))
        self._build_status(self.tabs)
        self._build_log(self.tabs)
        self.new_game()

    def _build_setup(self, parent):
        box = ttk.LabelFrame(parent, text="New game", padding=8)
        box.pack(fill="x")
        self.robot_vars = {}
        defaults = {"R1_E1": "Human", "R2_E1": "Human", "R1_E2": "Perceptron AI", "R2_E2": "Oracle"}
        for row, team in enumerate((1, 2)):
            ttk.Label(box, text=f"Team {team} ({'blue' if team == 1 else 'red'})").grid(row=row, column=0, sticky="w")
            for col, number in enumerate((1, 2)):
                robot_id = f"R{number}_E{team}"
                var = tk.StringVar(value=defaults[robot_id])
                ttk.Combobox(box, textvariable=var, values=list(PLAYER_TYPES), state="readonly", width=12).grid(
                    row=row, column=1 + col, padx=(6, 0), pady=2)
                self.robot_vars[robot_id] = var
        ttk.Label(box, text="Terrain").grid(row=2, column=0, sticky="w")
        self.terrain_var = tk.StringVar(value=Terrain.FULL.label)
        ttk.Combobox(box, textvariable=self.terrain_var, values=list(TERRAINS), state="readonly", width=26).grid(
            row=2, column=1, columnspan=2, sticky="w", padx=(6, 0), pady=2)
        ttk.Label(box, text="Seed").grid(row=3, column=0, sticky="w")
        self.seed_var = tk.StringVar(value="")
        ttk.Entry(box, textvariable=self.seed_var, width=8).grid(row=3, column=1, sticky="w", padx=(6, 0))
        ttk.Button(box, text="Start", command=self.new_game).grid(row=3, column=2, sticky="e", pady=(4, 0))
        ttk.Button(box, text="Dashboard", command=self.open_dashboard).grid(
            row=4, column=0, columnspan=3, sticky="we", pady=(6, 0))

    def _build_controls(self, parent):
        box = ttk.LabelFrame(parent, text="Play", padding=8)
        box.pack(fill="x", pady=(8, 0))
        ttk.Button(box, text="Step", command=self.step_once).grid(row=0, column=0)
        ttk.Button(box, text="Play turn", command=self.play_turn).grid(row=0, column=1, padx=4)
        self.run_button = ttk.Button(box, text="Auto ▶", command=self.toggle_run)
        self.run_button.grid(row=0, column=2)
        ttk.Label(box, text="Speed").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.speed = tk.IntVar(value=250)
        ttk.Scale(box, from_=800, to=20, variable=self.speed, orient="horizontal", length=180).grid(
            row=1, column=1, columnspan=2, sticky="we", pady=(6, 0))

    def _build_status(self, tabs):
        box = ttk.Frame(tabs, padding=6)
        tabs.add(box, text="Robots")
        columns = ("robot", "pos", "next", "hp", "state", "bonus")
        self.table = ttk.Treeview(box, columns=columns, show="headings", height=4)
        for col, text, width in zip(columns, ("Robot", "Cell", "Next CP", "HP", "State", "Bonuses"),
                                    (58, 48, 54, 36, 66, 70)):
            self.table.heading(col, text=text)
            self.table.column(col, width=width, anchor="center")
        self.table.pack(fill="x")

    def _build_log(self, tabs):
        box = ttk.Frame(tabs, padding=6)
        tabs.add(box, text="What happened")
        self.log = tk.Text(box, width=46, height=6, font=("Consolas", 9), state="disabled", wrap="word")
        scroll = ttk.Scrollbar(box, command=self.log.yview)
        self.log.config(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def open_dashboard(self):
        from .dashboard import Dashboard
        if self.dashboard is not None and self.dashboard.winfo_exists():
            self.dashboard.lift()
            return
        self.dashboard = Dashboard(self, self.reference)

    def new_game(self):
        self.stop()
        self.animator.cancel()
        self.board_view.clear_glide()
        seed = int(self.seed_var.get()) if self.seed_var.get().strip().isdigit() else None
        self.board = apply_terrain(self.reference, TERRAINS.get(self.terrain_var.get(), Terrain.FULL))
        strategies = {robot_id: make_strategy(PLAYER_TYPES[var.get()], None if seed is None else random.Random(seed * 10 + i))
                      for i, (robot_id, var) in enumerate(self.robot_vars.items())}
        self.game = Game(self.board, strategies, seed=seed)
        self.game.bus.subscribe(self.on_event)
        self.game.bus.subscribe(self.on_conveyors_start, EventType.CONVEYORS)
        self.game.bus.subscribe(self.on_conveyed, EventType.CONVEYED)
        self.conveyor_moves = []
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.ghost = None
        self.step_once()

    def step_once(self):
        self.animator.finish_now()
        self.conveyor_moves = []
        advanced = self.game.step()
        self.refresh(self.make_animation())
        return advanced

    def play_turn(self):
        self.animator.finish_now()
        self.conveyor_moves = []
        self.game.play_turn()
        self.refresh(self.make_animation())

    def toggle_run(self):
        if self.running:
            self.stop()
        else:
            self.running = True
            self.run_button.config(text="Pause ⏸")
            self._tick()

    def stop(self):
        self.running = False
        if self.after_id:
            self.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "run_button"):
            self.run_button.config(text="Auto ▶")

    def _tick(self):
        if not self.running:
            return
        if self.animator.running:
            self.after_id = self.after(30, self._tick)
            return
        if self.step_once():
            self.after_id = self.after(int(self.speed.get()), self._tick)
        elif self.game.waiting_for():
            self.after_id = self.after(200, self._tick)
        else:
            self.stop()

    def waiting_robot(self):
        waiting = self.game.waiting_for()
        return waiting[0] if waiting else None

    def on_program_change(self, cards):
        robot = self.waiting_robot()
        self.ghost = None
        if robot and cards:
            result = simulate(self.game.state, robot.id, cards)
            self.ghost = result.robot.position if result.robot.on_board() else None
        self.draw_board()

    def on_program_confirm(self, cards):
        robot = self.waiting_robot()
        if robot:
            self.game.submit_program(robot.id, cards)
            self.ghost = None
            self.step_once()

    def on_conveyors_start(self, event):
        self.conveyor_moves = []

    def on_conveyed(self, event):
        move = event.data.get("move")
        if move is not None:
            self.conveyor_moves.append((event.robot_id, move))

    def make_animation(self):
        return build_conveyor_animation(self.game.state, self.conveyor_moves, self.board_view.cell_center)

    def play_animation(self, animation):
        self.animator.start(animation, self.board_view.show_glide, self.animation_done)

    def animation_done(self):
        self.board_view.clear_glide()
        self.draw_board()
        self.update_table()

    def refresh(self, animation=None):
        robot = self.waiting_robot()
        if robot:
            if not self.program_panel.winfo_ismapped() or self.program_panel.title.cget("text").split(":")[0] != robot.id:
                self.program_panel.pack(fill="x", pady=(8, 0), before=self.tabs)
                self.program_panel.show(robot.id, self.game.hands[robot.id], self.game.program_size(robot))
        else:
            self.program_panel.pack_forget()
        state = self.game.state
        phase = self.game.phase.name
        self.turn_label.config(text=f"Turn {state.turn}   ·   {phase}" + (
            "   ·   your turn to choose" if robot else ""))
        if animation is None:
            self.draw_board()
            self.update_table()
        else:
            self.draw_board(hidden=animation.robot_ids)
            self.play_animation(animation)

    def update_table(self):
        state = self.game.state
        self.table.delete(*self.table.get_children())
        for r in state.robots():
            status = "finished" if r.finished() and r.on_board() else r.status.value
            nxt = "-" if r.finished() else f"CP{r.next_cp}"
            self.table.insert("", "end", values=(r.id, str(r.position) if r.on_board() else "-", nxt,
                                                 f"{r.hp}/{config.MAX_HP}", status,
                                                 " ".join(b.name.title() for b in r.bonuses)))

    def draw_board(self, hidden=()):
        state = self.game.state
        robot = self.waiting_robot()
        message = None
        if state.over:
            message = f"{state.winner.name} wins!" if state.winner else "Draw"
        if self.animator.running and not hidden:
            hidden = self.animator.animation.robot_ids
        self.board_view.draw(state, highlight=robot.id if robot else None, ghost=self.ghost, message=message,
                             hidden=hidden)

    def on_event(self, event):
        if event.type not in LOGGED:
            return
        text = f"── Turn {event.data['turn']} ──" if event.type is EventType.TURN_STARTED else str(event)
        self.log.config(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.config(state="disabled")


def run_app(map_path: str) -> None:
    RoboRallyApp(map_path).mainloop()
