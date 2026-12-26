"""The "One box, one list" layout: one field, and every video in one list.

The field takes a link or words to search YouTube for. Below it are the video
just found, then everything waiting, downloading and finished, in one list.
"""

import os
import re
import tkinter as tk
from tkinter import ttk

from .plain import BIG_ENTRY, BODY, FROM_LIST, PlainLayout
from ..downloader import (QUEUE_AT_ONCE_CHOICES, SPEED_LIMITS, progress_text,
                          quality_words)
from ..quality import (ANYWHERE, BEST, SOUND, choice_title, describe, heights,
                       nearest_choice)
from ..theme import THEMES, get_theme, words_on
from ..utils import speed_label
from ..widgets import ScrollableFrame, attach_context_menu, labelled_menu

MARGIN_PX = 26
# Each row is a handful of widgets, so a long history is shown in parts.
ROWS_AT_ONCE = 40
# A link typed without its https://, unlike a search for "AC/DC".
BARE_LINK_RE = re.compile(r"[\w-]+(\.[\w-]+)+/\S*")
ALL, UNFINISHED, FINISHED = "Everything", "Not finished", "Finished"
MORE = "more"
JOINING = "Joining picture and sound"
PLAYLIST_CHIPS = ((BEST, "Best quality", "each video's best"),
                  (ANYWHERE, "Plays anywhere", "MP4"),
                  ("1080p", "Up to 1080p", "Full HD"),
                  ("720p", "Up to 720p", "smaller files"),
                  (SOUND, "Sound only", "MP3"))


class Chip(tk.Frame):
    """A small choice: a name over its size, in a box that can be clicked."""

    def __init__(self, parent, name, detail, command):
        super().__init__(parent, highlightthickness=2, takefocus=True)
        self._labels = [tk.Label(self, text=name, anchor=tk.W,
                                 font=("Helvetica", 11, "bold")),
                        tk.Label(self, text=detail, anchor=tk.W, font=BODY)]
        for label in self._labels:
            label.pack(fill=tk.X, padx=12, pady=(6, 0))
        self._labels[-1].pack_configure(pady=(0, 6))
        for widget in (self, *self._labels):
            widget.bind("<Button-1>", lambda e: command())
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda e: command())
        self.mark(False)

    def mark(self, chosen):
        theme = get_theme()
        ground = theme.BG_LIGHTER if chosen else theme.BG
        self.config(bg=ground, highlightcolor=theme.FG,
                    highlightbackground=theme.ACCENT if chosen
                    else theme.BORDER)
        ink = words_on(ground, theme, theme.FG)
        self._labels[0].config(bg=ground, fg=ink)
        self._labels[1].config(bg=ground, fg=ink if chosen
                               else theme.FG_DIM)


class VideoRow(ttk.Frame):
    """One video in the list: its title, how it stands, what can be done."""

    def __init__(self, parent, title, actions):
        super().__init__(parent)
        ttk.Separator(self).pack(side=tk.BOTTOM, fill=tk.X)
        self._bar = tk.Frame(self, height=3, bg=get_theme().BG)
        self._bar.pack(side=tk.BOTTOM, fill=tk.X)
        self._fill = tk.Frame(self._bar, height=3, bg=get_theme().SUCCESS)
        for text, command in reversed(actions):
            ttk.Button(self, text=text, command=command,
                       style="Link.TButton").pack(side=tk.RIGHT, padx=(8, 0))
        words = ttk.Frame(self)
        words.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=10)
        name = ttk.Label(words, text=title, style="Heading.TLabel")
        name.pack(fill=tk.X)
        self._detail = ttk.Label(words)
        self._detail.pack(fill=tk.X, pady=(2, 0))
        words.bind("<Configure>", lambda e: [
            label.config(wraplength=max(e.width - 4, 100))
            for label in (name, self._detail)])

    def show(self, detail, percent=None, bad=False):
        self._detail.config(text=detail, style="Bad.TLabel" if bad
                            else "Dim.TLabel")
        if percent is None:
            self._fill.place_forget()
        else:
            self._fill.place(relwidth=percent / 100, relheight=1)


class OneListLayout(PlainLayout):
    PROMPT = "Paste a link above, or type to search YouTube."

    def __init__(self, app=None):
        super().__init__(app)
        self._filter = ALL
        self._rows_shown = ROWS_AT_ONCE
        self._rows = {}  # what a row stands for -> its VideoRow
        self._redraw_id = None
        self._progress = ""  # how far the one download outside the queue is

    def close(self):
        super().close()
        if self._redraw_id is not None:
            self.app.root.after_cancel(self._redraw_id)
            self._redraw_id = None

    # ── The window ───────────────────────────────────────────────────

    def build(self, parent):
        app = self.app
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)
        header = ttk.Frame(parent, padding=(MARGIN_PX, 16, MARGIN_PX, 10))
        header.grid(row=0, column=0, sticky=tk.EW)
        self._build_header(header)
        tools = ttk.Frame(parent, padding=(MARGIN_PX, 0, MARGIN_PX, 10))
        tools.grid(row=1, column=0, sticky=tk.EW)
        self._build_tools(tools)
        # Made before the pages: loading the queue and history writes to it.
        footer = ttk.Frame(parent, style="Footer.TFrame",
                           padding=(MARGIN_PX, 8))
        footer.grid(row=4, column=0, sticky=tk.EW)
        self._build_footer(footer)
        pages = ttk.Frame(parent)
        pages.grid(row=2, column=0, sticky=tk.NSEW)
        self._build_notebook(pages, MARGIN_PX)
        self._build_disclaimer(parent, app.DISCLAIMER_WRAP_PX).grid(
            row=3, column=0, pady=6)
        # build_search_page, run by _build_notebook, made this list.
        self._around_player += [header, tools, footer, self._disclaimer]

    def _build_header(self, parent):
        app = self.app
        ttk.Label(parent, text="Snatch", style="Title.TLabel").pack(
            side=tk.LEFT, padx=(0, 16))
        slot = ttk.Frame(parent)
        slot.pack(side=tk.RIGHT)
        self._build_update_buttons(slot)
        for text, command in (("Go", self._go), ("Paste", app.paste_url)):
            ttk.Button(parent, text=text, command=command,
                       style="Quiet.TButton").pack(side=tk.RIGHT, fill=tk.Y,
                                                   padx=(10, 0))
        # One field does both jobs, so both shortcuts reach it.
        box = ttk.Entry(parent, textvariable=app.url_var, font=BIG_ENTRY)
        box.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6)
        box.bind("<Return>", lambda e: self._go())
        attach_context_menu(box)
        app.url_entry = app.search_entry = box

    def _build_tools(self, parent):
        app = self.app
        self._back = ttk.Button(parent, text="Back to my videos",
                                style="Quiet.TButton",
                                command=lambda: app._select_tab_at(0))
        self._filters = ttk.Frame(parent)
        self._filters.pack(side=tk.LEFT)
        self._nav = []
        for name in (ALL, UNFINISHED, FINISHED):
            button = ttk.Button(self._filters, text=name,
                                command=lambda name=name: self._pick(name))
            button.pack(side=tk.LEFT, padx=(0, 6))
            self._nav.append(button)
        ttk.Button(parent, text="Settings", style="Quiet.TButton",
                   command=app.open_settings).pack(side=tk.RIGHT)
        theme = ttk.Combobox(parent, textvariable=app.theme_var, width=12,
                             values=list(THEMES), state="readonly", font=BODY)
        theme.pack(side=tk.RIGHT, padx=(0, 8))
        theme.bind("<<ComboboxSelected>>", lambda e: app._change_theme())
        ttk.Label(parent, text="Theme", style="Dim.TLabel").pack(
            side=tk.RIGHT, padx=(0, 6))
        self._start_all = ttk.Button(parent, style="Link.TButton",
                                     command=lambda: app._process_queue(
                                         only=self._waiting()))
        self._forget_all = ttk.Button(parent, text="Remove all waiting",
                                      style="Link.TButton",
                                      command=lambda: app._remove_from_queue(
                                          self._waiting()))
        self._offered = []  # which of these three are packed
        self._clear_done = ttk.Button(parent, text="Clear history",
                                      style="Link.TButton",
                                      command=app._clear_history)

    def _waiting(self):
        return [e for e in self.app.download_queue if e["status"] == "Pending"]

    def _build_footer(self, parent):
        app = self.app
        top = ttk.Frame(parent, style="Footer.TFrame")
        top.pack(fill=tk.X)
        slot = ttk.Frame(top, style="Footer.TFrame")
        slot.pack(side=tk.RIGHT)
        self._build_open_folder(slot)
        self._build_status(top, "Footer.TLabel").pack(
            side=tk.LEFT, fill=tk.X, expand=True)

        line = ttk.Frame(parent, style="Footer.TFrame")
        line.pack(fill=tk.X, pady=(8, 0))
        for text, variable, values, label in (
                ("Speed limit", app.speed_limit_var, SPEED_LIMITS, speed_label),
                ("Videos at once", app.queue_at_once_var,
                 QUEUE_AT_ONCE_CHOICES, str)):
            labelled_menu(line, variable, values, 8, label).pack(
                side=tk.RIGHT, padx=(6, 0))
            ttk.Label(line, text=text, style="Footer.TLabel").pack(
                side=tk.RIGHT, padx=(20, 0))
        ttk.Label(line, text="Save to", style="Footer.Dim.TLabel").pack(
            side=tk.LEFT, padx=(0, 8))
        # A grid, so that a long path is what gives way, not the button.
        place = ttk.Frame(line, style="Footer.TFrame")
        place.pack(side=tk.LEFT)
        place.columnconfigure(0, weight=1)
        ttk.Label(place, textvariable=app.save_path_var,
                  style="Footer.TLabel").grid(row=0, column=0, sticky=tk.EW)
        self._change_folder = ttk.Button(
            place, text="Change", style="Footer.Link.TButton",
            command=app.browse_folder)
        self._change_folder.grid(row=0, column=1, padx=(8, 0))

        self._build_running(parent)
        # Never shown: the list holds these videos.
        unshown = ttk.Frame(parent)
        self.build_queue_list(unshown)
        app.queue_status_label = ttk.Label(unshown)

    def _page_changed(self, _event=None):
        """The filters belong to the list; other pages have a way back."""
        on_list = self.app._current_tab_position() == 0
        for widget, shown in ((self._filters, on_list),
                              (self._back, not on_list)):
            widget.pack(side=tk.LEFT) if shown else widget.pack_forget()
        self._draw_tools()

    def _go(self):
        """Look a link up, or search for anything else."""
        app = self.app
        text = app.url_var.get().strip()
        # fetch_formats warns about an empty box and a bare link.
        if (not text or app._is_valid_url(text)
                or BARE_LINK_RE.fullmatch(text)):
            app._select_tab_at(0)
            app.fetch_formats()
        else:
            app._select_tab_at(1)
            app.search_var.set(text)
            app._perform_search()

    def _search_channel(self, _event):
        """Enter in Channel: search it for the words in the one box."""
        app = self.app
        text = app.url_var.get().strip()
        if text and not (app._is_valid_url(text) or BARE_LINK_RE.fullmatch(text)):
            app.search_var.set(text)
        app._perform_search()

    # ── The list page ────────────────────────────────────────────────

    def build_download_page(self, parent):
        scroller = ScrollableFrame(
            parent, min_height=lambda: column.winfo_reqheight())
        scroller.pack(fill=tk.BOTH, expand=True)
        column = ttk.Frame(scroller.content, padding=(MARGIN_PX, 0))
        column.pack(fill=tk.X)
        # The content's own size is set by the scroller, so a row that comes
        # or goes is seen only here.
        column.bind("<Configure>", scroller._layout)

        new = ttk.Frame(column)
        new.pack(fill=tk.X)
        self._build_steps(new)
        found = self._found
        self._build_video(found)
        self._build_playlist(found)
        self.app.playlist_tree.config(height=6)
        self._choice = tk.StringVar(value=self.app.quality)
        self._chips = {}
        self._chip_line = ttk.Frame(found)
        self._chip_line.pack(fill=tk.X)
        self._all_formats = ttk.Frame(found)
        self._build_all_formats(self._all_formats)
        self.app.format_tree.config(height=7)
        act = self._build_actions(found)
        act.pack(fill=tk.X, pady=(14, 20))
        ttk.Button(act, text="Remove", style="Link.TButton",
                   command=lambda: self.app.url_var.set("")).pack(
                       side=tk.RIGHT)
        self._build_options(act).pack(side=tk.RIGHT)
        ttk.Separator(found).pack(fill=tk.X)

        self._list = ttk.Frame(column)
        self._list.pack(fill=tk.X, pady=(10, 0))
        self._older = ttk.Button(column, text="Show older videos",
                                 style="Link.TButton", command=self._show_older)
        self._show_prompt()

    def download(self):
        """Send the video on screen to the list, and start it there, so that
        it stays in view and can be tried again if it stops."""
        app = self.app
        choice = self._plain_choice()
        if app.playlist_entries or not (self._found_url and app.formats
                                        and choice):
            super().download()
            return
        url, formats = self._found_url, app.formats
        if app._refuse_if_busy() or not app._url_is_usable(url, ""):
            return
        entry = app._queue_video(url, app.video_title or url, choice)
        if entry is None:
            return
        entry["formats"] = formats  # so the sizes shown are the ones fetched
        app.url_var.set("")
        app._process_queue(only=[entry])

    # ── What the new video is offered in ─────────────────────────────

    def _show_chips(self, chips):
        for chip in self._chip_line.winfo_children():
            chip.destroy()
        self._chips = {}
        for choice, name, detail in chips:
            chip = Chip(self._chip_line, name, detail,
                        lambda choice=choice: self._chip_clicked(choice))
            chip.pack(side=tk.LEFT, padx=(0, 8))
            self._chips[choice] = chip

    def _chip_clicked(self, choice):
        if choice == MORE:
            self._show_all_formats(not self._all_formats.winfo_manager())
        else:
            self._chosen(choice)

    def _show_all_formats(self, show):
        if show:
            self._all_formats.pack(fill=tk.X, pady=(12, 0),
                                   after=self._chip_line)
        else:
            self._all_formats.pack_forget()

    def _set_choice(self, choice):
        super()._set_choice(choice)
        for each, chip in self._chips.items():
            chip.mark(each == (MORE if choice == FROM_LIST else choice))

    def _offer_formats(self):
        app = self.app
        found = heights(app.formats)
        offered = [line[0] for line in found]
        wanted = {*offered[:1], "1080p", "720p"}
        if offered:
            wanted.add(nearest_choice(app.quality, offered))
        picked = [line for line in found if line[0] in wanted]
        best = describe(BEST, app.formats)
        if not found and best:
            # The site does not say how large the picture is.
            picked = [(BEST, "Best quality", "", "", best[1])]
        chips = [(choice, " ".join(filter(None, (
                      "4K" if choice == "2160p" else choice_title(choice),
                      kind.upper()))), size)
                 for choice, _, kind, _, size in picked]
        sound = describe(SOUND, app.formats)
        if sound:
            chips.append((SOUND, "Sound only", sound[1]))
        plain = [chip[0] for chip in chips]
        chips.append((MORE, "More", f"{len(app.formats)} formats"))
        self._show_chips(chips)
        self._show_all_formats(False)
        # The full list may have come with a row marked; the choice wins.
        app.format_tree.selection_set(())
        app.download_btn.config(text="Download")
        self._set_choice(nearest_choice(app.quality, plain) if plain
                         else FROM_LIST)

    def _offer_playlist(self):
        self._show_chips(PLAYLIST_CHIPS)
        self._show_all_formats(False)
        self._set_choice(nearest_choice(self.app.quality, list(self._chips)))
        self.app.playlist_frame.pack(fill=tk.X, pady=(0, 12),
                                     before=self._chip_line)

    # ── The list ─────────────────────────────────────────────────────

    def queue_changed(self):
        self._list_changed()

    def history_changed(self):
        self._list_changed()

    def downloads_started(self):
        self._progress = ""
        self._list_changed()

    def downloads_ended(self):
        super().downloads_ended()
        self._list_changed()

    def show_progress(self, text):
        super().show_progress(text)
        self._progress = text
        self._list_changed()

    def _list_changed(self):
        """Draw the list once, however many changes come together."""
        if self._redraw_id is None:
            self._redraw_id = self.app.root.after_idle(self._draw_list)

    def _pick(self, name):
        self._filter = name
        self._rows_shown = ROWS_AT_ONCE
        self._draw_tools()
        self._draw_list()

    def _show_older(self):
        self._rows_shown += ROWS_AT_ONCE
        self._draw_list()

    def _draw_tools(self):
        """The filter in use, and the buttons that suit what is listed."""
        app = self.app
        for button in self._nav:
            button.config(style="PickedOn.TButton"
                          if button.cget("text") == self._filter
                          else "Quiet.TButton")
        on_list = app._current_tab_position() == 0
        # A video that is downloading has its bar and Cancel in the list.
        if app.active_jobs and (not on_list or self._filter == FINISHED):
            self._running.pack(fill=tk.X, pady=(8, 0))
        else:
            self._running.pack_forget()
        waiting = len(self._waiting())
        self._start_all.config(text=f"Download all {waiting} waiting"
                               if waiting > 1 else "Download the one waiting")
        busy = app.is_downloading or app.is_processing_queue
        wanted = [button for button, shown in (
            (self._start_all, waiting and not busy),
            (self._forget_all, waiting),
            (self._clear_done, self._filter == FINISHED)) if on_list and shown]
        # Only on a change: packing them again at every step made them blink.
        if wanted != self._offered:
            for button in self._offered:
                button.pack_forget()
            for button in wanted:
                button.pack(side=tk.RIGHT, padx=(0, 8))
            self._offered = wanted

    def _draw_list(self):
        """Bring the rows in line with the queue, the downloads and history."""
        if self._redraw_id is not None:
            self.app.root.after_cancel(self._redraw_id)
            self._redraw_id = None
        self._draw_tools()
        items = self._items()
        shown = items[:self._rows_shown]
        # The buttons are part of the key: a row is made again when what can
        # be done with it changes, and only reworded otherwise.
        wanted = [(key, tuple(text for text, _ in actions))
                  for key, _, actions, _ in shown]
        if wanted != list(self._rows):
            for row in self._rows.values():
                row.destroy()
            self._rows = {}
            for key, (_, title, actions, _) in zip(wanted, shown):
                self._rows[key] = VideoRow(self._list, title, actions)
                self._rows[key].pack(fill=tk.X)
            if not wanted:
                # An emptied frame keeps its height until it is told.
                self._list.config(height=1)
        for key, (_, _, _, state) in zip(wanted, shown):
            self._rows[key].show(**state)
        if len(items) > len(shown):
            self._older.pack(anchor=tk.W, pady=8)
        else:
            self._older.pack_forget()

    def _items(self):
        """(key, title, actions, state) for each video the filter keeps."""
        app = self.app
        items = []
        # Cancel stops every download and keeps waiting ones from starting, so
        # it says "all" when that is more than one download.
        alone = len(app.active_jobs) < 2 and not (
            app.is_processing_queue
            and any(e["status"] == "Pending" for e in app._running_rows()))
        cancel = ("Cancel" if alone else "Cancel all", app.cancel_download)
        if self._filter != FINISHED:
            for job in app.active_jobs:
                if job.entry is None:
                    # Joining is the one step that says nothing of itself.
                    detail = (f"Downloading, {self._progress}"
                              if self._progress else JOINING if job.percent
                              else "Downloading")
                    items.append((id(job), job.history_title or job.url,
                                  [cancel], {"detail": detail,
                                             "percent": job.percent}))
            # A Done row is in the history as well, so it is shown there.
            items += [self._queue_item(entry, cancel)
                      for entry in app.download_queue
                      if entry["status"] != "Done"]
        if self._filter != UNFINISHED:
            items += [self._history_item(i, entry)
                      for i, entry in enumerate(app._load_history())]
        return items

    def _queue_item(self, entry, cancel):
        app = self.app
        status = entry["status"]
        running = next((job for job in app.active_jobs
                        if job.entry is entry), None)
        words = quality_words(entry)
        quality = f", {words}" if words else ""
        start = lambda: app._process_queue(only=[entry])  # noqa: E731
        remove = ("Remove", lambda: app._remove_from_queue([entry]))
        busy = app.is_downloading or app.is_processing_queue
        if running:
            done = progress_text(running.percent, running.eta)
            state = {"detail": JOINING if status == "Merging"
                     else f"Downloading, {done}",
                     "percent": running.percent}
            actions = [cancel]
        elif status == "Pending":
            state = {"detail": f"Waiting{quality}"}
            actions = [remove] if busy else [("Start now", start), remove]
        else:
            reason = (entry.get("reason") or "Download failed").removeprefix(
                "ERROR: ")
            state = {"detail": f"Stopped: {reason}" if status == "Failed"
                     else "Stopped before it finished", "bad": True}
            actions = [remove] if busy else [("Try again", start), remove]
        return id(entry), entry.get("title") or entry["url"], actions, state

    def _history_item(self, position, entry):
        app = self.app
        # history.json can be edited by hand, so nothing is sure to be text.
        date, title, kind, path = (str(entry.get(name) or "") for name in
                                   ("date", "title", "format", "path"))
        kind = choice_title(kind)  # "best" is stored as that one word
        detail = f"Finished {date}".strip()
        actions = []
        if path:
            actions = [("Open file", lambda: app._open_history_file(path)),
                       ("Open folder", lambda: app._open_history_folder(path))]
        # Older entries hold the folder and not the file.
        if os.path.splitext(path)[1]:
            actions.append(("What's inside", lambda: self._look_inside(path)))
        return ((position, date, path, title),
                title or str(entry.get("url") or "Unknown"), actions,
                {"detail": f"{detail}, {kind}" if kind else detail})

    def _look_inside(self, path):
        app = self.app
        app.media_file_var.set(path)
        app._select_tab_at(2)
        app.analyze_media_file()

    # ── Search page ──────────────────────────────────────────────────

    def build_search_page(self, parent):
        page = ttk.Frame(parent, padding=(MARGIN_PX, 0, MARGIN_PX, 8))
        page.pack(fill=tk.BOTH, expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=3, uniform="rows")
        page.rowconfigure(2, weight=2, uniform="rows")
        self.make_search_variables()
        filters = ttk.Frame(page)
        filters.grid(row=0, column=0, sticky=tk.EW, pady=(0, 10))
        self._build_search_filters(filters)
        self.app.search_channel_entry.bind("<Return>", self._search_channel)

        middle = ttk.Frame(page)
        middle.grid(row=1, column=0, sticky=tk.NSEW)
        side = ttk.Frame(middle)
        side.pack(side=tk.RIGHT, fill=tk.Y, padx=(20, 0))
        self._build_search_actions(side, stacked=True).pack(anchor=tk.N)
        self._search_status(side).pack(anchor=tk.W, pady=(12, 0))
        player = ttk.Frame(middle)
        player.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.build_player(player)

        results = ttk.Frame(page)
        results.grid(row=2, column=0, sticky=tk.NSEW, pady=(12, 0))
        self._build_results(results)
        self.app.search_tree.config(height=1)
        self._search_page = page
        self._player_box, self._search_side = player, side
        self._around_player = [filters, results]

    def fullscreen_changed(self, on):
        """Leave only the player on screen, and put the rest back after."""
        for widget in self._around_player:
            widget.grid_remove() if on else widget.grid()
        if on:
            self._search_side.pack_forget()
        else:
            self._search_side.pack(side=tk.RIGHT, fill=tk.Y, padx=(20, 0),
                                   before=self._player_box)
        self._search_page.rowconfigure(2, weight=0 if on else 2,
                                       uniform="" if on else "rows")
