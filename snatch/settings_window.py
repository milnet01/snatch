"""The Settings window: everything chosen once and rarely changed.

Every control acts at once on the app's own variables, so there is nothing to
apply. Done, Escape and the close button all save config.json.
"""

import os
import tkinter as tk
from tkinter import ttk

from . import __version__
from .cookies import BROWSERS
from .downloader import QUEUE_AT_ONCE_CHOICES, SPEED_LIMITS
from .layouts.registry import LAYOUT_NAMES
from .theme import get_theme
from .utils import speed_label
from .widgets import labelled_menu, theme_menu

NO_BROWSER = "No browser"
LABEL_COLUMN_PX = 210
# A long folder name is cut in the middle to this many characters.
MAX_PATH_CHARS = 52


def browser_label(value):
    return NO_BROWSER if value == "none" else value.capitalize()


def shorten_path(path, limit=MAX_PATH_CHARS):
    """`path` with its middle left out if it is longer than `limit`."""
    if len(path) <= limit:
        return path
    keep = (limit - 1) // 2
    return f"{path[:keep]}…{path[-keep:]}"


class SettingsWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Snatch settings")
        self.transient(app.root)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self._body = None
        self._layout_changed = False
        self.rebuild()
        self.done_btn.focus_set()

    def close(self):
        self.app._settings_window = None
        self.app._save_config()
        self.destroy()

    def rebuild(self):
        """Build the contents, again after a change of theme or layout."""
        again = self._body is not None
        if again:
            self._body.destroy()
        self.configure(bg=get_theme().BG)
        self._body = ttk.Frame(self, padding=(28, 20))
        self._body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(self._body, text="Settings",
                  style="Title.TLabel").pack(anchor=tk.W)

        self._build_look()
        self._build_downloads()
        self._build_private_videos()
        self._build_help()

        self.done_btn = ttk.Button(self._body, text="Done", command=self.close,
                                   style="Go.TButton")
        self.done_btn.pack(anchor=tk.E, pady=(18, 0))
        self.refresh()
        if again:
            # Rebuilt from one of the top menus: keep the keyboard there.
            (self.layout_combo if self._layout_changed
             else self.theme_combo).focus_set()
            self._layout_changed = False

    # ── The groups ───────────────────────────────────────────────────

    def _group(self, title):
        ttk.Separator(self._body).pack(fill=tk.X, pady=(14, 10))
        ttk.Label(self._body, text=title,
                  style="Heading.TLabel").pack(anchor=tk.W, pady=(0, 6))
        grid = ttk.Frame(self._body)
        grid.pack(fill=tk.X)
        grid.columnconfigure(0, minsize=LABEL_COLUMN_PX)
        return grid

    @staticmethod
    def _row(grid, label):
        """A labelled row; returns the frame its controls go in."""
        row = grid.grid_size()[1]
        ttk.Label(grid, text=label, style="Page.TLabel").grid(
            row=row, column=0, sticky=tk.W, pady=4)
        cell = ttk.Frame(grid)
        cell.grid(row=row, column=1, sticky=tk.W, pady=4)
        return cell

    @staticmethod
    def _hint(cell, text):
        ttk.Label(cell, text=text, style="Dim.TLabel").pack(
            side=tk.LEFT, padx=(12, 0))

    @staticmethod
    def _menu(cell, *args, **options):
        combo = labelled_menu(cell, *args, **options)
        combo.pack(side=tk.LEFT)
        return combo

    def _button(self, cell, text, command, style="Quiet.TButton"):
        button = ttk.Button(cell, text=text, command=command, style=style)
        button.pack(side=tk.LEFT, padx=(12, 0))
        return button

    def _build_look(self):
        app = self.app
        grid = self._group("Look")
        self._layout_name = tk.StringVar(value=app.layout_name)
        self.layout_combo = self._menu(
            self._row(grid, "Layout"), self._layout_name, list(LAYOUT_NAMES),
            20, LAYOUT_NAMES.get,
            on_change=self._change_layout)
        self.theme_combo = theme_menu(self._row(grid, "Theme"), app,
                                      self._change_theme, width=14,
                                      font=("Helvetica", 11))
        self.theme_combo.pack(side=tk.LEFT)

    def _build_downloads(self):
        app = self.app
        grid = self._group("Downloads")
        cell = self._row(grid, "Save to")
        self._save_path = ttk.Label(cell, style="Page.TLabel")
        self._save_path.pack(side=tk.LEFT)
        self._button(cell, "Change", self._change_folder)

        cell = self._row(grid, "Videos at once")
        self._menu(cell, app.queue_at_once_var, QUEUE_AT_ONCE_CHOICES, 4)
        self._hint(cell, "For the queue. Always 1 with a speed limit or a "
                         "cookies file.")

        cell = self._row(grid, "Speed limit")
        self._menu(cell, app.speed_limit_var, SPEED_LIMITS, 10, speed_label)

        cell = self._row(grid, "Pieces of a video at once")
        self._menu(cell, app.fragments_var, app.FRAGMENT_CHOICES, 4)
        self._hint(cell, "More can help on a slow connection. 1 with a speed "
                         "limit or several videos.")

    def _build_private_videos(self):
        grid = self._group("Private videos")
        cell = self._row(grid, "Use the sign-in from")
        self._browser = self._menu(cell, self.app.browser_var, BROWSERS, 12,
                                   browser_label,
                                   on_change=self._browser_changed)
        self._hint(cell, "For age-restricted or members-only videos.")

        cell = self._row(grid, "Or a cookies file")
        self._cookies_file = ttk.Label(cell, style="Page.TLabel")
        self._cookies_file.pack(side=tk.LEFT)
        self._button(cell, "Choose file", self._choose_cookies)
        self._forget_btn = self._button(cell, "Stop using it",
                                        self._forget_cookies)

    def _build_help(self):
        app = self.app
        grid = self._group("Help")
        cell = self._row(grid, f"Snatch {__version__}")
        ttk.Button(cell, text="Show the log", style="Link.TButton",
                   command=app._show_log_location).pack(side=tk.LEFT)
        donate = self._button(cell, "Donate",
                              lambda: app._show_donate_menu(donate),
                              "Link.TButton")

        cell = self._row(grid, "Keep a log")
        self._log_box = ttk.Checkbutton(
            cell, text="Record what Snatch does", variable=app.log_var,
            command=app._toggle_log, style="Option.TCheckbutton")
        self._log_box.pack(side=tk.LEFT)
        self._hint(cell, "For looking into a problem. It lists the links "
                         "you use.")

        cell = self._row(grid, "yt-dlp, the downloader")
        ttk.Label(cell, textvariable=app.version_var,
                  style="Page.TLabel").pack(side=tk.LEFT)
        self._ytdlp_btn = self._button(cell, "", app.update_ytdlp)

    # ── What the controls do ─────────────────────────────────────────

    def refresh(self):
        """Show what the app holds now."""
        app = self.app
        self._save_path.config(text=shorten_path(app.save_path_var.get()))
        cookies = app.cookies_file_var.get().strip()
        self._cookies_file.config(text=os.path.basename(cookies)
                                  or "None chosen")
        self._forget_btn.state(["!disabled" if cookies else "disabled"])
        self._ytdlp_btn.config(text=app.ytdlp_update_btn.cget("text"),
                               state=str(app.ytdlp_update_btn.cget("state")))

    def _change_theme(self):
        # First, as the menu is built again. The other menus here clear theirs.
        self.theme_combo.selection_clear()
        self.app._change_theme()

    def _change_layout(self):
        self._layout_changed = True
        self.app.change_layout(self._layout_name.get())

    # The browse methods refresh this window themselves, once a path is chosen.
    def _change_folder(self):
        self.app.browse_folder()

    def _browser_changed(self):
        self.app._on_browser_changed()
        self.refresh()

    def _choose_cookies(self):
        self.app.browse_cookies_file()

    def _forget_cookies(self):
        self.app.cookies_file_var.set("")
        self.refresh()
