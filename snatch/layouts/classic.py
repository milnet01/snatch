"""The classic layout: tabs, with every option on the Download page."""

import tkinter as tk
from tkinter import ttk

from .base import Layout
from ..cookies import BROWSERS
from ..downloader import QUEUE_AT_ONCE_CHOICES
from ..platform_utils import find_mpv
from ..player import _no_player_message
from ..quality import best_spec
from ..tabs.search import UPLOADED_BUCKETS
from ..theme import THEMES, get_theme
from ..widgets import ScrollableFrame, attach_context_menu


class ClassicLayout(Layout):
    """Everything on show at once, as Snatch looked up to 1.5.1."""

    FRAME_PADDING = 20

    def build(self, parent):
        """Header, disclaimer and the four tabs."""
        app = self.app
        # Header with title and version
        header_frame = ttk.Frame(parent)
        header_frame.pack(fill=tk.X, pady=(0, 15))

        title_label = ttk.Label(header_frame, text="Snatch",
                                style="Title.TLabel")
        title_label.pack(side=tk.LEFT)

        # Version, theme selector, and update section
        version_frame = ttk.Frame(header_frame)
        version_frame.pack(side=tk.RIGHT)

        # Packed only once a newer Snatch is known (SNAT-0021).
        app.app_update_btn = ttk.Button(version_frame, style="Small.TButton",
                                         command=app._on_app_update_click)
        if app.available_app_version:
            app._show_app_update(app.available_app_version,
                                  app.app_update_offer)

        # Opens the donation pages .github/FUNDING.yml lists (SNAT-0015).
        app._donate_menu = None
        app.donate_btn = ttk.Button(version_frame, text="Donate",
                                     command=app._show_donate_menu,
                                     style="Small.TButton")
        app.donate_btn.pack(side=tk.LEFT, padx=(0, 6))

        # Where the diagnostic log is, so a bug report can include it (SNAT-0022)
        ttk.Button(version_frame, text="Log", command=app._show_log_location,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 12))

        # Theme selector
        ttk.Label(version_frame, text="Theme:",
                  style="Version.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        app.theme_combo = ttk.Combobox(version_frame, textvariable=app.theme_var,
                                        values=list(THEMES.keys()),
                                        state="readonly", width=10)
        app.theme_combo.pack(side=tk.LEFT, padx=(0, 12))
        app.theme_combo.bind("<<ComboboxSelected>>", lambda e: app._change_theme())

        app.version_label = ttk.Label(version_frame, textvariable=app.version_var,
                                        style="Version.TLabel")
        app.version_label.pack(side=tk.LEFT, padx=(0, 10))

        app.ytdlp_update_btn = ttk.Button(version_frame, text="Up to date",
                                      command=app.update_ytdlp, style="Small.TButton",
                                      state=tk.DISABLED)
        app.ytdlp_update_btn.pack(side=tk.LEFT)

        # Packed before the notebook so the notebook's expand cannot push it
        # off the bottom of a short window.
        ttk.Label(parent, text=app.DISCLAIMER, style="Version.TLabel",
                  wraplength=app.DISCLAIMER_WRAP_PX,
                  justify=tk.CENTER).pack(side=tk.BOTTOM, pady=(10, 0))

        self.build_pages(parent)

    # What the format or playlist list keeps before the tab starts to scroll:
    # enough for its filter or button row and a few rows of results.
    LIST_MIN_HEIGHT_PX = 170

    def _download_tab_min_height(self, content):
        """The tab's fixed rows, measured so fonts on any platform count, plus a usable list."""
        app = self.app
        lists = app.format_tree.master.winfo_reqheight()
        if app.playlist_frame.winfo_manager():
            lists += app.playlist_frame.winfo_reqheight()
        return content.winfo_reqheight() - lists + self.LIST_MIN_HEIGHT_PX

    def build_download_page(self, parent):
        """Build the download tab contents — wide two-column layout"""
        app = self.app
        theme = get_theme()

        # The tab's rows do not fit the smallest window (SNAT-0086).
        scroller = ScrollableFrame(
            parent, min_height=lambda: self._download_tab_min_height(scroller.content))
        scroller.pack(fill=tk.BOTH, expand=True)
        parent = scroller.content

        # ── Row 1: URL bar (full width) ──────────────────────────────
        url_frame = ttk.LabelFrame(parent, text="Video URL", padding="12")
        url_frame.pack(fill=tk.X, pady=(0, 8))

        app.url_entry = ttk.Entry(url_frame, textvariable=app.url_var, font=("Helvetica", 10))
        app.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        app.url_entry.bind("<Return>", lambda e: app.fetch_formats())
        attach_context_menu(app.url_entry)

        paste_btn = ttk.Button(url_frame, text="Paste", command=app.paste_url,
                               style="Small.TButton")
        paste_btn.pack(side=tk.LEFT, padx=(0, 5))

        add_queue_btn = ttk.Button(url_frame, text="+ Queue", command=app._add_to_queue,
                                   style="Small.TButton")
        add_queue_btn.pack(side=tk.LEFT, padx=(0, 5))

        fetch_btn = ttk.Button(url_frame, text="Fetch Formats", command=app.fetch_formats)
        fetch_btn.pack(side=tk.RIGHT)

        # ── Row 2: Preview (left) | Auth + Save (right) ─────────────
        row2 = ttk.Frame(parent)
        row2.pack(fill=tk.X, pady=(0, 8))
        row2.columnconfigure(0, weight=1, uniform="half")
        row2.columnconfigure(1, weight=1, uniform="half")

        # Left: Video Preview
        app.preview_frame = ttk.LabelFrame(row2, text="Video Preview", padding="12")
        app.preview_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        app.thumb_label = tk.Label(app.preview_frame, bg=theme.BG,
                                    text="No video loaded", fg=theme.FG_DIM,
                                    font=("Helvetica", 9))
        app.thumb_label.pack(side=tk.LEFT, padx=(0, 12))

        preview_info = ttk.Frame(app.preview_frame)
        preview_info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        app.preview_title_var = tk.StringVar(value="")
        app.preview_uploader_var = tk.StringVar(value="")
        app.preview_duration_var = tk.StringVar(value="")

        app.preview_title_label = tk.Label(preview_info, textvariable=app.preview_title_var,
                                            bg=theme.BG, fg=theme.FG,
                                            font=("Helvetica", 10, "bold"),
                                            anchor="w", wraplength=350, justify="left")
        app.preview_title_label.pack(fill=tk.X, pady=(0, 4))

        app.preview_uploader_label = tk.Label(preview_info, textvariable=app.preview_uploader_var,
                                               bg=theme.BG, fg=theme.FG_DIM,
                                               font=("Helvetica", 9), anchor="w")
        app.preview_uploader_label.pack(fill=tk.X, pady=(0, 2))

        app.preview_duration_label = tk.Label(preview_info, textvariable=app.preview_duration_var,
                                               bg=theme.BG, fg=theme.FG_DIM,
                                               font=("Helvetica", 9), anchor="w")
        app.preview_duration_label.pack(fill=tk.X)

        # Right: Auth + Save stacked
        right_col = ttk.Frame(row2)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        auth_frame = ttk.LabelFrame(right_col, text="Authentication", padding="8")
        auth_frame.pack(fill=tk.X, pady=(0, 6))

        browser_row = ttk.Frame(auth_frame)
        browser_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(browser_row, text="Browser cookies:").pack(side=tk.LEFT, padx=(0, 6))
        browser_combo = ttk.Combobox(browser_row, textvariable=app.browser_var, values=BROWSERS,
                                      state="readonly", width=12)
        browser_combo.pack(side=tk.LEFT, padx=(0, 6))
        browser_combo.bind("<<ComboboxSelected>>", lambda e: app._on_browser_changed())
        app.refresh_cookies_btn = ttk.Button(browser_row, text="Refresh Cookies",
                                                command=app._refresh_cookies, style="Small.TButton")
        app.refresh_cookies_btn.pack(side=tk.LEFT)

        cookies_row = ttk.Frame(auth_frame)
        cookies_row.pack(fill=tk.X)
        ttk.Label(cookies_row, text="Cookies file:").pack(side=tk.LEFT, padx=(0, 6))
        cookies_entry = ttk.Entry(cookies_row, textvariable=app.cookies_file_var, font=("Helvetica", 9))
        attach_context_menu(cookies_entry)
        cookies_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
        ttk.Button(cookies_row, text="Browse...", command=app.browse_cookies_file,
                   style="Small.TButton").pack(side=tk.LEFT)

        save_frame = ttk.LabelFrame(right_col, text="Save Location", padding="8")
        save_frame.pack(fill=tk.X)
        save_entry = ttk.Entry(save_frame, textvariable=app.save_path_var, font=("Helvetica", 10))
        attach_context_menu(save_entry)
        save_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        ttk.Button(save_frame, text="Browse...", command=app.browse_folder).pack(side=tk.RIGHT)

        # ── Row 3: Format Filters + Treeview (full width) ───────────
        format_frame = ttk.LabelFrame(parent, text="Available Formats", padding="12")
        format_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        filter_frame = ttk.Frame(format_frame)
        filter_frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(filter_frame, text="Filter:", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(filter_frame, text="Resolution:").pack(side=tk.LEFT, padx=(0, 4))
        app.filter_res_combo = ttk.Combobox(filter_frame, textvariable=app.filter_res_var,
                                             values=["All"], state="readonly", width=10)
        app.filter_res_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_res_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

        ttk.Label(filter_frame, text="Type:").pack(side=tk.LEFT, padx=(0, 4))
        app.filter_type_combo = ttk.Combobox(filter_frame, textvariable=app.filter_type_var,
                                              values=["All", "Video+Audio", "Video Only", "Audio Only"],
                                              state="readonly", width=12)
        app.filter_type_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_type_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

        ttk.Label(filter_frame, text="Ext:").pack(side=tk.LEFT, padx=(0, 4))
        app.filter_ext_combo = ttk.Combobox(filter_frame, textvariable=app.filter_ext_var,
                                             values=["All"], state="readonly", width=8)
        app.filter_ext_combo.pack(side=tk.LEFT, padx=(0, 10))
        app.filter_ext_combo.bind("<<ComboboxSelected>>", lambda e: app._apply_filters())

        columns = ("format_id", "ext", "resolution", "fps", "filesize", "note")
        app.format_tree = ttk.Treeview(format_frame, columns=columns, show="headings",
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

        fmt_scrollbar = ttk.Scrollbar(format_frame, orient=tk.VERTICAL,
                                   command=app.format_tree.yview)
        app.format_tree.configure(yscrollcommand=fmt_scrollbar.set)
        app.format_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        fmt_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Pre-configure row color tags (used by _apply_filters)
        app.format_tree.tag_configure("video_only", foreground=theme.VIDEO_ONLY)
        app.format_tree.tag_configure("audio_only", foreground=theme.AUDIO_ONLY)
        app.format_tree.tag_configure("muxed", foreground=theme.SUCCESS)

        # Playlist treeview (hidden by default, shown for playlists)
        app.playlist_frame = ttk.LabelFrame(parent, text="Playlist Videos", padding="12")

        pl_btn_row = ttk.Frame(app.playlist_frame)
        pl_btn_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(pl_btn_row, text="Select All", command=app._playlist_select_all,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(pl_btn_row, text="Deselect All", command=app._playlist_deselect_all,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(pl_btn_row, text="Download Selected", command=app._download_playlist_selected,
                   style="Accent.TButton").pack(side=tk.RIGHT)

        pl_columns = ("select", "index", "title", "duration")
        app.playlist_tree = ttk.Treeview(app.playlist_frame, columns=pl_columns,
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

        pl_scroll = ttk.Scrollbar(app.playlist_frame, orient=tk.VERTICAL,
                                  command=app.playlist_tree.yview)
        app.playlist_tree.configure(yscrollcommand=pl_scroll.set)
        app.playlist_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pl_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # ── Row 4: Quick buttons (full width) ───────────────────────
        # Rows 4 to 6 are packed from the bottom and listed BEFORE the format
        # list, because Tk hands out space in packing order. The window can
        # be shorter than the tab wants (the default is), and the list is the
        # one row that can shrink; packed last, these were cut off instead,
        # Download button included (SNAT-0085).
        quick_frame = ttk.Frame(parent)
        quick_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(0, 8), before=format_frame)

        ttk.Label(quick_frame, text="Quick Select:", font=("Helvetica", 9, "bold")).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(quick_frame, text="Best Video+Audio",
                   command=lambda: app.quick_download(best_spec(), label="best")).pack(side=tk.LEFT, padx=3)
        ttk.Button(quick_frame, text="Best MP4",
                   command=lambda: app.quick_download("bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]", label="mp4")).pack(side=tk.LEFT, padx=3)
        ttk.Button(quick_frame, text="Audio Only (MP3)",
                   command=lambda: app.quick_download("bestaudio", audio_only=True, label="audio")).pack(side=tk.LEFT, padx=3)

        # ── Row 5: Queue (left) | Progress (right) ──────────────────
        row5 = ttk.Frame(parent)
        row5.pack(side=tk.BOTTOM, fill=tk.X, pady=(0, 8), before=quick_frame)
        row5.columnconfigure(0, weight=1, uniform="half")
        row5.columnconfigure(1, weight=1, uniform="half")

        # Left: Queue
        queue_frame = ttk.LabelFrame(row5, text="Download Queue", padding="8")
        queue_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        queue_btn_row = ttk.Frame(queue_frame)
        queue_btn_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(queue_btn_row, text="Clear Queue", command=app._clear_queue,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(queue_btn_row, text="Download Queue", command=app._process_queue,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Label(queue_btn_row, text="At once:").pack(side=tk.LEFT, padx=(5, 4))
        ttk.Combobox(queue_btn_row, textvariable=app.queue_at_once_var,
                     values=QUEUE_AT_ONCE_CHOICES,
                     state="readonly", width=3).pack(side=tk.LEFT)
        app.queue_status_label = ttk.Label(queue_btn_row, text="0 items in queue",
                                            style="Version.TLabel")
        app.queue_status_label.pack(side=tk.RIGHT)

        q_columns = ("num", "url", "status")
        app.queue_tree = ttk.Treeview(queue_frame, columns=q_columns, show="headings", height=3)
        app.queue_tree.heading("num", text="#")
        app.queue_tree.heading("url", text="URL")
        app.queue_tree.heading("status", text="Status")
        app.queue_tree.column("num", width=30, minwidth=25)
        app.queue_tree.column("url", width=300, minwidth=150)
        app.queue_tree.column("status", width=80, minwidth=50)
        app.queue_tree.pack(fill=tk.BOTH, expand=True)

        # Right: Progress + Speed
        progress_frame = ttk.LabelFrame(row5, text="Download Progress", padding="8")
        progress_frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        progress_top = ttk.Frame(progress_frame)
        progress_top.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(progress_top, text="Speed Limit:").pack(side=tk.LEFT, padx=(0, 4))
        speed_combo = ttk.Combobox(progress_top, textvariable=app.speed_limit_var,
                                   values=["Unlimited", "1M", "2M", "5M", "10M", "20M"],
                                   state="readonly", width=10)
        speed_combo.pack(side=tk.LEFT, padx=(0, 10))
        # Ignored while a speed limit is set; _rate_args says why.
        ttk.Label(progress_top, text="Parallel parts:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(progress_top, textvariable=app.fragments_var,
                     values=app.FRAGMENT_CHOICES,
                     state="readonly", width=3).pack(side=tk.LEFT)

        app.progress_bar = ttk.Progressbar(progress_frame, variable=app.progress_var,
                                             maximum=100, mode="determinate")
        app.progress_bar.pack(fill=tk.X, pady=(0, 8))

        app.status_label = ttk.Label(progress_frame, textvariable=app.status_var,
                                       style="Status.TLabel")
        app.status_label.pack(fill=tk.X)

        # ── Row 6: Buttons + Toggles (full width) ───────────────────
        btn_frame = ttk.Frame(parent)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(5, 0), before=row5)

        app.download_btn = ttk.Button(btn_frame, text="Download Selected Format",
                                        command=app.download_selected, style="Accent.TButton")
        app.download_btn.pack(side=tk.LEFT, padx=(0, 10))

        app.cancel_btn = ttk.Button(btn_frame, text="Cancel", command=app.cancel_download,
                                      state=tk.DISABLED)
        app.cancel_btn.pack(side=tk.LEFT, padx=(0, 10))

        app.open_folder_btn = ttk.Button(btn_frame, text="Open Folder",
                                          command=app._open_download_folder,
                                          style="Small.TButton")
        app.open_folder_btn.pack(side=tk.LEFT)
        app.open_folder_btn.pack_forget()

        # Toggles on the right
        toggle_outer = ttk.Frame(btn_frame)
        toggle_outer.pack(side=tk.RIGHT)

        sb_frame = ttk.Frame(toggle_outer)
        sb_frame.pack(side=tk.RIGHT, padx=(12, 0))
        app.sponsorblock_toggle = app._make_toggle(sb_frame, variable=app.sponsorblock_var,
                                                on_text="SponsorBlock On", off_text="SponsorBlock Off",
                                                on_color=theme.SPONSORBLOCK_ON, off_color=theme.BG_LIGHTER)
        app.sponsorblock_toggle.label.pack(side=tk.RIGHT, padx=(6, 0))
        app.sponsorblock_toggle.pack(side=tk.RIGHT)

        sub_frame = ttk.Frame(toggle_outer)
        sub_frame.pack(side=tk.RIGHT, padx=(12, 0))
        app.subtitle_toggle = app._make_toggle(sub_frame, variable=app.subtitle_var,
                                            on_text="Subtitles On", off_text="Subtitles Off",
                                            on_color=theme.SUBTITLE_ON, off_color=theme.BG_LIGHTER)
        app.subtitle_toggle.label.pack(side=tk.RIGHT, padx=(6, 0))
        app.subtitle_toggle.pack(side=tk.RIGHT)

        merge_frame = ttk.Frame(toggle_outer)
        merge_frame.pack(side=tk.RIGHT)
        app.merge_toggle = app._make_toggle(merge_frame, variable=app.merge_audio_var,
                                              on_text="Merge Audio", off_text="Format Only")
        app.merge_toggle.label.pack(side=tk.RIGHT, padx=(6, 0))
        app.merge_toggle.pack(side=tk.RIGHT)

    def build_search_page(self, parent):
        """Build the YouTube search tab with embedded player"""
        app = self.app
        theme = get_theme()

        # ── Search bar ──────────────────────────────────────────────
        search_bar = ttk.LabelFrame(parent, text="YouTube Search", padding="12")
        search_bar.pack(fill=tk.X, pady=(0, 8))

        app.search_var = tk.StringVar()
        app.search_entry = ttk.Entry(search_bar, textvariable=app.search_var,
                                      font=("Helvetica", 10))
        app.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        app.search_entry.bind("<Return>", lambda e: app._perform_search())
        attach_context_menu(app.search_entry)

        ttk.Label(search_bar, text="Channel:").pack(side=tk.LEFT, padx=(0, 4))
        app.search_channel_var = tk.StringVar()
        app.search_channel_entry = ttk.Entry(search_bar,
                                              textvariable=app.search_channel_var,
                                              font=("Helvetica", 10), width=20)
        app.search_channel_entry.pack(side=tk.LEFT, padx=(0, 10))
        app.search_channel_entry.bind("<Return>", lambda e: app._perform_search())
        attach_context_menu(app.search_channel_entry)

        ttk.Button(search_bar, text="Search",
                   command=app._perform_search).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(search_bar, text="Clear", command=app._clear_search,
                   style="Small.TButton").pack(side=tk.LEFT)

        # ── Filters row ────────────────────────────────────────────
        filter_row = ttk.Frame(parent)
        filter_row.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(filter_row, text="Category:",
                  font=("Helvetica", 9, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        app.search_category_var = tk.StringVar(value="Any")
        for cat in ["Any", "Trailer", "Gameplay", "Review", "Walkthrough"]:
            ttk.Radiobutton(filter_row, text=cat,
                            variable=app.search_category_var, value=cat,
                            style="Dark.TRadiobutton").pack(side=tk.LEFT, padx=(0, 4))

        ttk.Label(filter_row, text="|",
                  foreground=theme.BORDER).pack(side=tk.LEFT, padx=6)

        ttk.Label(filter_row, text="Duration:").pack(side=tk.LEFT, padx=(0, 4))
        app.search_duration_var = tk.StringVar(value="Any")
        ttk.Combobox(filter_row, textvariable=app.search_duration_var,
                     values=["Any", "Short (< 4 min)", "Medium (4-20 min)",
                             "Long (> 20 min)"],
                     state="readonly", width=16).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Uploaded:").pack(side=tk.LEFT, padx=(0, 4))
        app.search_uploaded_var = tk.StringVar(value="Any")
        ttk.Combobox(filter_row, textvariable=app.search_uploaded_var,
                     values=list(UPLOADED_BUCKETS),
                     state="readonly", width=11).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Sort:").pack(side=tk.LEFT, padx=(0, 4))
        app.search_sort_var = tk.StringVar(value="Relevance")
        ttk.Combobox(filter_row, textvariable=app.search_sort_var,
                     values=["Relevance", "Upload Date"],
                     state="readonly", width=12).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Results:").pack(side=tk.LEFT, padx=(0, 4))
        app.search_count_var = tk.StringVar(value="20")
        ttk.Combobox(filter_row, textvariable=app.search_count_var,
                     values=["10", "20", "50"],
                     state="readonly", width=5).pack(side=tk.LEFT)

        # ── Main content: Results (top) | Player (bottom) ─────────
        content = ttk.Frame(parent)
        content.pack(fill=tk.BOTH, expand=True)
        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)
        content.rowconfigure(2, weight=1)

        # Top: Search Results
        results_frame = ttk.LabelFrame(content, text="Search Results", padding="8")
        results_frame.grid(row=0, column=0, sticky="nsew")

        # The date for a row is fetched when the row is clicked.
        r_columns = ("num", "title", "channel", "duration", "views", "uploaded")
        app.search_tree = ttk.Treeview(results_frame, columns=r_columns,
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

        r_scroll = ttk.Scrollbar(results_frame, orient=tk.VERTICAL,
                                 command=app.search_tree.yview)
        app.search_tree.configure(yscrollcommand=r_scroll.set)
        app.search_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        r_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Action buttons + status
        results_btn_frame = ttk.Frame(content)
        results_btn_frame.grid(row=1, column=0, sticky="ew", pady=(4, 4))

        # Without mpv there is no in-app player and the click opens the
        # system browser instead. Say so on the button rather than looking
        # like playback that silently does something else.
        play_label = "Play" if find_mpv() else "Open in Browser"
        ttk.Button(results_btn_frame, text=play_label,
                   command=app._play_search_result).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(results_btn_frame, text="Download",
                   command=app._download_search_result,
                   style="Accent.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(results_btn_frame, text="Load in Download Tab",
                   command=app._load_search_to_download,
                   style="Small.TButton").pack(side=tk.LEFT)

        app.search_status_var = tk.StringVar(value="")
        ttk.Label(results_btn_frame, textvariable=app.search_status_var,
                  style="Version.TLabel").pack(side=tk.RIGHT)

        # Bottom: Player
        player_outer = ttk.LabelFrame(content, text="Player", padding="8")
        player_outer.grid(row=2, column=0, sticky="nsew")

        app.player_frame = tk.Frame(player_outer, bg=theme.PLAYER_BG, width=480, height=270)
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

        # Player controls
        controls_frame = ttk.Frame(player_outer)
        controls_frame.pack(fill=tk.X, pady=(0, 4))

        app.play_pause_btn = ttk.Button(controls_frame, text="Play", width=5,
                                          command=app._toggle_play_pause)
        app.play_pause_btn.pack(side=tk.LEFT, padx=(0, 3))

        ttk.Button(controls_frame, text="Stop", width=5,
                   command=app._stop_player).pack(side=tk.LEFT, padx=(0, 3))

        app.fullscreen_btn = ttk.Button(controls_frame, text="Fullscreen", width=10,
                                          command=app._toggle_fullscreen)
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
        seek_frame = ttk.Frame(player_outer)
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
