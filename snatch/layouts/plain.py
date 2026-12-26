"""What the layouts built around plain choices share.

Every layout but Classic looks a video up, offers it in plain
qualities, and shows search results as pictures with two lines of text. This
module holds those parts; each layout places them.
"""

import bisect
import threading
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from .base import PAGE_TITLES, Layout
from ..downloader import HAS_PIL, DownloaderMixin, quality_words
from ..logging_setup import get_logger
from ..platform_utils import find_mpv
from ..quality import held_back_text, is_choice
from ..tabs.search import (DURATION_CHOICES, RESULT_COUNTS, SEARCH_CATEGORIES,
                           SORT_CHOICES, UPLOADED_BUCKETS, is_playlist_row)
from ..theme import get_theme
from ..widgets import attach_context_menu

log = get_logger(__name__)

BODY = ("Helvetica", 11)
BIG_ENTRY = ("Helvetica", 13)
PICTURE_PX = DownloaderMixin.THUMBNAIL_SIZE
PICTURE_PACK = {"side": tk.LEFT, "padx": (0, 20)}
RESULT_PICTURE_PX = (112, 63)
# Clear space between a result's picture and its words.
PICTURE_GAP_PX = 12
# The one choice that is not a plain one: a row of the full format list.
FROM_LIST = "list"
NOTHING_FOUND = "Nothing to download was found."
# How much of a queued video's title the list shows.
LIST_TITLE_CHARS = 60
FORMAT_HEADINGS = {"format_id": "Id", "ext": "File type",
                   "resolution": "Quality", "fps": "Frames",
                   "filesize": "Size", "note": "Codec"}


def fit_lines(text, width, measure, max_lines):
    """`text` as lines no wider than `width`; the last ends in … if cut.

    `measure` gives the width of a string, as a tkinter Font's does.
    """
    lines, words = [], []
    for word in text.split():
        # A title may be one long word, as in Japanese. Each piece fills a
        # line, so what comes after the last line is left whole.
        for _ in range(max_lines):
            if len(word) < 2 or measure(word) <= width:
                break
            size = bisect.bisect_right(range(1, len(word)), width,
                                       key=lambda n: measure(word[:n])) or 1
            words.append(word[:size])
            word = word[size:]
        if word:
            words.append(word)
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


class PlainLayout(Layout):
    PAGE_PADDING = 0
    BUTTON = SMALL_BUTTON = "Quiet.TButton"
    NAV, NAV_ON = "Nav.TButton", "NavOn.TButton"
    # How the found video's part of the page is packed.
    FOUND_PACK = {"fill": tk.X}
    shows_ytdlp_lines = False
    # The first step, while no link has been looked up.
    PROMPT = "Paste a link to a video or a playlist, then press Find video."

    def __init__(self, app=None):
        super().__init__(app)
        # The link being looked up or whose choices show; None at the first step.
        self._found_url = None
        self._url_trace = None
        self._result_images = {}
        self._images_wanted = None  # the search whose pictures are loading

    @staticmethod
    def _measuring_font(parent):
        """The BODY font, for measuring text.

        Tk opens a font again for every measure while no widget uses it,
        which froze the window with a long queue. The unshown label uses it.
        """
        font = tkfont.Font(font=BODY)
        tk.Label(parent, font=font)
        return font

    def close(self):
        if self._url_trace is not None:
            self.app.url_var.trace_remove("write", self._url_trace)
            self._url_trace = None
        self._images_wanted = None
        self._result_images = {}

    # ── The window's frame ───────────────────────────────────────────

    def _build_nav(self, parent, **pack):
        """One button for each page. The notebook itself draws no tabs."""
        app = self.app
        self._nav = []
        for i, title in enumerate(PAGE_TITLES):
            # "Media info", as the other buttons here are written.
            button = ttk.Button(parent, text=title.capitalize(),
                                style=self.NAV,
                                command=lambda i=i: app._select_tab_at(i))
            button.pack(**pack)
            self._nav.append(button)

    def _page_changed(self, _event=None):
        shown = self.app._current_tab_position()
        for i, button in enumerate(self._nav):
            button.config(style=self.NAV_ON if i == shown else self.NAV)

    def _build_notebook(self, parent, margin):
        """The four pages, `margin` in from the sides."""
        app = self.app
        self.build_pages(parent, style="Pages.TNotebook")
        app.notebook.bind("<<NotebookTabChanged>>", self._page_changed)
        for page in (app.media_tab, app.history_tab):
            page.configure(padding=(margin, 16))
        self._page_changed()

    def _build_update_buttons(self, slot):
        """`slot` holds nothing else: the app packs the button when a newer
        Snatch is known, and must not land it among others."""
        app = self.app
        app.app_update_btn = ttk.Button(slot, style="Go.TButton",
                                        command=app._on_app_update_click)
        if app.available_app_version:
            app._show_app_update(app.available_app_version,
                                 app.app_update_offer)
        # Never shown: Settings has the button, and copies this one's state.
        app.ytdlp_update_btn = ttk.Button(slot, text=app.ytdlp_idle_text,
                                          state=tk.DISABLED)

    def _build_disclaimer(self, parent, wrap):
        self._disclaimer = ttk.Label(parent, text=self.app.DISCLAIMER,
                                     style="Version.TLabel", wraplength=wrap,
                                     justify=tk.CENTER)
        return self._disclaimer

    def _build_status(self, parent, style):
        app = self.app
        app.status_label = ttk.Label(parent, textvariable=app.status_var,
                                     style=style)
        app.status_label.bind("<Configure>", lambda e: app.status_label.config(
            wraplength=max(e.width - 4, 100)))
        return app.status_label

    def _build_open_folder(self, slot):
        self.app.open_folder_btn = ttk.Button(
            slot, text="Open folder", command=self.app._open_download_folder,
            style="Quiet.TButton")

    def _build_running(self, parent, stacked=False):
        """The bar, how far along, and Cancel: shown while one downloads."""
        app = self.app
        self._running = ttk.Frame(parent, style="Footer.TFrame")
        app.progress_bar = ttk.Progressbar(
            self._running, variable=app.progress_var, maximum=100,
            mode="determinate", style="Footer.Horizontal.TProgressbar")
        if stacked:
            app.progress_bar.pack(fill=tk.X, pady=(0, 6))
        app.cancel_btn = ttk.Button(self._running, text="Cancel",
                                    command=app.cancel_download,
                                    state=tk.DISABLED, style="Quiet.TButton")
        app.cancel_btn.pack(side=tk.RIGHT, padx=(10, 0))
        self._progress_text = ttk.Label(self._running, style="Footer.TLabel")
        if stacked:
            self._progress_text.pack(side=tk.LEFT)
        else:
            self._progress_text.config(width=26, anchor=tk.E)
            self._progress_text.pack(side=tk.RIGHT, padx=(10, 0))
            app.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

    def downloads_started(self):
        self._running.pack(fill=tk.X, pady=(8, 0))

    def downloads_ended(self):
        self._progress_text.config(text="")
        self._running.pack_forget()

    def show_progress(self, text):
        self._progress_text.config(text=text)

    def queue_row_text(self, entry):
        name = entry.get("title") or entry["url"]
        if len(name) > LIST_TITLE_CHARS:
            name = name[:LIST_TITLE_CHARS].rstrip() + "…"
        words = quality_words(entry).lower()
        if entry.get("reason"):
            name = f"{name} ({entry['reason']})"
        return f"{name}, {words}" if words else name

    # ── Looking a video up ───────────────────────────────────────────

    def _build_link_line(self, parent):
        app = self.app
        line = ttk.Frame(parent)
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
        self._build_steps(parent)

    def _build_steps(self, parent):
        """The line that says what to do, and what a found video replaces it
        with: only one of the two shows."""
        self._prompt = ttk.Label(parent, style="Dim.TLabel")
        self._found = ttk.Frame(parent)
        self._url_trace = self.app.url_var.trace_add("write",
                                                     self._link_edited)

    def _build_video(self, parent):
        app, theme = self.app, get_theme()
        video = ttk.Frame(parent)
        video.pack(fill=tk.X, pady=(20, 16))
        frame = tk.Frame(video, width=PICTURE_PX[0], height=PICTURE_PX[1],
                         bg=theme.ENTRY_BG)
        frame.pack_propagate(False)
        frame.pack(**PICTURE_PACK)
        self._picture = frame
        app.thumb_label = tk.Label(frame, bg=theme.ENTRY_BG, fg=theme.FG_DIM,
                                   font=BODY)
        app.thumb_label.pack(expand=True)
        app.preview_title_var = tk.StringVar()
        app.preview_uploader_var = tk.StringVar()
        app.preview_duration_var = tk.StringVar()
        words = self._words = ttk.Frame(video)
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
        # Little to ask for, so the length stays in view on a narrow page.
        app.playlist_tree.column("title", width=150)

    def _build_all_formats(self, parent, narrow=False):
        """The full format list, with its filters.

        `narrow` puts the sound option under the list, not beside the filters.
        """
        app = self.app
        filters = ttk.Frame(parent)
        filters.pack(fill=tk.X, pady=(0, 6))
        self.build_format_filters(filters, ("Quality", "Kind", "File type"))
        ttk.Checkbutton(parent if narrow else filters,
                        text="Add sound to video-only formats",
                        variable=app.merge_audio_var,
                        style="Option.TCheckbutton").pack(
                            side=tk.BOTTOM if narrow else tk.RIGHT,
                            anchor=tk.W, pady=(8 if narrow else 0, 0))
        self.build_format_list(parent)
        for column, text in FORMAT_HEADINGS.items():
            app.format_tree.heading(column, text=text)
        app.format_tree.bind("<<TreeviewSelect>>", self._format_selected)

    def _build_options(self, parent):
        app = self.app
        options = ttk.Frame(parent)
        for text, variable in (("Save subtitles", app.subtitle_var),
                               ("Cut out sponsor reads",
                                app.sponsorblock_var)):
            ttk.Checkbutton(options, text=text, variable=variable,
                            style="Option.TCheckbutton").pack(
                                side=tk.LEFT, padx=(0, 24))
        return options

    def _build_save_to(self, parent):
        app = self.app
        ttk.Button(parent, text="Change", command=app.browse_folder,
                   style="Link.TButton").pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Label(parent, textvariable=app.save_path_var,
                  style="Page.TLabel").pack(side=tk.RIGHT)
        ttk.Label(parent, text="Save to",
                  style="Dim.TLabel").pack(side=tk.RIGHT, padx=(0, 8))

    def _build_actions(self, parent):
        act = ttk.Frame(parent)
        self.app.download_btn = ttk.Button(act, text="Download", width=18,
                                           command=self.download,
                                           style="Go.TButton")
        self.app.download_btn.pack(side=tk.LEFT)
        self._add_btn = ttk.Button(act, text="Add to queue",
                                   command=self.add_to_queue,
                                   style="Quiet.TButton")
        self._add_btn.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
        return act

    # ── Which step is showing ────────────────────────────────────────

    def _show_prompt(self, text=None):
        """Back to the first step."""
        self._found_url = None
        self._found.pack_forget()
        self._prompt.config(text=text or self.PROMPT)
        self._prompt.pack(anchor=tk.W, pady=(24, 0))

    def _show_found(self):
        self._found_url = self.app.url_var.get().strip()
        self._prompt.pack_forget()
        self._found.pack(**self.FOUND_PACK)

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
            if not self.app.is_downloading:
                self.app.status_var.set("Ready")
            self._show_prompt()

    def found_message(self, count):
        if not count:
            return NOTHING_FOUND
        return f"Video found. {held_back_text(self.app.formats)}".strip()

    def formats_ready(self):
        if self.app.formats:
            self._offer_formats()
            self._add_btn.pack(side=tk.LEFT, fill=tk.Y, padx=(12, 0))
            self._show_found()
        else:
            self._show_prompt(f"{NOTHING_FOUND} Check the link, or try "
                              "another.")

    def _offer_formats(self):
        """Show the choices app.formats allows, with one of them chosen."""
        raise NotImplementedError

    def show_playlist(self):
        self._offer_playlist()
        # A playlist has no picture, and its list needs the room.
        self._picture.pack_forget()
        # Every video goes through the queue, so one button says it all.
        self.app.download_btn.config(text="Download selected")
        self._add_btn.pack_forget()
        self._show_found()

    def _offer_playlist(self):
        """Show app.playlist_frame, and choices that suit any video."""
        raise NotImplementedError

    def hide_playlist(self):
        self.app.playlist_frame.pack_forget()
        self._picture.pack(**PICTURE_PACK, before=self._words)

    # ── Choosing ─────────────────────────────────────────────────────

    def _set_choice(self, choice):
        """Mark `choice` as the one to download, without remembering it."""
        self._choice.set(choice)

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
        return choice if is_choice(choice) else None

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
        if app.playlist_entries:
            app._download_playlist_selected(self._plain_choice())
            return
        if self._found_url is None or not app.formats:
            # A link not looked up yet: the choice on screen, if there is one,
            # was made for another video.
            app._add_to_queue(self.search_choice())
            return
        choice = self._plain_choice()
        picked = None
        if choice is None:
            picked = app.picked_format()
            if picked is None:
                messagebox.showwarning("Add to queue",
                                       "Please select a format first")
                return
            app.remember_selected_format()
        app._add_to_queue(choice, app.video_title, picked)

    def search_choice(self):
        """The remembered quality as this layout can show it.

        A search result, or a link not looked up, is queued in it.
        """
        return self.app.quality

    # ── Search page ──────────────────────────────────────────────────

    def _build_search_line(self, parent):
        app = self.app
        line = ttk.Frame(parent)
        self.make_search_variables()
        app.search_entry = ttk.Entry(line, textvariable=app.search_var,
                                     font=BIG_ENTRY)
        app.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        app.search_entry.bind("<Return>", lambda e: app._perform_search())
        attach_context_menu(app.search_entry)
        for text, command in (("Search YouTube", app._perform_search),
                              ("Clear", app._clear_search)):
            ttk.Button(line, text=text, command=command,
                       style="Quiet.TButton").pack(side=tk.LEFT, fill=tk.Y,
                                                   padx=(10, 0))
        return line

    def _build_search_filters(self, parent, channel_below=False):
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
        channel = first
        if channel_below:
            channel = ttk.Frame(parent)
            channel.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(channel, text="Channel", style="Page.TLabel").pack(
            side=tk.LEFT, padx=(0, 6))
        app.search_channel_entry = ttk.Entry(
            channel, textvariable=app.search_channel_var, font=BODY, width=20)
        app.search_channel_entry.pack(side=tk.LEFT)
        app.search_channel_entry.bind("<Return>",
                                      lambda e: app._perform_search())
        attach_context_menu(app.search_channel_entry)
        more = FoldOut(parent, "More filters")
        more.pack(fill=tk.X, pady=(6, 0))
        menu(more.body, "Kind", app.search_category_var, SEARCH_CATEGORIES, 12)
        menu(more.body, "Order", app.search_sort_var, SORT_CHOICES, 12)
        menu(more.body, "Results", app.search_count_var, RESULT_COUNTS, 4)

    def _build_results(self, parent):
        """Results as pictures with two lines of text."""
        app = self.app
        self._result_font = self._measuring_font(parent)
        self.build_results_list(parent)
        # The columns stay, unshown: the logic keeps the upload date there.
        app.search_tree.config(show="tree", displaycolumns=(),
                               style="Results.Treeview")
        app.search_tree.bind("<Configure>", self._results_resized)
        self._results_width = 0
        # Holds a picture's place, so the words do not jump when it arrives.
        self._no_picture = tk.PhotoImage(
            width=RESULT_PICTURE_PX[0] + PICTURE_GAP_PX,
            height=RESULT_PICTURE_PX[1])

    def _build_search_actions(self, parent, stacked=False):
        """What can be done with the chosen result, in a row or a column."""
        app = self.app
        act = ttk.Frame(parent)
        later = ({"fill": tk.X, "pady": (10, 0)} if stacked else
                 {"side": tk.LEFT, "fill": tk.Y, "padx": (12, 0)})
        ttk.Button(act, text="Choose quality", style="Go.TButton",
                   command=app._load_search_to_download).pack(
                       side=tk.TOP if stacked else tk.LEFT)
        ttk.Button(act, text="Add to queue", style="Quiet.TButton",
                   command=lambda: app._queue_search_result(
                       self.search_choice())).pack(**later)
        # The player's own Play starts the chosen result, except where it is
        # out of use: with no mpv, or on Windows (see build_player).
        if not find_mpv() or not app._ipc_supported():
            ttk.Button(act, text="Play" if find_mpv() else "Open in browser",
                       style="Quiet.TButton", command=app._play_search_result
                       ).pack(**later)
        return act

    def _search_status(self, parent):
        return ttk.Label(parent, textvariable=self.app.search_status_var,
                         style="Dim.TLabel")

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
        measure = self._result_font.measure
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
        rows = [(str(i), entry)
                for i, entry in enumerate(self.app.search_results, 1)]
        # Last, because each needs a lookup of its own first.
        rows.sort(key=lambda row: is_playlist_row(row[1]))
        threading.Thread(target=self._pictures_thread,
                         args=(wanted, rows, self.app._cookie_state()),
                         daemon=True).start()

    def _pictures_thread(self, wanted, rows, cookie_state):
        for iid, entry in rows:
            if wanted is not self._images_wanted:
                return
            try:
                if is_playlist_row(entry) and not picture_link(entry):
                    self.app._playlist_pictures(entry, cookie_state)
                link = picture_link(entry)
                if not link:
                    continue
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
