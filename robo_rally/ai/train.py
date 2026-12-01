# Auteur : Dana
import argparse
import json
import random
import time
from itertools import permutations
from pathlib import Path

from ..engine import Game
from ..model import Board, Terrain, apply_terrain
from .features import FEATURES, as_vector, extract
from .human_games import DECISIONS_FILE, load_decisions, rebuild
from .oracle import OracleStrategy
from .pathfinding import DistanceMap
from .perceptron import WEIGHTS_FILE, Perceptron
from .perceptron_strategy import PerceptronStrategy
from .simulator import simulate
from .strategy import RandomStrategy

# La carte de référence (terrain complet).
MAP = Path(__file__).resolve().parents[2] / "maps" / "level1.txt"
RESULTS = Path(__file__).resolve().parents[2] / "results"
HUMAN_WEIGHTS_FILE = Path(__file__).parent / "weights_human.json"

# Une partie : le Perceptron contre le joueur aléatoire.
def play(board, perceptron, seed, ai_team):
    strategies = {ai_team: PerceptronStrategy(perceptron, random.Random(seed)),
                  3 - ai_team: RandomStrategy(random.Random(seed + 10_000))}
    game = Game(board, strategies, seed=seed)
    game.play_to_end()
    return game.state

# Note des poids sur une série de parties : +100 par victoire, -1 par tour joué, -15 par robot
# perdu. Les mêmes graines pour chaque essai : la comparaison est équitable.
def fitness(board, perceptron, seeds):
    total = 0.0
    for i, seed in enumerate(seeds):
        ai_team = 1 + i % 2
        state = play(board, perceptron, seed, ai_team)
        won = state.winner is not None and state.winner.id == ai_team
        deaths = sum(1 for r in state.robots() if r.team_id == ai_team and not r.on_board())
        total += 100 * won - state.turn - 15 * deaths
    return total / len(seeds)

# Boucle d'apprentissage.
def train(iterations=40, games=40, seed=0, verbose=True):
    board = Board.from_file(MAP)
    rng = random.Random(seed)
    seeds = [rng.randrange(1_000_000) for _ in range(games)]
    best = Perceptron.load()
    best_fit = fitness(board, best, seeds)
    if verbose:
        print(f"start: fitness {best_fit:.1f}")
    for it in range(1, iterations + 1):
        weights = best.as_dict()
        # On choisit 1 ou 2 poids au hasard et on les modifie un peu (loi normale).
        for name in rng.sample(FEATURES, rng.choice([1, 2])):
            weights[name] += rng.gauss(0, 0.3 * abs(weights[name]) + 0.1)
        candidate = Perceptron(weights, best.bias)
        fit = fitness(board, candidate, seeds)
        # On ne garde le changement que s'il améliore la note.
        if fit > best_fit:
            best, best_fit = candidate, fit
        if verbose:
            print(f"iteration {it:3}: candidate {fit:7.1f}   best {best_fit:7.1f}")
    return best, best_fit

# Tous les programmes possibles pour une situation, comme le fait le Perceptron en jeu :
# chaque ordre de `size` cartes de la main (jusqu'à 60), simulé avec les vraies règles, puis
# décrit par ses 14 features. Les doublons (deux cartes identiques dans la main) sont sautés.
# Renvoie une liste de (noms des cartes, vecteur de 14 nombres).
def candidates(state, robot_id, hand, size, distances):
    seen, out = set(), []
    for program in permutations(hand, size):
        names = tuple(card.name for card in program)
        if names in seen:
            continue
        seen.add(names)
        result = simulate(state, robot_id, list(program))
        out.append((names, as_vector(extract(state, result, distances))))
    return out

# Transforme chaque décision humaine enregistrée en un exemple d'apprentissage :
# (tous les programmes possibles avec leurs features, features du programme choisi par l'humain).
# La carte des distances est calculée une seule fois par terrain (mise en cache dans `distances`).
def prepare(decisions, reference):
    examples, distances = [], {}
    for record in decisions:
        state, robot_id, hand, program = rebuild(record, reference)
        if record["terrain"] not in distances:
            distances[record["terrain"]] = DistanceMap(state.board)
        options = candidates(state, robot_id, hand, len(program), distances[record["terrain"]])
        human = tuple(card.name for card in program)
        examples.append((options, next(x for names, x in options if names == human)))
    return examples

# Sépare les exemples en deux : 80 % pour apprendre, 20 % gardés de côté pour mesurer si l'IA
# imite bien l'humain sur des situations qu'elle n'a pas vues. Mélange fixé par la graine.
def split(examples, test_share=0.2, seed=0):
    order = list(range(len(examples)))
    random.Random(seed).shuffle(order)
    n_test = round(len(examples) * test_share)
    test = [examples[i] for i in order[:n_test]]
    train_set = [examples[i] for i in order[n_test:]]
    return train_set, test

# Vrai si l'IA aurait fait le même choix que l'humain : le programme de l'humain a le meilleur
# score parmi toutes les options (à une petite tolérance près pour les égalités).
def agrees(perceptron, options, x_human):
    best = max(perceptron.weighted_sum(x) for _, x in options)
    return perceptron.weighted_sum(x_human) >= best - 1e-9

# Pourcentage de situations où l'IA fait le même choix que l'humain (None s'il n'y en a aucune).
def agreement(perceptron, examples):
    if not examples:
        return None
    return 100 * sum(agrees(perceptron, options, x) for options, x in examples) / len(examples)

# Apprentissage par imitation (règle du perceptron appliquée à un classement).
# Pour chaque situation : si l'IA choisit déjà comme l'humain, on ne touche à rien ; sinon on
# déplace chaque poids vers le choix de l'humain : w <- w + taux * (x_humain - x_ia).
# Exemple : si le programme humain progressait plus, le poids "progress" augmente.
# On repasse sur tous les exemples `epochs` fois. Les poids de départ ne sont pas modifiés (copie).
def imitate(examples, start, epochs=10, rate=0.1):
    p = Perceptron(start.as_dict(), start.bias)
    for _ in range(epochs):
        for options, x_human in examples:
            if agrees(p, options, x_human):
                continue
            x_ai = max(options, key=lambda option: p.weighted_sum(option[1]))[1]
            p.weights = [w + rate * (h - a) for w, h, a in zip(p.weights, x_human, x_ai)]
    return p

# Évaluation en vraies parties : le Perceptron contre l'Oracle ou le joueur aléatoire.
# Chaque graine est jouée deux fois en échangeant les côtés (mêmes cartes, mêmes départs).
# Renvoie le nombre de parties, le % de victoires, les robots perdus et les tours, par partie.
def match(perceptron, opponent, seeds, terrain=Terrain.FULL):
    board = apply_terrain(Board.from_file(MAP), terrain)
    wins = lost = turns = 0
    for seed in seeds:
        for ai_team in (1, 2):
            other = 3 - ai_team
            rival = OracleStrategy(random.Random(seed * 10 + other)) if opponent == "oracle" \
                else RandomStrategy(random.Random(seed * 10 + other))
            state = Game(board, {ai_team: PerceptronStrategy(perceptron, random.Random(seed * 10 + ai_team)),
                                 other: rival}, seed=seed).play_to_end()
            wins += state.winner is not None and state.winner.id == ai_team
            lost += sum(1 for r in state.robots() if r.team_id == ai_team and not r.on_board())
            turns += state.turn
    n = 2 * len(seeds)
    return {"games": n, "win_rate": 100 * wins / n, "robots_lost": lost / n, "turns": turns / n}

# Tout le réentraînement à partir des parties humaines.
# Étapes : lire les décisions -> les transformer en exemples -> 80 % apprentissage / 20 % test
# -> imiter -> mesurer l'accord avec l'humain avant/après -> faire jouer l'IA avant/après
# contre l'Oracle et le joueur aléatoire. Renvoie les nouveaux poids et un rapport complet.
def retrain_from_humans(path=DECISIONS_FILE, epochs=10, rate=0.1, eval_seeds=50, verbose=True):
    decisions = load_decisions(path)
    if not decisions:
        raise SystemExit(f"no human decision in {path}: play some games as Humain in the window first")
    reference = Board.from_file(MAP)
    examples = prepare(decisions, reference)
    train_set, test = split(examples)
    before = Perceptron.load()
    after = imitate(train_set, before, epochs, rate)
    report = {"decisions": len(examples), "games": len({(d["seed"], d["terrain"]) for d in decisions}),
              "train": len(train_set), "test": len(test), "epochs": epochs, "rate": rate,
              "agreement_train": [agreement(before, train_set), agreement(after, train_set)],
              "agreement_test": [agreement(before, test), agreement(after, test)],
              "weights_before": before.as_dict(), "weights_after": after.as_dict()}
    if verbose:
        print(f"{len(examples)} human decisions ({report['games']} games): {len(train_set)} to learn, {len(test)} to test")
        for name in ("train", "test"):
            a, b = report[f"agreement_{name}"]
            if a is not None:
                print(f"  agreement with the human ({name}): {a:.1f}% before -> {b:.1f}% after")
    # Imiter l'humain ne veut pas dire mieux jouer : on vérifie en vraies parties.
    if eval_seeds:
        seeds = list(range(eval_seeds))
        for opponent in ("oracle", "random"):
            report[f"vs_{opponent}"] = [match(before, opponent, seeds), match(after, opponent, seeds)]
            if verbose:
                a, b = report[f"vs_{opponent}"]
                print(f"  vs {opponent}: wins {a['win_rate']:.1f}% before -> {b['win_rate']:.1f}% after, "
                      f"robots lost {a['robots_lost']:.2f} -> {b['robots_lost']:.2f}")
    return after, report

# Sans option : escalade, les poids trouvés remplacent weights.json.
# Avec --human : imitation, les poids vont dans weights_human.json et le rapport dans
# results/retraining_<date>.json ; --install les copie aussi dans weights.json (fenêtre + dashboard).
def main():
    parser = argparse.ArgumentParser(description="Ajuste les poids du perceptron : par escalade (hill climbing), "
                                                 "ou avec --human à partir des parties jouées par un humain.")
    parser.add_argument("--iterations", type=int, default=40)
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--human", action="store_true", help="learn from results/human_decisions.jsonl")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--rate", type=float, default=0.1)
    parser.add_argument("--eval-seeds", type=int, default=50, help="seeds for the before/after games (0 = skip)")
    parser.add_argument("--install", action="store_true",
                        help="with --human: also use the new weights in the window and the dashboard")
    args = parser.parse_args()
    if args.human:
        after, report = retrain_from_humans(epochs=args.epochs, rate=args.rate, eval_seeds=args.eval_seeds)
        after.save(HUMAN_WEIGHTS_FILE)
        RESULTS.mkdir(exist_ok=True)
        out = RESULTS / f"retraining_{time.strftime('%Y%m%d-%H%M%S')}.json"
        out.write_text(json.dumps(report, indent=1))
        print(f"saved: {HUMAN_WEIGHTS_FILE.name} and {out}")
        if args.install:
            after.save(WEIGHTS_FILE)
            print(f"installed in {WEIGHTS_FILE.name}: the window and the dashboard now use these weights")
        for name in FEATURES:
            print(f"  {name:14} {report['weights_before'][name]:+.3f} -> {report['weights_after'][name]:+.3f}")
        return
    best, fit = train(args.iterations, args.games, args.seed)
    best.save()
    print(f"saved weights (fitness {fit:.1f}):")
    for name, w in best.as_dict().items():
        print(f"  {name:14} {w:+.3f}")


if __name__ == "__main__":
    main()
