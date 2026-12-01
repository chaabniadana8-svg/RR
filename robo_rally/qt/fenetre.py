# Auteur : Sydney
import random

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QProgressBar,
                               QPushButton, QSlider, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from .. import config
from ..ai import make_strategy
from ..ai import human_games
from ..ai.simulator import simulate
from ..engine import Game
from ..model import Board, Terrain, apply_terrain
from . import icones, style, textes
from .bilan import FenetreBilan, SuiviDePartie
from .cartes import PanneauCartes
from .plateau import Plateau, photo_des_robots

ROBOTS = ["R1_E1", "R2_E1", "R1_E2", "R2_E2"]


class FenetrePrincipale(QMainWindow):
    def __init__(self, chemin_carte):
        super().__init__()
        self.setWindowTitle("Robo Rally")
        self.setWindowIcon(icones.manette())
        self.resize(1280, 820)
        self.carte_reference = Board.from_file(chemin_carte)
        self.partie = None
        self.main_affichee = None
        self.suivi = None
        self.bilan = None
        self.bilan_montre = False
        self.dashboard = None
        self.fichier_decisions = human_games.DECISIONS_FILE

        self.minuteur_auto = QTimer(self)
        self.minuteur_auto.setSingleShot(True)
        self.minuteur_auto.timeout.connect(self.pas_automatique)

        self.plateau = Plateau()
        self.plateau.animation_finie.connect(self.apres_animation)
        self.construire_interface()
        self.nouvelle_partie()

    def construire_interface(self):
        centre = QWidget()
        self.setCentralWidget(centre)
        principal = QVBoxLayout(centre)
        principal.setContentsMargins(16, 12, 16, 16)
        principal.addLayout(self.construire_entete())

        corps = QHBoxLayout()
        corps.addWidget(self.plateau, stretch=1)
        droite = QVBoxLayout()
        droite.addWidget(self.construire_nouvelle_partie())
        droite.addWidget(self.construire_controles())
        self.panneau_cartes = PanneauCartes()
        self.panneau_cartes.programme_change.connect(self.montrer_fantome)
        self.panneau_cartes.programme_valide.connect(self.valider_programme)
        droite.addWidget(self.panneau_cartes)
        droite.addWidget(self.construire_onglets(), stretch=1)
        panneau_droit = QWidget()
        panneau_droit.setLayout(droite)
        panneau_droit.setFixedWidth(410)
        corps.addWidget(panneau_droit)
        principal.addLayout(corps, stretch=1)

    def construire_entete(self):
        logo = QLabel()
        logo.setPixmap(icones.manette().pixmap(36, 36))
        titre = QLabel("Robo Rally")
        titre.setObjectName("titre")
        self.statut = QLabel()
        self.statut.setObjectName("statut")
        bouton_dashboard = QPushButton("Dashboard")
        bouton_dashboard.setIcon(icones.graphique())
        bouton_dashboard.setObjectName("principal")
        bouton_dashboard.clicked.connect(self.ouvrir_dashboard)

        ligne = QHBoxLayout()
        ligne.addWidget(logo)
        ligne.addWidget(titre)
        ligne.addStretch()
        ligne.addWidget(self.statut)
        ligne.addSpacing(12)
        ligne.addWidget(bouton_dashboard)
        return ligne

    def construire_nouvelle_partie(self):
        cadre = QGroupBox("Nouvelle partie")
        grille = QGridLayout(cadre)
        self.choix_joueurs = {}
        par_defaut = {"R1_E1": "Perceptron", "R2_E1": "Perceptron", "R1_E2": "Oracle", "R2_E2": "Oracle"}
        for ligne, equipe in enumerate((1, 2)):
            couleur = "bleue" if equipe == 1 else "rouge"
            grille.addWidget(QLabel(f"Équipe {equipe} ({couleur})"), ligne, 0)
            for colonne, numero in enumerate((1, 2)):
                robot_id = f"R{numero}_E{equipe}"
                liste = QComboBox()
                liste.addItems(list(textes.JOUEURS))
                liste.setCurrentText(par_defaut[robot_id])
                liste.setToolTip(robot_id)
                grille.addWidget(liste, ligne, 1 + colonne)
                self.choix_joueurs[robot_id] = liste

        grille.addWidget(QLabel("Terrain"), 2, 0)
        self.choix_terrain = QComboBox()
        self.choix_terrain.addItems(list(textes.TERRAINS))
        self.choix_terrain.setCurrentText(textes.NOM_TERRAIN[Terrain.FULL])
        grille.addWidget(self.choix_terrain, 2, 1, 1, 2)

        grille.addWidget(QLabel("Graine"), 3, 0)
        self.champ_graine = QLineEdit()
        self.champ_graine.setPlaceholderText("au hasard")
        grille.addWidget(self.champ_graine, 3, 1)
        bouton = QPushButton("Lancer")
        bouton.setIcon(icones.lecture())
        bouton.setObjectName("principal")
        bouton.clicked.connect(self.nouvelle_partie)
        grille.addWidget(bouton, 3, 2)
        return cadre

    def construire_controles(self):
        cadre = QGroupBox("Contrôles")
        grille = QGridLayout(cadre)
        bouton_pas = QPushButton("Pas à pas")
        bouton_pas.setIcon(icones.pas_suivant())
        bouton_pas.setToolTip("Joue une seule carte")
        bouton_pas.clicked.connect(self.jouer_un_pas)
        bouton_tour = QPushButton("Tour complet")
        bouton_tour.setIcon(icones.tour_complet())
        bouton_tour.clicked.connect(self.jouer_un_tour)
        self.bouton_auto = QPushButton("Auto")
        self.bouton_auto.setIcon(icones.lecture())
        self.bouton_auto.setCheckable(True)
        self.bouton_auto.toggled.connect(self.basculer_auto)
        grille.addWidget(bouton_pas, 0, 0)
        grille.addWidget(bouton_tour, 0, 1)
        grille.addWidget(self.bouton_auto, 0, 2)

        self.bouton_bilan = QPushButton("Bilan de la partie")
        self.bouton_bilan.setIcon(icones.graphique())
        self.bouton_bilan.setEnabled(False)
        self.bouton_bilan.clicked.connect(self.montrer_bilan)
        grille.addWidget(self.bouton_bilan, 2, 0, 1, 3)

        grille.addWidget(QLabel("Vitesse"), 1, 0)
        self.curseur_vitesse = QSlider(Qt.Horizontal)
        self.curseur_vitesse.setRange(1, 10)
        self.curseur_vitesse.setValue(5)
        grille.addWidget(self.curseur_vitesse, 1, 1, 1, 2)
        return cadre

    def construire_onglets(self):
        onglets = QTabWidget()
        self.tableau = QTableWidget(4, 6)
        self.tableau.setHorizontalHeaderLabels(["Robot", "Case", "Objectif", "PV", "État", "Bonus"])
        self.tableau.verticalHeader().setVisible(False)
        self.tableau.verticalHeader().setDefaultSectionSize(28)
        self.tableau.setMinimumHeight(4 * 28 + 34)
        self.tableau.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableau.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tableau.setSelectionMode(QTableWidget.NoSelection)
        self.barres_pv = {}
        for ligne, robot_id in enumerate(ROBOTS):
            barre = QProgressBar()
            barre.setRange(0, config.MAX_HP)
            barre.setFormat("%v")
            self.tableau.setCellWidget(ligne, 3, barre)
            self.barres_pv[robot_id] = barre
        onglets.addTab(self.tableau, "Robots")
        self.journal = QListWidget()
        onglets.addTab(self.journal, "Journal")
        return onglets

    def nouvelle_partie(self):
        self.bouton_auto.setChecked(False)
        self.plateau.terminer_animation()
        terrain = textes.TERRAINS[self.choix_terrain.currentText()]
        plateau = apply_terrain(self.carte_reference, terrain)
        texte = self.champ_graine.text().strip()
        graine = int(texte) if texte.isdigit() else random.randrange(1_000_000)
        joueurs = {}
        for numero, (robot_id, liste) in enumerate(self.choix_joueurs.items()):
            joueurs[robot_id] = make_strategy(textes.JOUEURS[liste.currentText()],
                                              random.Random(graine * 10 + numero))
        self.terrain_affiche = self.choix_terrain.currentText()
        self.partie = Game(plateau, joueurs, seed=graine)
        self.partie.bus.subscribe(self.quand_evenement)
        noms = {robot_id: liste.currentText() for robot_id, liste in self.choix_joueurs.items()}
        self.suivi = SuiviDePartie(self.partie, noms)
        self.bilan_montre = False
        self.graine_affichee = graine
        self.journal.clear()
        self.main_affichee = None
        self.plateau.message = None
        self.plateau.state = self.partie.state
        self.jouer_un_pas()

    def jouer_un_pas(self):
        if self.plateau.anime:
            self.plateau.terminer_animation()
        avant = photo_des_robots(self.partie.state)
        self.partie.step()
        self.animer_depuis(avant)

    def jouer_un_tour(self):
        if self.plateau.anime:
            self.plateau.terminer_animation()
        avant = photo_des_robots(self.partie.state)
        self.partie.play_turn()
        self.animer_depuis(avant)

    def animer_depuis(self, avant):
        self.rafraichir()
        self.plateau.animer(avant, self.partie.state, self.duree_animation())

    def duree_animation(self):
        return 760 - 64 * self.curseur_vitesse.value()

    def apres_animation(self):
        self.rafraichir()
        if self.partie.state.over and not self.bilan_montre:
            self.bilan_montre = True
            self.montrer_bilan()
        if self.bouton_auto.isChecked():
            pause = 800 - 75 * self.curseur_vitesse.value()
            self.minuteur_auto.start(pause)

    def basculer_auto(self, actif):
        self.bouton_auto.setText("Pause" if actif else "Auto")
        self.bouton_auto.setIcon(icones.pause() if actif else icones.lecture())
        if actif:
            self.pas_automatique()
        else:
            self.minuteur_auto.stop()

    def pas_automatique(self):
        if not self.bouton_auto.isChecked() or self.plateau.anime:
            return
        if self.partie.state.over:
            self.bouton_auto.setChecked(False)
        elif self.partie.waiting_for():
            self.minuteur_auto.start(300)
        else:
            self.jouer_un_pas()

    def robot_qui_attend(self):
        attente = self.partie.waiting_for()
        return attente[0] if attente else None

    def montrer_fantome(self, cartes):
        robot = self.robot_qui_attend()
        self.plateau.fantome = None
        if robot and cartes:
            resultat = simulate(self.partie.state, robot.id, cartes)
            if resultat.robot.on_board():
                self.plateau.fantome = resultat.robot.position
        self.plateau.update()

    def valider_programme(self, cartes):
        robot = self.robot_qui_attend()
        if robot:
            main = list(self.partie.hands[robot.id])
            self.partie.submit_program(robot.id, cartes)
            self.enregistrer_decision(robot.id, main, cartes)
            self.plateau.fantome = None
            self.jouer_un_pas()

    def enregistrer_decision(self, robot_id, main, cartes):
        decision = human_games.decision_to_dict(self.partie.state, robot_id, main, cartes, self.graine_affichee)
        try:
            human_games.save_decision(decision, self.fichier_decisions)
        except OSError as erreur:
            self.statusBar().showMessage(f"Décision non enregistrée : {erreur}", 5000)

    def quand_evenement(self, evenement):
        texte = textes.texte_evenement(evenement)
        if texte is None:
            return
        ligne = QListWidgetItem(texte)
        ligne.setForeground(QColor(textes.COULEUR_EVENEMENT.get(evenement.type, style.TEXTE)))
        self.journal.addItem(ligne)
        self.journal.scrollToBottom()

    def rafraichir(self):
        state = self.partie.state
        robot = self.robot_qui_attend()
        if robot and self.main_affichee != (robot.id, state.turn):
            self.main_affichee = (robot.id, state.turn)
            self.panneau_cartes.afficher(robot.id, self.partie.hands[robot.id], self.partie.program_size(robot))
        self.panneau_cartes.setVisible(robot is not None)
        self.plateau.surbrillance = robot.id if robot else None
        phase = textes.PHASES.get(self.partie.phase.name, self.partie.phase.name)
        texte = f"Tour {state.turn}  ·  {phase}"
        if robot:
            texte += "  ·  à vous de jouer"
        self.statut.setText(texte)
        self.bouton_bilan.setEnabled(state.over)
        if state.over:
            self.plateau.message = (f"{state.winner.name.replace('Team', 'Équipe')} gagne !"
                                    if state.winner else "Match nul")
        for ligne, r in enumerate(state.robots()):
            etat = "arrivé" if r.finished() and r.on_board() else textes.ETATS[r.status.value]
            valeurs = [r.id,
                       str(r.position) if r.on_board() else "—",
                       "—" if r.finished() else f"CP {r.next_cp}",
                       None,
                       etat,
                       ", ".join(textes.BONUS[b.name] for b in r.bonuses)]
            for colonne, valeur in enumerate(valeurs):
                if valeur is None:
                    continue
                case = QTableWidgetItem(valeur)
                case.setTextAlignment(Qt.AlignCenter)
                if colonne == 0:
                    case.setForeground(QColor(style.COULEUR_EQUIPE[r.team_id]))
                self.tableau.setItem(ligne, colonne, case)
            self.barres_pv[r.id].setValue(r.hp)
        self.plateau.update()

    def montrer_bilan(self):
        if self.bilan is not None:
            self.bilan.close()
        self.bilan = FenetreBilan(self, self.suivi, self.terrain_affiche, self.graine_affichee)
        self.bilan.show()

    def ouvrir_dashboard(self):
        from .dashboard import Dashboard
        if self.dashboard is None:
            self.dashboard = Dashboard(self.carte_reference)
        self.dashboard.show()
        self.dashboard.raise_()
