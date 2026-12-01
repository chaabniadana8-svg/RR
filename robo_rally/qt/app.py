# Auteur : Sydney
import sys

from PySide6.QtWidgets import QApplication

from . import icones
from .fenetre import FenetrePrincipale
from .style import FEUILLE_DE_STYLE


def lancer(chemin_carte):
    application = QApplication.instance() or QApplication(sys.argv)
    application.setStyle("Fusion")
    application.setStyleSheet(FEUILLE_DE_STYLE)
    application.setWindowIcon(icones.manette())
    fenetre = FenetrePrincipale(chemin_carte)
    fenetre.show()
    return application.exec()
