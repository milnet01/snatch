"""YouTube search logic for the Search tab"""

import base64
import json
import re
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox
from urllib.parse import quote

from ..utils import format_duration, format_view_count, clear_treeview
from ..cookies import run_lookup
from ..downloader import shown_error
from ..logging_setup import get_logger
from ..layouts.base import Layout
from ..quality import best_spec

log = get_logger(__name__)

# A --flat-playlist search measured 3.3 s for 20 results on 2026-08-19.
# This bounds a search that has stopped answering, not a normal one.
SEARCH_TIMEOUT_SEC = 120
# Duration filter boundaries, in seconds, matching the combobox labels:
# Short (< 4 min), Medium (4-20 min), Long (> 20 min).
SHORT_MAX_SEC = 4 * 60
MEDIUM_MAX_SEC = 20 * 60
# One full extraction, run for the single row a user clicks: measured 4.1 s
# on 2026-09-03. This bounds one that has stopped answering.
DATE_FETCH_TIMEOUT_SEC = 60
# One playlist's page, asked for its picture; normally about 3 s.
PLAYLIST_PICTURE_TIMEOUT_SEC = 30

# What the search page's menus offer. The code matches on these labels.
SEARCH_CATEGORIES = ("Any", "Trailer", "Gameplay", "Review", "Walkthrough")
DURATION_CHOICES = ("Any", "Short (< 4 min)", "Medium (4-20 min)",
                    "Long (> 20 min)")
SORT_CHOICES = ("Relevance", "Upload Date")
RESULT_COUNTS = ("10", "20", "50")

# YouTube's own pages. Any other single name after youtube.com/ is a channel,
# as old links have it. These are yt-dlp's list (_RESERVED_NAMES,
# 2026.12.22.232701), "redirect", and all of "t", not only "t/terms".
YOUTUBE_PAGES = (
    "about", "account", "browse", "c", "channel", "clip", "e", "embed",
    "explore", "feed", "feeds", "get_video_info", "hashtag", "iframe_api",
    "index", "live", "logout", "movies", "oembed", "oops", "playlist",
    "redirect", "results", "s/player", "search", "shared", "shorts", "signin",
    "source", "storefront", "t", "trending", "upload", "user", "v", "w",
    "watch", "watch_popup")
# A link to a channel, in any of the shapes YouTube has given them.
CHANNEL_LINK_RE = re.compile(
    r"(?:\A|[/.])youtube\.com/(@[^/?#\s]+|(?:channel|c|user)/[^/?#\s]+"
    rf"|(?!(?:{'|'.join(YOUTUBE_PAGES)})(?:[/?#\s]|\Z))[^@/?#\s]+)",
    re.IGNORECASE)
ANY_LINK_RE = re.compile(r"://|(?:\A|\.)youtu(?:be\.com|\.be)(?:/|\Z)",
                         re.IGNORECASE)

# How long the selection must hold still before its upload date is fetched,
# so arrowing through the list does not start a yt-dlp run per row.
DATE_FETCH_DEBOUNCE_MS = 350

# The "Uploaded" filter's labels, in combobox order, with YouTube's own
# upload-date bucket numbers (SNAT-0072). Verified 2026-09-25: each bucket's
# top results, fully extracted, were uploaded inside it. YouTube offers these
# five and no others, so "last 2 weeks" is not expressible.
UPLOADED_BUCKETS = {
    "Any": None,
    "Last hour": 1,
    "Today": 2,
    "This week": 3,
    "This month": 4,
    "This year": 5,
}


def search_filter_code(bucket, sort_by_date):
    """YouTube's sp= value for an upload-date bucket, or None for no filter.

    sp is a base64 protobuf that YouTube publishes no spec for: field 1 is
    the sort (2 = upload date), field 2 a message whose field 1 is the
    upload-date bucket. EgIIAw== decodes to exactly that shape for "this
    week". With a bucket set, YouTube keeps the filter but was measured not
    to order strictly newest-first, so the sort is sent and not relied on.
    """
    if bucket is None:
        return None
    raw = (b"\x08\x02" if sort_by_date else b"") + bytes((0x12, 2, 0x08, bucket))
    return base64.b64encode(raw).decode("ascii")


def build_search_target(query, channel, count, sort, uploaded):
    """Return what yt-dlp is asked to list, or raise ValueError to refuse.

    A channel search goes through /@handle/search, which takes no sp=, so an
    upload-date filter cannot apply there: refused rather than silently
    ignored.
    """
    bucket = UPLOADED_BUCKETS[uploaded]
    if channel:
        if bucket is not None:
            raise ValueError("The Uploaded filter works on a normal search, "
                             "not inside one channel. Clear the Channel box "
                             "or set Uploaded to Any.")
        link = CHANNEL_LINK_RE.search(channel)
        if not link and ANY_LINK_RE.search(channel):
            raise ValueError("That is not a link to a YouTube channel. Type "
                             "the channel's name, or paste a link to its page.")
        handle = link[1] if link else "@" + quote(channel.removeprefix("@"))
        if query:
            return f"https://www.youtube.com/{handle}/search?query={quote(query, safe='')}"
        return f"https://www.youtube.com/{handle}/videos"
    if bucket is not None:
        code = search_filter_code(bucket, sort == "Upload Date")
        return (f"https://www.youtube.com/results?search_query={quote(query, safe='')}"
                f"&sp={quote(code, safe='')}")
    prefix = f"ytsearchdate{count}" if sort == "Upload Date" else f"ytsearch{count}"
    return f"{prefix}:{query}"


def _entry_url(entry):
    """The link Play, Download and the date fetch open for a flat search row.

    The flat search can return a bare video id, which is made a YouTube link.
    "" when the row names nothing.
    """
    url = entry.get("url") or entry.get("webpage_url") or ""
    if url and not url.startswith("http"):
        url = f"https://www.youtube.com/watch?v={url}"
    return url


def is_playlist_row(entry):
    """A flat search row that is a playlist or channel tab, not a video."""
    return entry.get("ie_key") == "YoutubeTab"


def _format_upload_date(value):
    """yt-dlp's YYYYMMDD as YYYY-MM-DD; anything else as blank."""
    value = str(value or "")
    if len(value) == 8 and value.isdigit():
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    return ""


def _matches_duration(seconds, duration_filter):
    """True if a result of `seconds` length passes the Duration combobox.

    An unknown duration (None, e.g. a live stream) counts as 0 and so
    passes only "Short", which is how the filter has always treated it.
    """
    dur = seconds or 0
    if duration_filter.startswith("Short"):
        return dur < SHORT_MAX_SEC
    if duration_filter.startswith("Medium"):
        return SHORT_MAX_SEC <= dur <= MEDIUM_MAX_SEC
    if duration_filter.startswith("Long"):
        return dur > MEDIUM_MAX_SEC
    return True


class SearchTabMixin:
    """Mixin providing the Search tab UI and logic.
    Expects the host class to provide root, _get_base_cmd(),
    _get_cookie_args(), _cookie_state(), _play_in_mpv(), url_var, notebook,
    and other shared state.
    """

    # Replaced by the real one when the window is built.
    layout = Layout()
    # Upload-date fetch state (SNAT-0107): the pending debounce, whether one
    # extraction is running, and the one request waiting behind it.
    _date_after_id = None
    _date_running = False
    _date_wanted = None

    def _on_seek_press(self):
        """Mark that the user is dragging the seek bar"""
        self._user_seeking = True

    # ── Search animation ─────────────────────────────────────────────

    _SEARCH_ANIM_FRAMES = ("Searching.", "Searching..", "Searching...",
                           "Searching....", "Searching.....", "Searching......")
    _SEARCH_ANIM_MS = 400

    def _start_search_anim(self):
        """Start cycling-dots animation in the status label"""
        # Cancel any loop already running. _tick_search_anim overwrites
        # _search_anim_id, so a second loop makes the first uncancellable and
        # it rewrites the status label every 400 ms forever -- overwriting the
        # "N results" line the search finishes with. See SNAT-0049.
        self._stop_search_anim()
        self._search_anim_step = 0
        self._search_anim_id = self.root.after(0, self._tick_search_anim)

    def _tick_search_anim(self):
        """Advance one animation frame"""
        frames = self._SEARCH_ANIM_FRAMES
        self.search_status_var.set(frames[self._search_anim_step % len(frames)])
        self._search_anim_step += 1
        self._search_anim_id = self.root.after(self._SEARCH_ANIM_MS,
                                               self._tick_search_anim)

    def _stop_search_anim(self):
        """Cancel the animation loop"""
        anim_id = getattr(self, "_search_anim_id", None)
        if anim_id is not None:
            self.root.after_cancel(anim_id)
            self._search_anim_id = None

    # ── Search logic ────────────────────────────────────────────────

    def _perform_search(self):
        """Search YouTube using yt-dlp"""
        # Without this, two clicks start two yt-dlp subprocesses, and the tree
        # can end up showing one search's rows while self.search_results holds
        # the other's -- so Download and Play act on a different video from the
        # one highlighted. Same guard start_download already uses (SNAT-0049).
        if self.is_searching:
            messagebox.showwarning("Busy", "A search is already in progress")
            return

        query = self.search_var.get().strip()
        channel = self.search_channel_var.get().strip()
        if not query and not channel:
            messagebox.showwarning("Warning", "Please enter a search query or channel")
            return

        category = self.search_category_var.get()
        if category != "Any" and query:
            query = f"{query} {category.lower()}"

        count = int(self.search_count_var.get())
        try:
            search_target = build_search_target(
                query, channel, count, self.search_sort_var.get(),
                self.search_uploaded_var.get())
        except ValueError as exc:
            messagebox.showwarning("Search", str(exc))
            return

        # A date fetch still running for the previous search must not write
        # into this one's rows; it checks this number before it does.
        self._search_generation = getattr(self, "_search_generation", 0) + 1
        self.search_results = []  # Free old results before new search
        clear_treeview(self.search_tree)
        self._start_search_anim()

        self.is_searching = True
        # Read on this thread and passed in. Depending on the _tkinter build,
        # a .get() from a worker either takes the Tcl lock or raises
        # RuntimeError; test_thread_discipline.py fails any worker that
        # reads a Tk variable, so values go in as arguments.
        thread = threading.Thread(
            target=self._search_thread,
            args=(search_target, count, self.search_duration_var.get(),
                  self._cookie_state(), self._search_generation))
        thread.daemon = True
        thread.start()

    def _search_thread(self, search_target, max_results, duration_filter,
                       cookie_state, generation=None):
        """Run yt-dlp search in background.

        `generation` is the token _perform_search issued. Clearing the search
        or starting another bumps it, and a result that arrives under an older
        one is dropped on the main thread (SNAT-0107).
        """
        if generation is None:
            generation = getattr(self, "_search_generation", 0)
        try:
            log.info("Searching: %s", search_target)
            # --flat-playlist lists the results without fully extracting every
            # video. Measured 2026-08-19 on a 20-result search: 3.3s / 23 KB
            # with it, ~40s / 11.5 MB without. The slow path made the UI look
            # hung behind a "Searching..." label with no output for most of a
            # minute. The cost is that entries carry no height/resolution, so
            # that column stays blank; everything else the results table and
            # the Play/Download buttons need (title, channel, duration,
            # view_count, url) is present.
            # Checked 2026-09-02 against both channel forms this builds
            # (/@handle/videos and /@handle/search?query=): each returns flat
            # `_type: url` video entries, not a nested tab playlist, so the
            # one-level walk below is right for every target it is given.
            query = ["-J", "--flat-playlist", "--playlist-end",
                     str(max_results), "--", search_target]
            cookie_args = self._get_cookie_args(cookie_state, search_target)
            result = run_lookup(self._get_base_cmd(), cookie_args, query,
                                SEARCH_TIMEOUT_SEC)
            # Partly failed searches still list what they found.
            if (result.returncode != 0 and cookie_args
                    and result.stdout.strip() in ("", "null")):
                log.info("Searching again without cookies: %s",
                         shown_error(result.stderr))
                try:
                    retry = run_lookup(self._get_base_cmd(), [], query,
                                       SEARCH_TIMEOUT_SEC)
                    if retry.returncode == 0:
                        self._skip_cookies(search_target, cookie_args,
                                           result.stderr)
                    result = retry
                except subprocess.TimeoutExpired:
                    pass  # the first reason is reported below

            # Try parsing results even on non-zero exit (partial failures
            # like age-restricted videos still yield valid JSON output)
            if not result.stdout or not result.stdout.strip():
                self.root.after(0, lambda result=result, generation=generation:
                                self._search_error(result.stderr, generation))
                return

            try:
                data = json.loads(result.stdout)
            except json.JSONDecodeError:
                self.root.after(0, lambda result=result, generation=generation:
                                self._search_error(result.stderr, generation))
                return

            # yt-dlp emits JSON null here for a playlist with no listable
            # children, so a [] default does not help: `for entry in entries`
            # raises TypeError. Individual elements are null for deleted,
            # private and region-blocked videos, and entry.get() then raises
            # AttributeError -- in _display_search_results that is an
            # unhandled Tk traceback with the tree half-populated (SNAT-0050).
            # The whole reply is null when the search itself failed.
            entries = [e for e in ((data or {}).get("entries") or [])
                       if isinstance(e, dict)]
            del data  # Free large JSON response

            if not entries and result.returncode != 0:
                self.root.after(0, lambda result=result, generation=generation:
                                self._search_error(result.stderr, generation))
                return

            if duration_filter != "Any":
                entries = [e for e in entries
                           if _matches_duration(e.get("duration"), duration_filter)]

            # search_results is assigned in _display_search_results instead of
            # here, so it lands on the main thread in the same step as the tree
            # rows. Assigned here, a theme switch could clear it between this
            # line and the callback, leaving a populated tree whose every row
            # reported "Select a search result first" (SNAT-0049).
            self.root.after(0, lambda entries=entries, generation=generation:
                                self._display_search_results(entries, generation))

        except subprocess.TimeoutExpired:
            self.root.after(0, lambda generation=generation:
                                self._search_error("Search timed out", generation))
        except Exception as e:
            log.exception("Search failed")
            self.root.after(0, lambda e=e, generation=generation:
                                self._search_error(str(e), generation))

    def _stale_search(self, generation):
        """True when a newer search or a Clear has replaced this one."""
        return (generation is not None
                and generation != getattr(self, "_search_generation", 0))

    def _display_search_results(self, entries, generation=None):
        """Populate search results treeview"""
        if self._stale_search(generation):
            return
        log.info("The search found %d results", len(entries))
        self.is_searching = False
        self._stop_search_anim()
        self.search_results = entries
        clear_treeview(self.search_tree)

        for i, entry in enumerate(entries, 1):
            title = entry.get("title") or "Unknown"
            if is_playlist_row(entry):
                # The flat search gives a playlist no channel, duration or
                # views, and "?" in all three read as a fault (SNAT-0077).
                values = (i, title, "", "Playlist", "", "")
            else:
                values = (i, title,
                          entry.get("channel") or entry.get("uploader") or "",
                          format_duration(entry.get("duration")),
                          format_view_count(entry.get("view_count")),
                          _format_upload_date(entry.get("upload_date")))
            self.search_tree.insert("", tk.END, iid=str(i), values=values)

        self.search_status_var.set(f"{len(entries)} results")
        self.layout.results_shown()

    def _search_error(self, message, generation=None):
        if self._stale_search(generation):
            return
        display = shown_error(str(message))
        log.warning("The search failed: %s", display)
        self.is_searching = False
        self._stop_search_anim()
        self.search_status_var.set("Search failed")
        messagebox.showerror("Search Error", display)

    def _abandon_search(self):
        """Let a running search come to nothing."""
        self._stop_search_anim()
        self._search_generation = getattr(self, "_search_generation", 0) + 1
        # It will never report back, so it must not keep Search blocked.
        self.is_searching = False
        self._cancel_date_fetches()

    def _clear_search(self):
        """Clear search field and results"""
        self._abandon_search()
        self.search_var.set("")
        self.search_channel_var.set("")
        clear_treeview(self.search_tree)
        self.search_results = []
        self.search_status_var.set("")

    def _on_search_select(self, event):
        """Update now-playing label with selected result title"""
        sel = self.search_tree.selection()
        if not sel:
            return
        idx = int(sel[0]) - 1
        if idx < len(self.search_results):
            entry = self.search_results[idx]
            # `or`: a null title raised TypeError on the slice below.
            title = entry.get("title") or ""
            self.now_playing_var.set(f"Selected: {title[:50]}")
            self._schedule_upload_date(idx, entry)

    def _schedule_upload_date(self, idx, entry):
        """Ask for the selected row's date once the selection holds still.

        Arrowing through the list fires a selection event per row, and each
        used to start a yt-dlp run. Only the row left selected for
        DATE_FETCH_DEBOUNCE_MS is fetched (SNAT-0107).
        """
        if self._date_after_id is not None:
            self.root.after_cancel(self._date_after_id)
        self._date_after_id = self.root.after(
            DATE_FETCH_DEBOUNCE_MS, lambda idx=idx, entry=entry:
                self._date_debounce_fired(idx, entry))

    def _date_debounce_fired(self, idx, entry):
        self._date_after_id = None
        self._fetch_upload_date(idx, entry)

    def _cancel_date_fetches(self):
        """Forget a waiting date request; a running one is dropped on arrival."""
        if self._date_after_id is not None:
            self.root.after_cancel(self._date_after_id)
            self._date_after_id = None
        self._date_wanted = None

    def _fetch_upload_date(self, idx, entry):
        """Fill one row's Uploaded cell, off the GUI thread (SNAT-0071).

        The flat search returns no dates, and a full extraction costs about
        4 s a video, so it is paid only for a row someone clicks. Playlists
        are skipped: extracting one reads every video in it.
        """
        if is_playlist_row(entry) or entry.get("upload_date") or entry.get("_date_pending"):
            return
        if idx >= len(self.search_results) or self.search_results[idx] is not entry:
            return  # the rows were replaced while this waited
        url = _entry_url(entry)
        if not url.startswith(("http://", "https://")):
            return
        # One extraction at a time: the latest request waits for the running
        # one, and replaces any older request that was waiting.
        if self._date_running:
            self._date_wanted = (idx, entry)
            return
        self._date_running = True
        entry["_date_pending"] = True
        self.search_tree.set(str(idx + 1), "uploaded", "…")
        generation = getattr(self, "_search_generation", 0)
        cookie_state = self._cookie_state()  # read here, on the GUI thread

        def worker():
            date = ""
            try:
                done = run_lookup(
                    self._get_base_cmd(), self._get_cookie_args(cookie_state, url),
                    ["--skip-download", "--print", "%(upload_date)s",
                     "--", url], DATE_FETCH_TIMEOUT_SEC)
                lines = done.stdout.strip().splitlines()
                date = lines[-1] if lines else ""
            except subprocess.TimeoutExpired:
                log.warning("Upload date fetch timed out for %s", url)
            except Exception:
                log.exception("Upload date fetch failed for %s", url)
            self.root.after(0, lambda generation=generation, idx=idx, entry=entry,
                date=date: self._show_upload_date(
                    generation, idx, entry, date))

        threading.Thread(target=worker, daemon=True).start()

    def _show_upload_date(self, generation, idx, entry, date):
        """Main-thread half of _fetch_upload_date."""
        entry.pop("_date_pending", None)
        self._date_running = False
        wanted, self._date_wanted = self._date_wanted, None
        if wanted is not None:
            self._fetch_upload_date(*wanted)
        if generation != getattr(self, "_search_generation", 0):
            return  # a newer search replaced these rows
        if idx >= len(self.search_results) or self.search_results[idx] is not entry:
            return
        entry["upload_date"] = date if date.isdigit() else ""
        if self.search_tree.exists(str(idx + 1)):
            self.search_tree.set(str(idx + 1), "uploaded",
                                 _format_upload_date(entry["upload_date"]) or "unknown")
            self.layout.result_dated(str(idx + 1))

    def _playlist_pictures(self, entry, cookie_state):
        """Give a playlist's row its pictures. Worker thread.

        A flat search names none for a playlist, so this asks for its page:
        about 3 s each, measured 2026-12-23.
        """
        url = _entry_url(entry)
        if not url.startswith(("http://", "https://")):
            return
        done = run_lookup(
            self._get_base_cmd(), self._get_cookie_args(cookie_state, url),
            ["-J", "--flat-playlist", "--playlist-end", "1", "--", url],
            PLAYLIST_PICTURE_TIMEOUT_SEC)
        entry["thumbnails"] = json.loads(done.stdout).get("thumbnails")

    def _get_selected_search_url(self):
        """URL and title of the selected search result.

        With nothing usable selected it tells the user and returns
        (None, None), so a caller only has to stop.
        """
        sel = self.search_tree.selection()
        if sel:
            idx = int(sel[0]) - 1
            if idx < len(self.search_results):
                entry = self.search_results[idx]
                url = _entry_url(entry)
                if url:
                    return url, entry.get("title") or "Unknown"
        messagebox.showinfo("Info", "Select a search result first")
        return None, None

    def _download_search_result(self):
        """Download the selected search result with best format"""
        if self._refuse_if_busy():
            return
        url, title = self._get_selected_search_url()
        if not url:
            return
        self.url_var.set(url)
        self.notebook.select(self.download_tab)
        self._remember_title(url, title)
        self.quick_download(best_spec(), label="best")

    def _queue_search_result(self, choice=None):
        """Add the selected result to the download queue."""
        url, title = self._get_selected_search_url()
        if not url:
            return
        if self._queue_video(url, title, choice):
            self.search_status_var.set("Added to the queue")

    def _load_search_to_download(self):
        """Load selected result into Download tab and fetch formats"""
        url, title = self._get_selected_search_url()
        if not url:
            return
        self.url_var.set(url)
        self.notebook.select(self.download_tab)
        self.fetch_formats()

    def _play_search_result(self):
        """Play the selected search result in the embedded player"""
        url, title = self._get_selected_search_url()
        if not url:
            return
        self._play_in_mpv(url, title)
