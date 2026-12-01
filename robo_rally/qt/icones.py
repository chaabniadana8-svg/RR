# Auteur : Sydney
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from .style import TEXTE

TAILLE = 64


def _toile():
    image = QPixmap(TAILLE, TAILLE)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(TEXTE))
    return image, p


def _crayon(p, epaisseur=7):
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(TEXTE), epaisseur, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))


def _triangle(p, gauche, haut, largeur, hauteur):
    p.drawPolygon(QPolygonF([QPointF(gauche, haut), QPointF(gauche + largeur, haut + hauteur / 2),
                             QPointF(gauche, haut + hauteur)]))


def _fini(image, p):
    p.end()
    return QIcon(image)


def lecture():
    image, p = _toile()
    _triangle(p, 18, 10, 36, 44)
    return _fini(image, p)


def pause():
    image, p = _toile()
    p.drawRoundedRect(QRectF(16, 10, 12, 44), 3, 3)
    p.drawRoundedRect(QRectF(36, 10, 12, 44), 3, 3)
    return _fini(image, p)


def stop():
    image, p = _toile()
    p.drawRoundedRect(QRectF(14, 14, 36, 36), 5, 5)
    return _fini(image, p)


def pas_suivant():
    image, p = _toile()
    _triangle(p, 12, 12, 30, 40)
    p.drawRoundedRect(QRectF(44, 12, 9, 40), 3, 3)
    return _fini(image, p)


def tour_complet():
    image, p = _toile()
    _triangle(p, 6, 14, 26, 36)
    _triangle(p, 32, 14, 26, 36)
    return _fini(image, p)


def graphique():
    image, p = _toile()
    p.drawRoundedRect(QRectF(10, 34, 11, 20), 2, 2)
    p.drawRoundedRect(QRectF(27, 14, 11, 40), 2, 2)
    p.drawRoundedRect(QRectF(44, 24, 11, 30), 2, 2)
    p.drawRect(QRectF(6, 56, 52, 3))
    return _fini(image, p)


def annuler():
    image, p = _toile()
    _crayon(p)
    chemin = QPainterPath(QPointF(20, 26))
    chemin.cubicTo(QPointF(34, 12), QPointF(56, 18), QPointF(54, 38))
    chemin.cubicTo(QPointF(53, 50), QPointF(42, 54), QPointF(32, 52))
    p.drawPath(chemin)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(TEXTE))
    p.drawPolygon(QPolygonF([QPointF(8, 30), QPointF(24, 12), QPointF(28, 34)]))
    return _fini(image, p)


def valider():
    image, p = _toile()
    _crayon(p, 8)
    p.drawPolyline(QPolygonF([QPointF(12, 34), QPointF(26, 48), QPointF(52, 18)]))
    return _fini(image, p)


def manette():
    image = QPixmap(TAILLE, TAILLE)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)

    corps = QPainterPath()
    corps.addRoundedRect(QRectF(3, 16, 58, 28), 14, 14)
    corps.addEllipse(QRectF(4, 26, 22, 26))
    corps.addEllipse(QRectF(38, 26, 22, 26))
    p.setBrush(QColor("#3b82f6"))
    p.drawPath(corps.simplified())

    p.setBrush(QColor("white"))
    p.drawRoundedRect(QRectF(11, 27, 16, 6), 2, 2)
    p.drawRoundedRect(QRectF(16, 22, 6, 16), 2, 2)

    for x, y, couleur in [(46, 23, "#facc15"), (52, 30, "#ef4444"), (40, 30, "#22c55e"), (46, 37, "white")]:
        p.setBrush(QColor(couleur))
        p.drawEllipse(QPointF(x, y), 3.6, 3.6)
    p.end()
    return QIcon(image)
