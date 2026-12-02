"""Pure move-selection extraction of historical ``ai.main.<locals>.turn``.

Source commit: d29e37c287a46f8bc4f7d8c9b2adef0b030ae69a
Commit date: 2026-11-23T15:07:17-08:00
Commit message: Integrate early exit logic to ai, once flags = mine total
Original ai.py blob: dcbeea6b9a4b9697e354a8e71af62dabdcae42e5
Original solver.py blob: dcb8dd32014c326d4029eca4006fc300f1ad6c53
Original reader.py blob: dadf73396ff0e3b644f8e735324d2cd9ab5e3bce

This is an explicitly selected early rules-only baseline, not a claim about
which AI captured any saved snapshot. The original policy opens at (0, 0),
flags local certainties before revealing local or total-count safe tiles,
and stops when those rules have no move. It has no random or guessed moves,
mines-from-total rule, advanced deductions, CSP, or model dependencies.

Only move selection is retained: no Tk, game interaction, training, snapshot
writes, logging, or timers. The complete historical solver is frozen beside
this module, with only ``import reader`` made package-relative. The private
reader contains only the three tile constants that solver needs.
"""

from . import reader, solver

SOURCE_COMMIT = "d29e37c287a46f8bc4f7d8c9b2adef0b030ae69a"
SOURCE_COMMIT_DATE = "2026-11-23T15:07:17-08:00"
SOURCE_AI_BLOB = "dcbeea6b9a4b9697e354a8e71af62dabdcae42e5"
SOURCE_SOLVER_BLOB = "dcb8dd32014c326d4029eca4006fc300f1ad6c53"
SOURCE_READER_BLOB = "dadf73396ff0e3b644f8e735324d2cd9ab5e3bce"


def choose_move(board, total_mines):
    """Return ``(source, row, column)`` or None without modifying the board.

    Sources are ``opening``, ``flag``, and ``safe``. The fixed opening and
    minimum-coordinate rule priority match the original AI exactly.
    """
    if (board == reader.UNKNOWN).all():
        return "opening", 0, 0

    tiles_to_flag = solver.find_mines(board)
    safe_tiles = solver.find_safe_tiles(board)
    safe_tiles.update(solver.find_safe_tiles_from_total(board, total_mines))

    if tiles_to_flag:
        row, column = min(tiles_to_flag)
        return "flag", row, column
    if safe_tiles:
        row, column = min(safe_tiles)
        return "safe", row, column
    return None
