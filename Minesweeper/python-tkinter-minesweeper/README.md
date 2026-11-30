# Structuring
ai.py                  -> creates the game and schedules turns  
└── solver.py          -> pattern/rule logic handling  
    ├── reader.py      -> reads the visible board  
    └── interact.py    -> flags or reveals a tile

`tree_ai.py` and `replay_snapshot.py` share `tree_solver.choose_move()`:
local, total-mine-count, and advanced rules first, then CSP probability
estimates, then the trained decision tree if CSP cannot suggest a move.
Ordinary consistent positions with covered tiles usually receive a CSP move,
so retraining the tree alone may not change this policy's results.

# Train with saved snapshots

Run these commands from this directory:

```sh
python train_tree.py
```

Training combines `training_data.npz` with candidate tiles from every valid
`.npz` file in `snapshots/`. Features come only from the visible board; the saved
mine mask supplies Safe/Mine labels. Invalid snapshots are reported and skipped.
The combined examples are built in memory, so reruns do not append duplicate
batches to `training_data.npz` or modify snapshots. The output model is written
to `minesweeper_tree.joblib`. Snapshot-only training also works if the base
training archive is missing.

Optional `--training-data`, `--snapshots`, and `--model` arguments select the
base archive, training snapshot directory, and output model respectively.

**Do not use training snapshots as an independent benchmark.** Keep training
and evaluation snapshots from different games in separate directories, and
ensure evaluation games did not contribute to `training_data.npz` either. For
example, with existing separate `training_snapshots/` and `held_out_snapshots/`
directories:

```sh
python train_tree.py --snapshots training_snapshots --model candidate_tree.joblib
python replay_snapshot.py --snapshots held_out_snapshots --model candidate_tree.joblib
```

The trainer keeps identical feature patterns in the same train/test partition,
but the legacy data has no game IDs, so its classification report is not a
game-separated completion benchmark.

# Evaluate the tree agent on stalled games

`replay_snapshot.py` attempts every `.npz` game in `snapshots/`, once each,
without opening a window. It resumes where the rule based agent failed.

```sh
# Evaluate all saved stalled games with an existing trained model.
# If these snapshots were used for training, this is a regression check only.
python replay_snapshot.py

# Optionally select a different snapshot directory or trained model.
python replay_snapshot.py --snapshots snapshots --model minesweeper_tree.joblib
```

Requires NumPy, joblib, and scikit-learn, as used by the existing tree agent.
Tkinter and a display are not needed for batch evaluation. 

Each game is reported as `COMPLETED`, `LOST`, `STALLED`, or `ERROR`. The final
summary reports **Stalled games completed: completed/total (percentage)**,
followed by loss, remaining-stall, and error counts. Per-game output separates
CSP guesses from tree guesses. The total includes every
`.npz` file in the selected directory, even invalid snapshots, so failed loads
do not inflate the completion rate.
Just a benchmark, no saved data is returned.
