import random
import tkinter as tk

import interact
import minesweeper as ms
import reader
import snapshot
import solver
import tree_solver


def choose_move(board, model, total_mines):
    """Try certain deductions, then CSP probability estimates, then the tree."""
    if (board == reader.UNKNOWN).all():
        rows, columns = board.shape
        return "opening", random.randrange(rows), random.randrange(columns)

    mines = solver.find_mines(board)
    mines.update(solver.find_mines_from_total(board, total_mines))
    safe_tiles = solver.find_safe_tiles(board)
    safe_tiles.update(solver.find_safe_tiles_from_total(board, total_mines))

    if not mines and not safe_tiles:
        advanced_safe, advanced_mines = solver.find_advanced_moves(board)
        safe_tiles.update(advanced_safe)
        mines.update(advanced_mines)

    if mines:
        row, column = min(mines)
        return "flag", row, column
    if safe_tiles:
        row, column = min(safe_tiles)
        return "safe", row, column

    guess = solver.find_best_guess(board, total_mines)
    if guess is not None:
        return "csp", guess[0], guess[1]

    guess = tree_solver.find_safest_tile(board, model)
    if guess is None:
        return None
    return "tree", guess[0], guess[1]


def save_failure_snapshot(game, board, reason):
    try:
        path = snapshot.save_snapshot(board, game.tiles)
    except OSError as error:
        print(f"{reason}. Snapshot failed: {error}")
        return

    if path is None:
        print(f"{reason}. Snapshot skipped: fewer than two revealed tiles.")
    else:
        print(f"{reason}. Snapshot saved to: {path}")


class TreeMinesweeper(ms.Minesweeper):
    def gameOver(self, won):
        if not won:
            # Capture the board before the parent can show a dialog and restart.
            save_failure_snapshot(self, reader.readBoard(self), "Game lost")
        super().gameOver(won)


def main():

    move_count = {"Solver_flags": 0, "Solver_safest_moves": 0, "csp_moves": 0, "tree_moves": 0}
    window = tk.Tk()
    window.title("Minesweeper Tree")

    game = TreeMinesweeper(window)

    #Load model
    model = tree_solver.load_model()

    def turn():
        board = reader.readBoard(game)

        move = choose_move(board, model, game.mines)
        if move is None:
            save_failure_snapshot(game, board, "No Move")
            return



        source, row, column = move
        if source in ("flag", "tree_flag"):
            if source == "tree_flag":
                move_count["tree_moves"] += 1
            else:
                move_count["Solver_flags"] += 1
            interact.flag(game, row, column)
        else:
            if source == "safe":
                move_count["Solver_safest_moves"] += 1
            elif source == "csp":
                move_count["csp_moves"] += 1
            elif source in ("tree_safe", "tree"):
                move_count["tree_moves"] += 1
            interact.reveal(game, row, column)

    window.after(100, turn)
    window.mainloop()

    print("Rule flags:", move_count["Solver_flags"])
    print("Rule safe moves:", move_count["Solver_safest_moves"])
    print("CSP guesses:", move_count["csp_moves"])
    print("Tree moves:", move_count["tree_moves"])

if __name__ == "__main__":
    main()

