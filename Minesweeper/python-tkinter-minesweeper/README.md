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

## Globally weighted CSP probabilities

`solver.estimate_mine_probabilities()` counts each small constraint component's
valid layouts by mine count, then combines those counts with the remaining
mine total and the number of possible mine placements in unconstrained tiles.
This weights a local layout by how many compatible whole-board layouts it has,
rather than treating all local layouts as equally likely. Both `ai.py` and the
shared tree policy use these probabilities through `solver.find_best_guess()`.

Probabilities are exact under a uniform prior over compatible layouts when all
components have at most `max_unknowns` unknown tiles (default: 20). Larger
components use sequential importance sampling: feasible branches are randomized
and completed layouts receive inverse-proposal weights, rather than treating
biased search results as uniform samples. Each component is limited to
`sample_attempts=128` attempts and `sample_node_budget=20000` variable visits
across those attempts. The iterative sampler does not depend on recursion depth.
A local `seed=0` makes results reproducible without changing global RNG state.

Sampled histograms participate in the same global mine-count weighting as exact
components. Approximate estimates blend 90% sample-informed probabilities with
10% of the relaxed model that treats oversized components as unconstrained.
This preserves the remaining mine total and prevents sampled-only zero/one
estimates from becoming claimed certainties. It is a robustness heuristic, not
a calibrated confidence interval. If sampling finds no usable globally
compatible layouts, the solver falls back to the relaxed model; missing sample
support is not proof that the board is inconsistent.

The result remains dictionary-compatible and exposes `.exact`,
`.sampled_components`, and `.unresolved_components`. A zero attempt or node
limit disables sampling for callers that want the previous relaxed behavior.
These controls and `seed` are keyword arguments on both
`estimate_mine_probabilities()` and `find_best_guess()`. Existing flags are
assumed correct. Detected contradictions or impossible totals in the retained
exact constraints return no probabilities instead of clamping an invalid density.

### Information-aware guess selection

Mine risk remains the primary criterion across all covered tiles. When risks
are tied within `1e-12`, `find_best_guess()` prefers the reveal with the highest
estimated clue entropy, then uses coordinate order for reproducible final ties.
A zero-risk candidate is never displaced by a positive-risk candidate.

Clue entropy is computed by convolving neighboring mine probabilities as
independent Bernoulli variables. This is a bounded information-gain heuristic:
it ignores correlations, conditioning on the clicked tile being safe, and
zero-region flood-fill outcomes. It does not change the CSP probabilities or
replace the deterministic rules with sampled deductions.

Run the focused tests, including comparisons with exhaustive small-board
layout enumeration, from this directory:

```sh
python -m unittest discover -p test_solver_probabilities.py -v
```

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
