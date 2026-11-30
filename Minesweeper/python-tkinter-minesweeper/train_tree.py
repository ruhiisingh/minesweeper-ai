"""Train the tree on base examples and saved visible snapshot positions."""

import argparse
from pathlib import Path
from zipfile import BadZipFile

import joblib
import numpy as np
from sklearn.metrics import classification_report
from sklearn.model_selection import GroupShuffleSplit
from sklearn.tree import DecisionTreeClassifier

import replay_snapshot
import tree_solver


BASE_DIRECTORY = Path(__file__).resolve().parent
TRAINING_DATA_PATH = BASE_DIRECTORY / "training_data.npz"
SNAPSHOT_DIRECTORY = BASE_DIRECTORY / "snapshots"
MODEL_PATH = BASE_DIRECTORY / "minesweeper_tree.joblib"


def load_training_data(training_data=TRAINING_DATA_PATH, snapshots=SNAPSHOT_DIRECTORY):
    """Combine base and snapshot examples in memory, leaving all inputs unchanged."""
    training_data, snapshots = Path(training_data), Path(snapshots)
    feature_batches, label_batches = [], []
    if training_data.exists():
        with np.load(training_data, allow_pickle=False) as data:
            base_X, base_Y = data["X"], data["Y"]
        if base_X.ndim != 2 or base_Y.ndim != 1 or len(base_X) != len(base_Y):
            raise ValueError(f"{training_data} needs 2D X and matching 1D Y arrays.")
        if len(base_X):
            feature_batches.append(base_X)
            label_batches.append(base_Y)
        print(f"Loaded {len(base_X)} base training examples from {training_data}.")
    else:
        print(f"Base training data not found: {training_data}; trying snapshots only.")

    snapshot_features, snapshot_labels = [], []
    snapshot_count = 0
    for path in sorted(snapshots.glob("*.npz")):
        try:
            board, mine_mask = replay_snapshot.load_snapshot(path)
        except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
            print(f"Warning: skipping invalid snapshot {path.name}: {error}")
            continue
        snapshot_count += 1
        for row, column, attributes in tree_solver.get_candidate_tiles(board):
            snapshot_features.append(attributes)
            snapshot_labels.append(int(mine_mask[row, column]))

    print(
        f"Loaded {snapshot_count} snapshots with {len(snapshot_features)} "
        f"training examples from {snapshots}."
    )
    if snapshot_features:
        feature_batches.append(np.asarray(snapshot_features))
        label_batches.append(np.asarray(snapshot_labels))
        print(
            "Warning: snapshots contribute training examples; replaying those same "
            "snapshots after retraining is not held-out evaluation. "
            "Use a separate snapshot directory for evaluation."
        )
    if not feature_batches:
        raise ValueError(
            f"No training examples found in {training_data} or {snapshots}. "
            "Provide --training-data with nonempty X/Y arrays or --snapshots "
            "with valid .npz snapshots containing candidate tiles."
        )
    return np.concatenate(feature_batches), np.concatenate(label_batches)


def split_training_data(X, Y):
    """Keep identical feature patterns together, including across data sources."""
    patterns, groups = np.unique(X, axis=0, return_inverse=True)
    if len(patterns) < 2:
        raise ValueError(
            "Training needs at least two distinct feature patterns for a grouped "
            "train/test split. Add more base examples or snapshots."
        )
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(X, Y, groups.ravel()))
    return X[train_idx], X[test_idx], Y[train_idx], Y[test_idx]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--training-data", type=Path, default=TRAINING_DATA_PATH,
        help="Base X/Y .npz file (default: training_data.npz next to this script).",
    )
    parser.add_argument(
        "--snapshots", type=Path, default=SNAPSHOT_DIRECTORY,
        help="Training snapshot directory (default: snapshots/ next to this script).",
    )
    parser.add_argument(
        "--model", type=Path, default=MODEL_PATH,
        help="Output model file (default: minesweeper_tree.joblib next to this script).",
    )
    args = parser.parse_args(argv)
    try:
        X, Y = load_training_data(args.training_data, args.snapshots)
        X_train, X_test, Y_train, Y_test = split_training_data(X, Y)
    except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
        parser.error(f"Could not prepare training data: {error}")

    print("Training EX:", len(X))
    print("Features count:", X.shape[1])
    model = DecisionTreeClassifier(max_depth=12, class_weight="balanced", random_state=42)
    model.fit(X_train, Y_train)
    predictions = model.predict(X_test)
    print(classification_report(
        Y_test, predictions, labels=[0, 1], target_names=["Safe", "Mine"], zero_division=0,
    ))
    joblib.dump(model, str(args.model))
    print("Model saved to:", args.model)


if __name__ == "__main__":
    main()
