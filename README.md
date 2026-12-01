# Robo Rally (mini version)

12 x 12 board, 2 teams of 2 robots, 3 cards per turn, a perceptron AI, a hand-written oracle and a PySide6 window.

Authors: Dana (model, engine, config, pathfinding, simulator, oracle, training, console, main) and
Sydney (perceptron AI, statistics and dashboard, PySide6 and Tkinter windows, images).

## Run it

Python 3.10 or newer. The game, the AIs and the tests only need the standard library. The window uses
PySide6 (Qt); without it, `main.py` opens the older Tkinter window (on Linux Tkinter needs `python3-tk`).

```
python -m venv .venv                             # once: a private Python for the project
source .venv/bin/activate                        # Windows: .venv\Scripts\activate
pip install -r requirements.txt                  # PySide6
```

```
python main.py                                   # the window (PySide6)
python main.py --tk                              # the older Tkinter window
python main.py --console                         # AI vs random, printed in the terminal
python main.py --console --team1 ai --team2 ai --seed 7
python main.py --console --robots ai,oracle,ai,oracle   # one player per robot (R1_E1,R2_E1,R1_E2,R2_E2)
python main.py --benchmark 200                   # AI vs random over 200 games, with statistics
python main.py --benchmark 200 --team1 ai --team2 oracle  # perceptron vs oracle
python main.py --console --terrain walls         # one of the 4 terrains: open, holes, walls, full (default)
python main.py --compare 20                      # Perceptron vs Oracle on the 4 terrains, 20 seeds x 2 sides
python main.py --compare 20 --matchup vs_random  # each AI against the same random player
python -m unittest discover tests                # the tests (the window is tested without a screen)
python -m robo_rally.ai.train                    # optional: tune the AI's weights by playing games
python -m robo_rally.ai.train --human            # retrain the AI from the games played as "Humain" in the window
```

In the window (in French): choose who plays each robot (Humain, Perceptron, Oracle, Aléatoire) and the
**Terrain**, press **Lancer**, then **Pas à pas** (one card), **Tour complet**, or **Auto**. Every move is
animated (cards, pushes, conveyors, turns), and each robot has its HP bar.
A human player clicks 3 cards in order (a dashed square shows where the robot will end up), then
**Valider le programme**. When a game ends, **Bilan de la partie** opens: who won and why (facts only), each robot's numbers and the timeline of checkpoints and eliminations. **Dashboard** opens the Perceptron vs Oracle comparison (chart + table,
one terrain or all four).

## The 4 terrains (one map)

`model/terrain.py` builds them from the ONE reference map `maps/level1.txt`. A removed wall or hole becomes
a normal floor cell; nothing else moves (size, start cells, checkpoints, conveyors, bonus cells, robots, rules).

| Terrain | Walls | Holes | Conveyors |
|---|---|---|---|
| 1 · No obstacles (`open`) | no | no | yes |
| 2 · Holes only (`holes`) | no | 10 | yes |
| 3 · Walls only (`walls`) | 22 | no | yes |
| 4 · Full (`full`, the main mode) | 22 | 10 | yes |

A mechanism tied to an obstacle simply has nothing to act on without it: the Jump bonus (J) leaps over a
wall or a hole, so it does nothing on terrain 1; being pushed against a wall (damage) cannot happen on 1 and 2.
Since a push against a wall is the only way to lose HP, no robot ever loses HP on terrains 1 and 2: the repair
kit (K) and the regeneration bonus (R) can still be picked up there, but they never heal anyone.
The edge of the board is not an obstacle of the map: leaving the board eliminates a robot on every terrain.

## Rules added to the base game (all in `config.py`)

- **Hit points** (`MAX_HP = 3`): each damage costs 1 HP (pushed against a wall). A damaged
  robot plays 2 cards instead of 3. At 0 HP the robot is destroyed. A repair kit (K) gives back all HP.
  A fall (hole or edge) still eliminates the robot at once.
- **Regeneration bonus R**: +1 HP (never above `MAX_HP`). Picked up below max HP it is used at once,
  otherwise it is kept and used at the next damage (like the repair kit K, which gives back ALL the HP).
  The map has 2 R cells, (6,2) and (5,9), in place of the 2 Turbo cells (the map keeps 6 to 8 bonus cells).
- **Conveyors** (`CONVEYOR_ORIENTS_ROBOT = True`): still 1 cell at the end of the turn, and the robot ends
  facing the direction of the belt that carried it. (`False` applies the real board game's rule instead: a
  straight belt keeps the robot's heading, and a robot that a belt carries ONTO a curved belt turns a quarter
  turn the way it bends.) One cell per turn, so a robot can never loop forever between belts.

## Dashboard (Perceptron vs Oracle)

`qt/dashboard.py` (window) + `robo_rally/stats.py` (no window). **Run** plays real games with the real engine
in a background thread, on the 4 terrains with the same seeds. In a duel each seed is played twice with the
sides swapped, so each AI gets exactly the same decks and start cells as the other. The numbers are counted
from the events the engine published (falls, wall collisions, damage, pushes, ...) and from the final state
(checkpoints, HP left). The window shows a chart (pick the metric) and a table with every metric; it does not
comment on them. Each run is saved in `results/` (JSON with every game + CSV summary). Same seeds = same numbers.

## Project layout

```
robo_rally/
  config.py        game settings (one line each)
  model/           the data: Direction, Position, tiles, Board, Robot, Team, cards, Deck, GameState
  engine/          the rules (rules.py), the turn loop (game.py), the events (events.py)
  ai/              strategies: random, human, perceptron, oracle (+ simulator, features, pathfinding, training)
  qt/              the PySide6 window:
                   fenetre.py (main window), plateau.py (board + animations), cartes.py (human cards),
                   dashboard.py (statistics), textes.py (all French texts), style.py (colours, stylesheet)
  ui/              the older Tkinter window and the images (assets/, also used by qt/);
                   animation.py = easing and robot-turn images (no Tkinter inside, used by qt/ too)
  stats.py         real games on the 4 terrains -> statistics (used by the dashboard and --compare)
  console.py       text mode and benchmark
maps/level1.txt    the board (edit it in any text editor, legend at the top)
tests/             unit tests, one file per layer
tools/             make_assets.py draws the images (needs Pillow, only to change the look;
                   `python tools/make_assets.py robots` redraws only the robots and their turning images)
main.py            entry point
```

Each layer only uses the layers below it: `qt / ui -> ai -> engine -> model`. The model and the engine
never import Qt or Tkinter, so the whole game runs and is tested without a window.

## Conveyor animation

The rules still move a robot instantly (`RulesEngine.activate_conveyors`). The engine publishes one
`CONVEYED` event per robot with a `ConveyorMove` (cell it left, cell it reached, heading before and after).
The window replays it in about 450 ms (`ui/animation.py`): the robot starts at the centre of its cell,
speeds up gently, rolls at a steady speed, slows down and stops at the centre of the next cell. While it slides
it turns, image by image (`ui/assets/turn/`), until it faces the conveyor's direction. All robots carried at the same time share one clock.
The slide only draws what already happened: before showing it, `check_moves` compares it with the real state
(walls, holes, collisions, eliminated robots) and skips it if anything does not match.
It uses `after()` (never `sleep()`), so the window stays responsive. Auto mode waits for the slide to end,
and a click on Step ends the current slide at once.
To change the speed, edit `CONVEYOR_DURATION_MS` in `ui/animation.py`.

## Retraining from human games

Every program a person validates in the window (player "Humain") is added to `results/human_decisions.jsonl`
(`ai/human_games.py`): the situation, the 5 cards of the hand and the cards chosen. `python -m robo_rally.ai.train --human`
rebuilds each situation, simulates every possible program like the Perceptron does, and moves the weights towards
the human choice (w <- w + rate * (x_human - x_ai)). 20 % of the decisions are kept aside to measure the agreement
with the human, then the AI plays against the Oracle and the random player before and after. The weights are saved
in `ai/weights_human.json` and the summary in `results/retraining_<date>.json`; `--install` makes the window and
the dashboard use them.

## The two players

- **Perceptron AI** (`ai/perceptron_strategy.py`): tries every order of 3 cards from its hand (up to 60),
  simulates each one with the real rules (cards, conveyors), describes the result with 14 numbers
  (`ai/features.py`) and scores it with a perceptron.
- **Oracle** (`ai/oracle.py`): the "ideal player written by hand". It reads the shortest path (BFS, around
  walls and holes) to the next checkpoint and picks, card by card, the one that brings it closest, while making
  sure the cards left can still fill the program without falling. It counts a held Turbo and Jump and the
  end-of-turn conveyor step. No simulation, no learning, ignores the other robots (pushes).

Both play the same game through the same engine: they get the same hand size, the same rules and the same map.

## Results

The numbers of the report come from two runs saved in `results/` (100 seeds, the 4 terrains, sides swapped):

- `comparison_duel_20261127-212409` : Perceptron vs Oracle (800 games);
- `comparison_vs_random_20261127-212645` : each AI vs the same random player (1,600 games).

Each run has a `.json` file (every game) and a `.csv` summary (opens in a spreadsheet). To play them again:
`python main.py --compare 100` and `python main.py --compare 100 --matchup vs_random` (same seeds = same numbers).
