"""Main application class composing all mixins"""

import os
import re
import tkinter as tk
from tkinter import ttk, messagebox

from . import HAS_DND, __version__
from .platform_utils import app_data_dir, is_macos, resource_path
from .theme import THEMES, get_theme, set_theme, setup_styles
from .utils import (close_dialogs, lower_link_scheme, open_or_report,
                    read_json_file, set_aside_files, text_value,
                    tighten_user_data_permissions, toggle_value,
                    unread_files, write_private_json)
from .player import PlayerMixin
from .version import VersionMixin
from .cookies import BROWSERS, drop_cookies
from .downloader import SPEED_LIMITS, DownloaderMixin
from .layouts.registry import DEFAULT_LAYOUT, LAYOUTS
from .quality import BEST, is_choice
from .settings_window import SettingsWindow
from .tabs.download import DownloadTabMixin
from .tabs.search import SearchTabMixin
from .tabs.media_info import MediaInfoTabMixin
from .tabs.history import HistoryTabMixin
from .logging_setup import (describe_log, get_logger, is_logging, log_path,
                            start_logging, stop_logging)
from .update_installer import cleanup_stale, detect_installer
from .instance_lock import InstanceLock

log = get_logger(__name__)

# Where Donate leads. .github/FUNDING.yml is the source of truth, but it is not
# bundled, so the app cannot read it; tests/test_donate_links.py holds these to it.
DONATE_LINKS = (
    ("GitHub Sponsors", "https://github.com/sponsors/milnet01"),
    ("Patreon", "https://patreon.com/AntsProjectsHub"),
    ("PayBru", "https://paybru.co.za/tip/ants-projects-hub"),
)

# Shown along the bottom of the window. The README carries the same text,
# and so do the project website and trailers, so change all of them together.
DISCLAIMER = (
    "Only download videos you have the right to download. Respect copyright "
    "and each site's terms of service. Snatch is not affiliated with or "
    "endorsed by YouTube, Google, any other site it works with, or the "
    "yt-dlp project it is built on."
)


class SnatchApp(DownloadTabMixin, SearchTabMixin, MediaInfoTabMixin,
               HistoryTabMixin, PlayerMixin, VersionMixin, DownloaderMixin):

    # The narrowest the window gets. The disclaimer wraps at that less a
    # margin each side, so it is not cut off.
    MIN_WINDOW_WIDTH = 1000
    MIN_WINDOW_HEIGHT = 750
    DISCLAIMER_WRAP_PX = MIN_WINDOW_WIDTH - 40
    DISCLAIMER = DISCLAIMER

    def __init__(self, root):
        self.root = root
        self.root.title(f"Snatch v{__version__}")
        self.root.resizable(True, True)
        self.root.minsize(self.MIN_WINDOW_WIDTH, self.MIN_WINDOW_HEIGHT)

        # Variables
        self.url_var = tk.StringVar()
        self.url_var.trace_add("write", self._lower_link_scheme)
        self.progress_var = tk.DoubleVar(value=0)
        self.status_var = tk.StringVar(value="Ready")
        self.version_var = tk.StringVar(value="Checking version...")
        self.formats = []
        self.active_jobs = []
        self.is_downloading = False
        self.is_searching = False
        self.ytdlp_current_version = None
        self.ytdlp_latest_version = None
        self.browser_var = tk.StringVar(value="none")
        self.merge_audio_var = tk.IntVar(value=1)
        self._base_title = f"Snatch v{__version__}"

        # User-data folder (config, history, queue). From source it is the
        # project root; a packaged or distro install keeps it elsewhere, so
        # app_data_dir() decides (STANDARDS.md 14).
        self.data_dir = app_data_dir()
        # One-time tightening of user data files that predate the 0o600 write
        # path. atomic_private_write only fixes a file on SAVE; one that is
        # never saved again -- or was copied in from an older install -- keeps
        # its old mode forever. See SNAT-0006.
        tighten_user_data_permissions(self.data_dir)
        self.config_file = os.path.join(self.data_dir, "config.json")
        saved_config = self._load_config()
        self.save_path_var = tk.StringVar(
            value=saved_config.get("save_path", os.path.expanduser("~/Downloads"))
        )
        self.media_file_var = tk.StringVar(
            value=saved_config.get("media_file", "")
        )
        self.cookies_path = os.path.join(self.data_dir, "cookies.txt")
        # No key yet: the copy Snatch last made, if any. An empty one means the
        # user turned the file off, which must outlast a restart.
        # One the user chose is kept while it is missing: its drive may only be
        # unplugged, and get_cookie_args passes a missing file over.
        cookies_file = saved_config.get("cookies_file")
        if not isinstance(cookies_file, str):
            cookies_file = (self.cookies_path
                            if os.path.isfile(self.cookies_path) else "")
        self.cookies_file_var = tk.StringVar(value=cookies_file)

        # Restore dropdowns and toggles from config
        self.browser_var.set(
            text_value(saved_config.get("browser"), "none", BROWSERS))
        self.merge_audio_var.set(toggle_value(saved_config.get("merge_audio"), 1))

        # State variables
        self.video_title = ""
        self.fetch_notes = []
        self.failed_cookie_args = None
        self.video_thumbnail = None
        self.subtitle_var = tk.IntVar(value=toggle_value(saved_config.get("subtitles"), 0))
        self.sponsorblock_var = tk.IntVar(value=toggle_value(saved_config.get("sponsorblock"), 0))
        self.speed_limit_var = tk.StringVar(value=text_value(
            saved_config.get("speed_limit"), "Unlimited", SPEED_LIMITS))
        self.fragments_var = tk.StringVar(value=saved_config.get("fragments", "1"))
        self.queue_at_once_var = tk.StringVar(value=saved_config.get("queue_at_once", "1"))
        self.preferred_resolution = text_value(
            saved_config.get("preferred_resolution"), "")
        self.preferred_ext = text_value(saved_config.get("preferred_ext"), "")
        # The plain quality choice last picked (quality.is_choice).
        self.quality = saved_config.get("quality")
        if not is_choice(self.quality):
            self.quality = BEST
        self.download_queue = []
        self.is_processing_queue = False
        self.history_file = os.path.join(self.data_dir, "history.json")
        self.queue_file = os.path.join(self.data_dir, "queue.json")
        # What later starts do. The box shows what this one is doing, which
        # SNATCH_LOG may have decided.
        self.keep_log = toggle_value(saved_config.get("keep_log"), 0)
        self.log_var = tk.IntVar(value=int(is_logging()))
        self.dismissed_app_version = saved_config.get("dismissed_app_version", "")
        # A distro package asks once ever to fetch yt-dlp (SNAT-0028).
        self.ytdlp_offer_shown = saved_config.get("ytdlp_offer_shown") is True
        self.available_app_version = None
        # Every ToggleSwitch made by _make_toggle, so _cleanup_toggles reaches
        # each one without a list of names.
        self._toggles = []
        # None unless this build can replace itself (SNAT-0038).
        self.update_installer = detect_installer()
        if self.update_installer is not None:
            cleanup_stale(self.update_installer)
        self.app_update_offer = None
        self._update_dialog = None
        self.filter_res_var = tk.StringVar(value="All")
        self.filter_type_var = tk.StringVar(value="All")
        self.filter_ext_var = tk.StringVar(value="All")
        self.playlist_entries = []
        self.last_download_path = ""
        self.last_download_title = ""
        self.last_download_format = ""

        # Search & player state
        self.search_results = []
        self.mpv_process = None
        self.mpv_socket_path = ""
        self._mpv_socket_dir = None
        self.player_update_id = None
        self.player_paused = False
        self._user_seeking = False

        # Theme — restore from config, set before widget creation.
        # set_theme() falls back to Dark for an unknown name but does not say
        # so, so theme_var used to keep the bogus string and _save_config
        # wrote it straight back: a typo'd theme was persisted forever while
        # the app silently ran Dark. Correct it here instead.
        theme_name = text_value(saved_config.get("theme"), "Dark")
        if theme_name not in THEMES:
            log.warning("Unknown theme %r in config; using Dark", theme_name)
            theme_name = "Dark"
        self.theme_var = tk.StringVar(value=theme_name)
        set_theme(theme_name)

        # Which layout builds the window (snatch/layouts/). An unknown name
        # falls back, and is corrected here for the reason given above.
        self.layout_name = text_value(saved_config.get("layout"), DEFAULT_LAYOUT)
        if self.layout_name not in LAYOUTS:
            log.warning("Unknown layout %r in config; using %s",
                        self.layout_name, DEFAULT_LAYOUT)
            self.layout_name = DEFAULT_LAYOUT

        # Set root background from active theme
        self.root.configure(bg=get_theme().BG)

        # Restore window geometry
        self.root.geometry(self._sanitize_geometry(
            saved_config.get("window_geometry")))

        self._set_icon()
        setup_styles()
        self.create_widgets()

        # Restore last active tab. A config carrying "2" rather than 2 makes
        # the comparison raise TypeError, which happens after the widgets are
        # built but still inside __init__, so the window never appears.
        # The file keeps the tab's position, which is all it can hold.
        last_tab = saved_config.get("last_tab", 0)
        if isinstance(last_tab, int):
            self._select_tab_at(last_tab)

        # Once the main loop runs: their threads answer through it, and the
        # warning about JavaScript below can hold it up.
        self.root.after(0, self.check_ytdlp_version)
        self.root.after(0, self.check_app_update)
        self.queue_lock = InstanceLock(os.path.join(self.data_dir,
                                                    "snatch.lock"))
        self.queue_locked_out = not self.queue_lock.acquire()
        self._load_queue()
        if self.queue_locked_out:
            why = ("Snatch cannot write to its own folder, so it"
                   if self.queue_lock.unusable
                   else "Another Snatch window is open. This one")
            self.status_var.set(
                f"{why} will not load or save the download queue.")
        elif self.download_queue:
            self._refresh_queue_tree()
            self.status_var.set(f"Restored {len(self.download_queue)} queued videos. "
                                "They wait until you start the queue.")
        trouble = []
        if set_aside_files:
            names = ", ".join(map(os.path.basename, set_aside_files))
            trouble.append("A damaged data file was put aside, not "
                           f"deleted: {names}.")
            set_aside_files.clear()
        if unread_files():
            trouble.append(
                f"Could not read {', '.join(unread_files())}, so changes are "
                "not saved there. Start Snatch again to retry.")
        if trouble:  # in place of what the queue said above
            text = " ".join(trouble)
            self.status_var.set(text)
            # A box as well: the checks above soon write over the status line.
            self.root.after(0, lambda: messagebox.showwarning(
                "Your saved data", text))
        self.check_js_runtime()

        # Drag & drop support
        if HAS_DND:
            self._setup_drag_drop()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if is_macos():
            # Cmd+Q, the Dock and logging out. Tk's own answer is to exit
            # at once, with nothing saved or stopped.
            self.root.createcommand("::tk::mac::Quit", self._on_close)
        self._bind_escape()
        self._setup_keyboard_shortcuts()

    def _lower_link_scheme(self, *_args):
        """"Https://", as some keyboards type it, becomes "https://"."""
        text = self.url_var.get()
        lowered = lower_link_scheme(text)
        if lowered != text:
            self.url_var.set(lowered)

    def _bind_escape(self):
        """Bind Escape for the current state: it leaves fullscreen while the
        player is fullscreen, and otherwise cancels the download.

        One place, called at start-up and on every fullscreen change. Rebind
        rather than unbind: unbinding removes every Escape binding at once.
        """
        if self._fullscreen:
            self.root.bind("<Escape>", lambda e: self._toggle_fullscreen())
        else:
            self.root.bind("<Escape>", lambda e: self.cancel_download())

    DEFAULT_GEOMETRY = "1200x900"
    # Tk accepts WxH with an optional origin. root.geometry() always returns
    # the long form, so the long form is what _save_config writes.
    _GEOMETRY_RE = re.compile(r"^(\d+)x(\d+)(?:([+-])(-?\d+)([+-])(-?\d+))?$")
    # How far above the screen a window may start: a maximised one on Windows
    # does by a few pixels, but the title bar must stay in reach.
    MAX_ABOVE_SCREEN = 40

    def _sanitize_geometry(self, geometry):
        """Return a geometry string Tk will accept, dropping a dead origin.

        Two failures this guards. A hand-edited or truncated value raises
        TclError out of root.geometry(), which runs before the window exists,
        so the app does not start. And an origin saved on a monitor that is no
        longer attached reopens the window where the user cannot reach it, so
        the offset is kept only while it still lands on a screen that exists
        now. A negative sign anchors to the right or bottom edge, which is
        always present, so those are left alone. "+-20" is 20 off the left or
        the top edge.

        On Windows the screen is the main monitor and the virtual root is all
        of them, so a place on either is kept.
        """
        match = self._GEOMETRY_RE.match(str(geometry or "").strip())
        if not match:
            return self.DEFAULT_GEOMETRY
        width, height, x_sign, x, y_sign, y = match.groups()
        size = f"{width}x{height}"
        if x_sign is None:
            return size
        root = self.root
        left, top = min(0, root.winfo_vrootx()), min(0, root.winfo_vrooty())
        right = max(root.winfo_screenwidth(),
                    root.winfo_vrootx() + root.winfo_vrootwidth())
        bottom = max(root.winfo_screenheight(),
                     root.winfo_vrooty() + root.winfo_vrootheight())
        if x_sign == "+" and not left - int(width) < int(x) < right:
            return size
        if y_sign == "+" and not (
                top - self.MAX_ABOVE_SCREEN <= int(y) < bottom):
            return size
        return f"{size}{x_sign}{x}{y_sign}{y}"

    def _load_config(self):
        """Load saved settings from config file"""
        # Nothing here may raise: this runs inside SnatchApp.__init__, where
        # a bad config.json must not stop the app launching.
        data = read_json_file(self.config_file, set_aside_as=dict)
        return data or {}

    def _save_config(self):
        """Save current settings to config file"""
        config = {
            "save_path": self.save_path_var.get(),
            "media_file": self.media_file_var.get(),
            # In fullscreen, the size to go back to.
            "window_geometry": (self._windowed_geometry if self._fullscreen
                                else self.root.geometry()),
            "preferred_resolution": self.preferred_resolution,
            "preferred_ext": self.preferred_ext,
            "quality": self.quality,
            "browser": self.browser_var.get(),
            "cookies_file": self.cookies_file_var.get().strip(),
            "merge_audio": self.merge_audio_var.get(),
            "subtitles": self.subtitle_var.get(),
            "sponsorblock": self.sponsorblock_var.get(),
            "speed_limit": self.speed_limit_var.get(),
            "fragments": self.fragments_var.get(),
            "queue_at_once": self.queue_at_once_var.get(),
            "keep_log": self.keep_log,
            "dismissed_app_version": self.dismissed_app_version,
            "ytdlp_offer_shown": self.ytdlp_offer_shown,
            "theme": self.theme_var.get(),
            "layout": self.layout_name,
            "last_tab": self._current_tab_position(),
        }
        try:
            write_private_json(self.config_file, config)
        except OSError:
            log.warning("Could not save config to %s",
                        self.config_file, exc_info=True)

    def _set_icon(self):
        """Set the window icon from the bundled icon file.

        From the install, not the data folder: on the AppImage and a distro
        package those differ (SNAT-0028).
        """
        icon_path = resource_path("icon.png")
        if os.path.isfile(icon_path):
            try:
                self._icon = tk.PhotoImage(file=icon_path)
                self.root.iconphoto(True, self._icon)
            except Exception:
                log.debug("Window icon %s could not be loaded",
                          icon_path, exc_info=True)

    def create_widgets(self):
        """Build the window's contents with the chosen layout."""
        self.layout = LAYOUTS[self.layout_name](self)
        self.main_frame = ttk.Frame(self.root,
                                    padding=self.layout.FRAME_PADDING)
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        self.layout.build(self.main_frame)
        # Bound to the box itself, ahead of what Tk's own entry does with
        # them: Ctrl+D deletes text there, and Ctrl+Enter counts as Enter too.
        for keys, action in (("<Control-d>", self.layout.download),
                             ("<Control-Return>", self.fetch_formats)):
            self.url_entry.bind(
                keys, lambda e, action=action: (action(), "break")[1])

    def _current_tab_position(self):
        """Where the shown tab sits in the notebook (what config.json keeps)."""
        return self.notebook.index(self.notebook.select())

    def _select_tab_at(self, position):
        """Show the tab at `position`; an out-of-range one is ignored."""
        if 0 <= position < self.notebook.index("end"):
            self.notebook.select(position)

    def _cleanup_toggles(self):
        """Remove trace callbacks from all ToggleSwitch widgets"""
        for widget in self._toggles:
            widget.cleanup()
        self._toggles = []

    # The menu the last Donate click made.
    _donate_menu = None

    def _show_donate_menu(self, button=None):
        """Offer the donation pages, just below the Donate button pressed."""
        theme = get_theme()
        button = button or self.donate_btn
        # A menu per click, never freed, grew the process (SNAT-0128).
        if self._donate_menu is not None:
            self._donate_menu.destroy()
        menu = self._donate_menu = tk.Menu(button, tearoff=0,
                       bg=theme.BG_LIGHT, fg=theme.FG,
                       activebackground=theme.BUTTON_BG,
                       activeforeground=theme.BUTTON_FG)
        for label, url in DONATE_LINKS:
            menu.add_command(label=label, command=lambda url=url: open_or_report(url, "the link"))
        menu.tk_popup(button.winfo_rootx(),
                      button.winfo_rooty() + button.winfo_height())

    def _toggle_log(self):
        """Start or stop the log, now and for later starts."""
        if not self.log_var.get():
            stop_logging()
        elif not start_logging(self.data_dir):
            self.log_var.set(0)
            messagebox.showerror("The log", "The log could not be started. "
                                 "Snatch cannot write to:\n"
                                 f"{log_path(self.data_dir)}")
            return
        self.keep_log = self.log_var.get()
        self._save_config()

    def _show_log_location(self):
        """Tell the user where the diagnostic log is, and offer its folder."""
        text, folder = describe_log(self.data_dir)
        if folder is None:
            messagebox.showinfo("The log", text)
            return
        if messagebox.askyesno("The log", f"{text}\n\nOpen this folder?"):
            open_or_report(folder, "the folder")

    def _change_theme(self):
        """Switch theme and rebuild the UI"""
        theme_name = self.theme_var.get()
        if THEMES.get(theme_name) is get_theme():
            return
        set_theme(theme_name)
        theme = get_theme()

        # Re-apply ttk styles
        setup_styles(theme)

        # Update root background
        self.root.configure(bg=theme.BG)

        self._rebuild_window()
        self._save_config()

    def change_layout(self, name):
        """Switch to another layout from the registry and rebuild the UI."""
        if name == self.layout_name:
            return
        self.layout_name = name
        self._rebuild_window()
        self._save_config()

    def open_settings(self):
        """Open the Settings window, or bring the open one forward."""
        if self._settings_window is not None:
            self._settings_window.lift()
            self._settings_window.focus_set()
            return
        self._settings_window = SettingsWindow(self)

    def _rebuild_window(self):
        """Destroy every widget and build them again: new theme or layout.

        Running downloads and the queue carry on. A video that was found, and
        the search results, are dropped with the widgets that showed them.
        """
        # A lookup's answer would land in a window that no longer shows it is
        # looking, for whatever link is in the box by then.
        self.abandon_fetch()
        if self._fullscreen:
            self._toggle_fullscreen()  # the new widgets start outside it
        if not self.is_downloading:
            self.status_var.set("Ready")
        # Stop active player and animation before destroying widgets
        self._stop_player()
        self._abandon_search()

        # Clean up before destroying widgets
        self._cleanup_toggles()
        self.formats = []
        self.playlist_entries = []
        self.video_thumbnail = None
        self.search_results = []

        # Rebuild UI — destroy and recreate all widgets
        current_tab = self._current_tab_position()
        self.layout.close()
        self.main_frame.destroy()
        self.create_widgets()
        self._select_tab_at(current_tab)

        # Re-apply drag & drop on new widgets
        if HAS_DND:
            self._setup_drag_drop()

        # Re-populate data that was loaded before
        if hasattr(self, 'history_tree'):
            self._load_history_into_tree()
        self._refresh_queue_tree()

        # Restore the update button. create_widgets rebuilds it
        # disabled, while version_var survives and keeps showing the old
        # text — so a user with a pending yt-dlp update who changed theme was
        # left with a disabled button contradicting the label and no route to
        # the update until restart.
        if self._ytdlp_updating:
            self._set_ytdlp_button("Updating...", tk.DISABLED)
        elif self.ytdlp_latest_version and self.ytdlp_current_version and \
                self._version_compare(self.ytdlp_latest_version, self.ytdlp_current_version) > 0:
            # Deliberately NOT _show_update_available(): that ends in
            # _prompt_update(), which opens a modal dialog. Calling it here
            # would pop an update prompt on every theme switch. Only the
            # button state needs restoring; the user has already been asked.
            self._set_ytdlp_button(f"Update to {self.ytdlp_latest_version}",
                                   tk.NORMAL)
        else:
            self._refresh_idle_button()

        self._restore_running_download_buttons()
        if self._settings_window is not None:
            self._settings_window.rebuild()

    def _restore_running_download_buttons(self):
        """create_widgets rebuilds everything in its idle state; a download
        still running needs it the other way round (SNAT-0110), and one that
        ended needs its Open folder button."""
        if self.is_downloading:
            self.download_btn.config(state=tk.DISABLED)
            self.cancel_btn.config(state=tk.NORMAL)
            self.layout.downloads_started()
        elif self.last_download_path:
            self.open_folder_btn.pack(side=tk.LEFT, padx=(10, 0))
        for job in self.active_jobs:
            if job.entry is not None:
                self._show_queue_progress(force=True)
            elif job.merging:
                self._show_merge_progress()
            elif job.percent:
                self._job_progress(job, job.percent)

    def _setup_keyboard_shortcuts(self):
        """Bind global keyboard shortcuts"""
        self.root.bind("<Control-d>", lambda e: self.layout.download())
        self.root.bind("<Control-Return>", lambda e: self.fetch_formats())
        self.root.bind("<Control-q>", lambda e: self.layout.add_to_queue())
        self.root.bind("<Control-o>", lambda e: self._open_download_folder())
        self.root.bind("<Control-l>", lambda e: self._focus_url_entry())
        self.root.bind("<Control-f>", lambda e: self._focus_search_entry())
        self.root.bind("<Control-Key-1>", lambda e: self.notebook.select(self.download_tab))
        self.root.bind("<Control-Key-2>", lambda e: self.notebook.select(self.search_tab))
        self.root.bind("<Control-Key-3>", lambda e: self.notebook.select(self.media_tab))
        self.root.bind("<Control-Key-4>", lambda e: self.notebook.select(self.history_tab))

    def _focus_url_entry(self):
        """Focus the URL entry and switch to Download tab"""
        self.notebook.select(self.download_tab)
        self.url_entry.focus_set()
        self.url_entry.select_range(0, tk.END)

    def _focus_search_entry(self):
        """Focus the search entry and switch to Search tab"""
        self.notebook.select(self.search_tab)
        self.search_entry.focus_set()
        self.search_entry.select_range(0, tk.END)

    def _update_title_progress(self, percent=None, text=None):
        """Update window title with download progress"""
        if text:
            self.root.title(f"[{text}] {self._base_title}")
        elif percent is not None:
            self.root.title(f"[{percent:.0f}%] {self._base_title}")
        else:
            self.root.title(self._base_title)

    def _confirm_close(self):
        """True unless a download is running and the user wants to keep it."""
        if not self.is_downloading:
            return True
        return messagebox.askyesno("Download in Progress",
                                   "A download is still running.\n\n"
                                   "Are you sure you want to quit?")

    def _shutdown_state(self):
        """Stop what is running and save what persists.

        Clears nothing, so the app stays usable when an update calls this and
        then fails to install (SNAT-0038).
        """
        if self.is_downloading:
            self.cancel_download()
        self._stop_player(blocking=True)
        close_dialogs()
        # A lookup still running would leave its copy of the sign-in cookies.
        drop_cookies()
        self._stop_search_anim()
        self._save_config()
        self._save_queue()

    def _on_close(self):
        """Handle window close -- confirm if a download is active"""
        if not self._confirm_close():
            return
        self._shutdown_state()

        self.layout.close()
        self._cleanup_toggles()

        # Release large data structures
        self.formats = []
        self.search_results = []
        self.playlist_entries = []
        self.download_queue = []
        self.video_thumbnail = None
        self._history_cache = None

        self.queue_lock.release()
        self.root.destroy()
