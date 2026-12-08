"""Convert the game's tile state into the board visible to the agent."""

import numpy as np

import minesweeper as ms

# Revealed clues 1–8 keep their numeric values; a revealed zero is EMPTY.
UNKNOWN = 0
EMPTY = 9
FLAG = 10
EXPLODED_MINE = 11


def read_board(game):
    """Return the visible board without exposing hidden mines or clues."""
    rows = len(game.tiles)
    columns = len(game.tiles[0])
    board = np.full((rows, columns), UNKNOWN, dtype=np.int8)

    for row, tiles in enumerate(game.tiles):
        for column, tile in enumerate(tiles):
            if tile["state"] == ms.STATE_FLAGGED:
                board[row, column] = FLAG
            elif tile["state"] == ms.STATE_CLICKED:
                count = tile["mines"]
                board[row, column] = EMPTY if count == 0 else count
    return board
