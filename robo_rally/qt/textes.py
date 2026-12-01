# Auteur : Sydney
from ..engine import EventType
from ..model import Terrain

JOUEURS = {
    "Humain": "human",
    "Perceptron": "ai",
    "Oracle": "oracle",
    "Aléatoire": "random",
}

TERRAINS = {
    "1 · Sans obstacles": Terrain.OPEN,
    "2 · Trous uniquement": Terrain.HOLES,
    "3 · Murs uniquement": Terrain.WALLS,
    "4 · Complet (murs + trous)": Terrain.FULL,
}
NOM_TERRAIN = {terrain: nom for nom, terrain in TERRAINS.items()}

CARTES = {
    "Move 1": "Avancer 1",
    "Move 2": "Avancer 2",
    "Move 3": "Avancer 3",
    "Back Up": "Reculer",
    "Turn Right": "Tourner à droite",
    "Turn Left": "Tourner à gauche",
    "U-Turn": "Demi-tour",
}

BONUS = {"SHIELD": "Bouclier", "BOOST": "Turbo", "REPAIR": "Kit", "JUMP": "Saut", "REGEN": "Régénération"}

ETATS = {"active": "actif", "damaged": "endommagé", "eliminated": "éliminé"}

PHASES = {"Draw": "Distribution", "Programming": "Programmation", "Cards": "Cartes",
          "End of turn": "Fin du tour", "Game over": "Partie terminée"}

MESURES = {
    "games": "Parties jouées",
    "win_rate": "Taux de victoire (%)",
    "draw_rate": "Taux de nul (%)",
    "loss_rate": "Taux de défaite (%)",
    "turns": "Tours par partie",
    "checkpoints": "Checkpoints atteints / partie",
    "finished": "Robots arrivés / partie",
    "falls_hole": "Chutes dans un trou / partie",
    "falls_edge": "Sorties du plateau / partie",
    "destroyed": "Détruits (0 PV) / partie",
    "robots_lost": "Robots perdus / partie",
    "wall_bumps": "Collisions avec un mur / partie",
    "damage_taken": "Dégâts subis (PV perdus) / partie",
    "hp_left": "PV restants en fin de partie",
    "pushed": "Fois poussé / partie",
    "repairs": "Réparations / partie",
    "regens": "Régénérations (+1 PV) / partie",
    "bonuses": "Bonus ramassés / partie",
    "jumps": "Sauts / partie",
    "conveyed": "Déplacements par tapis / partie",
}


def carte(nom_anglais: str) -> str:
    return CARTES.get(nom_anglais, nom_anglais)


def texte_evenement(e):
    qui = e.robot_id or ""
    d = e.data
    t = e.type
    if t is EventType.TURN_STARTED:
        return f"──────  Tour {d['turn']}  ──────"
    if t is EventType.CARD_PLAYED:
        return f"{qui} joue « {carte(d['card'])} »"
    if t is EventType.PUSHED:
        return f"{qui} est poussé"
    if t is EventType.BLOCKED:
        return f"{qui} est bloqué par un mur"
    if t is EventType.JUMPED:
        return f"{qui} saute par-dessus un obstacle"
    if t is EventType.CONVEYORS:
        return "Les tapis roulants avancent"
    if t is EventType.DAMAGED:
        return f"{qui} perd 1 PV (reste {d.get('hp', '?')})"
    if t is EventType.REPAIRED:
        return f"{qui} est réparé ({d.get('hp', '?')} PV)"
    if t is EventType.REGENERATED:
        return f"{qui} se régénère : +1 PV ({d.get('hp', '?')} PV)"
    if t is EventType.ELIMINATED:
        cause = {"hole": "tombe dans un trou", "edge": "sort du plateau",
                 "destroyed": "est détruit (0 PV)"}.get(d.get("cause"), "est éliminé")
        return f"{qui} {cause}"
    if t is EventType.CHECKPOINT:
        return f"{qui} valide le checkpoint {d['number']}"
    if t is EventType.FINISHED:
        return f"{qui} a terminé la course !"
    if t is EventType.BONUS_PICKED:
        return f"{qui} ramasse le bonus {BONUS.get(d['bonus'], d['bonus'])}"
    if t is EventType.SHIELD_USED:
        return f"{qui} bloque une poussée avec son bouclier"
    if t is EventType.GAME_WON:
        return f"{d['team'].replace('Team', 'Équipe')} gagne la partie !"
    if t is EventType.GAME_DRAW:
        return "Match nul"
    return None


COULEUR_EVENEMENT = {
    EventType.TURN_STARTED: "#8b95a7",
    EventType.ELIMINATED: "#f87171",
    EventType.DAMAGED: "#fbbf24",
    EventType.CHECKPOINT: "#4ade80",
    EventType.FINISHED: "#4ade80",
    EventType.GAME_WON: "#facc15",
    EventType.BONUS_PICKED: "#60a5fa",
    EventType.REPAIRED: "#60a5fa",
    EventType.REGENERATED: "#f472b6",
}
