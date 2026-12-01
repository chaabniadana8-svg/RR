# Auteur : Dana
import argparse
from pathlib import Path

from robo_rally.model import Board, Terrain, apply_terrain

MAP = Path(__file__).parent / "maps" / "level1.txt"


def main():
    parser = argparse.ArgumentParser(description="Robo Rally - mini version")
    parser.add_argument("--console", action="store_true", help="play in the terminal instead of the window")
    parser.add_argument("--tk", action="store_true", help="use the older Tkinter window instead of PySide6")
    parser.add_argument("--benchmark", type=int, metavar="GAMES", help="play GAMES games team1 vs team2 (sides swapped each game), print stats")
    parser.add_argument("--team1", default="ai", help="human, random, ai or oracle (default: ai)")
    parser.add_argument("--team2", default="random", help="human, random, ai or oracle (default: random)")
    parser.add_argument("--robots", metavar="P1,P2,P3,P4",
                        help="one player per robot, in the order R1_E1,R2_E1,R1_E2,R2_E2 (console only)")
    parser.add_argument("--seed", type=int, default=None, help="same seed = same game")
    parser.add_argument("--map", default=str(MAP), help="board file (the reference map)")
    parser.add_argument("--terrain", default="full", choices=[t.value for t in Terrain],
                        help="open = no walls/holes, holes = holes only, walls = walls only, full = the whole map")
    parser.add_argument("--compare", type=int, metavar="SEEDS",
                        help="Perceptron vs Oracle on the 4 terrains with SEEDS seeds; prints and saves the numbers")
    parser.add_argument("--matchup", default="duel", choices=["duel", "vs_random"],
                        help="with --compare: duel = Perceptron vs Oracle, vs_random = each AI vs Random")
    parser.add_argument("--first-seed", type=int, default=0, help="with --compare: first seed (default 0)")
    args = parser.parse_args()

    reference = Board.from_file(args.map)
    board = apply_terrain(reference, Terrain(args.terrain))
    if args.compare:
        from robo_rally import stats
        seeds = list(range(args.first_seed, args.first_seed + args.compare))
        records = stats.run_comparison(
            reference, seeds, args.matchup,
            progress=lambda done, total, label: print(f"\r  {done}/{total} games  ({label})".ljust(50), end=""))
        print(f"\n{len(records)} real games, {stats.MATCHUPS[args.matchup]}, seeds {seeds[0]}..{seeds[-1]}")
        print(stats.format_table(stats.summarize(records)))
        print(f"\nSaved: {stats.save(records, seeds, args.matchup)}  (+ .csv)")
    elif args.benchmark:
        from robo_rally.console import benchmark
        benchmark(board, args.benchmark, args.team1, args.team2)
    elif args.console:
        from robo_rally.console import parse_robots, play_in_console
        robots = parse_robots(args.robots) if args.robots else None
        play_in_console(board, args.team1, args.team2, args.seed, robots=robots)
    elif not args.tk and pyside6_installed():
        from robo_rally.qt.app import lancer
        raise SystemExit(lancer(args.map))
    else:
        if not args.tk:
            print("PySide6 is not installed (pip install -r requirements.txt): opening the Tkinter window.")
        from robo_rally.ui.app import run_app
        run_app(args.map)


def pyside6_installed() -> bool:
    try:
        import PySide6
        return True
    except ImportError:
        return False


if __name__ == "__main__":
    main()
