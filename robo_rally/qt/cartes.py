# Auteur : Sydney
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from . import icones
from .textes import carte


class PanneauCartes(QGroupBox):
    programme_change = Signal(list)
    programme_valide = Signal(list)

    def __init__(self):
        super().__init__("Vos cartes")
        self.main = []
        self.choisies = []
        self.nombre = 3

        self.consigne = QLabel()
        self.grille = QGridLayout()
        self.resume = QLabel()
        self.resume.setWordWrap(True)
        self.bouton_annuler = QPushButton("Annuler")
        self.bouton_annuler.setIcon(icones.annuler())
        self.bouton_valider = QPushButton("Valider le programme")
        self.bouton_valider.setIcon(icones.valider())
        self.bouton_valider.setObjectName("principal")
        self.bouton_annuler.clicked.connect(self.annuler)
        self.bouton_valider.clicked.connect(self.valider)

        boutons = QHBoxLayout()
        boutons.addWidget(self.bouton_annuler)
        boutons.addWidget(self.bouton_valider)
        colonne = QVBoxLayout(self)
        colonne.addWidget(self.consigne)
        colonne.addLayout(self.grille)
        colonne.addWidget(self.resume)
        colonne.addLayout(boutons)
        self.boutons_cartes = []

    def afficher(self, robot_id, main, nombre):
        self.main, self.choisies, self.nombre = main, [], nombre
        self.consigne.setText(f"<b>{robot_id}</b> : choisissez {nombre} cartes, dans l'ordre")
        for bouton in self.boutons_cartes:
            bouton.deleteLater()
        self.boutons_cartes = []
        for i, c in enumerate(main):
            bouton = QPushButton(carte(c.name))
            bouton.setObjectName("carte")
            bouton.clicked.connect(lambda _=False, i=i: self.choisir(i))
            self.grille.addWidget(bouton, i // 3, i % 3)
            self.boutons_cartes.append(bouton)
        self.mettre_a_jour()

    def choisir(self, i):
        if i not in self.choisies and len(self.choisies) < self.nombre:
            self.choisies.append(i)
            self.mettre_a_jour()

    def annuler(self):
        if self.choisies:
            self.choisies.pop()
            self.mettre_a_jour()

    def valider(self):
        if len(self.choisies) == self.nombre:
            self.programme_valide.emit(self.programme())

    def programme(self):
        return [self.main[i] for i in self.choisies]

    def mettre_a_jour(self):
        for i, bouton in enumerate(self.boutons_cartes):
            bouton.setEnabled(i not in self.choisies)
        etapes = [f"{n + 1}. {carte(c.name)}" for n, c in enumerate(self.programme())]
        etapes += [f"{n + 1}. …" for n in range(len(etapes), self.nombre)]
        self.resume.setText("Programme :  " + "   ".join(etapes))
        self.bouton_valider.setEnabled(len(self.choisies) == self.nombre)
        self.programme_change.emit(self.programme())
