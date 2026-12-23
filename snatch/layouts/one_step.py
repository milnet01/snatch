"""The "One step at a time" layout: paste a link, choose, download.

The Download page shows one step's controls at a time: the link first, and
the choices once the video is found. A strip along the bottom follows the
downloads whichever page is open. Options set once live in Settings.
"""

import threading
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .base import Layout
from ..downloader import HAS_PIL, DownloaderMixin
from ..logging_setup import get_logger
from ..platform_utils import find_mpv
from ..quality import (ANYWHERE, BEST, CHOICES, GENERAL_TEXT, SOUND, TITLES,
                       describe, not_offered_text)
from ..tabs.search import (DURATION_CHOICES, RESULT_COUNTS, SEARCH_CATEGORIES,
                           SORT_CHOICES, UPLOADED_BUCKETS)
from ..theme import get_theme
from ..widgets import ScrollableFrame, attach_context_menu

log = get_logger(__name__)

BODY = ("Helvetica", 11)
BIG_ENTRY = ("Helvetica", 13)
# Lines longer than this are hard to follow on a wide window.
MAX_COLUMN_PX = 980
SIDE_MARGIN_PX = 32
PICTURE_PX = DownloaderMixin.THUMBNAIL_SIZE
RESULT_PICTURE_PX = (112, 63)
# The one choice that is not a plain one: a row of the full format list.
FROM_LIST = "list"
QUEUE_ROWS_SHOWN = 5
NOTHING_FOUND = "Nothing to download was found."
# Clear space between a result's picture and its words.
PICTURE_GAP_PX = 12
FORMAT_HEADINGS = {"format_id": "Id", "ext": "File type",
                   "resolution": "Quality", "fps": "Frames",
                   "filesize": "Size", "note": "Codec"}


def fit_lines(text, width, measure, max_lines):
    """`text` as lines no wider than `width`; the last ends in … if cut.

    `measure` gives the width of a string, as a tkinter Font's does.
    """
    lines, words = [], text.split()
    while words and len(lines) < max_lines:
        count = 1
        while (count < len(words)
               and measure(" ".join(words[:count + 1])) <= width):
            count += 1
        lines.append(" ".join(words[:count]))
        words = words[count:]
    if lines and (words or measure(lines[-1]) > width):
        last = lines[-1]
        while last and measure(last + "…") > width:
            last = last[:-1]
        lines[-1] = last.rstrip(" ,") + "…"
    return lines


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
        self._text.config(bg=ground, fg=theme.FG_DIM)
        self._size.config(bg=ground, fg=ink)


class FoldOut(ttk.Frame):
    """A line of text that shows or hides the `body` frame below it."""

    def __init__(self, parent, text):
        super().__init__(parent)
        self._text = text
        self._button = ttk.Button(self, command=self.toggle,
                                  style="Link.TButton")
        self._button.pack(anchor=tk.W)
        self.body = ttk.Frame(self)
        self.open = False
        self.set_text(text)

    def set_text(self, text):
        self._text = text
        self._button.config(text=f"{'▾' if self.open else '▸'} {text}")

    def toggle(self):
        self.open = not self.open
        if self.open:
            self.body.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
        else:
            self.body.pack_forget()
        self.set_text(self._text)


class OneStepLayout(Layout):
    PAGE_PADDING = 0
    BUTTON = SMALL_BUTTON = "Quiet.TButton"
    shows_ytdlp_lines = False

    def __init__(self, app=None):
        super().__init__(app)
        # The link being looked up or whose choices show; None at the first step.
        self._found_url = None
        self._url_trace = None
        self._result_images = {}
        self._images_wanted = None  # the search whose pictures are loading

    # ── The window ───────────────────────────────────────────────────

    def build(self, parent):
        app = self.app
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)

        self._header = ttk.Frame(parent, padding=(SIDE_MARGIN_PX, 10))
        self._header.grid(row=0, column=0, sticky=tk.EW)
        self._build_header(self._header)
        ttk.Separator(parent).grid(row=1, column=0, sticky=tk.EW)

        # Made before the pages: loading the queue and history writes to it.
        self._footer = ttk.Frame(parent, style="Footer.TFrame",
                                 padding=(SIDE_MARGIN_PX, 8))
        self._footer.grid(row=4, column=0, sticky=tk.EW)
        self._build_footer(self._footer)

        pages = ttk.Frame(parent)
        pages.grid(row=2, column=0, sticky=tk.NSEW)
        self.build_pages(pages, style="Pages.TNotebook")
        app.notebook.bind("<<NotebookTabChanged>>", self._page_changed)
        for page in (app.media_tab, app.history_tab):
            page.configure(padding=(SIDE_MARGIN_PX, 16))
        self._page_changed()

        self._disclaimer = ttk.Label(
            parent, text=app.DISCLAIMER, style="Version.TLabel",
            wraplength=app.DISCLAIMER_WRAP_PX, justify=tk.CENTER)
        self._disclaimer.grid(row=3, column=0, pady=6)

        self._url_trace = app.url_var.trace_add("write", self._link_edited)

    def close(self):
        if self._url_trace is not None:
            self.app.url_var.trace_remove("write", self._url_trace)
            self._url_trace = None
        self._images_wanted = None
        self._result_images = {}

    def _build_header(self, parent):
        app = self.app
        ttk.Label(parent, text="Snatch", style="Title.TLabel").pack(
            side=tk.LEFT, padx=(0, 24))
        self._nav = []
        for i, title in enumerate(("Download", "Search", "Media info",
                                   "History")):
            button = ttk.Button(parent, text=title, style="Nav.TButton",
                                command=lambda i=i: app._select_tab_at(i))
            button.pack(side=tk.LEFT, padx=(0, 4))
            self._nav.append(button)
        ttk.Button(parent, text="Settings", style="Quiet.TButton",
                   command=app.open_settings).pack(side=tk.RIGHT)
        # In a slot of its own: the app packs the button when a newer Snatch
        # is known, and must not land it among the page names.
        slot = ttk.Frame(parent)
        slot.pack(side=tk.RIGHT)
        app.app_update_btn = ttk.Button(slot, style="Go.TButton",
                                        command=app._on_app_update_click)
        if app.available_app_version:
            app._show_app_update(app.available_app_version,
                                 app.app_update_offer)
        # Never shown: Settings has the button, and copies this one's state.
        app.ytdlp_update_btn = ttk.Button(parent, text="Up to date",
                                          state=tk.DISABLED)

    def _page_changed(self, _event=None):
        shown = self.app._current_tab_position()
        for i, button in enumerate(self._nav):
            button.config(style="NavOn.TButton" if i == shown
                          else "Nav.TButton")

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
        app.open_folder_btn = ttk.Button(slot, text="Open folder",
                                         command=app._open_download_folder,
                                         style="Quiet.TButton")
        app.status_label = ttk.Label(top, textvariable=app.status_var,
                                     style="Footer.TLabel")
        app.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        app.status_label.bind("<Configure>", lambda e: app.status_label.config(
            wraplength=max(e.width - 4, 100)))

        # The second line shows only while something downloads.
        self._running = ttk.Frame(parent, style="Footer.TFrame")
        app.cancel_btn = ttk.Button(self._running, text="Cancel",
                                    command=app.cancel_download,
                                    state=tk.DISABLED, style="Quiet.TButton")
        app.cancel_btn.pack(side=tk.RIGHT, padx=(10, 0))
        self._progress_text = ttk.Label(self._running, width=26, anchor=tk.E,
                                        style="Footer.TLabel")
        self._progress_text.pack(side=tk.RIGHT, padx=(10, 0))
        app.progress_bar = ttk.Progressbar(
            self._running, variable=app.progress_var, maximum=100,
            mode="determinate", style="Footer.Horizontal.TProgressbar")
        app.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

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

    def queue_row_text(self, entry):
        name = entry.get("title") or entry["url"]
        choice = entry.get("choice")
        return f"{name}, {TITLES[choice].lower()}" if choice else name

    def downloads_started(self):
        self._running.pack(fill=tk.X, pady=(8, 0))

    def downloads_ended(self):
        self._progress_text.config(text="")
        self._running.pack_forget()

    def show_progress(self, text):
        self._progress_text.config(text=text)

    # ── Download page ────────────────────────────────────────────────

    def build_download_page(self, parent):
        app = self.app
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

        line = ttk.Frame(column)
        line.pack(fill=tk.X)
        app.url_entry = ttk.Entry(line, textvariable=app.url_var,
                                  font=BIG_ENTRY)
        app.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        app.url_entry.bind("<Return>", lambda e: app.fetch_formats())
        attach_context_menu(app.url_entry)
        for text, command in (("Paste", app.paste_url),
                              ("Find video", app.fetch_formats)):
            ttk.Button(line, text=text, command=command,
                       style="Quiet.TButton").pack(side=tk.LEFT, fill=tk.Y,
                                                   padx=(10, 0))

        self._prompt = ttk.Label(column, style="Dim.TLabel")
        self._found = ttk.Frame(column)
        self._build_video(self._found)
        self._build_playlist(self._found)
        self._build_choices(self._found)
        self._build_extras(self._found)
        self._show_prompt()

    def _build_video(self, parent):
        app, theme = self.app, get_theme()
        video = ttk.Frame(parent)
        video.pack(fill=tk.X, pady=(20, 16))
        frame = tk.Frame(video, width=PICTURE_PX[0], height=PICTURE_PX[1],
                         bg=theme.ENTRY_BG)
        frame.pack_propagate(False)
        frame.pack(side=tk.LEFT, padx=(0, 20))
        app.thumb_label = tk.Label(frame, bg=theme.ENTRY_BG, fg=theme.FG_DIM,
                                   font=BODY)
        app.thumb_label.pack(expand=True)
        app.preview_title_var = tk.StringVar()
        app.preview_uploader_var = tk.StringVar()
        app.preview_duration_var = tk.StringVar()
        words = ttk.Frame(video)
        words.pack(side=tk.LEFT, fill=tk.X, expand=True)
        title = ttk.Label(words, textvariable=app.preview_title_var,
                          style="VideoTitle.TLabel")
        title.pack(fill=tk.X)
        words.bind("<Configure>",
                   lambda e: title.config(wraplength=max(e.width - 4, 100)))
        for variable in (app.preview_uploader_var, app.preview_duration_var):
            ttk.Label(words, textvariable=variable,
                      style="Dim.TLabel").pack(anchor=tk.W, pady=(5, 0))

    def _build_playlist(self, parent):
        app = self.app
        app.playlist_frame = ttk.Frame(parent)
        buttons = ttk.Frame(app.playlist_frame)
        buttons.pack(fill=tk.X, pady=(0, 6))
        for text, command in (("Select all", app._playlist_select_all),
                              ("Select none", app._playlist_deselect_all)):
            ttk.Button(buttons, text=text, command=command,
                       style="Quiet.TButton").pack(side=tk.LEFT, padx=(0, 8))
        self.build_playlist_list(app.playlist_frame)
        app.playlist_tree.heading("select", text="Save")
        for column, width in (("select", 60), ("index", 50),
                              ("duration", 90)):
            app.playlist_tree.column(column, width=width, stretch=False)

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
        body = self._all_formats.body
        filters = ttk.Frame(body)
        filters.pack(fill=tk.X, pady=(0, 6))
        self.build_format_filters(filters, ("Quality", "Kind", "File type"))
        ttk.Checkbutton(filters, text="Add sound to video-only formats",
                        variable=app.merge_audio_var,
                        style="Option.TCheckbutton").pack(side=tk.RIGHT)
        self.build_format_list(body)
        app.format_tree.config(height=7)
        for column, text in FORMAT_HEADINGS.items():
            app.format_tree.heading(column, text=text)
        app.format_tree.bind("<<TreeviewSelect>>", self._format_selected)

    def _build_extras(self, parent):
        app = self.app
        extras = ttk.Frame(parent)
        extras.pack(fill=tk.X, pady=(14, 0))
        for text, variable in (("Save subtitles", app.subtitle_var),
                               ("Cut out sponsor reads",
                                app.sponsorblock_var)):
            ttk.Checkbutton(extras, text=text, variable=variable,
                            style="Option.TCheckbutton").pack(
                                side=tk.LEFT, padx=(0, 24))
        ttk.Button(extras, text="Change", command=app.browse_folder,
                   style="Link.TButton").pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Label(extras, textvariable=app.save_path_var,
                  style="Page.TLabel").pack(side=tk.RIGHT)
        ttk.Label(extras, text="Save to",
                  style="Dim.TLabel").pack(side=tk.RIGHT, padx=(0, 8))

        act = ttk.Frame(parent)
        act.pack(fill=tk.X, pady=(18, 0))
        app.download_btn = ttk.Button(act, text="Download", width=16,
                                      command=self.download,
                                      style="Go.TButton")
        app.download_btn.pack(side=tk.LEFT)
        self._add_btn = ttk.Button(act, text="Add to queue",
                                   command=self.add_to_queue,
                                   style="Quiet.TButton")
        self._add_btn.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))

    # ── Which step is showing ────────────────────────────────────────

    def _show_prompt(self, text="Paste a link to a video or a playlist, then "
                                "press Find video."):
        """Back to the first step."""
        self._found_url = None
        self._found.pack_forget()
        self._prompt.config(text=text)
        self._prompt.pack(anchor=tk.W, pady=(24, 0))

    def _show_found(self):
        self._found_url = self.app.url_var.get().strip()
        self._prompt.pack_forget()
        self._found.pack(fill=tk.X)

    def fetch_started(self):
        self._show_prompt("Finding the video…")
        self._found_url = self.app.url_var.get().strip()

    def fetch_failed(self):
        self._show_prompt()

    def _link_edited(self, *_args):
        """The choices are for one video, so a new link puts them away."""
        if (self._found_url is not None
                and self.app.url_var.get().strip() != self._found_url):
            self.app.abandon_fetch()
            self.app._hide_playlist()
            self.app.status_var.set("Ready")
            self._show_prompt()

    def found_message(self, count):
        return "Video found." if count else NOTHING_FOUND

    def formats_ready(self):
        app = self.app
        if not app.formats:
            self._show_prompt(f"{NOTHING_FOUND} Check the link, or try "
                              "another.")
            return
        for choice, row in self._rows.items():
            offer = describe(choice, app.formats)
            if offer:
                row.show(*offer)
            else:
                row.show(not_offered_text(), available=False)
        # The list may have come with a row marked; the plain choice wins.
        app.format_tree.selection_set(())
        offered = [c for c in (app.quality, BEST, ANYWHERE, SOUND)
                   if self._rows[c].available]
        self._set_choice(offered[0] if offered else FROM_LIST)
        self._all_formats.set_text(
            f"Choose from all {len(app.formats)} formats")
        self._all_formats.pack(fill=tk.X, pady=(8, 0),
                               after=self._rows[CHOICES[-1]])
        app.download_btn.config(text="Download")
        self._add_btn.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
        self._show_found()

    def show_playlist(self):
        app = self.app
        for choice, row in self._rows.items():
            row.show(GENERAL_TEXT[choice])
        self._set_choice(app.quality)
        self._all_formats.pack_forget()
        app.playlist_frame.pack(fill=tk.X, pady=(0, 16), before=self._heading)
        # Every video goes through the queue, so one button says it all.
        app.download_btn.config(text="Download selected")
        self._add_btn.pack_forget()
        self._show_found()

    def hide_playlist(self):
        self.app.playlist_frame.pack_forget()

    # ── Choosing ─────────────────────────────────────────────────────

    def _set_choice(self, choice):
        self._choice.set(choice)
        for row in self._rows.values():
            row.redraw()

    def _chosen(self, choice):
        """The user clicked a plain choice, which is remembered."""
        self.app.quality = choice
        self.app.format_tree.selection_set(())
        self._set_choice(choice)

    def _format_selected(self, _event):
        if self.app.format_tree.selection():
            self._set_choice(FROM_LIST)

    def _plain_choice(self):
        choice = self._choice.get()
        return choice if choice in CHOICES else None

    def download(self):
        app = self.app
        if app.playlist_entries:
            app._download_playlist_selected(self._plain_choice(), start=True)
        elif self._found_url is None or not app.formats:
            # Nothing to choose from yet: the first step comes first.
            app.fetch_formats()
        elif self._plain_choice():
            app.download_choice(self._plain_choice())
        else:
            app.download_selected()

    def add_to_queue(self):
        app = self.app
        found = self._found_url is not None and app.formats
        choice = self._plain_choice()
        if choice is None:
            app.remember_selected_format()
        app._add_to_queue(choice, app.video_title if found else None)

    # ── Search page ──────────────────────────────────────────────────

    def build_search_page(self, parent):
        app = self.app
        page = ttk.Frame(parent, padding=(SIDE_MARGIN_PX, 18))
        page.pack(fill=tk.BOTH, expand=True)
        page.columnconfigure(0, weight=20, uniform="half")
        page.columnconfigure(1, weight=23, uniform="half")
        page.rowconfigure(2, weight=1)

        line = ttk.Frame(page)
        line.grid(row=0, column=0, columnspan=2, sticky=tk.EW)
        self.make_search_variables()
        app.search_entry = ttk.Entry(line, textvariable=app.search_var,
                                     font=BIG_ENTRY)
        app.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        ttk.Button(line, text="Search YouTube", command=app._perform_search,
                   style="Quiet.TButton").pack(side=tk.LEFT, fill=tk.Y,
                                               padx=(10, 0))
        ttk.Button(line, text="Clear", command=app._clear_search,
                   style="Quiet.TButton").pack(side=tk.LEFT, fill=tk.Y,
                                               padx=(10, 0))

        filters = ttk.Frame(page)
        filters.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=14)
        self._build_search_filters(filters)

        results = ttk.Frame(page)
        results.grid(row=2, column=0, sticky=tk.NSEW, padx=(0, 20))
        self.build_results_list(results)
        # One column with the picture and two lines of text. The others stay
        # as hidden columns, where the logic keeps the upload date.
        app.search_tree.config(show="tree", displaycolumns=(),
                               style="Results.Treeview")
        app.search_tree.bind("<Configure>", self._results_resized)
        self._results_width = 0
        # Holds a picture's place, so the words do not jump when it arrives.
        self._no_picture = tk.PhotoImage(
            width=RESULT_PICTURE_PX[0] + PICTURE_GAP_PX,
            height=RESULT_PICTURE_PX[1])

        right = ttk.Frame(page)
        right.grid(row=2, column=1, sticky=tk.NSEW)
        act = ttk.Frame(right)
        act.pack(side=tk.BOTTOM, fill=tk.X, pady=(14, 0))
        ttk.Button(act, text="Choose quality", style="Go.TButton",
                   command=app._load_search_to_download).pack(side=tk.LEFT)
        ttk.Button(act, text="Add to queue", style="Quiet.TButton",
                   command=lambda: app._queue_search_result(app.quality)
                   ).pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
        # The player's own Play starts the chosen result, except where it is
        # out of use: with no mpv, or on Windows (see build_player).
        if not find_mpv() or not app._ipc_supported():
            ttk.Button(act, text="Play" if find_mpv() else "Open in browser",
                       style="Quiet.TButton", command=app._play_search_result
                       ).pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
        status = ttk.Label(right, textvariable=app.search_status_var,
                           style="Dim.TLabel")
        status.pack(side=tk.BOTTOM, anchor=tk.W, pady=(10, 0))
        self.build_player(right)
        for entry in (app.search_entry, app.search_channel_entry):
            entry.bind("<Return>", lambda e: app._perform_search())
            attach_context_menu(entry)
        self._not_player = (line, filters, results, act, status)

    def _build_search_filters(self, parent):
        app = self.app

        def menu(frame, label, variable, values, width):
            ttk.Label(frame, text=label, style="Page.TLabel").pack(
                side=tk.LEFT, padx=(0, 6))
            ttk.Combobox(frame, textvariable=variable, values=values,
                         state="readonly", width=width, font=BODY).pack(
                             side=tk.LEFT, padx=(0, 20))


        first = ttk.Frame(parent)
        first.pack(fill=tk.X)
        menu(first, "Length", app.search_duration_var, DURATION_CHOICES, 17)
        menu(first, "Uploaded", app.search_uploaded_var,
             list(UPLOADED_BUCKETS), 11)
        ttk.Label(first, text="Channel", style="Page.TLabel").pack(
            side=tk.LEFT, padx=(0, 6))
        app.search_channel_entry = ttk.Entry(
            first, textvariable=app.search_channel_var, font=BODY, width=20)
        app.search_channel_entry.pack(side=tk.LEFT)
        more = FoldOut(parent, "More filters")
        more.pack(fill=tk.X, pady=(6, 0))
        menu(more.body, "Kind", app.search_category_var, SEARCH_CATEGORIES, 12)
        menu(more.body, "Order", app.search_sort_var, SORT_CHOICES, 12)
        menu(more.body, "Results", app.search_count_var, RESULT_COUNTS, 4)

    def fullscreen_changed(self, on):
        """Leave only the player on screen, and put the rest back after."""
        outer = (self._header, self._footer, self._disclaimer)
        for widget in outer + self._not_player[:3]:
            widget.grid_remove() if on else widget.grid()
        page = self._not_player[0].master
        page.columnconfigure(0, weight=0 if on else 20,
                             uniform="" if on else "half")
        page.columnconfigure(1, uniform="" if on else "half")

    # ── Search results ───────────────────────────────────────────────

    def results_shown(self):
        # Before the rows are drawn: letting go of a picture blanks its row.
        self._result_images = {}
        for i in range(len(self.app.search_results)):
            self._draw_result(str(i + 1))
        self._load_pictures()

    def result_dated(self, iid):
        self._draw_result(iid)

    def _results_resized(self, event):
        if event.width != self._results_width:
            self._results_width = event.width
            for iid in self.app.search_tree.get_children():
                self._draw_result(iid)

    def _draw_result(self, iid):
        """The title on up to two lines, then the details on one."""
        tree = self.app.search_tree
        values = tree.set(iid)
        width = self._results_width or tree.winfo_reqwidth()
        # Less the picture and the tree's own indent.
        room = width - RESULT_PICTURE_PX[0] - PICTURE_GAP_PX - 30
        measure = tkfont.Font(font=BODY).measure
        lines = fit_lines(values["title"], room, measure, 2)
        details = [values["duration"], values["views"] and
                   f"{values['views']} views", values["uploaded"],
                   values["channel"]]
        details = ", ".join(text for text in details if text)
        lines += fit_lines(details, room, measure, 1)
        tree.item(iid, text="\n".join(lines),
                  image=self._result_images.get(iid, self._no_picture))

    def _load_pictures(self):
        """Fetch the results' small pictures, one by one, off the Tk thread."""
        wanted = self._images_wanted = object()
        if not HAS_PIL:
            return
        links = [(str(i), picture_link(entry))
                 for i, entry in enumerate(self.app.search_results, 1)]
        threading.Thread(target=self._pictures_thread, args=(wanted, links),
                         daemon=True).start()

    def _pictures_thread(self, wanted, links):
        for iid, link in links:
            if wanted is not self._images_wanted:
                return
            if not link:
                continue
            try:
                picture = self.app._fetch_thumbnail(link)
                picture.thumbnail(RESULT_PICTURE_PX)
            except Exception:
                log.debug("No picture for a search result", exc_info=True)
                continue
            self.app.root.after(0, lambda iid=iid, picture=picture:
                                self._show_picture(wanted, iid, picture))

    def _show_picture(self, wanted, iid, picture):
        """Main thread: put one picture beside its result."""
        if wanted is self._images_wanted and self.app.search_tree.exists(iid):
            from PIL import Image, ImageTk
            framed = Image.new("RGBA", (RESULT_PICTURE_PX[0] + PICTURE_GAP_PX,
                                        RESULT_PICTURE_PX[1]))
            framed.paste(picture, ((RESULT_PICTURE_PX[0] - picture.width) // 2,
                                   (RESULT_PICTURE_PX[1] - picture.height) // 2))
            self._result_images[iid] = ImageTk.PhotoImage(framed)
            self.app.search_tree.item(iid, image=self._result_images[iid])
        picture.close()


def picture_link(entry):
    """The smallest https picture of a search result that is large enough."""
    pictures = [p for p in entry.get("thumbnails") or []
                if isinstance(p, dict)
                and str(p.get("url", "")).startswith("https://")]
    if not pictures:
        return ""
    pictures.sort(key=lambda p: p.get("width") or 0)
    for picture in pictures:
        if (picture.get("width") or 0) >= RESULT_PICTURE_PX[0]:
            return picture["url"]
    return pictures[-1]["url"]
