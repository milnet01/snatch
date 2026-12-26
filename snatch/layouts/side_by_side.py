"""The "Side by side" layout: page names, the page, and the downloads.

The downloads stay in view down the right-hand side whichever page is open.
The Download page offers each picture height the video has.
"""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .plain import BODY, FROM_LIST, PlainLayout, fit_lines
from ..downloader import QUEUE_AT_ONCE_CHOICES, SPEED_LIMITS, quality_words
from ..quality import (ANYWHERE, BEST, SOUND, choice_title, describe, heights,
                       nearest_choice, not_offered_text)
from ..theme import THEMES
from ..utils import speed_label
from ..widgets import labelled_menu

# The left column's least width, its margins, and the longest version it must
# hold on one line, a nightly one, whose width depends on the PC's fonts.
SIDEBAR_PX = 170
SIDEBAR_MARGINS_PX = 40
LONGEST_VERSION = "v0000.00.00.000000"
LABEL_EDGES_PX = 4  # a label is this much wider than its words
DOWNLOADS_PX = 300
MARGIN_PX = 24
# Where the disclaimer wraps until the page's real width is known.
NARROW_WRAP_PX = 400
QUALITY_COLUMNS = (("name", "Quality", 130), ("type", "File type", 80),
                   ("fps", "Frames a second", 120), ("size", "Size", 80))
# The full format list, beside the two groups named by a quality choice.
VIDEO, ALL = "video", "all"
# What a playlist offers, since its videos differ: (choice, name, file type).
PLAYLIST_LINES = ((BEST, "Best each has", ""), (ANYWHERE, "Plays anywhere", "mp4"),
                  ("1080p", "Up to 1080p", ""), ("720p", "Up to 720p", ""), ("480p", "Up to 480p", ""))
# The full list's columns, all in view beside the downloads.
FORMAT_WIDTHS = {"format_id": 65, "ext": 65, "resolution": 80, "fps": 55,
                 "filesize": 75, "note": 110}
# How the downloads list words a queue row's state.
STATUS_WORDS = {"Pending": "waiting", "Done": "finished"}


class SideBySideLayout(PlainLayout):
    NAV, NAV_ON = "SideNav.TButton", "SideNavOn.TButton"
    FOUND_PACK = {"fill": tk.BOTH, "expand": True}
    UPDATE_TEXT = "Update Snatch"  # the sidebar has no room for the version

    def __init__(self, app=None):
        super().__init__(app)
        self._lines = {}  # what each group lists, one tuple per quality
        self._showing = None
        self._before_sound = BEST  # the picture quality to go back to

    # ── The window ───────────────────────────────────────────────────

    def build(self, parent):
        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        def column(style, width, at):
            # Its contents must not set the width, or a long title would.
            frame = ttk.Frame(parent, style=style, width=width,
                              padding=(12, 16))
            frame.pack_propagate(False)
            frame.grid(row=0, column=at, rowspan=3, sticky=tk.NS)
            return frame

        self._side_room = max(
            SIDEBAR_PX - SIDEBAR_MARGINS_PX,
            tkfont.Font(font=BODY).measure(LONGEST_VERSION)
            + LABEL_EDGES_PX)
        sidebar = column("Side.TFrame",
                         self._side_room + SIDEBAR_MARGINS_PX, 0)
        self._build_sidebar(sidebar)
        # Made before the pages: loading the queue and history writes to it.
        downloads = column("Footer.TFrame", DOWNLOADS_PX, 2)
        self._build_downloads(downloads)

        pages = ttk.Frame(parent)
        pages.grid(row=0, column=1, sticky=tk.NSEW)
        self._build_notebook(pages, MARGIN_PX)
        status = self._build_status(parent, "Page.TLabel")
        status.grid(row=1, column=1, sticky=tk.EW, padx=MARGIN_PX)
        self._build_disclaimer(parent, NARROW_WRAP_PX).grid(
            row=2, column=1, pady=(4, 8))
        pages.bind("<Configure>", lambda e: self._disclaimer.config(
            wraplength=max(e.width - 2 * MARGIN_PX, 100)))
        # build_search_page, run by _build_notebook, made this list.
        self._around_player += [sidebar, downloads, status, self._disclaimer]

    def _build_sidebar(self, parent):
        app = self.app
        ttk.Label(parent, text="Snatch", style="Side.Title.TLabel").pack(
            anchor=tk.W, padx=8, pady=(0, 14))
        self._build_nav(parent, fill=tk.X, pady=1)
        ttk.Button(parent, text="Settings", style=self.NAV,
                   command=app.open_settings).pack(fill=tk.X, pady=1)

        end = ttk.Frame(parent, style="Side.TFrame")
        end.pack(side=tk.BOTTOM, fill=tk.X, padx=8)
        slot = ttk.Frame(end, style="Side.TFrame")
        slot.pack(fill=tk.X)
        self._build_update_buttons(slot)
        app.app_update_btn.config(style="Side.Go.TButton")
        ttk.Label(end, text="Theme", style="Side.TLabel").pack(anchor=tk.W)
        theme = ttk.Combobox(end, textvariable=app.theme_var,
                             values=list(THEMES), state="readonly", font=BODY)
        theme.pack(fill=tk.X, pady=(4, 10))
        theme.bind("<<ComboboxSelected>>", lambda e: app._change_theme())
        donate = ttk.Button(end, text="Donate", style=self.NAV,
                            padding=(0, 4),
                            command=lambda: app._show_donate_menu(donate))
        donate.pack(anchor=tk.W)
        ttk.Label(end, text="yt-dlp", style="Side.TLabel").pack(anchor=tk.W,
                                                               pady=(8, 0))
        self._version_label = ttk.Label(
            end, textvariable=app.version_var, style="Side.TLabel",
            wraplength=self._side_room)
        self._version_label.pack(anchor=tk.W)

    # ── The downloads ────────────────────────────────────────────────

    def _build_downloads(self, parent):
        app = self.app
        top = ttk.Frame(parent, style="Footer.TFrame")
        top.pack(fill=tk.X)
        ttk.Label(top, text="Downloads", style="Footer.Heading.TLabel").pack(
            side=tk.LEFT)
        ttk.Button(top, text="Clear", style="Footer.Link.TButton",
                   command=app._clear_queue).pack(side=tk.RIGHT)

        foot = ttk.Frame(parent, style="Footer.TFrame")
        foot.pack(side=tk.BOTTOM, fill=tk.X)
        foot.columnconfigure(0, weight=1)
        for row, (text, variable, values, label) in enumerate((
                ("Videos at once", app.queue_at_once_var,
                 QUEUE_AT_ONCE_CHOICES, str),
                ("Speed limit", app.speed_limit_var, SPEED_LIMITS,
                 speed_label))):
            ttk.Label(foot, text=text, style="Footer.TLabel").grid(
                row=row, column=0, sticky=tk.W, pady=4)
            labelled_menu(foot, variable, values, 9, label).grid(
                row=row, column=1)

        act = ttk.Frame(parent, style="Footer.TFrame")
        act.pack(side=tk.BOTTOM, fill=tk.X, pady=12)
        ttk.Button(act, text="Download queue", command=app._process_queue,
                   style="Quiet.TButton").pack(side=tk.LEFT)
        slot = ttk.Frame(act, style="Footer.TFrame")
        slot.pack(side=tk.RIGHT)
        self._build_open_folder(slot)

        # Holds the bar's place above the list, whenever it shows.
        now = ttk.Frame(parent, style="Footer.TFrame")
        now.pack(fill=tk.X)
        ttk.Frame(now, style="Footer.TFrame", height=1).pack()
        self._build_running(now, stacked=True)

        queue = ttk.Frame(parent, style="Footer.TFrame")
        queue.pack(fill=tk.BOTH, expand=True, pady=(12, 0))
        self.build_queue_list(queue)
        # The columns stay, unshown: the logic writes a row's state there.
        app.queue_tree.config(show="tree", displaycolumns=(),
                              style="Queue.Treeview")
        app.queue_tree.bind("<Configure>", lambda e: self.queue_changed())
        app.queue_status_label = ttk.Label(parent)  # the list says it
        self._queue_font = self._measuring_font(queue)

    def downloads_ended(self):
        super().downloads_ended()
        # An emptied frame keeps its height until something else is packed.
        self._running.master.config(height=1)

    def queue_changed(self):
        """Word each row again: its title, then its quality and state."""
        tree = self.app.queue_tree
        room = tree.winfo_width() - 30
        for entry in self.app.download_queue:
            iid = str(id(entry))
            if not tree.exists(iid):
                continue
            title = fit_lines(entry.get("title") or entry["url"], room,
                              self._queue_font.measure, 1)
            state = entry["status"]
            details = [STATUS_WORDS.get(state, state.lower())]
            if quality_words(entry):
                details.insert(0, quality_words(entry))
            details = ", ".join(details)
            if entry.get("reason"):
                details = f"{details}: {entry['reason'].removeprefix('ERROR: ')}"
                details = fit_lines(details, room, self._queue_font.measure, 1)[0]
            text = "\n".join(title + [details[0].upper() + details[1:]])
            if tree.item(iid, "text") != text:
                tree.item(iid, text=text)

    # ── Download page ────────────────────────────────────────────────

    def build_download_page(self, parent):
        page = ttk.Frame(parent, padding=(MARGIN_PX, 20, MARGIN_PX, 8))
        page.pack(fill=tk.BOTH, expand=True)
        self._build_link_line(page)
        found = self._found
        # From the bottom up, so a short window shrinks the list and not
        # the buttons.
        self._build_actions(found).pack(side=tk.BOTTOM, fill=tk.X,
                                        pady=(14, 0))
        save_to = ttk.Frame(found)
        save_to.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))
        self._build_save_to(save_to)
        self._build_options(found).pack(side=tk.BOTTOM, fill=tk.X,
                                        pady=(12, 0))
        self._build_video(found)
        self._build_playlist(found)
        self.app.playlist_tree.config(height=5)
        self._build_qualities(found)
        self._show_prompt()

    def _build_qualities(self, parent):
        app = self.app
        self._choice = tk.StringVar(value=app.quality)
        self._groups = ttk.Frame(parent)
        self._groups.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(self._groups, text="Choose a quality",
                  style="Heading.TLabel").pack(side=tk.LEFT)
        self._group_buttons = {}
        for group, text in ((ALL, "All formats"), (SOUND, "Sound only"),
                            (VIDEO, "Video")):
            button = ttk.Button(self._groups, text=text,
                                command=lambda g=group: self._pick_group(g))
            button.pack(side=tk.RIGHT, padx=(6, 0))
            self._group_buttons[group] = button

        self._quality_box = ttk.Frame(parent)
        columns = [name for name, _, _ in QUALITY_COLUMNS]
        tree = self._quality_tree = ttk.Treeview(
            self._quality_box, columns=columns, show="headings",
            selectmode="browse", height=3, style="Choice.Treeview")
        for name, text, width in QUALITY_COLUMNS:
            tree.heading(name, text=text, anchor=tk.W)
            tree.column(name, width=width, anchor=tk.W)
        scrollbar = ttk.Scrollbar(self._quality_box, orient=tk.VERTICAL,
                                  command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree.bind("<<TreeviewSelect>>", self._quality_selected)

        self._formats_box = ttk.Frame(parent)
        self._build_all_formats(self._formats_box, narrow=True)
        app.format_tree.config(height=3)
        for column, width in FORMAT_WIDTHS.items():
            app.format_tree.column(column, width=width, minwidth=width)

    def _show_group(self, group):
        """Show `group`'s list, without choosing anything in it."""
        self._showing = group
        for name, button in self._group_buttons.items():
            button.config(style="PickedOn.TButton" if name == group
                          else "Quiet.TButton")
        shown, hidden = ((self._formats_box, self._quality_box)
                         if group == ALL else
                         (self._quality_box, self._formats_box))
        hidden.pack_forget()
        shown.pack(fill=tk.BOTH, expand=True)
        tree = self._quality_tree
        tree.delete(*tree.get_children())
        for choice, *values in self._lines.get(group, ()):
            tree.insert("", tk.END, iid=choice, values=values)

    def _pick_group(self, group):
        """The user pressed one of the group buttons."""
        if group == self._showing:
            return
        self._show_group(group)
        if group == ALL:
            self._set_choice(FROM_LIST)
        elif group == SOUND:
            if self.app.quality != SOUND:
                self._before_sound = self.app.quality
            self._chosen(SOUND)
        else:
            # Looking is not choosing: a height this video lacks stays
            # remembered for the next one.
            if self.app.quality == SOUND:
                self.app.quality = self._before_sound
            self._mark_nearest(group)

    def _mark_nearest(self, group):
        """Mark the line in `group` the remembered quality stands for."""
        self._set_choice(nearest_choice(
            self.app.quality, [line[0] for line in self._lines[group]]))

    def _set_choice(self, choice):
        super()._set_choice(choice)
        tree = self._quality_tree
        if tree.exists(choice):
            tree.selection_set(choice)
            tree.see(choice)
        named = choice not in (BEST, FROM_LIST)
        # A playlist keeps show_playlist's "Download selected".
        if not self.app.playlist_entries:
            self.app.download_btn.config(
                text=f"Download {choice_title(choice).lower()}"
                if named else "Download")

    def _quality_selected(self, _event):
        chosen = self._quality_tree.selection()
        # The same choice again is this layout marking it, not the user.
        if chosen and chosen[0] != self._choice.get():
            self._chosen(chosen[0])

    def _offer_formats(self):
        app = self.app
        video = heights(app.formats)
        best = describe(BEST, app.formats)
        if not video and best:
            # The site does not say how large the picture is.
            video = [(BEST, "The one on offer", "", "", best[1])]
        sound = describe(SOUND, app.formats)
        self._lines = {
            VIDEO: video,
            SOUND: [(SOUND, "Best sound", "mp3", "", sound[1])] if sound
            else []}
        for group, lines in self._lines.items():
            self._group_buttons[group].state(
                ["!disabled" if lines else "disabled"])
        self._group_buttons[ALL].pack(side=tk.RIGHT, padx=(6, 0),
                                      before=self._group_buttons[SOUND])
        if not video and not sound:
            app.status_var.set(not_offered_text())
        # The full list may have come with a row marked; the choice wins.
        app.format_tree.selection_set(())
        self._offer_lines()

    def _offer_playlist(self):
        self._lines = {
            VIDEO: [(choice, name, kind, "", "")
                    for choice, name, kind in PLAYLIST_LINES],
            SOUND: [(SOUND, "Best sound", "mp3", "", "")]}
        for group in self._lines:
            self._group_buttons[group].state(["!disabled"])
        self._group_buttons[ALL].pack_forget()
        self._offer_lines()
        self.app.playlist_frame.pack(fill=tk.X, pady=(0, 12),
                                     before=self._groups)

    def _offer_lines(self):
        """Show the group the remembered quality is in, with it marked."""
        quality = self.app.quality
        wanted = (SOUND, VIDEO) if quality == SOUND else (VIDEO, SOUND)
        for group in wanted:
            if self._lines[group]:
                self._show_group(group)
                self._mark_nearest(group)
                return
        self._show_group(ALL)
        self._set_choice(FROM_LIST)

    # ── Search page ──────────────────────────────────────────────────

    def build_search_page(self, parent):
        page = ttk.Frame(parent, padding=(MARGIN_PX, 20, MARGIN_PX, 8))
        page.pack(fill=tk.BOTH, expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=3, uniform="rows")
        page.rowconfigure(4, weight=2, uniform="rows")

        line = self._build_search_line(page)
        line.grid(row=0, column=0, sticky=tk.EW)
        filters = ttk.Frame(page)
        filters.grid(row=1, column=0, sticky=tk.EW, pady=10)
        self._build_search_filters(filters, channel_below=True)
        player = ttk.Frame(page)
        player.grid(row=2, column=0, sticky=tk.NSEW)
        self.build_player(player)
        act = self._build_search_actions(page)
        act.grid(row=3, column=0, sticky=tk.EW, pady=10)
        self._search_status(act).pack(side=tk.LEFT, padx=(12, 0))
        results = ttk.Frame(page)
        results.grid(row=4, column=0, sticky=tk.NSEW)
        self._build_results(results)
        self.app.search_tree.config(height=1)
        self._search_page = page
        self._around_player = [line, filters, act, results]

    def fullscreen_changed(self, on):
        """Leave only the player on screen, and put the rest back after."""
        for widget in self._around_player:
            widget.grid_remove() if on else widget.grid()
        self._search_page.rowconfigure(4, weight=0 if on else 2,
                                       uniform="" if on else "rows")
