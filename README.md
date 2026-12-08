# Minesweeper AI
Team Sweepers - CS 450 Fall 2026

Two agents play Minesweeper using deterministic rules first and constraint satisfaction (CSP) to estimate mine risk when there is no certain move. If CSP returns no guess, `ai.py` stops and `tree_ai.py` tries a trained decision tree.

## Quick start

Use **Python 3.12 or newer** with Tkinter. The graphical agents also need a desktop display. Run `python -m tkinter` (or `python3 -m tkinter`) to check that a test window opens. If Tkinter is missing, install the Tk package for your Python distribution (for example, `python3-tk` on Debian/Ubuntu).

Open a terminal at the repository root. The setup below saves its absolute path so later commands work without hard-coding where you cloned the project.

```bash
# Linux or macOS (Bash/Zsh)
repo_root="$(pwd -P)"
game_dir="$repo_root/Minesweeper/python-tkinter-minesweeper"
python3 -m venv "$repo_root/.venv"
source "$repo_root/.venv/bin/activate"
python -m pip install -r "$repo_root/requirements.txt"
```

```powershell
# Windows (PowerShell)
$repoRoot = (Get-Location).Path
$gameDir = Join-Path $repoRoot 'Minesweeper/python-tkinter-minesweeper'
py -m venv (Join-Path $repoRoot '.venv')
. (Join-Path $repoRoot '.venv/Scripts/Activate.ps1')
python -m pip install -r (Join-Path $repoRoot 'requirements.txt')
```

In the same terminal, run one graphical agent. The commands temporarily use the game directory because Tkinter loads the tile images from `images/` relative to the working directory.

```bash
# Linux or macOS (Bash/Zsh)
(cd "$game_dir" && python "$game_dir/ai.py")
# Or, for the decision-tree fallback:
(cd "$game_dir" && python "$game_dir/tree_ai.py")
```

```powershell
# Windows (PowerShell)
Push-Location $gameDir
try {
    python (Join-Path $gameDir 'ai.py')
    # Replace ai.py with tree_ai.py for the decision-tree fallback.
} finally {
    Pop-Location
}
```

### Train and replay

These scripts can run from the repository root. Replay evaluates saved positions without a window. Training overwrites the bundled model unless you pass `--model`.

```bash
# Linux or macOS (Bash/Zsh)
python "$game_dir/replay_snapshot.py"
python "$game_dir/train_tree.py"
```

```powershell
# Windows (PowerShell)
python (Join-Path $gameDir 'replay_snapshot.py')
python (Join-Path $gameDir 'train_tree.py')
```

Replay accepts `--snapshots` for a different snapshot directory and `--model` for a different model file. Training accepts `--model` to write a separate model instead of overwriting the bundled one. Run either script with `--help` to see all options.

## Project structure

![File-access trees showing how ai.py and tree_ai.py read the board, choose a move, and apply it](/ai-logic-comparison.png)

The source files are in [`/Minesweeper/python-tkinter-minesweeper/`](/Minesweeper/python-tkinter-minesweeper/):

- [`ai.py`](/Minesweeper/python-tkinter-minesweeper/ai.py) and [`tree_ai.py`](/Minesweeper/python-tkinter-minesweeper/tree_ai.py) coordinate the two graphical agents.
- [`reader.py`](/Minesweeper/python-tkinter-minesweeper/reader.py) extracts the player-visible board; [`interact.py`](/Minesweeper/python-tkinter-minesweeper/interact.py) applies flags and reveals.
- [`solver.py`](/Minesweeper/python-tkinter-minesweeper/solver.py) provides shared deterministic deductions and CSP guesses.
- [`tree_solver.py`](/Minesweeper/python-tkinter-minesweeper/tree_solver.py) adds the decision-tree fallback and shares the tree agent's policy with [`replay_snapshot.py`](/Minesweeper/python-tkinter-minesweeper/replay_snapshot.py).
- [`snapshot.py`](/Minesweeper/python-tkinter-minesweeper/snapshot.py) saves positions for training and replay; [`train_tree.py`](/Minesweeper/python-tkinter-minesweeper/train_tree.py) trains the model.

## Libraries and documentation

Install the third-party dependencies from [`requirements.txt`](/requirements.txt):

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

- **Original game:** [Paulius J. (`ripexz`), `python-tkinter-minesweeper`](https://github.com/ripexz/python-tkinter-minesweeper). This project builds its AI on top of that Tkinter game. See the [original MIT license](/Minesweeper/python-tkinter-minesweeper/LICENSE.txt).
- **Solver rules:** The deterministic pattern rules in [`solver.py`](/Minesweeper/python-tkinter-minesweeper/solver.py) are based on the [Minesweeper Blast pattern guide](https://minesweeperblast.com/patterns/). These patterns use the visible number clues to identify tiles that must be safe or must contain a mine.


## Interpreting results

### Replay evaluation

Use the [replay command](#train-and-replay) to evaluate the agent on saved positions.

| Result | Meaning |
| --- | --- |
| COMPLETED | The agent revealed every safe tile. |
| LOST | The agent revealed a mine. |
| STALLED | The agent could not select a valid next move. |
| ERROR | The snapshot could not be loaded or validated. |

Each result includes the number of actions taken and separate counts for CSP
and decision-tree guesses. Actions include flags and reveals; one reveal can
uncover several tiles. The tree is only used when neither the deterministic
rules nor CSP returns a move.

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
win rate for new games. Training includes saved snapshots by default, so
replaying those same snapshots after retraining is not an independent test.
Use `--snapshots` with a separate evaluation directory for a held-out replay.

### Decision-tree training

Use the [training command](#train-and-replay) to print a classification report for tile examples
in the held-out 20% of distinct feature-pattern groups. This is not necessarily
20% of all tile rows. `Safe` means a tile contains no mine; `Mine` means it
contains a mine.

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

These metrics evaluate individual tile classifications, not the full move
policy. The tree agent tries rules and CSP before using the model's estimated
mine risk, so replay results measure something different.

Identical feature patterns stay on the same side of the train/test split,
but different patterns from the same game can still appear on both sides.
Evaluation on separate, unseen games provides stronger evidence of
generalization.
