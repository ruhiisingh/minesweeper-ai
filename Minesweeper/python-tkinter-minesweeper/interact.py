"""Apply agent moves through the game's handlers instead of simulating clicks."""

import minesweeper as ms


def reveal(game, row, column):
    """Reveal an untouched tile without toggling flags or reopening clues."""
    tile = game.tiles[row][column]

    if tile["state"] != ms.STATE_DEFAULT:
        return
    game.onClick(tile)


def flag(game, row, column):
    """Flag an untouched tile; never toggle an existing flag off."""
    tile = game.tiles[row][column]

    if tile["state"] == ms.STATE_DEFAULT:
        game.onRightClick(tile)
