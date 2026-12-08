"""Run the rule/CSP agent and collect labeled examples for tree training."""

from pathlib import Path
import random
import tkinter as tk

import numpy as np

import interact
import minesweeper as ms
import reader
import snapshot
import solver

TRAINING_DATA_PATH = Path(__file__).resolve().parent / "training_data.npz"


def collect_training_examples(game, board):
    """Pair visible features with hidden mine labels, for training only."""
    features = []
    outcomes = []

    rows, cols = board.shape

    for row in range(rows):
        for col in range(cols):
            if board[row, col] != reader.UNKNOWN:
                continue
            attributes = solver.get_tree_attributes(board, row, col)

            # Exclude covered tiles with no visible neighbor information.
            if all(value == reader.UNKNOWN or value == solver.EDGE for value in attributes):
                continue

            features.append(attributes)

            outcomes.append(int(game.tiles[row][col]["isMine"]))

    return features, outcomes


def main():
    if TRAINING_DATA_PATH.exists():
        with np.load(TRAINING_DATA_PATH) as old_data:
            train_features = old_data["X"].tolist()
            train_labels = old_data["Y"].tolist()
            print("Loaded training examples:", len(train_features))
    else:
        train_features = []
        train_labels = []
    window = tk.Tk()
    window.title("Minesweeper")

    game = ms.Minesweeper(window)

    def turn():
        board = reader.read_board(game)

        features, labels = collect_training_examples(game, board)
        train_features.extend(features)
        train_labels.extend(labels)
        if train_features:
            np.savez(
                TRAINING_DATA_PATH,
                X=np.array(train_features, dtype=np.int8),
                Y=np.array(train_labels, dtype=np.int8),
            )
        if (board == reader.UNKNOWN).all():
            rows, cols = board.shape
            interact.reveal(game, row=random.randrange(rows), column=random.randrange(cols))

        else:
            move = solver.choose_certain_move(board, game.mines)
            if move is not None:
                source, row, column = move
                if source == "flag":
                    interact.flag(game, row, column)
                else:
                    interact.reveal(game, row, column)
            else:
                # Save the stalled position before a guess changes the board.
                path = snapshot.save_snapshot(board, game.tiles)
                if path is None:
                    print(
                        "NO other safe move. Snapshot skipped: "
                        "fewer than two revealed tiles."
                    )
                else:
                    print(f"NO other safe move. Snapshot saved to: {path}")

                guess = solver.find_best_guess(board, game.mines)
                if guess is None:
                    return
                print("Guessing", guess)
                interact.reveal(game, guess[0], guess[1])

        window.after(50, turn)

    window.after(50, turn)
    window.mainloop()

if __name__ == "__main__":
    main()
