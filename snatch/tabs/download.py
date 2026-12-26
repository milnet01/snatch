"""What the download page's buttons and fields do"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox

from ..widgets import ToggleSwitch
from ..utils import choose_path, lower_link_scheme, open_or_report
from ..logging_setup import get_logger

log = get_logger(__name__)


class DownloadTabMixin:
    """Mixin providing the download page's behaviour: paste, folders, cookies
    and drag and drop. The page itself is built by a layout (snatch/layouts/).
    """

    # ── Download tab helpers ────────────────────────────────────────

    def _make_toggle(self, parent, **kwargs):
        """A ToggleSwitch, recorded so _cleanup_toggles can reach it."""
        toggle = ToggleSwitch(parent, **kwargs)
        self._toggles.append(toggle)
        return toggle

    def _on_browser_changed(self):
        """Clear cookies file when a browser is selected for extraction"""
        if self.browser_var.get() != "none":
            self.cookies_file_var.set("")

    def paste_url(self):
        """Paste clipboard contents into the URL field"""
        try:
            clipboard = self.root.clipboard_get()
            if clipboard:
                self.url_var.set(clipboard.strip())
        except tk.TclError:
            pass

    def _show_settings_change(self):
        """The Settings window, if open, shows the same values."""
        if self._settings_window is not None:
            self._settings_window.refresh()

    def browse_folder(self):
        """Ask for the folder to save to."""
        initial_dir = self.save_path_var.get()

        def use(path):
            self.save_path_var.set(path)
            self._show_settings_change()

        choose_path(
            self.root, use,
            lambda: filedialog.askdirectory(initialdir=initial_dir),
            directory=True, initial_dir=initial_dir,
            title="Select Save Location")

    def browse_cookies_file(self):
        """Ask for a cookies.txt file."""
        initial_dir = os.path.expanduser("~")

        def use(path):
            self.cookies_file_var.set(path)
            self.browser_var.set("none")
            self._show_settings_change()

        choose_path(
            self.root, use,
            lambda: filedialog.askopenfilename(
                initialdir=initial_dir, title="Select cookies.txt file",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]),
            initial_dir=initial_dir, title="Select cookies.txt file",
            file_filter=["Text files (*.txt) | *.txt", "All files | *"])

    def _open_download_folder(self):
        """Open the folder of the last download"""
        path = self.last_download_path or self.save_path_var.get()
        resolved = os.path.realpath(path)
        if os.path.isdir(resolved):
            open_or_report(resolved, "the folder")
        elif os.path.isfile(resolved):
            open_or_report(os.path.dirname(resolved), "the folder")
        else:
            fallback = os.path.realpath(self.save_path_var.get())
            if os.path.isdir(fallback):
                open_or_report(fallback, "the folder")
            else:
                messagebox.showwarning("Not Found",
                                       f"Folder not found:\n{fallback}")

    def _setup_drag_drop(self):
        """Register URL entry as drag & drop target"""
        from tkinterdnd2 import DND_TEXT
        try:
            self.url_entry.drop_target_register(DND_TEXT)
            self.url_entry.dnd_bind("<<Drop>>", self._on_url_drop)
        except Exception:
            log.debug("Drag-and-drop registration failed; the URL entry "
                      "stays type-only", exc_info=True)

    def _on_url_drop(self, event):
        """Handle dropped URL - validate before accepting"""
        data = event.data.strip()
        # Tk wraps dropped text containing spaces in braces.
        if data.startswith("{") and data.endswith("}"):
            data = data[1:-1]
        data = lower_link_scheme(data.strip())
        if self._is_valid_url(data):
            self.url_var.set(data)
        else:
            self.status_var.set("Dropped text is not a valid URL")
