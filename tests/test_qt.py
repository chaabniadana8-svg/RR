# Auteur : Sydney
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

from robo_rally import stats
from robo_rally.model import Board, Terrain

LEVEL1 = Path(__file__).parent.parent / "maps" / "level1.txt"


@unittest.skipIf(QApplication is None, "PySide6 n'est pas installé")
class TestFenetreQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from robo_rally.qt.fenetre import FenetrePrincipale
        self.fenetre = FenetrePrincipale(str(LEVEL1))
        self.dossier = tempfile.TemporaryDirectory()
        self.fenetre.fichier_decisions = Path(self.dossier.name) / "decisions.jsonl"
        for liste in self.fenetre.choix_joueurs.values():
            liste.setCurrentText("Oracle")
        self.fenetre.champ_graine.setText("3")
        self.fenetre.nouvelle_partie()

    def tearDown(self):
        self.fenetre.plateau.terminer_animation()
        self.fenetre.close()
        self.dossier.cleanup()

    def test_le_terrain_choisi_est_celui_du_moteur(self):
        for nom, terrain in [("1 · Sans obstacles", Terrain.OPEN), ("3 · Murs uniquement", Terrain.WALLS)]:
            self.fenetre.choix_terrain.setCurrentText(nom)
            self.fenetre.nouvelle_partie()
            plateau = self.fenetre.partie.state.board
            self.assertIs(plateau.terrain, terrain)
            self.assertIs(self.fenetre.plateau.state, self.fenetre.partie.state)

    def test_les_robots_glissent_de_leur_ancienne_a_leur_nouvelle_case(self):
        f = self.fenetre
        for _ in range(30):
            f.plateau.terminer_animation()
            f.jouer_un_pas()
            if f.plateau.glissades:
                break
        g = f.plateau.glissades[0]
        robot = f.partie.state.robot_by_id(g["id"])
        self.assertEqual(g["arrivee"], (robot.position.x, robot.position.y))
        self.assertTrue(f.plateau.anime)
        f.plateau.terminer_animation()
        self.assertFalse(f.plateau.anime)
        self.assertEqual(f.plateau.glissades, [])

    def test_le_tableau_montre_l_etat_reel(self):
        f = self.fenetre
        for _ in range(5):
            f.jouer_un_tour()
            f.plateau.terminer_animation()
        for ligne, robot in enumerate(f.partie.state.robots()):
            self.assertEqual(f.tableau.item(ligne, 0).text(), robot.id)
            self.assertEqual(f.barres_pv[robot.id].value(), robot.hp)
        self.assertGreater(f.journal.count(), 0)

    def test_un_humain_choisit_ses_cartes(self):
        f = self.fenetre
        f.choix_joueurs["R1_E1"].setCurrentText("Humain")
        f.nouvelle_partie()
        self.assertTrue(f.panneau_cartes.isVisibleTo(f))
        main = f.partie.hands["R1_E1"]
        for i in (2, 0, 1):
            f.panneau_cartes.choisir(i)
        f.panneau_cartes.valider()
        robot = f.partie.state.robot_by_id("R1_E1")
        self.assertEqual(robot.program, [main[2], main[0], main[1]])

    def test_la_decision_humaine_est_enregistree(self):
        from robo_rally.ai import human_games
        f = self.fenetre
        f.choix_joueurs["R1_E1"].setCurrentText("Humain")
        f.nouvelle_partie()
        main = [carte.name for carte in f.partie.hands["R1_E1"]]
        for i in (2, 0, 1):
            f.panneau_cartes.choisir(i)
        f.panneau_cartes.valider()
        decisions = human_games.load_decisions(f.fichier_decisions)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0]["robot"], "R1_E1")
        self.assertEqual(decisions[0]["hand"], main)
        self.assertEqual(decisions[0]["program"], [main[2], main[0], main[1]])
        self.assertEqual(decisions[0]["seed"], 3)


    def jouer_jusqu_a_la_fin(self):
        f = self.fenetre
        for _ in range(120):
            if f.partie.state.over:
                break
            f.jouer_un_tour()
            f.plateau.terminer_animation()
        self.assertTrue(f.partie.state.over)

    def test_le_bilan_s_ouvre_a_la_fin_et_dit_la_verite(self):
        f = self.fenetre
        self.jouer_jusqu_a_la_fin()
        self.assertIsNotNone(f.bilan)
        self.assertTrue(f.bilan.isVisible())
        self.assertTrue(f.bouton_bilan.isEnabled())
        state, suivi = f.partie.state, f.suivi
        titre, phrases = suivi.explication()
        if state.winner is not None:
            self.assertIn(state.winner.name.replace("Team", "Équipe"), titre)
        else:
            self.assertEqual(titre, "Match nul")
        for robot in state.robots():
            valeurs = suivi.valeurs_du_robot(robot)
            self.assertEqual(valeurs["checkpoints"], f"{robot.next_cp - 1} / 3")
            self.assertEqual(valeurs["pv"], f"{robot.hp} / 3")
            self.assertEqual(robot.id in suivi.elimination, not robot.on_board())
        validations = sum(1 for _, texte, _ in suivi.chronologie if "valide le checkpoint" in texte)
        self.assertEqual(validations, sum(r.next_cp - 1 for r in state.robots()))
        f.bilan.close()

    def test_meme_graine_meme_partie(self):
        f = self.fenetre
        resultats = []
        for _ in range(2):
            f.champ_graine.setText("11")
            f.nouvelle_partie()
            self.jouer_jusqu_a_la_fin()
            resultats.append([(r.position, r.hp, r.next_cp, r.status) for r in f.partie.state.robots()])
            f.bilan.close()
        self.assertEqual(resultats[0], resultats[1])

    def test_explication_d_un_match_nul(self):
        from robo_rally.engine import Game
        from robo_rally.ai import RandomStrategy
        from robo_rally.qt.bilan import SuiviDePartie
        partie = Game(Board.from_file(LEVEL1), {1: RandomStrategy(), 2: RandomStrategy()}, seed=1)
        suivi = SuiviDePartie(partie, {r.id: "Aléatoire" for r in partie.state.robots()})
        for robot in partie.state.robots():
            partie.engine.eliminate(robot, "test", "hole")
        partie.engine.check_victory()
        titre, phrases = suivi.explication()
        self.assertEqual(titre, "Match nul")
        self.assertIn("Tous les robots ont été éliminés.", phrases)


@unittest.skipIf(QApplication is None, "PySide6 n'est pas installé")
class TestDashboardQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_affiche_les_chiffres_des_vraies_parties(self):
        from robo_rally.qt.dashboard import Dashboard
        carte = Board.from_file(LEVEL1)
        with tempfile.TemporaryDirectory() as dossier, mock.patch.object(stats, "RESULTS_DIR", Path(dossier)):
            d = Dashboard(carte)
            d.choix_graines.setValue(1)
            d.lancer()
            d.fil.wait(120_000)
            for _ in range(5):
                self.app.processEvents()
            attendu = stats.summarize(stats.run_comparison(carte, [0], "duel"))
            self.assertEqual(d.resume, attendu)
            self.assertEqual(d.tableau.rowCount(), len(stats.METRICS))
            self.assertEqual(d.tableau.columnCount(), 1 + 4 * 2)
            self.assertEqual(len(list(Path(dossier).glob("*.json"))), 1)
            d.choix_terrain.setCurrentText("2 · Trous uniquement")
            self.assertEqual(d.tableau.columnCount(), 1 + 2)
            self.assertEqual(len(d.graphique.series()), 1)
            d.close()


if __name__ == "__main__":
    unittest.main()
