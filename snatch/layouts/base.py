"""What every window layout shares.

A layout builds the widgets and stores on the app the ones the logic uses
(app.format_tree, app.progress_bar and so on). The logic never builds a page;
where layouts differ in what should happen, it calls one of the hooks below.
"""

import os
import tkinter as tk
from tkinter import ttk

from ..theme import get_theme
from ..widgets import attach_context_menu


class Layout:
    """Base layout. Its hooks do nothing, which is also what a test host gets."""

    FRAME_PADDING = 0

    def __init__(self, app=None):
        self.app = app

    # ── Pages ────────────────────────────────────────────────────────

    def build(self, parent):
        """Build the whole window inside `parent`."""
        raise NotImplementedError

    def build_download_page(self, parent):
        raise NotImplementedError

    def build_search_page(self, parent):
        raise NotImplementedError

    def build_pages(self, parent, **notebook_options):
        """The four pages, in the order config.json's last_tab counts them."""
        app = self.app
        app.notebook = ttk.Notebook(parent, **notebook_options)
        app.notebook.pack(fill=tk.BOTH, expand=True)
        app.download_tab = self._add_page("Download", self.build_download_page)
        app.search_tab = self._add_page("Search", self.build_search_page)
        app.media_tab = self._add_page("Media Info", self.build_media_info_page)
        app.history_tab = self._add_page("History", self.build_history_page)

    def _add_page(self, title, build):
        page = ttk.Frame(self.app.notebook, padding="10")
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

        ttk.Button(file_frame, text="Browse...",
                   command=app.browse_media_file).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(file_frame, text="Analyze",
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
            selectbackground=theme.ACCENT,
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
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Open Folder", command=app._history_open_folder,
                   style="Small.TButton").pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Clear History", command=app._clear_history,
                   style="Small.TButton").pack(side=tk.RIGHT)

        # History Treeview
        h_columns = ("date", "title", "format", "path")
        app.history_tree = ttk.Treeview(parent, columns=h_columns, show="headings", height=20)
        app.history_tree.heading("date", text="Date")
        app.history_tree.heading("title", text="Title")
        app.history_tree.heading("format", text="Format")
        app.history_tree.heading("path", text="Path")
        app.history_tree.column("date", width=140, minwidth=100)
        app.history_tree.column("title", width=300, minwidth=150)
        app.history_tree.column("format", width=80, minwidth=50)
        app.history_tree.column("path", width=250, minwidth=100)

        app.history_tree.bind("<Double-1>", lambda e: app._history_open_file())

        h_scroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=app.history_tree.yview)
        app.history_tree.configure(yscrollcommand=h_scroll.set)

        app.history_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        h_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Load existing history
        app._load_history_into_tree()
