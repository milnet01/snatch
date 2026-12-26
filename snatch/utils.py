"""Shared utility functions"""

import contextlib
import errno
import os
import json
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time

from .logging_setup import get_logger
from .platform_utils import (create_private_file, is_windows,
                             no_window_kwargs)

log = get_logger(__name__)

# zenity blocks until the user picks a file or cancels, so this bounds how
# long a dialog may sit open, not any work Snatch is doing.
ZENITY_DIALOG_TIMEOUT_SEC = 300
# How long a helper program past its limit may take over each step of ending.
STOP_GRACE_SEC = 2
# Antivirus can hold a freshly written .exe for a moment.
REPLACE_ATTEMPTS = 5
REPLACE_RETRY_SEC = 0.5
# yt-dlp.exe's temporary folders on Windows; see unpack_folder. One younger
# than this may belong to a yt-dlp that has not started to use it.
UNPACK_PREFIX = "snatch-unpacked-"
UNPACK_STALE_AGE_SEC = 3600
# The names of those in use by this copy of Snatch, whatever their age.
_unpack_folders = set()


@contextlib.contextmanager
def atomic_private_write(path):
    """Write `path` atomically, owner-only (0o600), yielding a text handle.

    Used for config.json, cookies.txt, history.json and queue.json. The content
    goes to a fresh temp file whose mode is set explicitly, and os.replace
    installs that inode, so the 0o600 holds whatever mode an existing target
    had (the mode argument of os.open applies only when a file is created).

    Nothing is destroyed until a complete file is ready to take its place, so
    a failure part-way (disk full, quota) leaves the old file, not a
    truncated one that would read back as "no history".

    The temp file is created in the target's own directory because os.replace
    is atomic only within one filesystem. Encoding is explicit, so the locale
    cannot decide it (a non-ASCII cookie value fails under LC_ALL=C).

    The content is fsynced before the replace: without it a crash soon after
    can leave the new name pointing at an empty file.
    """
    directory = os.path.dirname(os.path.abspath(path)) or "."
    fd, tmp = create_private_file(
        directory, "." + os.path.basename(path) + "-")
    try:
        # Wrapped first, so the descriptor is closed on every path below.
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            # os.fchmod reached Windows only in Python 3.13, and the Windows
            # build runs 3.12: unguarded, it raised AttributeError and no
            # private file was ever written there (SNAT-0073). Windows mode
            # bits are not the access mechanism anyway (STANDARDS.md 14).
            if hasattr(os, "fchmod"):
                os.fchmod(handle.fileno(), 0o600)
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
        tmp = None
        fsync_directory(directory)
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


# Files that are there and could not be read, or not be moved out of the way.
# Saving would destroy what they hold, so write_private_json refuses them.
_kept_unread = set()
# Where damaged files were moved, for the window to tell the user.
set_aside_files = []


def unread_files():
    """The names of the files that are not being saved, for the same use."""
    return sorted(map(os.path.basename, _kept_unread))


def _set_aside(path):
    """Move a file Snatch cannot use to a free `<name>.bad` name."""
    spare, number = path + ".bad", 2
    while os.path.exists(spare):
        spare, number = f"{path}.bad{number}", number + 1
    try:
        os.replace(path, spare)
    except OSError:
        log.warning("Could not move %s out of the way", path, exc_info=True)
        _kept_unread.add(path)
    else:
        _kept_unread.discard(path)
        set_aside_files.append(spare)


def read_json_file(path, set_aside_as=None):
    """The parsed contents of a user data file, or None.

    Never raises: the callers run during start-up, where a file that cannot
    be read must not stop the app. A missing file is normal and silent; any
    other failure is logged. `set_aside_as` is the type the file must hold,
    list or dict: one that is damaged, or holds something else, is renamed to
    `<name>.bad`, so the next save cannot overwrite it. One that cannot be
    opened may be sound: it stays, and is not saved over until it is read.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if set_aside_as and not isinstance(data, set_aside_as):
            raise ValueError(f"expected a {set_aside_as.__name__}, "
                             f"got a {type(data).__name__}")
        _kept_unread.discard(path)
        return data
    except FileNotFoundError:
        _kept_unread.discard(path)
        return None
    except OSError as exc:
        log.warning("Could not read %s: %s", path, exc)
        if set_aside_as:
            _kept_unread.add(path)
        return None
    except (ValueError, RecursionError) as exc:
        # RecursionError is absurdly deep nesting. ValueError covers JSONDecodeError and UnicodeDecodeError.
        log.warning("Could not read %s: %s", path, exc)
        if set_aside_as:
            _set_aside(path)
        return None


def toggle_value(value, default):
    """A saved on/off setting as 0 or 1.

    config.json is meant to be hand-editable, and a hand-written "yes" or
    null in an IntVar raises TclError at start-up (SNAT-0110). Anything that
    is not clearly 0 or 1 falls back to `default`.
    """
    if isinstance(value, bool):
        return int(value)
    if value in (0, 1):
        return int(value)
    return default


def text_value(value, default, allowed=None):
    """A saved text setting, or `default` when it is not text or not offered.

    The same reason as toggle_value: a list in a menu's place stopped the
    window opening.
    """
    if isinstance(value, str) and (allowed is None or value in allowed):
        return value
    return default


def fsync_directory(directory):
    """Best effort: make a rename inside `directory` survive a crash.

    POSIX only; Windows cannot open a directory this way, and its rename
    durability is not reached through fsync.
    """
    if is_windows():
        return
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def retried(move):
    """Run `move` until it works; the last OSError after a few tries."""
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            move()
            return
        except OSError:
            if attempt + 1 == REPLACE_ATTEMPTS:
                raise
            time.sleep(REPLACE_RETRY_SEC)


def write_private_json(path, data):
    """Serialise `data` to `path` via atomic_private_write. Raises on failure."""
    if path in _kept_unread:
        raise PermissionError(errno.EACCES, "it could not be read, so it was "
                              "left as it is", path)
    with atomic_private_write(path) as handle:
        json.dump(data, handle, indent=2)


# Files inside app_data_dir() that hold user data and must be owner-only.
PRIVATE_DATA_FILES = ("config.json", "history.json", "cookies.txt", "queue.json")
PRIVATE_MODE = 0o600


def tighten_user_data_permissions(directory):
    """Chmod the user data files in `directory` to 0o600. Returns names fixed.

    atomic_private_write guarantees the mode only for a file that is SAVED.
    A file that is never written again keeps whatever bits it already had --
    which is how these got loose: the original os.open form set a mode that
    applies only on creation, so every file that predates it stayed 0o644 or
    0o664 forever. It also catches a file copied in from an older install,
    which is how the ones measured on 2026-08-19 arrived.

    Skipped on Windows: POSIX mode bits are not the access-control mechanism
    there, S_IMODE never reads back 0o600, so the pass would chmod on every
    startup and never converge.

    Symlinks are skipped rather than followed -- chmod follows a link, so
    following one would re-mode a file outside the data directory. The file
    is opened with O_NOFOLLOW and re-moded through that descriptor, so a
    link swapped in between the check and the chmod is not followed either.

    Never raises: this runs at startup, and a permission pass that stops the
    app launching is worse than the mode it was fixing.
    """
    if is_windows():
        return []
    fixed = []
    for name in PRIVATE_DATA_FILES:
        path = os.path.join(directory, name)
        try:
            # O_NONBLOCK: opening a FIFO planted under this name must not hang.
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError:
            continue  # Absent, unreadable, or a symlink (ELOOP)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                continue
            if stat.S_IMODE(info.st_mode) == PRIVATE_MODE:
                continue
            os.fchmod(fd, PRIVATE_MODE)
        except OSError:
            continue
        finally:
            os.close(fd)
        fixed.append(name)
    return fixed


def format_duration(seconds):
    """Format seconds into H:MM:SS or M:SS string"""
    if not seconds:
        return "?"
    total = int(seconds)
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def format_filesize(size_bytes):
    """Format byte count into human-readable string"""
    if not size_bytes:
        return "Unknown"
    if size_bytes > 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
    if size_bytes > 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    if size_bytes > 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes} B"


def speed_label(value):
    """A saved speed limit, such as "5M", as a menu shows it."""
    return "None" if value == "Unlimited" else value.replace("M", " MB/s")


def format_view_count(views):
    """Format view count into compact string (e.g. 1.2M, 3.4K)"""
    if not views:
        return "?"
    if views >= 1_000_000:
        return f"{views / 1_000_000:.1f}M"
    if views >= 1_000:
        return f"{views / 1_000:.1f}K"
    return str(views)


def lower_link_scheme(text):
    """"Https://", as some keyboards type it, becomes "https://"."""
    return re.sub(r"\A\s*https?://", lambda match: match[0].lower(), text,
                  flags=re.IGNORECASE)


def _delete_unpacked(folder):
    """Delete a folder of unpack_folder's, unless a program runs from it.

    Windows refuses to rename a folder with a program running inside
    (measured 2026-12-26), so renaming it first shows that nothing does.
    Just after a program was stopped some files cannot be deleted yet, so
    this may be called again for the rest.
    """
    unused = folder + "-old"
    if os.path.isdir(folder):
        os.rename(folder, unused)
    shutil.rmtree(unused)


def _sweep_unpacked():
    """Delete what a Snatch that was killed left behind. Never raises."""
    try:
        entries = list(os.scandir(tempfile.gettempdir()))
    except OSError:
        return
    for entry in entries:
        if (not entry.name.startswith(UNPACK_PREFIX)
                or entry.name in _unpack_folders):
            continue
        try:
            age = time.time() - entry.stat(follow_symlinks=False).st_mtime
            if (entry.is_dir(follow_symlinks=False)
                    and age >= UNPACK_STALE_AGE_SEC):
                _delete_unpacked(entry.path)
        except OSError:
            log.debug("Left %s for next time", entry.path, exc_info=True)


@contextlib.contextmanager
def unpack_folder():
    """Popen arguments that give yt-dlp, or the mpv that starts one, a
    temporary folder of its own.

    Windows only; {} elsewhere. yt-dlp.exe unpacks about 30 MB into the
    temporary folder on every run, and leaves it there when it is stopped.
    Its folder is deleted at the end of the `with`, or by a later run.
    """
    folder = None
    if is_windows():
        _sweep_unpacked()
        try:
            folder = tempfile.mkdtemp(prefix=UNPACK_PREFIX)
        except OSError:
            log.warning("yt-dlp gets no folder of its own", exc_info=True)
    if folder is None:
        yield {}
        return
    name = os.path.basename(folder)
    _unpack_folders.add(name)
    try:
        yield {"env": {**os.environ, "TMP": folder, "TEMP": folder}}
    finally:
        _unpack_folders.discard(name)
        try:
            retried(lambda: _delete_unpacked(folder))
        except OSError:
            log.debug("Left %s for next time", folder, exc_info=True)


def run_captured(cmd, timeout):
    """Run a helper program and keep what it prints, as text.

    yt-dlp and ffprobe print UTF-8, which is not what Windows assumes, and a
    file's own tags may hold bytes that are not UTF-8 at all.
    """
    if not is_windows():
        return subprocess.run(cmd, capture_output=True, encoding="utf-8",
                              errors="replace", timeout=timeout,
                              **no_window_kwargs())
    # At its limit subprocess.run ends only yt-dlp.exe, then waits for the
    # program that started, which holds the pipes. Here the whole tree ends.
    with unpack_folder() as own_folder:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, encoding="utf-8",
                                errors="replace", **own_folder,
                                **no_window_kwargs())
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Imported here: downloader imports this module.
            from .downloader import stop_processes
            stop_processes([proc], STOP_GRACE_SEC, STOP_GRACE_SEC)
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.communicate(timeout=STOP_GRACE_SEC)
            raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def choose_path(root, on_path, fallback, **dialog):
    """Ask for a file or folder; `on_path(path)` runs if one was chosen.

    `dialog` is what zenity_file_dialog takes. zenity is waited for on a
    worker, or the window would freeze for as long as it is open. `fallback`
    asks with tkinter's own dialog, where zenity cannot.
    """
    def ask_here():
        path = fallback()
        if path:
            on_path(path)

    if is_windows() or not shutil.which("zenity"):
        ask_here()
        return
    if getattr(root, "_choosing_path", False):
        return  # one dialog at a time
    root._choosing_path = True

    def chosen(path):
        root._choosing_path = False
        if path is None:
            ask_here()
        elif path:
            on_path(path)

    threading.Thread(
        target=lambda: root.after(
            0, lambda path=zenity_file_dialog(**dialog): chosen(path)),
        daemon=True).start()


# The zenity dialogs now open, for close_dialogs.
_open_dialogs = set()


def close_dialogs():
    """Close any file dialog still open: it would outlive the window."""
    for dialog in tuple(_open_dialogs):
        _open_dialogs.discard(dialog)
        dialog.terminate()


def zenity_file_dialog(*, directory=False, initial_dir="", title="", file_filter=None):
    """Show a zenity file dialog. The path, "" if the user chose none or
    close_dialogs closed it, or None if zenity could not ask."""
    cmd = ["zenity", "--file-selection", "--filename", initial_dir + "/", "--title", title]
    if directory:
        cmd.append("--directory")
    if file_filter:
        for f in file_filter:
            cmd.extend(["--file-filter", f])
    try:
        dialog = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, encoding="utf-8",
                                  errors="replace")
    except (OSError, ValueError):  # ValueError: a null character in the path
        log.warning("Could not run zenity", exc_info=True)
        return None
    with dialog:  # closes its pipes
        _open_dialogs.add(dialog)
        try:
            path, trouble = dialog.communicate(
                timeout=ZENITY_DIALOG_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            dialog.kill()
            return ""
        finally:
            closed_by_snatch = dialog not in _open_dialogs
            _open_dialogs.discard(dialog)
    if closed_by_snatch:
        return ""
    # 1 is Cancel. Anything else but 0 is zenity failing to open a window.
    if dialog.returncode not in (0, 1):
        log.warning("zenity failed: %s", trouble.strip())
        return None
    return path.strip() if dialog.returncode == 0 else ""


def clear_treeview(tree):
    """Bulk-delete all items from a ttk.Treeview"""
    children = tree.get_children()
    if children:
        tree.delete(*children)


def open_or_report(path, what="the location"):
    """Open `path` with the system opener; say so if that fails.

    open_path raises OSError when there is no opener (xdg-open missing) or
    it refuses to start, and each caller used to let that pass silently or
    handle it alone (SNAT-0106 follow-up). Returns True when it was opened.
    """
    # Imported here: selftest.py imports this module and must still start where
    # tkinter is broken, and a test can replace platform_utils.open_path.
    from tkinter import messagebox
    from .platform_utils import open_path
    try:
        open_path(path)
    except OSError as exc:
        log.warning("Could not open %s", path, exc_info=True)
        messagebox.showerror(
            "Could not open",
            f"Could not open {what}:\n{path}\n\n{exc.strerror or exc}")
        return False
    return True
