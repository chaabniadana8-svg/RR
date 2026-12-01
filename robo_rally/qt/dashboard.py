# Auteur : Sydney
from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView, QValueAxis
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QComboBox, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
                               QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import stats
from ..model import Terrain
from . import icones, style, textes

IA = [("ai", "Perceptron", style.COULEUR_PERCEPTRON), ("oracle", "Oracle", style.COULEUR_ORACLE)]
MATCHS = {"Perceptron contre Oracle": "duel", "Chaque IA contre Aléatoire": "vs_random"}


class FilDeCalcul(QThread):
    progression = Signal(int, int, str)
    termine = Signal(object)

    def __init__(self, carte, graines, match):
        super().__init__()
        self.carte, self.graines, self.match = carte, graines, match

    def run(self):
        parties = stats.run_comparison(
            self.carte, self.graines, self.match,
            progress=lambda faites, total, terrain: self.progression.emit(faites, total, terrain),
            should_stop=self.isInterruptionRequested)
        self.termine.emit(parties)


class Dashboard(QWidget):
    def __init__(self, carte_reference):
        super().__init__()
        self.setWindowTitle("Robo Rally · Dashboard")
        self.setWindowIcon(icones.graphique())
        self.resize(1180, 820)
        self.carte = carte_reference
        self.resume = {}
        self.fil = None

        colonne = QVBoxLayout(self)
        colonne.setContentsMargins(16, 12, 16, 16)
        titre = QLabel("Dashboard · Perceptron vs Oracle")
        titre.setObjectName("titre")
        colonne.addWidget(titre)
        colonne.addWidget(self.construire_reglages())
        colonne.addLayout(self.construire_filtres())
        colonne.addWidget(self.construire_graphique(), stretch=3)
        colonne.addWidget(self.construire_tableau(), stretch=2)
        self.info_sauvegarde = QLabel("")
        self.info_sauvegarde.setObjectName("sous_titre")
        colonne.addWidget(self.info_sauvegarde)
        self.mettre_a_jour_affichage()

    def construire_reglages(self):
        cadre = QGroupBox("Simulation (vrai moteur de jeu)")
        ligne = QHBoxLayout(cadre)
        self.choix_match = QComboBox()
        self.choix_match.addItems(list(MATCHS))
        self.choix_graines = QSpinBox()
        self.choix_graines.setRange(1, 500)
        self.choix_graines.setValue(10)
        self.choix_premiere = QSpinBox()
        self.choix_premiere.setRange(0, 1_000_000)
        self.bouton_lancer = QPushButton("Lancer")
        self.bouton_lancer.setIcon(icones.lecture())
        self.bouton_lancer.setObjectName("principal")
        self.bouton_lancer.clicked.connect(self.lancer)
        self.bouton_arreter = QPushButton("Arrêter")
        self.bouton_arreter.setIcon(icones.stop())
        self.bouton_arreter.setEnabled(False)
        self.bouton_arreter.clicked.connect(self.arreter)
        self.barre = QProgressBar()
        self.barre.setValue(0)
        self.texte_progression = QLabel("Cliquez sur Lancer.")

        for widget in (QLabel("Match"), self.choix_match, QLabel("Graines"), self.choix_graines,
                       QLabel("Première graine"), self.choix_premiere, self.bouton_lancer, self.bouton_arreter):
            ligne.addWidget(widget)
        ligne.addWidget(self.barre, stretch=1)
        ligne.addWidget(self.texte_progression)
        return cadre

    def construire_filtres(self):
        ligne = QHBoxLayout()
        self.choix_terrain = QComboBox()
        self.choix_terrain.addItem("Tous les terrains")
        self.choix_terrain.addItems(list(textes.TERRAINS))
        self.choix_mesure = QComboBox()
        for cle, _ in stats.METRICS:
            if cle != "games":
                self.choix_mesure.addItem(textes.MESURES[cle], cle)
        self.choix_terrain.currentIndexChanged.connect(self.mettre_a_jour_affichage)
        self.choix_mesure.currentIndexChanged.connect(self.mettre_a_jour_affichage)
        ligne.addWidget(QLabel("Terrain"))
        ligne.addWidget(self.choix_terrain)
        ligne.addSpacing(16)
        ligne.addWidget(QLabel("Mesure du graphique"))
        ligne.addWidget(self.choix_mesure)
        ligne.addStretch()
        return ligne

    def construire_graphique(self):
        self.graphique = QChart()
        self.graphique.setTheme(QChart.ChartThemeDark)
        self.graphique.setBackgroundBrush(QColor(style.PANNEAU))
        self.graphique.setAnimationOptions(QChart.SeriesAnimations)
        self.graphique.legend().setAlignment(Qt.AlignTop)
        vue = QChartView(self.graphique)
        vue.setRenderHint(QPainter.Antialiasing)
        vue.setMinimumHeight(300)
        return vue

    def construire_tableau(self):
        self.tableau = QTableWidget()
        self.tableau.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tableau.verticalHeader().setVisible(False)
        return self.tableau

    def lancer(self):
        if self.fil is not None and self.fil.isRunning():
            return
        premiere = self.choix_premiere.value()
        graines = list(range(premiere, premiere + self.choix_graines.value()))
        match = MATCHS[self.choix_match.currentText()]
        self.fil = FilDeCalcul(self.carte, graines, match)
        self.fil.progression.connect(self.quand_progression)
        self.fil.termine.connect(lambda parties: self.quand_termine(parties, graines, match))
        self.bouton_lancer.setEnabled(False)
        self.bouton_arreter.setEnabled(True)
        self.texte_progression.setText("Démarrage…")
        self.fil.start()

    def arreter(self):
        if self.fil is not None:
            self.fil.requestInterruption()

    def quand_progression(self, faites, total, terrain):
        self.barre.setMaximum(total)
        self.barre.setValue(faites)
        nom = textes.NOM_TERRAIN.get(Terrain.from_name(terrain.split(" · ")[0]), terrain)
        self.texte_progression.setText(f"{faites} / {total} parties  ·  {nom}")

    def quand_termine(self, parties, graines, match):
        self.bouton_lancer.setEnabled(True)
        self.bouton_arreter.setEnabled(False)
        self.resume = stats.summarize(parties)
        self.texte_progression.setText(f"{len(parties)} vraies parties jouées")
        if parties:
            chemin = stats.save(parties, graines, match)
            self.info_sauvegarde.setText(f"Résultats sauvegardés : {chemin}  (+ .csv) · graines "
                                         f"{graines[0]} à {graines[-1]}")
        self.mettre_a_jour_affichage()

    def terrains_choisis(self):
        nom = self.choix_terrain.currentText()
        terrains = list(Terrain) if nom == "Tous les terrains" else [textes.TERRAINS[nom]]
        return [t for t in terrains if t.value in self.resume]

    def mettre_a_jour_affichage(self):
        self.dessiner_graphique()
        self.remplir_tableau()

    def dessiner_graphique(self):
        mesure = self.choix_mesure.currentData()
        self.graphique.removeAllSeries()
        for axe in self.graphique.axes():
            self.graphique.removeAxis(axe)
        self.graphique.setTitle(textes.MESURES[mesure] if self.resume else "Aucune partie jouée pour l'instant")
        terrains = self.terrains_choisis()
        if not terrains:
            return
        serie = QBarSeries()
        maximum = 0.0
        for cle, nom, couleur in IA:
            barres = QBarSet(nom)
            barres.setColor(QColor(couleur))
            barres.setBorderColor(QColor(couleur))
            for t in terrains:
                valeur = round(self.resume[t.value].get(cle, {}).get(mesure, 0.0), 2)
                barres.append(valeur)
                maximum = max(maximum, valeur)
            serie.append(barres)
        serie.setLabelsVisible(True)
        serie.setLabelsFormat("@value")
        serie.setLabelsPosition(QBarSeries.LabelsOutsideEnd)
        self.graphique.addSeries(serie)

        axe_x = QBarCategoryAxis()
        axe_x.append([textes.NOM_TERRAIN[t] for t in terrains])
        axe_y = QValueAxis()
        axe_y.setRange(0, maximum * 1.1 if maximum > 0 else 1)
        axe_y.applyNiceNumbers()
        axe_y.setLabelFormat("%g")
        axe_y.setGridLineColor(QColor(style.BORDURE))
        self.graphique.addAxis(axe_x, Qt.AlignBottom)
        self.graphique.addAxis(axe_y, Qt.AlignLeft)
        serie.attachAxis(axe_x)
        serie.attachAxis(axe_y)

    def remplir_tableau(self):
        terrains = self.terrains_choisis()
        colonnes = [(t, cle, nom) for t in terrains for cle, nom, _ in IA]
        self.tableau.clear()
        self.tableau.setColumnCount(1 + len(colonnes))
        self.tableau.setRowCount(len(stats.METRICS))
        entetes = ["Mesure (par partie, par équipe)"]
        entetes += [f"{textes.NOM_TERRAIN[t].split(' · ')[0]} · {nom}" for t, _, nom in colonnes]
        self.tableau.setHorizontalHeaderLabels(entetes)
        self.tableau.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tableau.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for ligne, (mesure, _) in enumerate(stats.METRICS):
            self.tableau.setItem(ligne, 0, QTableWidgetItem(textes.MESURES[mesure]))
            for colonne, (t, cle, _) in enumerate(colonnes, start=1):
                valeur = self.resume[t.value].get(cle, {}).get(mesure)
                case = QTableWidgetItem("—" if valeur is None else format_nombre(valeur))
                case.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.tableau.setItem(ligne, colonne, case)

    def closeEvent(self, event):
        self.arreter()
        super().closeEvent(event)


def format_nombre(valeur):
    return f"{valeur:.0f}" if float(valeur).is_integer() else f"{valeur:.2f}"
