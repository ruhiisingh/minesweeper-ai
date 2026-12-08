"""Choose tree-agent moves from rules, CSP, or a trained model."""

from pathlib import Path
import random

import joblib

import reader
import solver

MODEL_PATH = Path(__file__).resolve().parent / "minesweeper_tree.joblib"


def load_model(path=MODEL_PATH):
    """Load the decision-tree model from a Joblib file."""
    return joblib.load(str(path))


def get_mine_probability(model, attributes):
    """Return the predicted probability for the mine class (label 1)."""
    probabilities = model.predict_proba([attributes])[0]

    for label, probability in zip(model.classes_, probabilities):
        if int(label) == 1:
            return float(probability)

    return 0.0

def get_candidate_tiles(board):
    """Yield covered tiles that have some visible neighbor information."""
    rows, columns = board.shape

    for row in range(rows):
        for col in range(columns):
            if board[row, col] != reader.UNKNOWN:
                continue

            attributes = solver.get_tree_attributes(board, row, col)

            if all(value == reader.UNKNOWN or value == solver.EDGE for value in attributes):
                continue

            yield row, col, attributes


def find_safe_tiles(board, model, threshold=0.10):
    """Return candidates at or below the requested estimated mine risk."""
    safe_tiles = set()

    for row, col, attributes in get_candidate_tiles(board):
        prob = get_mine_probability(model, attributes)

        if prob <= threshold:
            safe_tiles.add((row, col))

    return safe_tiles


def find_safest_tile(board, model):
    safest_tile = None
    lowest_prob = 1.0

    for row, col, attributes in get_candidate_tiles(board):
        prob = get_mine_probability(model, attributes)

        if prob < lowest_prob:
            lowest_prob = prob
            safest_tile = (row, col)

    return safest_tile


def choose_move(board, model, total_mines):
    """Shared GUI/replay policy: certain rules, then CSP estimates, then the tree."""
    if (board == reader.UNKNOWN).all():
        rows, columns = board.shape
        return "opening", random.randrange(rows), random.randrange(columns)

    move = solver.choose_certain_move(board, total_mines)
    if move is not None:
        return move

    guess = solver.find_best_guess(board, total_mines)
    if guess is not None:
        return "csp", guess[0], guess[1]

    # Let the model recommend safe reveals only.
    tree_safe = find_safe_tiles(board, model, threshold=0.05)

    if tree_safe:
        row, column = min(tree_safe)
        return "tree_safe", row, column

    safest_tile = find_safest_tile(board, model)
    if safest_tile is None:
        return None

    row, column = safest_tile
    return "tree", row, column


