"""Evaluate saved stalled games, or demo a mine layout with baseline and tree agents."""

import argparse
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from pickle import UnpicklingError
from zipfile import BadZipFile

import numpy as np

import reader
import solver
import tree_solver

BASE_DIRECTORY = Path(__file__).resolve().parent
SNAPSHOT_DIRECTORY = BASE_DIRECTORY / "snapshots"
HISTORICAL_SNAPSHOT_ID = "a300b1eb24884f31aa7bcba2235f4415"


@dataclass(frozen=True)
class ReplayResult:
    status: str
    moves: int = 0
    tree_moves: int = 0
    detail: str = ""
    csp_moves: int = 0


def neighbor_counts(mine_mask):
    counts = np.zeros(mine_mask.shape, dtype=np.int8)
    for row, column in np.ndindex(mine_mask.shape):
        counts[row, column] = sum(
            int(mine_mask[r, c])
            for r, c in solver.get_neighbors(mine_mask, row, column)
        )
    return counts


def load_snapshot(path):
    """Validate and restore the exact visible position and simulator mine mask."""
    with np.load(path, allow_pickle=False) as data:
        if not {"visible_board", "mine_mask", "total_mines"} <= set(data.files):
            raise ValueError("Snapshot needs visible_board, mine_mask, and total_mines.")
        board = data["visible_board"]
        mine_mask = data["mine_mask"]
        total_mines = data["total_mines"]

    if board.ndim != 2 or not all(board.shape) or mine_mask.shape != board.shape:
        raise ValueError("Snapshot boards must be nonempty, matching 2D arrays.")
    if not np.issubdtype(board.dtype, np.integer) or not np.isin(board, range(11)).all():
        raise ValueError("Visible board contains unsupported tile values.")
    if not np.isin(mine_mask, (0, 1)).all():
        raise ValueError("Mine mask must contain only boolean or 0/1 values.")

    board = board.astype(np.int8, copy=True)
    mine_mask = mine_mask.astype(bool, copy=True)
    if total_mines.shape != () or total_mines.item() != int(mine_mask.sum()):
        raise ValueError("Snapshot total_mines does not match its mine mask.")

    revealed = ((board >= 1) & (board <= 8)) | (board == reader.EMPTY)
    if np.any(revealed & mine_mask):
        raise ValueError("An ongoing snapshot cannot have a revealed mine.")
    if np.any((board == reader.FLAG) & ~mine_mask):
        raise ValueError("Replay rules require existing flags to be correct.")
    clues = np.where(board == reader.EMPTY, 0, board)
    if np.any(revealed & (clues != neighbor_counts(mine_mask))):
        raise ValueError("Visible clues do not match the saved mine layout.")
    return board, mine_mask


def reveal_tile(board, counts, row, column):
    """Reveal a safe tile, expanding zeroes without opening flagged cells."""
    pending = deque([(row, column)])
    while pending:
        row, column = pending.popleft()
        if board[row, column] != reader.UNKNOWN:
            continue
        count = counts[row, column]
        board[row, column] = reader.EMPTY if count == 0 else count
        if count == 0:
            pending.extend(solver.get_neighbors(board, row, column))


def choose_rule_move(board, total_mines):
    """Use ai.py's certain deductions, stopping before any opening or CSP guess."""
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
    return None


def select_demo_baseline(snapshot_id, baseline="auto"):
    """Select the pinned historical comparison without changing current helpers."""
    if baseline not in ("auto", "current", "d29e37c"):
        raise ValueError(f"Unknown demo baseline: {baseline}")
    historical = baseline == "d29e37c" or (
        baseline == "auto" and Path(snapshot_id).stem == HISTORICAL_SNAPSHOT_ID
    )
    if historical:
        from historical_d29e37c import choose_move

        return choose_move, "Historical ai.py (d29e37c; rules only)"
    return choose_rule_move, "Rule-only solver (current)"


def with_opening(choose_move, opening):
    """Give both demos the same visible-only, controlled first click."""
    row, column = opening

    def choose(board, total_mines):
        if (board == reader.UNKNOWN).all():
            return "opening", row, column
        return choose_move(board, total_mines)

    return choose


class ReplaySession:
    """Step through a private copy of a saved position with a visible-board policy.

    Only the simulator/game sees the mine mask. The GUI can bind an original
    Minesweeper instance; batch evaluation keeps the array-based simulator.
    """

    def __init__(self, board, mine_mask, choose_move, *, label=None):
        self.board = board.copy()
        self._mine_mask = mine_mask.astype(bool, copy=True)
        self._counts = neighbor_counts(self._mine_mask)
        self.total_mines = int(self._mine_mask.sum())
        self._choose_move = choose_move
        self.label = label
        self.moves = 0
        self.tree_moves = 0
        self.csp_moves = 0
        self.last_move = None
        self.result = None
        self.game = None

    def bind_game(self, game_factory, parent):
        """Restore the full state into a native game without exposing it to policy."""
        if self.moves or self.result is not None or self.game is not None:
            raise ValueError("A native game must be bound to a fresh replay session.")
        game = game_factory(parent, self.board.copy(), self._mine_mask.copy())
        restored = reader.readBoard(game)
        if not np.array_equal(restored, self.board):
            raise ValueError("The restored game does not match the saved visible position.")
        self.game = game
        return game

    def _completed(self):
        revealed = ((self.board >= 1) & (self.board <= 8)) | (self.board == reader.EMPTY)
        return bool(np.all(revealed | self._mine_mask))

    def _finish(self, status, detail=""):
        self.result = ReplayResult(
            status, self.moves, self.tree_moves, detail, csp_moves=self.csp_moves,
        )
        return self.result

    def step(self):
        """Apply at most one move; finished sessions remain unchanged."""
        if self.result is not None:
            return self.result
        if self.game is not None:
            self.board = reader.readBoard(self.game)
        if self._completed():
            return self._finish("completed")

        decision = self._choose_move(self.board, self.total_mines)
        if decision is None:
            return self._finish("stalled", "No move available.")
        try:
            source, row, column = decision
        except (TypeError, ValueError):
            return self._finish("stalled", f"Invalid decision: {decision!r}")
        if (
            source not in ("opening", "flag", "safe", "csp", "tree", "tree_safe", "tree_flag")
            or not isinstance(row, (int, np.integer))
            or not isinstance(column, (int, np.integer))
            or not (0 <= row < self.board.shape[0] and 0 <= column < self.board.shape[1])
            or self.board[row, column] != reader.UNKNOWN
        ):
            return self._finish(
                "stalled", f"Invalid decision: {source} at {(row, column)}",
            )

        # Each action consumes at least one covered tile, so replay cannot loop.
        self.moves += 1
        self.tree_moves += int(source in ("tree", "tree_safe", "tree_flag"))
        self.csp_moves += int(source == "csp")
        self.last_move = (source, int(row), int(column))
        is_flag = source in ("flag", "tree_flag")
        if self.game is not None:
            import interact

            if is_flag:
                interact.flag(self.game, row, column)
            else:
                interact.reveal(self.game, row, column)
            self.board = reader.readBoard(self.game)
        elif is_flag:
            self.board[row, column] = reader.FLAG
        elif not self._mine_mask[row, column]:
            reveal_tile(self.board, self._counts, row, column)

        if not is_flag and self._mine_mask[row, column]:
            self.board[row, column] = reader.EXPLODED_MINE
            return self._finish(
                "lost", f"Mine revealed at {(row, column)} after {source} move.",
            )

        if self._completed():
            return self._finish("completed")
        return None


def replay_game(board, mine_mask, model):
    """Play one position using exactly the same move policy as tree_ai.py."""
    session = ReplaySession(
        board, mine_mask,
        lambda visible, total: tree_solver.choose_move(visible, model, total),
    )
    while session.result is None:
        session.step()
    return session.result


def evaluate_snapshots(paths, model):
    """Attempt each file once; invalid snapshots stay in the total as errors."""
    for path in paths:
        try:
            board, mine_mask = load_snapshot(path)
            result = replay_game(board, mine_mask, model)
        except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
            result = ReplayResult("error", detail=str(error))
        yield path, result


def resolve_snapshot_path(game, directory):
    """Resolve an explicit path, or a snapshot filename/ID under directory."""
    game = game.expanduser()
    candidates = [game, directory / game]
    if not game.suffix:
        candidates.extend(path.with_suffix(".npz") for path in list(candidates))
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"Snapshot not found: {game}. Supply a .npz path or a game ID in {directory}."
    )


def positive_delay(value):
    delay = int(value)
    if delay <= 0:
        raise argparse.ArgumentTypeError("Playback delay must be a positive number of milliseconds.")
    return delay


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--snapshots", type=Path, default=SNAPSHOT_DIRECTORY,
        help="Directory of saved .npz games (default: snapshots/ next to this script).",
    )
    parser.add_argument(
        "--model", type=Path, default=tree_solver.MODEL_PATH,
        help="Trained decision-tree file (default: minesweeper_tree.joblib).",
    )
    parser.add_argument(
        "--game", type=Path, metavar="SNAPSHOT",
        help="Play one .npz path, filename, or snapshot ID from an all-UNKNOWN board in two windows.",
    )
    parser.add_argument(
        "--delay", type=positive_delay, default=250, metavar="MS",
        help="Milliseconds between demo moves (default: 250; used with --game).",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="With --game, resume the saved revealed/flagged position instead of starting over.",
    )
    parser.add_argument(
        "--opening", type=int, nargs=2, default=(0, 0), metavar=("ROW", "COLUMN"),
        help="Shared first click on an all-UNKNOWN board, zero-based (default: 0 0).",
    )
    parser.add_argument(
        "--baseline", choices=("auto", "current", "d29e37c"), default="auto",
        help="Left solver: auto pins a300b1eb... to historical ai.py; current uses certain rules; "
             "d29e37c uses the earlier rules-only AI (demo only).",
    )
    args = parser.parse_args(argv)
    if args.game is None and (
        args.resume or args.baseline != "auto" or tuple(args.opening) != (0, 0)
    ):
        parser.error("--resume, --opening, and --baseline are demo options; use them with --game.")
    selected = None
    paths = []
    if args.game is not None:
        try:
            selected_path = resolve_snapshot_path(args.game, args.snapshots)
            saved_board, mine_mask = load_snapshot(selected_path)
            row, column = args.opening
            if not (0 <= row < saved_board.shape[0] and 0 <= column < saved_board.shape[1]):
                parser.error(f"Opening {(row, column)} is outside the {saved_board.shape} board.")
            selected = (selected_path, saved_board, mine_mask)
        except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
            parser.error(f"Could not load selected game: {error}")
    else:
        if not args.snapshots.is_dir():
            parser.error(f"Snapshot directory not found: {args.snapshots}")
        paths = sorted(args.snapshots.glob("*.npz"))
        if not paths:
            parser.error(f"No snapshots found in {args.snapshots}.")

    try:
        model = tree_solver.load_model(args.model)
    except FileNotFoundError:
        parser.error(f"Trained model not found: {args.model}. Run python train_tree.py first, or use --model.")
    except (OSError, ValueError, ImportError, EOFError, UnpicklingError) as error:
        parser.error(f"Could not load trained model: {error}")

    if selected is not None:
        from tkinter import TclError

        from replay_demo import show_demo

        path, saved_board, mine_mask = selected
        board = saved_board if args.resume else np.full_like(saved_board, reader.UNKNOWN)
        rule_policy, rule_label = select_demo_baseline(path.stem, args.baseline)

        def make_sessions():
            return (
                ReplaySession(
                    board, mine_mask, with_opening(rule_policy, args.opening), label=rule_label,
                ),
                ReplaySession(
                    board, mine_mask,
                    with_opening(
                        lambda visible, total: tree_solver.choose_move(visible, model, total),
                        args.opening,
                    ),
                    label="Tree agent (rules -> CSP -> tree)",
                ),
            )

        start = "saved revealed/flagged state" if args.resume else (
            f"all UNKNOWN; shared opening {tuple(args.opening)}"
        )
        print(f"Replaying {path.name} from {start}.")
        print(f"Left: {rule_label} | Right: tree agent (rules -> CSP -> tree).")
        try:
            show_demo(make_sessions, path.name, args.delay)
        except TclError as error:
            parser.error(
                f"Could not open replay windows: {error}. A working Tk display is required "
                "for --game; omit --game for headless batch evaluation."
            )
        return None

    outcomes = Counter()
    for index, (path, result) in enumerate(evaluate_snapshots(paths, model), 1):
        outcomes[result.status] += 1
        detail = f" {result.detail}" if result.detail else ""
        print(
            f"[{index}/{len(paths)}] {path.name}: {result.status.upper()} "
            f"({result.moves} moves, {result.csp_moves} CSP guesses, "
            f"{result.tree_moves} tree guesses).{detail}"
        )

    completed = outcomes["completed"]
    total = len(paths)
    print(f"\nStalled games completed: {completed}/{total} ({completed / total:.1%})")
    print(
        f"Lost: {outcomes['lost']} | Still stalled: {outcomes['stalled']} "
        f"| Errors: {outcomes['error']}"
    )
    return outcomes


if __name__ == "__main__":
    main()
