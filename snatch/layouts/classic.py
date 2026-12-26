"""The classic layout: tabs, with every option on the Download page."""

import tkinter as tk
from tkinter import ttk

from .base import Layout
from ..cookies import BROWSERS
from ..downloader import QUEUE_AT_ONCE_CHOICES, SPEED_LIMITS, quality_words
from ..platform_utils import find_mpv
from ..quality import best_spec
from ..tabs.search import (DURATION_CHOICES, RESULT_COUNTS, SEARCH_CATEGORIES,
                           SORT_CHOICES, UPLOADED_BUCKETS)
from ..theme import THEMES, get_theme
from ..widgets import ScrollableFrame, attach_context_menu

LINK_CHARS = 70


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

        app.ytdlp_update_btn = ttk.Button(version_frame, text=app.ytdlp_idle_text,
                                      command=app.update_ytdlp, style="Small.TButton",
                                      state=tk.DISABLED)
        app.ytdlp_update_btn.pack(side=tk.LEFT)

        ttk.Button(version_frame, text="Settings", command=app.open_settings,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(6, 0))

        # Packed before the notebook so the notebook's expand cannot push it
        # off the bottom of a short window.
        ttk.Label(parent, text=app.DISCLAIMER, style="Version.TLabel",
                  wraplength=app.DISCLAIMER_WRAP_PX,
                  justify=tk.CENTER).pack(side=tk.BOTTOM, pady=(10, 0))

        self.build_pages(parent)

    def queue_row_text(self, entry):
        """The link, its format, and why it stopped."""
        parts = (entry["url"][:LINK_CHARS], quality_words(entry),
                 entry.get("reason"))
        return ", ".join(part for part in parts if part)

    def show_playlist(self):
        # Before the format list, which is empty for a playlist: in a short
        # window the row packed first keeps its space (SNAT-0085).
        self.app.playlist_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 12),
                                     before=self.app.format_tree.master)

    def hide_playlist(self):
        self.app.playlist_frame.pack_forget()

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
                                            anchor="w", wraplength=270, justify="left")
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

        self.build_format_filters(filter_frame)

        self.build_format_list(format_frame)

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

        self.build_playlist_list(app.playlist_frame)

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

        self.build_queue_list(queue_frame)

        # Right: Progress + Speed
        progress_frame = ttk.LabelFrame(row5, text="Download Progress", padding="8")
        progress_frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        progress_top = ttk.Frame(progress_frame)
        progress_top.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(progress_top, text="Speed Limit:").pack(side=tk.LEFT, padx=(0, 4))
        speed_combo = ttk.Combobox(progress_top, textvariable=app.speed_limit_var,
                                   values=SPEED_LIMITS,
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
        app.status_label.bind("<Configure>", lambda e: app.status_label.config(
            wraplength=max(e.width - 4, 100)))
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

        self.make_search_variables()
        app.search_entry = ttk.Entry(search_bar, textvariable=app.search_var,
                                      font=("Helvetica", 10))
        app.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        app.search_entry.bind("<Return>", lambda e: app._perform_search())
        attach_context_menu(app.search_entry)

        ttk.Label(search_bar, text="Channel:").pack(side=tk.LEFT, padx=(0, 4))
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
        for cat in SEARCH_CATEGORIES:
            ttk.Radiobutton(filter_row, text=cat,
                            variable=app.search_category_var, value=cat,
                            style="Dark.TRadiobutton").pack(side=tk.LEFT, padx=(0, 4))

        ttk.Label(filter_row, text="|",
                  foreground=theme.BORDER).pack(side=tk.LEFT, padx=6)

        ttk.Label(filter_row, text="Duration:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(filter_row, textvariable=app.search_duration_var,
                     values=DURATION_CHOICES,
                     state="readonly", width=16).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Uploaded:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(filter_row, textvariable=app.search_uploaded_var,
                     values=list(UPLOADED_BUCKETS),
                     state="readonly", width=11).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Sort:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(filter_row, textvariable=app.search_sort_var,
                     values=SORT_CHOICES,
                     state="readonly", width=12).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Label(filter_row, text="Results:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(filter_row, textvariable=app.search_count_var,
                     values=RESULT_COUNTS,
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

        self.build_results_list(results_frame)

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

        ttk.Label(results_btn_frame, textvariable=app.search_status_var,
                  style="Version.TLabel").pack(side=tk.RIGHT)

        # Bottom: Player
        player_outer = ttk.LabelFrame(content, text="Player", padding="8")
        player_outer.grid(row=2, column=0, sticky="nsew")

        self.build_player(player_outer)
