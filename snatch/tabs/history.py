"""History tab UI and download history management"""

import os
import tkinter as tk
from tkinter import messagebox
from datetime import datetime

from ..layouts.base import Layout
from ..logging_setup import get_logger
from ..quality import choice_title
from ..utils import clear_treeview, read_json_file, write_private_json
from ..utils import open_or_report

log = get_logger(__name__)


class HistoryTabMixin:
    """Mixin providing the History tab UI and logic."""

    layout = Layout()  # the app has its own

    MAX_HISTORY_ENTRIES = 200
    # In-memory cache to avoid repeated disk reads. Per instance: the methods
    # assign self._history_cache, so this is only the default, and the app
    # clears its own copy on close (SNAT-0110).
    _history_cache = None

    # ── History helpers ──────────────────────────────────────────────

    def _load_history(self):
        """Load history from cache or JSON file"""
        if self._history_cache is not None:
            return self._history_cache
        # Nothing here may raise. _load_history_into_tree calls this from
        # _create_history_tab, which runs inside SnatchApp.__init__ — so an
        # unreadable or malformed history.json used to stop the app launching
        # at all, with no UI route to repair it. Only FileNotFoundError and
        # JSONDecodeError were caught; PermissionError, UnicodeDecodeError,
        # IsADirectoryError and valid-but-wrong-shaped JSON all escaped.
        self._history_cache = []
        data = read_json_file(self.history_file, set_aside_as=list)
        self._history_cache = [e for e in data or [] if isinstance(e, dict)]
        return self._history_cache

    def _save_history(self, history):
        """Save history to disk, then update the cache. False if it failed.

        The order matters: the cache used to be assigned first, so a failed
        write left memory and disk disagreeing and the user looking at a
        healthy list that was not saved. And the failure was swallowed
        entirely, so both callers reported success.
        """
        try:
            write_private_json(self.history_file, history)
        except OSError as exc:
            log.warning("Could not save %s", self.history_file, exc_info=True)
            if hasattr(self, "status_var"):
                self.status_var.set(f"Could not save history: {exc.strerror or exc}")
            return False
        self._history_cache = history
        return True

    def _add_history_entry(self, title, url, fmt, path):
        """Add a new download to history. False if it could not be saved."""
        # Read again: another Snatch window may have added its own since.
        before = self._history_cache
        self._history_cache = None
        history = self._load_history()
        entry = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "title": title or "Unknown",
            "url": url,
            "format": fmt,
            "path": path,
        }
        # A new list, not insert() on the cached one: mutating the cache
        # before the write meant a failed save still showed the entry.
        history = [entry] + history[:self.MAX_HISTORY_ENTRIES - 1]
        saved = self._save_history(history)
        if not saved and before is not None:
            self._history_cache = before
        self._load_history_into_tree()
        return saved

    def _load_history_into_tree(self):
        """Populate the history treeview from cached history"""
        if not hasattr(self, "history_tree"):
            return
        clear_treeview(self.history_tree)
        history = self._load_history()
        for entry in history:
            self.history_tree.insert("", tk.END, values=(
                entry.get("date", ""),
                entry.get("title", ""),
                # "best" is stored as that one word. Edited by hand, it may
                # not be text at all.
                choice_title(str(entry.get("format") or "")),
                entry.get("path", ""),
            ))
        self.layout.history_changed()

    @staticmethod
    def _safe_resolve_path(path):
        """Resolve a path to its real location, rejecting suspicious paths"""
        if not path:
            return None
        # Checked on the INPUT, before realpath. os.path.realpath raises
        # ValueError on an embedded null byte, so a check on its RESULT was
        # unreachable and the function raised where its callers -- both of
        # which test `if resolved` -- expect None. Found by tests/ on its
        # first run (SNAT-0020).
        if "\x00" in path:
            return None
        return os.path.realpath(path)

    def _history_open_file(self):
        """Open the selected history entry's location"""
        sel = self.history_tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Select a history entry first")
            return
        self._open_history_file(self.history_tree.set(sel[0], "path"))

    def _open_history_file(self, path):
        resolved = self._safe_resolve_path(path)
        # A file for entries that recorded one; older entries hold only the
        # folder, which opens as well.
        if resolved and (os.path.isfile(resolved) or os.path.isdir(resolved)):
            open_or_report(resolved, "the file")
        else:
            messagebox.showwarning("Not Found", f"Path not found:\n{path}")

    def _history_open_folder(self):
        """Open folder for selected history entry"""
        sel = self.history_tree.selection()
        if not sel:
            messagebox.showinfo("Info", "Select a history entry first")
            return
        self._open_history_folder(self.history_tree.set(sel[0], "path"))

    def _open_history_folder(self, path):
        resolved = self._safe_resolve_path(path)
        # path may name a file since moved: the folder it was in still helps.
        if resolved and not os.path.isdir(resolved):
            resolved = os.path.dirname(resolved)
        if resolved and os.path.isdir(resolved):
            open_or_report(resolved, "the folder")
        else:
            messagebox.showwarning("Not Found", f"Folder not found:\n{path}")

    def _clear_history(self):
        """Clear all download history"""
        if messagebox.askyesno("Clear History", "Delete all download history?"):
            self._save_history([])  # Also updates cache
            self._load_history_into_tree()
