"""The "One step at a time" layout: paste a link, choose, download.

The Download page shows one step's controls at a time: the link first, and
the choices once the video is found. A strip along the bottom follows the
downloads whichever page is open. Options set once live in Settings.
"""

import tkinter as tk
from tkinter import ttk

from .plain import BODY, FROM_LIST, FoldOut, PlainLayout
from ..quality import (ANYWHERE, BEST, CHOICES, GENERAL_TEXT, SOUND, TITLES,
                       describe, not_offered_text, without_heights)
from ..theme import get_theme
from ..widgets import ScrollableFrame

# Lines longer than this are hard to follow on a wide window.
MAX_COLUMN_PX = 980
SIDE_MARGIN_PX = 32
QUEUE_ROWS_SHOWN = 5


class ChoiceRow(tk.Frame):
    """One quality choice: a large box that can be clicked anywhere."""

    def __init__(self, parent, title, variable, value, command):
        super().__init__(parent, highlightthickness=2)
        self._variable, self._value, self._command = variable, value, command
        self._radio = ttk.Radiobutton(self, text="", variable=variable,
                                      value=value, command=command)
        self._title = tk.Label(self, text=title, width=15, anchor=tk.W,
                               font=("Helvetica", 12, "bold"))
        self._text = tk.Label(self, anchor=tk.W, font=BODY)
        self._size = tk.Label(self, anchor=tk.E, font=BODY)
        self._radio.pack(side=tk.LEFT, padx=(14, 10), pady=9)
        self._title.pack(side=tk.LEFT)
        self._size.pack(side=tk.RIGHT, padx=(10, 16))
        self._text.pack(side=tk.LEFT, fill=tk.X, expand=True)
        for widget in (self, self._title, self._text, self._size):
            widget.bind("<Button-1>", self._clicked)
        self.available = True
        self.redraw()

    def _clicked(self, _event):
        if self.available:
            self._variable.set(self._value)
            self._radio.focus_set()
            self._command()

    def show(self, text, size="", available=True):
        self.available = available
        self._text.config(text=text)
        self._size.config(text=size)
        self._radio.state(["!disabled" if available else "disabled"])
        self.redraw()

    def redraw(self):
        """Match the colours to whether this is the chosen row."""
        theme = get_theme()
        chosen = self._variable.get() == self._value
        ground = theme.BG_LIGHT if chosen else theme.BG
        edge = theme.ACCENT if chosen else theme.BORDER
        self.config(bg=ground, highlightbackground=edge, highlightcolor=edge)
        self._radio.config(style="ChoiceOn.TRadiobutton" if chosen
                           else "Choice.TRadiobutton")
        ink = theme.FG if self.available else theme.FG_DIM
        self._title.config(bg=ground, fg=ink)
        self._text.config(bg=ground, fg=theme.FG if chosen else theme.FG_DIM)
        self._size.config(bg=ground, fg=ink)


class OneStepLayout(PlainLayout):

    # ── The window ───────────────────────────────────────────────────

    def build(self, parent):
        app = self.app
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)

        self._header = ttk.Frame(parent, padding=(SIDE_MARGIN_PX, 10))
        self._header.grid(row=0, column=0, sticky=tk.EW)
        self._build_header(self._header)
        self._header_line = ttk.Separator(parent)
        self._header_line.grid(row=1, column=0, sticky=tk.EW)

        # Made before the pages: loading the queue and history writes to it.
        self._footer = ttk.Frame(parent, style="Footer.TFrame",
                                 padding=(SIDE_MARGIN_PX, 8))
        self._footer.grid(row=4, column=0, sticky=tk.EW)
        self._build_footer(self._footer)

        pages = ttk.Frame(parent)
        pages.grid(row=2, column=0, sticky=tk.NSEW)
        self._build_notebook(pages, SIDE_MARGIN_PX)
        self._build_disclaimer(parent, app.DISCLAIMER_WRAP_PX).grid(
            row=3, column=0, pady=6)

    def _build_header(self, parent):
        ttk.Label(parent, text="Snatch", style="Title.TLabel").pack(
            side=tk.LEFT, padx=(0, 24))
        self._build_nav(parent, side=tk.LEFT, padx=(0, 4))
        ttk.Button(parent, text="Settings", style="Quiet.TButton",
                   command=self.app.open_settings).pack(side=tk.RIGHT)
        slot = ttk.Frame(parent)
        slot.pack(side=tk.RIGHT)
        self._build_update_buttons(slot)

    def _build_footer(self, parent):
        app = self.app
        top = ttk.Frame(parent, style="Footer.TFrame")
        top.pack(fill=tk.X)
        app.queue_status_label = ttk.Label(top)  # the button below says it
        self._queue_btn = ttk.Button(top, style="Quiet.TButton",
                                     command=self._toggle_queue)
        self._queue_btn.pack(side=tk.RIGHT, padx=(10, 0))
        slot = ttk.Frame(top, style="Footer.TFrame")
        slot.pack(side=tk.RIGHT)
        self._build_open_folder(slot)
        self._build_status(top, "Footer.TLabel").pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        self._build_running(parent)

        self._queue_panel = ttk.Frame(parent, style="Footer.TFrame")
        buttons = ttk.Frame(self._queue_panel, style="Footer.TFrame")
        buttons.pack(fill=tk.X, pady=(8, 6))
        ttk.Button(buttons, text="Download queue", command=app._process_queue,
                   style="Quiet.TButton").pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(buttons, text="Clear queue", command=app._clear_queue,
                   style="Quiet.TButton").pack(side=tk.LEFT)
        self.build_queue_list(self._queue_panel)
        app.queue_tree.config(height=QUEUE_ROWS_SHOWN)
        app.queue_tree.heading("url", text="Video")
        app.queue_tree.column("num", width=40, stretch=False)
        app.queue_tree.column("status", width=130, stretch=False)
        self._queue_open = False
        self.queue_changed()

    def _toggle_queue(self, show=None):
        self._queue_open = not self._queue_open if show is None else show
        if self._queue_open:
            self._queue_panel.pack(side=tk.BOTTOM, fill=tk.X)
        else:
            self._queue_panel.pack_forget()
        self.queue_changed()

    def queue_changed(self):
        waiting = sum(entry["status"] == "Pending"
                      for entry in self.app.download_queue)
        verb = "Hide" if self._queue_open else "Show"
        self._queue_btn.config(text=f"{waiting} waiting. {verb} queue"
                               if waiting else f"{verb} queue")

    # ── Download page ────────────────────────────────────────────────

    def build_download_page(self, parent):
        scroller = ScrollableFrame(
            parent, min_height=lambda: column.winfo_reqheight())
        scroller.pack(fill=tk.BOTH, expand=True)
        column = ttk.Frame(scroller.content, padding=(0, 20))
        column.pack(fill=tk.X, padx=SIDE_MARGIN_PX)

        def fit(event):
            margin = max(SIDE_MARGIN_PX, (event.width - MAX_COLUMN_PX) // 2)
            column.pack_configure(padx=margin)
        scroller.content.bind("<Configure>", fit, add="+")
        # The content's own size is set by the scroller, so a step that shows
        # or hides is seen only here.
        column.bind("<Configure>", scroller._layout)

        self._build_link_line(column)
        found = self._found
        self._build_video(found)
        self._build_playlist(found)
        self._build_choices(found)
        options = self._build_options(found)
        options.pack(fill=tk.X, pady=(14, 0))
        self._build_save_to(options)
        self._build_actions(found).pack(fill=tk.X, pady=(18, 0))
        self._show_prompt()

    def _build_choices(self, parent):
        app = self.app
        self._heading = ttk.Label(parent, text="What do you want to save?",
                                  style="Heading.TLabel")
        self._heading.pack(anchor=tk.W)
        self._choice = tk.StringVar(value=app.quality)
        self._rows = {}
        for choice in CHOICES:
            row = ChoiceRow(parent, TITLES[choice], self._choice, choice,
                            lambda choice=choice: self._chosen(choice))
            row.pack(fill=tk.X, pady=(8, 0))
            self._rows[choice] = row

        self._all_formats = FoldOut(parent, "")
        self._all_formats.pack(fill=tk.X, pady=(8, 0))
        self._build_all_formats(self._all_formats.body)
        app.format_tree.config(height=7)

    def _offer_formats(self):
        app = self.app
        for choice, row in self._rows.items():
            offer = describe(choice, app.formats)
            if offer:
                row.show(*offer)
            else:
                row.show(not_offered_text(), available=False)
        # The list may have come with a row marked; the plain choice wins.
        app.format_tree.selection_set(())
        offered = [c for c in (self.search_choice(), BEST, ANYWHERE, SOUND)
                   if c in self._rows and self._rows[c].available]
        self._set_choice(offered[0] if offered else FROM_LIST)
        self._all_formats.set_text(
            f"Choose from all {len(app.formats)} formats")
        self._all_formats.pack(fill=tk.X, pady=(8, 0),
                               after=self._rows[CHOICES[-1]])
        app.download_btn.config(text="Download")

    def _offer_playlist(self):
        for choice, row in self._rows.items():
            row.show(GENERAL_TEXT[choice])
        self._set_choice(self.search_choice())
        self._all_formats.pack_forget()
        self.app.playlist_frame.pack(fill=tk.X, pady=(0, 16),
                                     before=self._heading)

    def search_choice(self):
        # A height remembered from another layout has no row here.
        return without_heights(self.app.quality)

    def _set_choice(self, choice):
        super()._set_choice(choice)
        for row in self._rows.values():
            row.redraw()

    # ── Search page ──────────────────────────────────────────────────

    def build_search_page(self, parent):
        page = ttk.Frame(parent, padding=(SIDE_MARGIN_PX, 18))
        page.pack(fill=tk.BOTH, expand=True)
        page.columnconfigure(0, weight=20, uniform="half")
        page.columnconfigure(1, weight=23, uniform="half")
        page.rowconfigure(2, weight=1)

        line = self._build_search_line(page)
        line.grid(row=0, column=0, columnspan=2, sticky=tk.EW)
        filters = ttk.Frame(page)
        filters.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=14)
        self._build_search_filters(filters)
        results = ttk.Frame(page)
        results.grid(row=2, column=0, sticky=tk.NSEW, padx=(0, 20))
        self._build_results(results)

        right = ttk.Frame(page)
        right.grid(row=2, column=1, sticky=tk.NSEW)
        self._below_player = ttk.Frame(right)
        self._below_player.pack(side=tk.BOTTOM, fill=tk.X)
        self._search_status(self._below_player).pack(anchor=tk.W, pady=(10, 0))
        self._build_search_actions(self._below_player).pack(fill=tk.X,
                                                            pady=(14, 0))
        self.build_player(right)
        self._player_side = right
        self._search_page = page
        self._beside_player = (line, filters, results)

    def fullscreen_changed(self, on):
        """Leave only the player on screen, and put the rest back after."""
        for widget in (self._header, self._header_line, self._footer,
                       self._disclaimer, *self._beside_player):
            widget.grid_remove() if on else widget.grid()
        if on:
            self._below_player.pack_forget()
        else:
            # Before the player, or a small window would cut it off.
            self._below_player.pack(side=tk.BOTTOM, fill=tk.X,
                                    before=self._player_side.pack_slaves()[0])
        page = self._search_page
        page.columnconfigure(0, weight=0 if on else 20,
                             uniform="" if on else "half")
        page.columnconfigure(1, uniform="" if on else "half")
