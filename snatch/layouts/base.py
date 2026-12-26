"""What every window layout shares.

A layout builds the widgets and stores on the app the ones the logic uses
(app.format_tree, app.progress_bar and so on). The logic never builds a page;
where layouts differ in what should happen, it calls one of the hooks below.
"""

import os
import tkinter as tk
from tkinter import ttk

from ..platform_utils import find_mpv
from ..player import _no_player_message
from ..theme import get_theme
from ..widgets import attach_context_menu


# In the order config.json's last_tab counts them.
PAGE_TITLES = DOWNLOAD, SEARCH, MEDIA_INFO, HISTORY = (
    "Download", "Search", "Media Info", "History")


class Layout:
    """Base layout, whose hooks suit the classic window; most do nothing.
    A test host gets this one."""

    FRAME_PADDING = 0
    # The buttons on the pages every layout shares, and in the player.
    BUTTON = "TButton"
    SMALL_BUTTON = "Small.TButton"
    # What the button for a newer Snatch says.
    UPDATE_TEXT = "Snatch {} available"

    def __init__(self, app=None):
        self.app = app

    # ── What the logic tells a layout ────────────────────────────────
    # Called on the main thread. A layout overrides the ones it needs.

    # Whether the status line repeats yt-dlp's own output during a download.
    shows_ytdlp_lines = True

    def fetch_started(self):
        """A link is being looked up."""

    def fetch_failed(self):
        """The lookup ended with an error, already shown to the user."""

    def formats_ready(self):
        """app.formats and the format list hold a new video."""

    def found_message(self, count):
        """The status line once `count` formats have been found."""
        return (f"Found {count} formats. Video-only formats will auto-merge "
                "with best audio.")

    def show_playlist(self):
        """app.playlist_entries holds a playlist; show its list."""

    def hide_playlist(self):
        """No playlist is loaded any more."""

    def queue_row_text(self, entry):
        """What the queue list calls a row."""
        return entry["url"][:70]

    def queue_changed(self):
        """Rows were added, removed, or changed state."""

    def history_changed(self):
        """A finished download was added, or the history was cleared."""

    def downloads_started(self):
        """At least one download is running."""

    def show_progress(self, text):
        """`text` is how far along it is, such as "62%, about 40 s left"."""

    def downloads_ended(self):
        """None is running any more."""

    def results_shown(self):
        """app.search_results and the results list hold a new search."""

    def result_dated(self, iid):
        """One result's upload date arrived."""

    def fullscreen_changed(self, on):
        """The window entered or left fullscreen for the player."""

    def close(self):
        """The widgets are about to be destroyed."""

    # ── What a shortcut key does ─────────────────────────────────────

    def download(self):
        self.app.download_selected()

    def add_to_queue(self):
        self.app._add_to_queue()

    # ── Pages ────────────────────────────────────────────────────────

    PAGE_PADDING = 10

    def build(self, parent):
        """Build the whole window inside `parent`."""
        raise NotImplementedError

    def build_download_page(self, parent):
        raise NotImplementedError

    def build_search_page(self, parent):
        raise NotImplementedError

    def build_pages(self, parent, **notebook_options):
        """The four pages, in the order of PAGE_TITLES."""
        app = self.app
        app.notebook = ttk.Notebook(parent, **notebook_options)
        app.notebook.pack(fill=tk.BOTH, expand=True)
        app.download_tab = self._add_page(DOWNLOAD, self.build_download_page)
        app.search_tab = self._add_page(SEARCH, self.build_search_page)
        app.media_tab = self._add_page(MEDIA_INFO, self.build_media_info_page)
        app.history_tab = self._add_page(HISTORY, self.build_history_page)

    def _add_page(self, title, build):
        page = ttk.Frame(self.app.notebook, padding=self.PAGE_PADDING)
        self.app.notebook.add(page, text=title)
        build(page)
        return page

    def build_media_info_page(self, parent):
        """Build the media info tab contents"""
        app = self.app
        # File selection
        file_frame = ttk.LabelFrame(parent, text="Select Media File", padding="12")
        file_frame.pack(fill=tk.X, pady=(0, 12))

        file_entry = ttk.Entry(file_frame, textvariable=app.media_file_var, font=("Helvetica", 10))
        file_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        attach_context_menu(file_entry)

        ttk.Button(file_frame, text="Browse...", style=self.BUTTON,
                   command=app.browse_media_file).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(file_frame, text="Analyze", style=self.BUTTON,
                   command=app.analyze_media_file).pack(side=tk.RIGHT)

        # Media info display
        info_frame = ttk.LabelFrame(parent, text="Media Information", padding="12")
        info_frame.pack(fill=tk.BOTH, expand=True)

        theme = get_theme()
        text_scroll = ttk.Scrollbar(info_frame, orient=tk.VERTICAL)
        app.media_info_text = tk.Text(
            info_frame,
            wrap=tk.WORD,
            font=("Courier", 10),
            bg=theme.ENTRY_BG,
            fg=theme.FG,
            insertbackground=theme.FG,
            selectbackground=theme.BUTTON_BG,
            selectforeground=theme.BUTTON_FG,
            borderwidth=1,
            relief="solid",
            highlightbackground=theme.BORDER,
            highlightcolor=theme.ACCENT,
            state=tk.DISABLED
        )
        text_scroll.config(command=app.media_info_text.yview)
        app.media_info_text.config(yscrollcommand=text_scroll.set)
        # Read-only report — copy out, never paste in.
        attach_context_menu(app.media_info_text, editable=False)

        app.media_info_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        text_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Auto-analyze if a file was remembered
        if app.media_file_var.get() and os.path.isfile(app.media_file_var.get()):
            app.root.after(100, app.analyze_media_file)

    def build_history_page(self, parent):
        """Build the download history tab"""
        app = self.app
        # Buttons
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(fill=tk.X, pady=(0, 12))

        ttk.Button(btn_frame, text="Open File", command=app._history_open_file,
                   style=self.SMALL_BUTTON).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Open Folder", command=app._history_open_folder,
                   style=self.SMALL_BUTTON).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Clear History", command=app._clear_history,
                   style=self.SMALL_BUTTON).pack(side=tk.RIGHT)

        # History Treeview
        h_columns = ("date", "title", "format", "path")
        app.history_tree = ttk.Treeview(parent, columns=h_columns, show="headings", height=20)
        app.history_tree.heading("date", text="Date")
        app.history_tree.heading("title", text="Title")
        app.history_tree.heading("format", text="Format")
        app.history_tree.heading("path", text="Path")
        app.history_tree.column("date", width=140, minwidth=100)
        app.history_tree.column("title", width=300, minwidth=150)
        app.history_tree.column("format", width=100, minwidth=50)
        app.history_tree.column("path", width=250, minwidth=100)

        app.history_tree.bind("<Double-1>", lambda e: app._history_open_file())

        h_scroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=app.history_tree.yview)
        app.history_tree.configure(yscrollcommand=h_scroll.set)

        app.history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        h_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Load existing history
        app._load_history_into_tree()

    # ── Parts more than one layout uses ──────────────────────────────

    def build_format_filters(self, parent,
                             labels=("Resolution:", "Type:", "Ext:")):
        """The three menus that narrow the format list."""
        app = self.app
        ttk.Label(parent, text=labels[0]).pack(side=tk.LEFT, padx=(0, 4))
        app.filter_res_combo = ttk.Combobox(parent, textvariable=app.filter_res_var,
                                             values=["All"], state="readonly", width=10)
        app.filter_res_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_res_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

        ttk.Label(parent, text=labels[1]).pack(side=tk.LEFT, padx=(0, 4))
        app.filter_type_combo = ttk.Combobox(parent, textvariable=app.filter_type_var,
                                              values=["All", "Video+Audio", "Video Only", "Audio Only"],
                                              state="readonly", width=12)
        app.filter_type_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_type_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

        ttk.Label(parent, text=labels[2]).pack(side=tk.LEFT, padx=(0, 4))
        app.filter_ext_combo = ttk.Combobox(parent, textvariable=app.filter_ext_var,
                                             values=["All"], state="readonly", width=8)
        app.filter_ext_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_ext_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

    def build_format_list(self, parent):
        """Every format the site offers, coloured by kind."""
        app = self.app
        theme = get_theme()
        columns = ("format_id", "ext", "resolution", "fps", "filesize", "note")
        app.format_tree = ttk.Treeview(parent, columns=columns, show="headings",
                                         selectmode="browse", height=10)

        app.format_tree.heading("format_id", text="Format ID")
        app.format_tree.heading("ext", text="Ext")
        app.format_tree.heading("resolution", text="Resolution")
        app.format_tree.heading("fps", text="FPS")
        app.format_tree.heading("filesize", text="Size")
        app.format_tree.heading("note", text="Codec Info")

        app.format_tree.column("format_id", width=80, minwidth=60)
        app.format_tree.column("ext", width=60, minwidth=40)
        app.format_tree.column("resolution", width=110, minwidth=80)
        app.format_tree.column("fps", width=50, minwidth=40)
        app.format_tree.column("filesize", width=90, minwidth=60)
        app.format_tree.column("note", width=350, minwidth=200)

        fmt_scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL,
                                   command=app.format_tree.yview)
        app.format_tree.configure(yscrollcommand=fmt_scrollbar.set)
        app.format_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        fmt_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Pre-configure row color tags (used by _apply_filters)
        app.format_tree.tag_configure("video_only", foreground=theme.VIDEO_ONLY)
        app.format_tree.tag_configure("audio_only", foreground=theme.AUDIO_ONLY)
        app.format_tree.tag_configure("muxed", foreground=theme.SUCCESS)

    def build_playlist_list(self, parent):
        """A playlist's videos, each with a mark to click."""
        app = self.app
        pl_columns = ("select", "index", "title", "duration")
        app.playlist_tree = ttk.Treeview(parent, columns=pl_columns,
                                          show="headings", selectmode="extended", height=8)
        app.playlist_tree.heading("select", text="Sel")
        app.playlist_tree.heading("index", text="#")
        app.playlist_tree.heading("title", text="Title")
        app.playlist_tree.heading("duration", text="Duration")
        app.playlist_tree.column("select", width=40, minwidth=30)
        app.playlist_tree.column("index", width=40, minwidth=30)
        app.playlist_tree.column("title", width=500, minwidth=200)
        app.playlist_tree.column("duration", width=80, minwidth=60)
        app.playlist_tree.bind("<ButtonRelease-1>", app._toggle_playlist_select)

        pl_scroll = ttk.Scrollbar(parent, orient=tk.VERTICAL,
                                  command=app.playlist_tree.yview)
        app.playlist_tree.configure(yscrollcommand=pl_scroll.set)
        app.playlist_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pl_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def build_queue_list(self, parent):
        """The rows waiting to download."""
        app = self.app
        q_columns = ("num", "url", "status")
        app.queue_tree = ttk.Treeview(parent, columns=q_columns, show="headings", height=3)
        app.queue_tree.heading("num", text="#")
        app.queue_tree.heading("url", text="URL")
        app.queue_tree.heading("status", text="Status")
        app.queue_tree.column("num", width=30, minwidth=25)
        app.queue_tree.column("url", width=300, minwidth=150)
        app.queue_tree.column("status", width=80, minwidth=50)
        app.queue_tree.pack(fill=tk.BOTH, expand=True)

    def make_search_variables(self):
        """What the search reads: the words, and each filter at its default."""
        app = self.app
        app.search_var = tk.StringVar()
        app.search_channel_var = tk.StringVar()
        app.search_category_var = tk.StringVar(value="Any")
        app.search_duration_var = tk.StringVar(value="Any")
        app.search_uploaded_var = tk.StringVar(value="Any")
        app.search_sort_var = tk.StringVar(value="Relevance")
        app.search_count_var = tk.StringVar(value="20")
        app.search_status_var = tk.StringVar()

    def build_results_list(self, parent):
        """Search results. Callers may show the columns differently."""
        app = self.app
        # The date for a row is fetched when the row is clicked.
        r_columns = ("num", "title", "channel", "duration", "views", "uploaded")
        app.search_tree = ttk.Treeview(parent, columns=r_columns,
                                         show="headings", selectmode="browse",
                                         height=8)
        app.search_tree.heading("num", text="#")
        app.search_tree.heading("title", text="Title")
        app.search_tree.heading("channel", text="Channel")
        app.search_tree.heading("duration", text="Duration")
        app.search_tree.heading("views", text="Views")
        app.search_tree.heading("uploaded", text="Uploaded")
        app.search_tree.column("num", width=30, minwidth=25)
        app.search_tree.column("title", width=380, minwidth=200)
        app.search_tree.column("channel", width=140, minwidth=80)
        app.search_tree.column("duration", width=70, minwidth=45)
        app.search_tree.column("views", width=90, minwidth=50)
        app.search_tree.column("uploaded", width=90, minwidth=70)

        app.search_tree.bind("<<TreeviewSelect>>", app._on_search_select)
        app.search_tree.bind("<Double-1>", lambda e: app._play_search_result())

        r_scroll = ttk.Scrollbar(parent, orient=tk.VERTICAL,
                                 command=app.search_tree.yview)
        app.search_tree.configure(yscrollcommand=r_scroll.set)
        app.search_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        r_scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def build_player(self, parent):
        """The video area with its controls and seek bar."""
        app = self.app
        theme = get_theme()
        app.player_frame = tk.Frame(parent, bg=theme.PLAYER_BG, width=480, height=270)
        app.player_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        app.player_frame.pack_propagate(False)
        # Double-click the video area to toggle fullscreen, the convention
        # every other player uses.
        app.player_frame.bind("<Double-Button-1>", lambda e: app._toggle_fullscreen())

        app.player_status_label = tk.Label(app.player_frame,
                                            text="No video loaded",
                                            bg=theme.PLAYER_BG, fg=theme.FG_DIM,
                                            font=("Helvetica", 11))
        app.player_status_label.place(relx=0.5, rely=0.5, anchor="center")
        app.player_frame.bind("<Configure>", lambda e: (
            app.player_status_label.config(wraplength=max(e.width - 20, 100))))

        # Player controls
        controls_frame = ttk.Frame(parent)
        controls_frame.pack(fill=tk.X, pady=(0, 4))

        app.play_pause_btn = ttk.Button(controls_frame, text="Play", width=5,
                                          command=app._toggle_play_pause,
                                          style=self.BUTTON)
        app.play_pause_btn.pack(side=tk.LEFT, padx=(0, 3))

        ttk.Button(controls_frame, text="Stop", width=5,
                   command=app._stop_player, style=self.BUTTON).pack(side=tk.LEFT, padx=(0, 3))

        app.fullscreen_btn = ttk.Button(controls_frame, text="Fullscreen", width=10,
                                          command=app._toggle_fullscreen,
                                          style=self.BUTTON)
        app.fullscreen_btn.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(controls_frame, text="Vol:").pack(side=tk.LEFT, padx=(0, 4))
        app.volume_var = tk.IntVar(value=80)
        app.volume_scale = ttk.Scale(controls_frame, from_=0, to=100,
                                       variable=app.volume_var,
                                       orient=tk.HORIZONTAL, length=80,
                                       command=app._on_volume_change)
        app.volume_scale.pack(side=tk.LEFT, padx=(0, 8))

        app.now_playing_var = tk.StringVar(value="")
        tk.Label(controls_frame, textvariable=app.now_playing_var,
                 bg=theme.BG, fg=theme.FG_DIM,
                 font=("Helvetica", 8), anchor="w").pack(side=tk.LEFT,
                                                          fill=tk.X, expand=True)

        # Seek bar
        seek_frame = ttk.Frame(parent)
        seek_frame.pack(fill=tk.X)

        app.seek_var = tk.DoubleVar(value=0)
        app.seek_scale = ttk.Scale(seek_frame, from_=0, to=100,
                                     variable=app.seek_var,
                                     orient=tk.HORIZONTAL)
        app.seek_scale.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        app.seek_scale.bind("<Button-1>",
                             lambda e: app._on_seek_press())
        app.seek_scale.bind("<ButtonRelease-1>", app._on_seek_release)

        app.player_time_var = tk.StringVar(value="--:-- / --:--")
        ttk.Label(seek_frame, textvariable=app.player_time_var,
                  style="Version.TLabel").pack(side=tk.RIGHT)

        # Where mpv's IPC transport is not reachable, say so rather than
        # shipping controls that quietly do nothing. On Windows mpv serves
        # --input-ipc-server over a named pipe, not a filesystem socket, so
        # every _mpv_command returns None there. Stop and Fullscreen do not
        # use IPC and stay live.
        if not app._ipc_supported():
            for widget in (app.play_pause_btn, app.volume_scale,
                           app.seek_scale):
                widget.state(["disabled"])
            app.player_time_var.set("transport controls unavailable "
                                     "on this platform")

        # Same authority as the Play button and the player itself: a packaged
        # build ships mpv, which shutil.which() cannot see.
        if not find_mpv():
            app.player_status_label.config(text=_no_player_message(),
                                            fg=theme.ACCENT)
