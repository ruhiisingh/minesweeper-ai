"""Run two original Minesweeper game instances restored from one full snapshot."""

import tkinter as tk
import tkinter.font as tkfont
from time import monotonic

import minesweeper as ms
import reader

_PADDING = 6


class SnapshotMinesweeper(ms.Minesweeper):
    """The original GUI/gameplay, with saved state and nonmodal replay endings."""

    def __init__(self, parent, board, mine_mask):
        self._saved_board = board.copy()
        self.outcome = None
        super().__init__(parent, mine_mask=mine_mask)

    def setup(self):
        super().setup()
        self.outcome = None
        for row in range(self.rows):
            for column in range(self.columns):
                tile = self.tiles[row][column]
                value = int(self._saved_board[row, column])
                if value == reader.FLAG:
                    tile["state"] = ms.STATE_FLAGGED
                    tile["button"].config(image=self.images["flag"])
                    self.flagCount += 1
                    self.correctFlagCount += int(tile["isMine"])
                elif value != reader.UNKNOWN:
                    tile["state"] = ms.STATE_CLICKED
                    self.clickedCount += 1
                    count = tile["mines"]
                    image = self.images["numbers"][count - 1] if count else self.images["clicked"]
                    tile["button"].config(image=image)
                # Only the scheduled solvers may change a replay's board.
                tile["button"].unbind(ms.BTN_CLICK)
                tile["button"].unbind(ms.BTN_FLAG)

    def gameOver(self, won):
        self.outcome = bool(won)
        self.show_mines()

    def updateTimer(self):
        """The shared replay controller drives the original timer label."""


class _SessionView:
    def __init__(self, window, heading, session, toggle_pause, step, restart):
        self.window = window
        self._elapsed = 0.0
        self._running_since = None
        self.frame = tk.Frame(window)
        self.frame.pack(fill="both", expand=True)
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(0, weight=1)

        # This canvas is only a viewport: the original game creates and manages
        # every tile, image, binding, and counter inside its own packed frame.
        self.viewport = tk.Canvas(self.frame, width=1, height=1, highlightthickness=0)
        self.viewport.grid(row=0, column=0, sticky="nsew")
        self.vscroll = tk.Scrollbar(self.frame, orient="vertical", command=self.viewport.yview)
        self.vscroll.grid(row=0, column=1, sticky="ns")
        self.hscroll = tk.Scrollbar(self.frame, orient="horizontal", command=self.viewport.xview)
        self.hscroll.grid(row=1, column=0, sticky="ew")
        self.viewport.configure(xscrollcommand=self.hscroll.set, yscrollcommand=self.vscroll.set)
        self.game_host = tk.Frame(self.viewport)
        self.viewport.create_window(0, 0, window=self.game_host, anchor="nw")
        self.game_host.bind("<Configure>", self._update_scrollregion)
        self._bind_session(session)

        footer = tk.Frame(self.frame)
        footer.grid(row=2, column=0, columnspan=2, sticky="ew", padx=_PADDING, pady=_PADDING)
        footer.columnconfigure(0, weight=1)
        self.heading = tk.Label(footer, text=heading, anchor="w", justify="left", width=1)
        self.heading.grid(row=0, column=0, sticky="ew", pady=(0, 2))
        self.status = tk.Label(footer, anchor="w", justify="left", width=1)
        self.counters = tk.Label(footer, anchor="w", justify="left", width=1)
        self.last_action = tk.Label(footer, anchor="w", justify="left", width=1)
        self.detail = tk.Label(footer, anchor="nw", justify="left", width=1)
        for row, label in enumerate(
            (self.status, self.counters, self.last_action, self.detail), start=1
        ):
            label.grid(row=row, column=0, sticky="ew", pady=(0, 2))
        line_height = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        footer.rowconfigure(3, minsize=2 * line_height + 4)
        footer.rowconfigure(4, minsize=2 * line_height + 4)
        self._default_foreground = str(self.status.cget("foreground"))

        controls = tk.Frame(footer)
        controls.grid(row=5, column=0, sticky="ew", pady=(4, 0))
        for column in range(3):
            controls.columnconfigure(column, weight=1, uniform="controls")
        self.pause_button = tk.Button(controls, text="Pause", command=toggle_pause)
        self.step_button = tk.Button(controls, text="Step", command=step)
        self.restart_button = tk.Button(controls, text="Restart", command=restart)
        for column, button in enumerate(
            (self.pause_button, self.step_button, self.restart_button)
        ):
            button.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 6, 0))

    def _bind_session(self, session):
        self.session = session
        self.game = session.bind_game(SnapshotMinesweeper, self.game_host)
        self.labels = self.game.labels
        self.images = self.game.images
        self.tiles = self.game.tiles

    def replace_session(self, session):
        self.game.frame.destroy()
        self._bind_session(session)
        self.reset_clock()
        self.viewport.xview_moveto(0)
        self.viewport.yview_moveto(0)
        self.draw_board()
        self._update_scrollregion()

    def _update_scrollregion(self, event=None):
        bounds = self.viewport.bbox("all")
        if bounds is not None:
            self.viewport.configure(scrollregion=bounds)

    def set_text_width(self, width):
        for label in (
            self.heading, self.status, self.counters, self.last_action, self.detail
        ):
            label.configure(wraplength=width)

    def refresh_status(self, paused, finished):
        session = self.session
        result = session.result
        state = result.status.capitalize() if result is not None else (
            "Paused" if paused else "Playing"
        )
        color = {
            "completed": "#247039", "lost": "#b53232", "error": "#b53232",
            "stalled": "#86530b",
        }.get(result.status if result is not None else "", self._default_foreground)
        self.status.configure(text=f"Status: {state}", foreground=color)
        self.game.refreshLabels()
        self.update_clock(paused)
        self.counters.configure(
            text=f"Moves: {session.moves}   CSP: {session.csp_moves}   Tree: {session.tree_moves}"
        )
        if session.last_move is None:
            action = "Last action: none (initial position)"
        else:
            source, row, column = session.last_move
            action = f"Last action: {source.replace('_', ' ')} at ({row}, {column})"
        self.last_action.configure(text=action)
        self.detail.configure(text=(
            result.detail if result is not None and result.detail else
            "Orange outline: last action. Coordinates are zero-based (row, column)."
        ))
        self.pause_button.configure(
            text="Resume" if paused else "Pause", state="disabled" if finished else "normal",
        )
        self.step_button.configure(state="disabled" if finished else "normal")

    def update_clock(self, paused):
        now = monotonic()
        if self._running_since is not None:
            self._elapsed += now - self._running_since
        self._running_since = now if not paused and self.session.result is None else None
        seconds = int(self._elapsed)
        self.labels["time"].configure(
            text=f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"
        )

    def reset_clock(self):
        self._elapsed = 0.0
        self._running_since = None
        self.labels["time"].configure(text="00:00:00")

    def draw_board(self, event=None):
        # Gameplay already updated the original buttons; don't repaint images or
        # hide the original game's end-of-game mine/wrong-flag display.
        last_tile = self.session.last_move[1:] if self.session.last_move is not None else None
        background = self.game.frame.cget("background")
        for row, tiles in self.game.tiles.items():
            for column, tile in tiles.items():
                highlight = "#f29b18" if (row, column) == last_tile else background
                tile["button"].configure(highlightbackground=highlight, highlightcolor=highlight)


class _ReplayDemo:
    def __init__(self, make_sessions, snapshot_name, delay_ms):
        self.make_sessions = make_sessions
        self.delay_ms = max(1, int(delay_ms))
        self.paused = False
        self.closed = False
        self._after_id = None
        self._clock_after_id = None
        rule_session, tree_session = make_sessions()
        self.root = tk.Tk()
        self.root.withdraw()
        tree_window = tk.Toplevel(self.root)
        tree_window.withdraw()
        headings = (
            rule_session.label or "Rule-only solver",
            tree_session.label or "Tree agent (rules -> CSP -> tree)",
        )
        self.views = []
        for window, heading, session in zip(
            (self.root, tree_window), headings, (rule_session, tree_session)
        ):
            window.title(f"Minesweeper - {heading} - {snapshot_name}")
            window.protocol("WM_DELETE_WINDOW", self.close)
            self.views.append(_SessionView(
                window, heading, session, self.toggle_pause, self.step, self.restart,
            ))
        self._refresh_status()
        self._fit_windows()
        for view in self.views:
            view.window.deiconify()
        self.root.update_idletasks()
        self._schedule_tick()
        self._update_clocks()

    def _fit_windows(self):
        self.root.update_idletasks()
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        margin, gap = 16, 24
        # Window managers may override placement; scroll the original game rather
        # than resize its buttons when a client area is smaller than its board.
        border_width, title_height = 16, 48
        width_limit = max(1, (screen_width - 2 * margin - gap) // 2 - border_width)
        height_limit = max(1, screen_height - 2 * margin - title_height)
        game_width = max(view.game.frame.winfo_reqwidth() for view in self.views)
        game_height = max(view.game.frame.winfo_reqheight() for view in self.views)
        scrollbar_width = max(view.vscroll.winfo_reqwidth() for view in self.views)
        width = min(width_limit, max(360, game_width + scrollbar_width))
        for view in self.views:
            view.set_text_width(max(1, width - 2 * _PADDING))
        self.root.update_idletasks()
        chrome = max(
            view.window.winfo_reqheight() - view.viewport.winfo_reqheight()
            for view in self.views
        )
        height = min(height_limit, chrome + game_height)
        left = max(margin, (screen_width - 2 * (width + border_width) - gap) // 2)
        top = max(margin, (screen_height - height - title_height) // 2)
        for index, view in enumerate(self.views):
            view.viewport.configure(
                width=max(1, width - scrollbar_width), height=max(1, height - chrome),
            )
            view.window.geometry(
                f"{width}x{height}+{left + index * (width + border_width + gap)}+{top}"
            )
            view.window.minsize(min(width, 320), min(height, chrome + 80))

    def _finished(self):
        return all(view.session.result is not None for view in self.views)

    def _refresh_status(self):
        finished = self._finished()
        for view in self.views:
            view.refresh_status(self.paused, finished)

    def _update_clocks(self):
        if self.closed:
            return
        for view in self.views:
            view.update_clock(self.paused)
        self._clock_after_id = self.root.after(100, self._update_clocks)

    def _cancel_tick(self):
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None

    def _schedule_tick(self):
        if not self.closed and not self.paused and not self._finished() and self._after_id is None:
            self._after_id = self.root.after(self.delay_ms, self._tick)

    def _tick(self):
        self._after_id = None
        if self.closed or self.paused:
            return
        self._advance()
        self._schedule_tick()

    def _advance(self):
        for view in self.views:
            if view.session.result is None:
                view.session.step()
                view.draw_board()
        self._refresh_status()

    def toggle_pause(self):
        if self.closed or self._finished():
            return
        self.paused = not self.paused
        if self.paused:
            self._cancel_tick()
        self._refresh_status()
        self._schedule_tick()

    def step(self):
        if self.closed:
            return
        self.paused = True
        self._cancel_tick()
        self._advance()

    def restart(self):
        if self.closed:
            return
        self._cancel_tick()
        self.paused = False
        for view, session in zip(self.views, self.make_sessions()):
            view.replace_session(session)
        self._refresh_status()
        self._schedule_tick()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self._cancel_tick()
        if self._clock_after_id is not None:
            self.root.after_cancel(self._clock_after_id)
            self._clock_after_id = None
        self.root.destroy()


def show_demo(make_sessions, snapshot_name, delay_ms=250):
    """Restore fresh replay sessions into two independent original game GUIs.

    ``make_sessions()`` returns labeled baseline and tree-agent ReplaySessions.
    Each is bound to a SnapshotMinesweeper with its full mine mask and chosen
    initial visible state (all UNKNOWN by default, or the saved position on resume).
    Only reader.readBoard() is passed to either move policy. Restart restores both
    complete game instances. Display errors propagate to the CLI.
    """
    demo = _ReplayDemo(make_sessions, snapshot_name, delay_ms)
    try:
        demo.root.mainloop()
    finally:
        demo.close()
