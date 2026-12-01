# Auteur : Sydney
import tkinter as tk
from typing import Dict, Iterable, List, Optional, Tuple

from ..model import Board, GameState, Position
from .animation import Pose
from .assets import CELL, Assets

MARGIN = 22


class BoardView(tk.Canvas):
    def __init__(self, master, assets: Assets):
        size = Board.SIZE * CELL + 2 * MARGIN
        super().__init__(master, width=size, height=size, bg="#2b2f33", highlightthickness=0)
        self.assets = assets
        self._glide_items: Dict[str, int] = {}
        self._glide_sprites: Dict[str, str] = {}
        self._poses: List[Pose] = []

    def cell_origin(self, pos: Position):
        return MARGIN + pos.x * CELL, MARGIN + pos.y * CELL

    def cell_center(self, pos: Position) -> Tuple[float, float]:
        x, y = self.cell_origin(pos)
        return x + CELL / 2, y + CELL / 2

    def draw(self, state: GameState, highlight: Optional[str] = None, ghost: Optional[Position] = None,
             message: Optional[str] = None, hidden: Iterable[str] = ()) -> None:
        hidden = set(hidden)
        self.delete("all")
        self._glide_items, self._glide_sprites = {}, {}
        for i in range(Board.SIZE):
            c = MARGIN + i * CELL + CELL // 2
            self.create_text(c, MARGIN // 2, text=str(i), fill="#c9ced3", font=("Segoe UI", 9))
            self.create_text(MARGIN // 2, c, text=str(i), fill="#c9ced3", font=("Segoe UI", 9))

        for pos in state.board.positions():
            x, y = self.cell_origin(pos)
            image = self.assets.tile(state.board.tile_at(pos), used_bonus=pos in state.used_bonuses)
            self.create_image(x, y, image=image, anchor="nw")

        if ghost is not None and state.board.in_bounds(ghost):
            x, y = self.cell_origin(ghost)
            self.create_rectangle(x + 3, y + 3, x + CELL - 3, y + CELL - 3, outline="#ffffff", width=3, dash=(6, 4))

        for robot in state.robots_on_board():
            if robot.id in hidden:
                continue
            x, y = self.cell_origin(robot.position)
            if robot.id == highlight:
                self.create_rectangle(x + 1, y + 1, x + CELL - 1, y + CELL - 1, outline="#ffe14d", width=3)
            self.create_image(x, y, image=self.assets.robot(robot), anchor="nw")
            if robot.finished():
                self.create_text(x + CELL - 8, y + 9, text="✔", fill="#3dff7a", font=("Segoe UI", 11, "bold"))

        if message:
            w = int(self["width"])
            self.create_rectangle(0, w // 2 - 40, w, w // 2 + 40, fill="#000000", stipple="gray50", outline="",
                                  tags="overlay")
            self.create_text(w // 2, w // 2, text=message, fill="#ffe14d", font=("Segoe UI", 26, "bold"),
                             tags="overlay")

        if self._poses:
            self.show_glide(self._poses)

    def show_glide(self, poses: List[Pose]) -> None:
        self._poses = list(poses)
        for pose in poses:
            item = self._glide_items.get(pose.robot_id)
            if item is None:
                item = self.create_image(pose.x, pose.y, image=self.assets.sprite(pose.sprite),
                                         anchor="center", tags="glide")
                self._glide_items[pose.robot_id] = item
                self._glide_sprites[pose.robot_id] = pose.sprite
            else:
                self.coords(item, pose.x, pose.y)
                if self._glide_sprites[pose.robot_id] != pose.sprite:
                    self.itemconfigure(item, image=self.assets.sprite(pose.sprite))
                    self._glide_sprites[pose.robot_id] = pose.sprite
        self.tag_raise("overlay")

    def clear_glide(self) -> None:
        self.delete("glide")
        self._glide_items, self._glide_sprites, self._poses = {}, {}, []
