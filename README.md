# Minesweeper AI
Team Sweepers - CS 450 Fall 2026

AI that plays minesweeper. It tries the deterministic rules first, if those don't find anything it uses CSP probabilities, and if that doesn't work either it falls back to the decision tree.

# Structuring
ai.py  
  ├── owns the game and coordinates each turn  
  ├── reader.py → returns only player(agent)-visible board information  
  └── solver.py → finds moves using deterministic rules/patterns  

Other files (all in `Minesweeper/python-tkinter-minesweeper`):
- `tree_ai.py` - same as ai.py but also uses the decision tree
- `tree_solver.py` - move picking shared by tree_ai.py and replay_snapshot.py
- `interact.py` - left/right click (reveal/flag) for the ai
- `snapshot.py` - saves the board to `snapshots/` when the ai gets stuck or loses
- `train_tree.py` - trains the decision tree
- `replay_snapshot.py` / `replay_demo.py` - replays saved snapshots

More details on the CSP/training stuff are in `Minesweeper/python-tkinter-minesweeper/README.md`.

## Libraries and documentation

Install the third-party dependencies from [`requirements.txt`](requirements.txt):

| Library | What this project uses it for |
| --- | --- |
| [NumPy](https://numpy.org/doc/stable/) | Represents boards as arrays and reads or writes `.npz` snapshots and training data. |
| [scikit-learn](https://scikit-learn.org/stable/user_guide.html) | Trains the decision-tree classifier, splits training and test data, and reports classification metrics. |
| [Joblib](https://joblib.readthedocs.io/en/stable/) | Saves the trained model and loads it for gameplay and replay. |

The project also imports these Python standard-library modules. They are not installed by `pip`; Tkinter may require your OS's Tcl/Tk package.

| Module | Where it fits |
| --- | --- |
| [`argparse`](https://docs.python.org/3/library/argparse.html) | Command-line options for training and replay. |
| [`collections`](https://docs.python.org/3/library/collections.html) | Queues for revealing neighboring tiles and counts for replay outcomes. |
| [`dataclasses`](https://docs.python.org/3/library/dataclasses.html) | Structured replay results. |
| [`datetime`](https://docs.python.org/3/library/datetime.html) | Tracks elapsed time in the game. |
| [`math`](https://docs.python.org/3/library/math.html) | Combinatorial counts and entropy calculations in the solver. |
| [`pathlib`](https://docs.python.org/3/library/pathlib.html) | Paths for models, snapshots, and training data. |
| [`pickle`](https://docs.python.org/3/library/pickle.html) | Handles deserialization errors when loading a saved model during replay. |
| [`platform`](https://docs.python.org/3/library/platform.html) | Chooses the right-click binding for macOS or other platforms. |
| [`random`](https://docs.python.org/3/library/random.html) | Randomizes mine placement and opening moves, and supports solver sampling. |
| [`time`](https://docs.python.org/3/library/time.html) | Imported by the original game; its timer uses `datetime`. |
| [`tkinter`](https://docs.python.org/3/library/tkinter.html) | Displays the game and schedules AI turns through Tk's event loop. |
| [`uuid`](https://docs.python.org/3/library/uuid.html) | Generates unique filenames for saved snapshots. |
| [`zipfile`](https://docs.python.org/3/library/zipfile.html) | Handles malformed `.npz` archives during training and replay. |

## Credits

- **Original game:** [Paulius J. (`ripexz`), `python-tkinter-minesweeper`](https://github.com/ripexz/python-tkinter-minesweeper). This project builds its AI on top of that Tkinter game. See the [original MIT license](Minesweeper/python-tkinter-minesweeper/LICENSE.txt).
- **Solver rules:** The deterministic pattern rules in [`solver.py`](Minesweeper/python-tkinter-minesweeper/solver.py) are based on the [Minesweeper Blast pattern guide](https://minesweeperblast.com/patterns/). These patterns use the visible number clues to identify tiles that must be safe or must contain a mine.

# Python virtual Environment
Run these commands (While located in repo root):
- `python -m venv .venv`
- Activate your virtual environment
    - Mac/Unix/Linux based users (depends on terminal shell):
        - `source .venv/bin/activate`
        - `source .venv/bin/activate.csh`
        - `source .venv/bin/activate.fish`
    - Windows:
        - Run this while in powershell `.venv\Scripts\activate`
- Install required packages (while using the venv)
    - `pip install -r requirements.txt`

# How to run
Ensuring python is installed in your system and present in your PATH, running `python ai.py` while located in `/Minesweeper/python-tkinter-minesweeper` should start an floating game instance.

- `python tree_ai.py` runs the version with the decision tree
- `python train_tree.py` retrains the tree (this overwrites `minesweeper_tree.joblib`)
- `python replay_snapshot.py` runs the ai on all the saved snapshots (no window)
- `python replay_snapshot.py --game <snapshot id>` shows one game in two windows, old ai vs tree ai

## Interpreting results

### Replay evaluation

Run `python replay_snapshot.py` to evaluate the agent on saved positions.

| Result | Meaning |
| --- | --- |
| COMPLETED | The agent revealed every safe tile. |
| LOST | The agent revealed a mine. |
| STALLED | The agent could not select a valid next move. |
| ERROR | The snapshot could not be loaded or validated. |

Each result includes the number of actions taken and how many were
decision-tree guesses. Actions include flags and reveals; one reveal
can automatically uncover several tiles. Tree guesses occur when the
deterministic rules find no move.

For example, this illustrative summary:

```text
Stalled games completed: 7/10 (70.0%)
Lost: 2 | Still stalled: 1 | Errors: 0
```

means the agent completed seven of the ten saved positions, hit a mine
in two, and stopped without completing one.

The completion rate is:

completed snapshots / all evaluated snapshots × 100

Invalid snapshots remain in the denominator as errors. This measures
performance on the selected saved positions; it does not establish a
win rate for new games.

### Decision-tree training

Run `python train_tree.py` to print a classification report for the
held-out 20% of tile examples. `Safe` means a tile contains no mine;
`Mine` means it contains a mine.

| Metric | Meaning |
| --- | --- |
| Precision | Of the tiles predicted as this class, how many were correct? |
| Recall | Of the tiles actually belonging to this class, how many were identified? |
| F1-score | A combined measure of precision and recall. |
| Support | The number of test examples belonging to this class. |
| Accuracy | The fraction of all test predictions that were correct. |
| Macro average | The average across classes, giving each class equal weight. |
| Weighted average | The average weighted by each class's support. |

For example, Safe precision of 0.98 means 98% of test tiles predicted
safe were actually safe. It does not mean a 98% chance of winning.

These metrics evaluate individual tile classifications. Gameplay uses
rules first, then selects a tile using the model's estimated mine risk,
so replay results provide a separate measure of game performance.

The split is by tile example. Related examples from the same game can
appear in both training and testing; evaluation on separate, unseen
games provides stronger evidence of generalization.
