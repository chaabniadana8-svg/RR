# Auteur : Sydney
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from .. import config
from ..model import Board, BonusTile, CheckpointTile, ConveyorTile, HoleTile, Rotation, WallTile
from ..ui.animation import glide_progress, sprite_key

DOSSIER_IMAGES = Path(__file__).resolve().parent.parent / "ui" / "assets"
LETTRES = "NESW"
MARGE = 24


def photo_des_robots(state):
    return {r.id: (r.position.x, r.position.y, r.direction.value, r.on_board()) for r in state.robots()}


def police(taille, gras=False):
    f = QFont()
    f.setPointSize(max(1, taille))
    f.setBold(gras)
    return f


def charger_images():
    images = {}
    for chemin in list(DOSSIER_IMAGES.glob("*.png")) + list((DOSSIER_IMAGES / "turn").glob("*.png")):
        images[chemin.stem] = QPixmap(str(chemin))
    return images


class Plateau(QWidget):
    animation_finie = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(560, 560)
        self.images = charger_images()
        self.state = None
        self.surbrillance = None
        self.fantome = None
        self.message = None

        self.glissades = []
        self.duree_ms = 400
        self.etape = None
        self.chrono = QElapsedTimer()
        self.minuteur = QTimer(self)
        self.minuteur.setInterval(16)
        self.minuteur.timeout.connect(self.image_suivante)

    def taille_case(self):
        cote = min(self.width(), self.height()) - 2 * MARGE
        return cote / Board.SIZE

    def coin_case(self, x, y):
        c = self.taille_case()
        gauche = (self.width() - c * Board.SIZE) / 2
        haut = (self.height() - c * Board.SIZE) / 2
        return gauche + x * c, haut + y * c

    def animer(self, avant, state, duree_ms):
        self.state = state
        self.duree_ms = duree_ms
        self.glissades = []
        for robot in state.robots():
            x0, y0, d0, vivant_avant = avant[robot.id]
            if not vivant_avant:
                continue
            x1, y1, d1 = robot.position.x, robot.position.y, robot.direction.value
            disparait = not robot.on_board()
            if (x0, y0, d0) == (x1, y1, d1) and not disparait:
                continue
            quart_de_tour = (d1 - d0) % 4
            self.glissades.append({
                "id": robot.id, "lettre": robot.label,
                "depart": (x0, y0), "arrivee": (x1, y1),
                "angle_depart": 90 * d0,
                "rotation": {0: 0, 1: 90, 2: 180, 3: -90}[quart_de_tour],
                "disparait": disparait,
            })
        if self.glissades:
            self.demarrer("glisse")
        else:
            self.update()
            QTimer.singleShot(0, self.animation_finie.emit)

    def demarrer(self, etape):
        self.etape = etape
        self.chrono.start()
        self.minuteur.start()
        self.update()

    def avancement(self):
        return min(1.0, self.chrono.elapsed() / max(1, self.duree_ms))

    def image_suivante(self):
        if self.avancement() >= 1.0:
            self.terminer_animation()
            return
        self.update()

    def terminer_animation(self):
        if self.etape is None:
            return
        self.minuteur.stop()
        self.etape = None
        self.glissades = []
        self.update()
        self.animation_finie.emit()

    @property
    def anime(self):
        return self.etape is not None

    def image_de_case(self, case, bonus_deja_pris):
        if isinstance(case, WallTile):
            return self.images["wall"]
        if isinstance(case, HoleTile):
            return self.images["hole"]
        if isinstance(case, CheckpointTile):
            return self.images[f"checkpoint_{case.number}"]
        if isinstance(case, BonusTile) and not bonus_deja_pris:
            return self.images[f"bonus_{case.bonus.value}"]
        if isinstance(case, ConveyorTile):
            lettre = LETTRES[case.direction.value]
            if case.turn is None:
                return self.images[f"conveyor_{lettre}"]
            sens = "r" if case.turn is Rotation.RIGHT else "l"
            return self.images[f"conveyor_{sens}_{lettre}"]
        return self.images["floor"]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#11141a"))
        if self.state is None:
            return
        c = self.taille_case()
        self.dessiner_coordonnees(p, c)
        self.dessiner_cases(p, c)
        self.dessiner_fantome(p, c)
        self.dessiner_robots(p, c)
        if self.message:
            self.dessiner_message(p)

    def dessiner_coordonnees(self, p, c):
        p.setPen(QColor("#6b7383"))
        p.setFont(police(9))
        for i in range(Board.SIZE):
            x, y = self.coin_case(i, 0)
            p.drawText(QRectF(x, y - MARGE, c, MARGE), Qt.AlignCenter, str(i))
            x, y = self.coin_case(0, i)
            p.drawText(QRectF(x - MARGE, y, MARGE, c), Qt.AlignCenter, str(i))

    def dessiner_cases(self, p, c):
        for pos in self.state.board.positions():
            image = self.image_de_case(self.state.board.tile_at(pos), pos in self.state.used_bonuses)
            x, y = self.coin_case(pos.x, pos.y)
            p.drawPixmap(QRectF(x, y, c, c), image, QRectF(image.rect()))

    def dessiner_fantome(self, p, c):
        if self.fantome is None or not self.state.board.in_bounds(self.fantome):
            return
        x, y = self.coin_case(self.fantome.x, self.fantome.y)
        p.setPen(QPen(QColor("white"), 3, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(x + 3, y + 3, c - 6, c - 6), 6, 6)

    def dessiner_robots(self, p, c):
        qui_glisse = {g["id"]: g for g in self.glissades}
        t = glide_progress(self.avancement()) if self.etape == "glisse" else 1.0
        for robot in self.state.robots():
            g = qui_glisse.get(robot.id)
            if g is None and not robot.on_board():
                continue
            if g is None:
                x, y = robot.position.x, robot.position.y
                angle, opacite = 90 * robot.direction.value, 1.0
            else:
                (x0, y0), (x1, y1) = g["depart"], g["arrivee"]
                x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                angle = g["angle_depart"] + g["rotation"] * t
                opacite = 1.0 - max(0.0, (t - 0.5) / 0.5) if g["disparait"] else 1.0
                if g["disparait"] and t >= 1.0:
                    continue
            gauche, haut = self.coin_case(x, y)
            p.setOpacity(opacite)
            if robot.id == self.surbrillance:
                p.setPen(QPen(QColor("#facc15"), 3))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(gauche + 2, haut + 2, c - 4, c - 4), 6, 6)
            image = self.images[sprite_key(robot.label, angle)]
            p.drawPixmap(QRectF(gauche, haut, c, c), image, QRectF(image.rect()))
            if robot.on_board():
                self.dessiner_points_de_vie(p, robot, gauche, haut, c)
            if robot.finished() and robot.on_board():
                self.dessiner_badge_arrive(p, gauche + c * 0.78, haut + c * 0.2, c * 0.17)
            p.setOpacity(1.0)

    def dessiner_badge_arrive(self, p, x, y, rayon):
        p.setPen(QPen(QColor("#11141a"), 1.5))
        p.setBrush(QColor("#22c55e"))
        p.drawEllipse(QPointF(x, y), rayon, rayon)
        p.setPen(QPen(QColor("white"), max(1.5, rayon / 3.5), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([QPointF(x - rayon * 0.45, y), QPointF(x - rayon * 0.1, y + rayon * 0.4),
                        QPointF(x + rayon * 0.5, y - rayon * 0.35)])

    def dessiner_points_de_vie(self, p, robot, gauche, haut, c):
        n = config.MAX_HP
        largeur = (c - 12) / n
        if robot.hp == n:
            couleur = "#22c55e"
        elif robot.hp >= 2:
            couleur = "#f59e0b"
        else:
            couleur = "#ef4444"
        for i in range(n):
            x = gauche + 6 + i * largeur
            rect = QRectF(x + 1, haut + c - 7, largeur - 2, 4)
            p.fillRect(rect, QColor(couleur) if i < robot.hp else QColor("#3a404c"))

    def dessiner_message(self, p):
        h = self.height()
        bandeau = QRectF(0, h / 2 - 42, self.width(), 84)
        p.fillRect(bandeau, QColor(0, 0, 0, 170))
        p.setPen(QColor("#facc15"))
        p.setFont(police(24, gras=True))
        p.drawText(bandeau, Qt.AlignCenter, self.message)
