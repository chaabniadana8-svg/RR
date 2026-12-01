# Auteur : Sydney
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from .. import config
from ..engine import EventType
from . import style

CAUSES = {"hole": "tombé dans un trou", "edge": "sorti du plateau", "destroyed": "détruit, 0 PV"}

COLONNES = [
    ("checkpoints", "Checkpoints"),
    ("pv", "PV restants"),
    ("degats", "Dégâts subis"),
    ("murs", "Murs touchés"),
    ("pousse", "Fois poussé"),
    ("bonus", "Bonus"),
    ("regen", "Régénérations"),
    ("tapis", "Tapis"),
]


class SuiviDePartie:
    def __init__(self, partie, joueurs):
        self.partie = partie
        self.joueurs = joueurs
        self.tour = 0
        self.compteurs = {r.id: dict.fromkeys(["degats", "murs", "pousse", "bonus", "regen", "tapis"], 0) for r in partie.state.robots()}
        self.elimination = {}
        self.arrivee = {}
        self.chronologie = []
        partie.bus.subscribe(self.quand_evenement)

    def quand_evenement(self, e):
        qui = e.robot_id
        if e.type is EventType.TURN_STARTED:
            self.tour = e.data["turn"]
        elif e.type is EventType.DAMAGED:
            self.compteurs[qui]["degats"] += 1
        elif e.type is EventType.BLOCKED:
            self.compteurs[qui]["murs"] += 1
        elif e.type is EventType.PUSHED:
            self.compteurs[qui]["pousse"] += 1
        elif e.type is EventType.BONUS_PICKED:
            self.compteurs[qui]["bonus"] += 1
        elif e.type is EventType.CONVEYED:
            self.compteurs[qui]["tapis"] += 1
        elif e.type is EventType.REGENERATED:
            self.compteurs[qui]["regen"] += 1
        elif e.type is EventType.CHECKPOINT:
            self.chronologie.append((self.tour, f"{qui} valide le checkpoint {e.data['number']}", "#4ade80"))
            if e.data["number"] == 3:
                self.arrivee[qui] = self.tour
        elif e.type is EventType.ELIMINATED:
            cause = e.data.get("cause")
            self.elimination[qui] = (self.tour, cause)
            self.chronologie.append((self.tour, f"{qui} est éliminé : {CAUSES.get(cause, cause)}", "#f87171"))

    def valeurs_du_robot(self, robot):
        valeurs = dict(self.compteurs[robot.id])
        valeurs["checkpoints"] = f"{robot.next_cp - 1} / 3"
        valeurs["pv"] = f"{robot.hp} / {config.MAX_HP}"
        return valeurs

    def etat_final(self, robot):
        if robot.id in self.elimination:
            tour, cause = self.elimination[robot.id]
            return f"éliminé au tour {tour} ({CAUSES.get(cause, cause)})"
        if robot.finished():
            return f"arrivé au tour {self.arrivee.get(robot.id, '?')}"
        return f"en course, vers le checkpoint {robot.next_cp}"

    def etat_court(self, robot):
        if robot.id in self.elimination:
            return f"éliminé (tour {self.elimination[robot.id][0]})"
        if robot.finished():
            return f"arrivé (tour {self.arrivee.get(robot.id, '?')})"
        return "en course"

    def explication(self):
        state = self.partie.state
        phrases = []
        if state.winner is not None:
            equipe = state.winner
            nom = equipe.name.replace("Team", "Équipe")
            titre = f"{nom} gagne la partie au tour {state.turn}"
            arrives = [r for r in equipe.robots if r.on_board() and r.finished()]
            perdus = [r for r in equipe.robots if not r.on_board()]
            for r in arrives:
                phrases.append(f"{r.id} ({self.joueurs[r.id]}) a validé les 3 checkpoints au tour "
                               f"{self.arrivee.get(r.id, '?')}.")
            for r in perdus:
                phrases.append(f"{r.id} ({self.joueurs[r.id]}) a été {self.etat_final(r)}.")
            phrases.append("Règle : une équipe gagne quand tous ses robots encore en jeu ont validé "
                           "les 3 checkpoints.")
            for adverse in (t for t in state.teams if t is not equipe):
                for r in adverse.robots:
                    phrases.append(f"En face, {r.id} ({self.joueurs[r.id]}) : {self.etat_final(r)}.")
        else:
            titre = "Match nul"
            if state.turn >= config.MAX_TURNS:
                phrases.append(f"La limite de {config.MAX_TURNS} tours est atteinte sans vainqueur.")
            elif all(team.is_out() for team in state.teams):
                phrases.append("Tous les robots ont été éliminés.")
            else:
                phrases.append("Les deux équipes ont rempli la condition de victoire au même moment.")
            for r in state.robots():
                phrases.append(f"{r.id} ({self.joueurs[r.id]}) : {self.etat_final(r)}.")
        return titre, phrases


class FenetreBilan(QDialog):
    def __init__(self, parent, suivi, terrain, graine):
        super().__init__(parent)
        self.setWindowTitle("Bilan de la partie")
        self.resize(1180, 660)
        state = suivi.partie.state
        titre, phrases = suivi.explication()

        colonne = QVBoxLayout(self)
        colonne.setContentsMargins(18, 14, 18, 14)
        grand_titre = QLabel(titre)
        grand_titre.setObjectName("titre")
        colonne.addWidget(grand_titre)
        infos = QLabel(f"Terrain : {terrain}   ·   Graine : {graine}   ·   {state.turn} tours joués")
        infos.setObjectName("sous_titre")
        colonne.addWidget(infos)

        texte = QLabel("<br>".join(phrases))
        texte.setWordWrap(True)
        texte.setObjectName("explication")
        colonne.addWidget(texte)

        robots = state.robots()
        tableau = QTableWidget(len(robots), 3 + len(COLONNES))
        tableau.setHorizontalHeaderLabels(["Robot", "Joueur", "État final"] + [t for _, t in COLONNES])
        tableau.verticalHeader().setVisible(False)
        tableau.setEditTriggers(QTableWidget.NoEditTriggers)
        tableau.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        tableau.horizontalHeader().setStretchLastSection(True)
        for ligne, r in enumerate(robots):
            valeurs = suivi.valeurs_du_robot(r)
            cases = [r.id, suivi.joueurs[r.id], suivi.etat_court(r)] + [str(valeurs[c]) for c, _ in COLONNES]
            for col, valeur in enumerate(cases):
                case = QTableWidgetItem(valeur)
                case.setTextAlignment(Qt.AlignCenter)
                if col == 0:
                    case.setForeground(QColor(style.COULEUR_EQUIPE[r.team_id]))
                tableau.setItem(ligne, col, case)
        tableau.setMinimumHeight(len(robots) * 30 + 40)
        colonne.addWidget(QLabel("Chiffres de la partie, robot par robot"))
        colonne.addWidget(tableau)

        colonne.addWidget(QLabel("Chronologie"))
        liste = QListWidget()
        for tour, phrase, couleur in suivi.chronologie:
            ligne = QListWidgetItem(f"Tour {tour:>3}   {phrase}")
            ligne.setForeground(QColor(couleur))
            liste.addItem(ligne)
        colonne.addWidget(liste, stretch=1)

        boutons = QHBoxLayout()
        boutons.addStretch()
        fermer = QPushButton("Fermer")
        fermer.setObjectName("principal")
        fermer.clicked.connect(self.accept)
        boutons.addWidget(fermer)
        colonne.addLayout(boutons)
