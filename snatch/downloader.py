"""Download engine, format fetching/filtering, and queue management"""

import contextlib
import glob
import hashlib
import os
import re
import collections
import json
import signal
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
from importlib.util import find_spec
from tkinter import messagebox
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

from .utils import format_duration, format_filesize, clear_treeview
from .cookies import (cookie_source, cookies_rewritten, download_cookies,
                      file_unreadable, get_cookie_args, run_lookup)
from .platform_utils import (find_ytdlp, find_ffmpeg, find_ffprobe,
                             find_jsruntime, is_windows, install_hint,
                             no_window_kwargs)
from .logging_setup import get_logger
from .layouts.base import Layout
from .quality import (SOUND_ONLY, best_spec, choice_title, exactly,
                      history_label, is_choice, job_args)
from .version import _open_https
from .utils import (read_json_file, run_captured, unpack_folder,
                    write_private_json)

log = get_logger(__name__)

# Whether Pillow is installed, found without importing it. Pillow was most of
# the app's import time, and only a thumbnail needs it, so it is imported
# where a thumbnail is decoded (SNAT-0029).
HAS_PIL = find_spec("PIL") is not None

# A whole channel can hold more videos than a window can list.
MAX_PLAYLIST_VIDEOS = 5000
THUMBNAIL_TYPES = ("JPEG", "PNG", "WEBP", "GIF")

# How many queued videos may download together (SNAT-0069). Small, because
# unbounded parallel downloads invite rate limiting. "1" is the default.
QUEUE_AT_ONCE_CHOICES = ("1", "2", "3")
# What the speed limit menu offers, as yt-dlp's --limit-rate takes it.
SPEED_LIMITS = ("Unlimited", "1M", "2M", "5M", "10M", "20M")
# 180 bytes of title: a file name may hold 255, and yt-dlp adds to it.
OUTPUT_TEMPLATE = "%(title).180B.%(ext)s"
# Two videos with one title would write one file. yt-dlp's lock does not stop
# that: sanitize_open falls back to a plain open, and never locks on Windows.
PARALLEL_OUTPUT_TEMPLATE = "%(title).180B [%(id)s].%(ext)s"
# Inside the save folder: a folder per link and format for unfinished files, so
# that a cancelled 360p is never continued as a 720p. Short, for Windows.
PARTS_FOLDER = ".snatch"
PARTS_KEPT_DAYS = 7
# What yt-dlp prints for each finished file: its picture size, then its path.
FINISHED_FILE_TEMPLATE = "%(width)sx%(height)s %(filepath)s"
FILE_SIZE_CHECK_TIMEOUT_SEC = 30
# What it prints for each file when it is only asked for the names.
LOOK_TEMPLATE = "%(width)sx%(height)s@%(playlist_index)s %(filename)s"
NAMES_UNKNOWN_TEXT = ("ERROR: Snatch could not find out which files are saved "
                      "already, so nothing was downloaded.")
# How much two heights may differ and be one quality: a site may call 718
# lines 720p.
SAME_QUALITY_SHARE = 0.05
# yt-dlp output lines never shown in the status bar. [Cookies] lines can name
# the browser's cookie-store path (STANDARDS.md 5.2).
STATUS_HIDDEN_PREFIXES = ("[debug]", "[Cookies]")
QUEUE_FINISHED_STATES = ("Done", "Failed", "Cancelled")
QUEUE_RUNNING_MAX_PERCENT = 99
# queue.json is user-editable; this bounds what it can make the app hold.
MAX_SAVED_QUEUE_ROWS = 10_000
QUEUE_TITLE_CHARS = 300
# The most of yt-dlp's own words an error message repeats.
ERROR_CHARS = 500
FAILURE_REASON_CHARS = 200
# What failure_reason returns when yt-dlp gave none; its callers test for it.
NO_REASON = "Download failed"
# Parts of yt-dlp errors that are the same trouble on every site.
KNOWN_FAILURES = (
    ("No space left on device",
     "The disk is full. Free some space, then try again."),
    ("Failed to resolve",
     "The site could not be reached. Check your internet connection."))
SIGN_IN_HINT = (
    "\n\nIf this video is age-restricted or asks you to sign in, choose the "
    "browser you are signed in with (in Settings, under Private videos) and "
    "try again.")
ALREADY_THERE_RE = re.compile(
    r"\[download\] (.+) has already been downloaded")
ALREADY_THERE_TEXT = ("Nothing was downloaded: this folder already has a file "
                      "named {}. Move or rename it to download it again.")
NOT_MOVED_RE = re.compile(r'Cannot move file .+ since "(.+)" already exists')
NAME_TAKEN_TEXT = ("Not saved: a file named {} appeared in this folder during "
                   "the download. Move or rename it, then try again.")
# File endings that hold sound, for a site that does not name the codecs.
SOUND_FILE_TYPES = ("mp3", "m4a", "aac", "ogg", "oga", "opus", "flac", "wav",
                    "wma")
# The first column of the playlist tree: whether a video will be downloaded.
PLAYLIST_CHECKED = "[x]"
PLAYLIST_UNCHECKED = "[ ]"
# Bound on `taskkill /T`, which ends a download's whole process tree.
TASKKILL_TIMEOUT_SEC = 10


def queue_limit(at_once, speed_limit, uses_cookies_file):
    """How many queue items may run at once, given the current settings.

    One at a time under a speed limit, which yt-dlp counts per process, and
    with a cookies file, which each yt-dlp rewrites as it exits.
    """
    if speed_limit in SPEED_LIMITS and speed_limit != "Unlimited":
        return 1
    if uses_cookies_file or at_once not in QUEUE_AT_ONCE_CHOICES:
        return 1
    return int(at_once)


def video_key(url):
    """The same for every link to one YouTube video; other links as they are."""
    parts = urlsplit(url)
    host = re.sub(r"^(www|m|music)\.", "", (parts.hostname or "").lower())
    found = None
    if host == "youtu.be":
        found = re.match(r"/([\w-]+)", parts.path)
    elif host == "youtube.com":
        found = (re.match(r"/(?:shorts|live|embed)/([\w-]+)", parts.path)
                 or re.search(r"(?:^|&)v=([\w-]+)", parts.query))
    return f"youtube:{found[1]}" if found else url


def next_queue_entries(queue, active_urls, slots):
    """The next Pending rows to start, holding back any video already running:
    two downloads of one would write the same files."""
    chosen = []
    taken = set(map(video_key, active_urls))
    for entry in queue:
        if len(chosen) >= slots:
            break
        if entry["status"] == "Pending" and video_key(entry["url"]) not in taken:
            chosen.append(entry)
            taken.add(video_key(entry["url"]))
    return chosen


def queue_percent(queue, running_percents):
    """The whole queue's progress, 0-100. Failed rows count as finished."""
    if not queue:
        return 0
    finished = sum(e["status"] in QUEUE_FINISHED_STATES for e in queue)
    percent = (finished + sum(running_percents) / 100) / len(queue) * 100
    # A download at 100% is still merging or being moved into place.
    return min(percent, QUEUE_RUNNING_MAX_PERCENT) if running_percents else percent


def rows_to_save(queue):
    """The rows worth keeping across a restart: everything not yet Done."""
    return [{key: e.get(key) for key in ("url", "title", "choice", "picked")
             if key in ("url", "title") or key in e}
            for e in queue if e["status"] != "Done"]


def is_playlist_data(data):
    """True when yt-dlp's JSON describes a playlist rather than one video."""
    return data.get("_type") == "playlist" or "entries" in data


# What a picked format may ask yt-dlp for: one id, with or without sound.
_PICKED_SPEC_RE = re.compile(
    r"(best\*\[format_id=\w+\]|[^\s/\[\]()+,]+)(\+bestaudio)?")


def is_picked(value):
    """True for what DownloaderMixin.picked_format makes, or a saved copy."""
    return (isinstance(value, dict)
            and isinstance(value.get("format_spec"), str)
            and bool(_PICKED_SPEC_RE.fullmatch(value["format_spec"]))
            and isinstance(value.get("merge"), bool)
            and isinstance(value.get("label"), str))


def quality_words(entry):
    """What a queue row will be downloaded as, or "" if that is not set."""
    if entry.get("choice"):
        return choice_title(entry["choice"])
    return entry["picked"]["label"] if entry.get("picked") else ""


def folder_fault(path):
    """Why no video can be saved in `path`, or None."""
    if not path or not os.path.isdir(path):
        return "The folder to save to is not there"
    if os.path.expandvars(path) != path:
        # yt-dlp would put the variable's value there, and save elsewhere.
        return ("yt-dlp reads part of this folder's name as a system "
                "variable. Choose a folder without $ or % in its name")
    return None


def queue_row(url, title, choice=None, picked=None):
    """A new, Pending queue row; the title is bounded, since a site sent it.

    `choice` is one quality.is_choice accepts, and `picked` a row of the full
    format list. With neither, the row downloads in the format last picked.
    """
    row = {"url": url, "status": "Pending", "title": title[:QUEUE_TITLE_CHARS]}
    if is_choice(choice):
        row["choice"] = choice
    elif is_picked(picked):
        row["picked"] = picked
    return row


def failure_reason(lines):
    """Why yt-dlp gave up, in as plain words as its last ERROR line allows."""
    error = next((line for line in reversed(lines)
                  if line.startswith("ERROR: ")), "")
    for sign, words in KNOWN_FAILURES:
        if sign in error:
            return words
    # "ERROR: [site] video id: reason", then advice for a command line.
    reason = re.sub(r"^ERROR: (\[[^\]]+\] (\S+: )?)?", "", error)
    reason = re.split(r" \(caused by |\. Use --|; please report", reason)[0]
    # An error about cookies can name the path of the browser's cookie store
    # (STANDARDS.md 5.2).
    if not reason or "cookie" in reason.lower():
        return NO_REASON
    return reason[:FAILURE_REASON_CHARS]


def shown_error(stderr):
    """yt-dlp's errors, fit for a message box or the log.

    Only its ERROR lines, bounded, and without the folder a browser keeps its
    cookies in (STANDARDS.md 5.2).
    """
    return "\n".join(map(hide_cookie_path, _error_lines(stderr)))[:ERROR_CHARS]


def _error_lines(stderr):
    """yt-dlp's ERROR lines, or its last line when it printed none."""
    lines = [line for line in (stderr or "").splitlines() if line.strip()]
    return [line for line in lines if line.startswith("ERROR:")] or lines[-1:]


def cookies_unreadable(stderr):
    """True if yt-dlp's errors are about reading the cookies themselves.

    Its advice after a sign-in error ("Use --cookies ...") names them too.
    DPAPI is what Windows locks Chrome's cookies with.
    """
    return any(re.search("cookie|DPAPI",
                         re.split(r"\buse --", line, flags=re.I)[0], re.I)
               for line in _error_lines(stderr))


def hide_cookie_path(line):
    if "cookie" not in line.lower():
        return line
    return re.sub(r"""(['"])(?:/|[A-Za-z]:\\).*?\1""", "its folder", line)


def nothing_found_reason(stderr):
    """Why a lookup that worked found nothing to download, or "".

    The site's own reason comes as a warning then, before two that only say
    there is nothing.
    """
    warnings = [line.replace("WARNING: ", "ERROR: ", 1)
                for line in (stderr or "").splitlines()
                if line.startswith("WARNING: ") and not line.endswith(
                    ("No video formats found!",
                     "Requested format is not available"))]
    reason = failure_reason(warnings)
    return "" if reason == NO_REASON else reason


def stream_codecs(fmt):
    """(vcodec, acodec) of a yt-dlp format; "none" where there is no stream.

    A codec yt-dlp does not know is null or left out, and that stream may
    well exist: the Internet Archive names hardly any. With no picture size
    either, a sound codec or a sound file's ending says there is no picture.
    """
    vcodec, acodec = fmt.get("vcodec"), fmt.get("acodec")
    sized = fmt.get("width") or fmt.get("height")
    if not vcodec and not sized and acodec != "none" and (
            acodec or fmt.get("ext") in SOUND_FILE_TYPES):
        vcodec = "none"
    return vcodec, acodec


def progress_text(percent, eta):
    """"62%, about 40 s left". `eta` is yt-dlp's own text, or None."""
    text = f"{percent:.0f}%"
    if not eta:
        return text
    seconds = 0
    for part in eta.split(":"):
        seconds = seconds * 60 + int(part)
    minutes = round(seconds / 60)
    if seconds < 60:
        left = f"{seconds} s"
    elif minutes < 60:
        left = f"{minutes} min"
    else:
        left = f"{minutes // 60} h {minutes % 60} min"
    return f"{text}, about {left} left"


def parse_saved_queue(data, is_valid_url):
    """Rows from a queue.json's contents, whatever those turn out to be.

    Each comes back Pending, whatever it was. A file left by a killed process
    may name a half-written download, and yt-dlp decides for itself whether
    that can resume. The URL check is the one a typed URL gets.
    """
    if not isinstance(data, list):
        return []
    rows = []
    for item in data[:MAX_SAVED_QUEUE_ROWS]:
        url = item.get("url") if isinstance(item, dict) else None
        if not isinstance(url, str) or not is_valid_url(url):
            continue
        title = item.get("title")
        if not isinstance(title, str) or not title:
            title = url
        rows.append(queue_row(url, title, item.get("choice"),
                              item.get("picked")))
    return rows


def _wait_all(procs, grace_sec, clock):
    """Wait for `procs` against one shared deadline; return those still alive."""
    deadline = clock() + grace_sec
    alive = []
    for proc in procs:
        try:
            proc.wait(timeout=max(0, deadline - clock()))
        except subprocess.TimeoutExpired:
            alive.append(proc)
    return alive


def _own_group(proc):
    """The process group `proc` leads, or None when it does not lead one.

    A download is started in its own session (SNAT-0105), so its group is
    its pid and ffmpeg, which yt-dlp starts to merge, shares it. The check
    keeps a signal from ever reaching our own group if that did not happen.
    """
    pid = getattr(proc, "pid", None)
    if not isinstance(pid, int) or not hasattr(os, "killpg"):
        return None
    try:
        return pid if os.getpgid(pid) == pid and pid != os.getpgid(0) else None
    except OSError:
        return None


def _taskkill_tree(proc):
    """Windows: end `proc` and every process it started. True on success.

    Windows has no process groups to signal, and killing yt-dlp alone
    leaves its ffmpeg running (SNAT-0105). `taskkill /T` walks the tree
    while the parent still exists, so it runs before any terminate().
    """
    # By full path: by name, Windows looks beside Snatch.exe first.
    taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                            "System32", "taskkill.exe")
    try:
        done = subprocess.run([taskkill, "/T", "/F", "/PID", str(proc.pid)],
                              capture_output=True, timeout=TASKKILL_TIMEOUT_SEC,
                              **no_window_kwargs())
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def _signal_tree(proc, sig, fallback):
    """Send `sig` to `proc`'s whole group where it leads one, else call
    `fallback` (terminate or kill) on the process alone. On Windows the
    whole tree is ended with taskkill, and `fallback` runs only if that
    fails."""
    if is_windows():
        if not _taskkill_tree(proc):
            fallback()
        return
    group = _own_group(proc)
    if group is None:
        fallback()
        return
    try:
        os.killpg(group, sig)
    except ProcessLookupError:
        pass  # already gone


def _group_lives(group):
    """True while any process of a group that was ours is left."""
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass  # macOS says so for a group of zombies; the deadline bounds it
    return True


def stop_processes(procs, terminate_grace_sec, kill_grace_sec,
                   clock=time.monotonic):
    """Ask every process to stop, then insist: yt-dlp's, or the player's.

    May run on a worker thread, so it must not touch Tk.

    The deadlines are shared, so the window waits no longer for three
    processes than for one. On POSIX the signal goes to the process group,
    so ffmpeg children of yt-dlp stop with it (SNAT-0105). ffmpeg can take
    long to stop, and yt-dlp may be gone before it: the group is watched, not
    only its leader.
    """
    groups = [group for group in map(_own_group, procs) if group is not None]
    deadline = clock() + terminate_grace_sec
    for proc in procs:
        try:
            _signal_tree(proc, signal.SIGTERM, proc.terminate)
        except OSError:
            log.debug("Terminating yt-dlp failed", exc_info=True)
    alive = _wait_all(procs, terminate_grace_sec, clock)
    for proc in alive:
        try:
            _signal_tree(proc, getattr(signal, "SIGKILL", signal.SIGTERM),
                         proc.kill)
        except OSError:
            log.debug("Killing yt-dlp failed", exc_info=True)
    while (groups := [g for g in groups if _group_lives(g)]) \
            and clock() < deadline:
        time.sleep(0.05)
    for group in groups:
        with contextlib.suppress(OSError):
            os.killpg(group, signal.SIGKILL)
    _wait_all(alive, kill_grace_sec, clock)


def is_single_video_link(url):
    """True for a link that names one video but also carries a playlist id.

    `watch?v=X&list=Y` and `youtu.be/X?list=Y` are what a user copies while
    a playlist plays. They mean the one video (SNAT-0093); a link to the
    playlist page itself has no `v` and still gets the whole playlist.
    """
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    if "list" not in query:
        return False
    host = (parts.hostname or "").lower()
    return "v" in query or (host == "youtu.be" and len(parts.path) > 1)


def short_side(size):
    """The shorter side of a "1920x1080", which names its quality; or None."""
    sides = re.fullmatch(r"(\d+)x(\d+)", size)
    return min(map(int, sides.groups())) if sides else None


def file_short_side(path):
    """The shorter side of the picture in a video file, or None."""
    try:
        found = run_captured(
            [find_ffprobe(), "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x",
             "--", os.path.realpath(path)], FILE_SIZE_CHECK_TIMEOUT_SEC)
    except (OSError, subprocess.SubprocessError):
        log.warning("Could not read the picture size of a file", exc_info=True)
        return None
    # A file in a transport stream lists its picture more than once.
    lines = found.stdout.split()
    return short_side(lines[0]) if lines else None


def other_quality(size, path):
    """"1080p" if a video of `size` is another quality than the file at `path`.

    "" where they match, and where either is unknown: else each press of
    Download would make another copy.
    """
    wanted = short_side(size)
    there = file_short_side(path) if wanted else None
    if there is None or abs(there - wanted) <= SAME_QUALITY_SHARE * wanted:
        return ""
    log.info("%s is there in %sp; saving %sp beside it", path, there, wanted)
    return f"{wanted}p"


def would_be_changed(path, job):
    """Whether making `path` would change a file saved before: the video an
    MP3 would be made from, or subtitles that would be cut with the sponsors."""
    if job.audio_only and os.path.isfile(path):
        return True
    subtitles = glob.escape(os.path.splitext(path)[0]) + ".en*"
    return bool(job.options["sponsorblock"] and job.options["subtitles"]
                and glob.glob(subtitles))


def parts_folder(url, format_spec, audio_only):
    """Where one link in one format keeps its unfinished files, below the
    save folder."""
    key = "\n".join((url, format_spec, str(audio_only)))
    return os.path.join(PARTS_FOLDER,
                        hashlib.sha256(key.encode()).hexdigest()[:8])


def drop_half_made(job):
    """Delete what a cancelled conversion or cut left among a job's parts:
    yt-dlp would take it for a finished file. Downloaded parts stay."""
    parts = os.path.join(job.save_path, PARTS_FOLDER)
    folder = os.path.join(job.save_path, job.parts)
    if os.path.islink(parts) or os.path.islink(folder):
        return
    for path in glob.glob(os.path.join(glob.escape(folder), "*")):
        if (path.endswith(".mp3") and job.audio_only
                or job.options["sponsorblock"]
                and not re.search(r"\.part|\.ytdl$", os.path.basename(path))):
            os.unlink(path)


def clear_parts(save_path, finished, in_use=()):
    """Delete the unfinished files of `finished`, a parts_folder, and those
    nobody came back to, but none `in_use`. Best effort: they only take up
    room."""
    parts = os.path.join(save_path, PARTS_FOLDER)
    if os.path.islink(parts):
        return
    shutil.rmtree(os.path.join(save_path, finished), ignore_errors=True)
    kept = {os.path.basename(folder) for folder in in_use}
    oldest = time.time() - PARTS_KEPT_DAYS * 24 * 60 * 60
    try:
        with os.scandir(parts) as found:
            folders = [entry.path for entry in found
                       if re.fullmatch("[0-9a-f]{8}", entry.name)
                       and entry.name not in kept
                       and entry.is_dir(follow_symlinks=False)]
        for folder in folders:
            with os.scandir(folder) as files:
                newest = max((entry.stat(follow_symlinks=False).st_mtime
                              for entry in files),
                             default=os.path.getmtime(folder))
            if newest < oldest:
                shutil.rmtree(folder, ignore_errors=True)
        os.rmdir(parts)  # refused while anything is in it
    except OSError:
        pass  # no such folder, or something is still in it


class DownloadJob:
    """One running download. `entry` is its queue row, or None if single."""

    def __init__(self, url, save_path, format_spec, options, audio_only=False,
                 merge=False, history_title=None, history_format=None,
                 entry=None):
        self.url = url
        self.save_path = save_path
        self.format_spec = format_spec
        self.options = options
        self.audio_only = audio_only
        self.parts = parts_folder(url, format_spec, audio_only)
        # Only forces an MP4 container (--merge-output-format mp4).
        self.merge = merge
        self.history_title = history_title
        self.history_format = history_format
        self.entry = entry
        self.proc = None
        self.merging = False
        self.cancelled = False
        self.percent = 0.0
        self.eta = None
        # Where yt-dlp is told to write the finished file's path, and what
        # it wrote (SNAT-0106). None until the worker has run.
        self.path_file = None
        self.final_path = None
        # How many subtitles yt-dlp began to save, and how many of those it
        # said it could not fetch (SNAT-0131). A playlist can have both.
        self.subtitles_begun = self.subtitles_failed = 0
        # Set when the chosen cookies file could not be read, so yt-dlp ran
        # without it.
        self.cookies_skipped = False
        # Set when they are all that was saved: the video was there already.
        self.only_subtitles = False
        # Names of files yt-dlp left alone because they were there already,
        # and whether a playlist had both those and new ones.
        self.already_there = set()
        self.partly_there = False
        # Goes into the file name once the plain one turned out to be taken:
        # "1080p" beside another quality (SNAT-0159), "sound" beside a video.
        self.name_note = ""
        # From _keep_saved_files: the places in a playlist to download, whether
        # it left any out, and how the look ended if it could not see them all.
        self.items = ""
        self.left_out_some = False
        self.look_failure = None
        # Names that were taken by the time yt-dlp had finished the file.
        self.not_moved = set()


class FormatLookup:
    """One run of _fetch_formats_thread, for the steps it is made of."""

    def __init__(self, url, browser, cookie_args, fresh):
        self.url = url
        self.browser = browser
        # Emptied once a step finds the video is better off without them;
        # cookies_requested keeps that there were some.
        self.cookie_args = cookie_args
        self.cookies_requested = bool(cookie_args)
        # Makes a callback for the main thread do nothing in an outdated run.
        self.fresh = fresh
        # Sentences for the status line, each with a space before it.
        self.notes = []
        # Such a sentence, for an error, when the cookies were never read.
        self.unread_note = ""


class DownloaderMixin:
    """Mixin providing download, format fetching, queue, and filter logic.
    Expects the host class to provide all relevant GUI widgets and state variables.
    """

    # Replaced by the real one when the window is built.
    layout = Layout()
    # The jobs now running. The app gives itself a list; this is the default.
    active_jobs = ()
    _cached_runtimes = None
    # Bumped by every fetch; a worker whose token is older is stale.
    _fetch_generation = 0

    PROGRESS_THROTTLE_SEC = 0.15
    # yt-dlp's wording for a subtitle it could not fetch, shown as a warning
    # once --ignore-errors is on, and the note the user is given for it.
    SUBTITLE_WARNING = "Unable to download video subtitles"
    SUBTITLES_SKIPPED_NOTE = "The subtitles were skipped (they could not be downloaded)."
    SOME_SUBTITLES_SKIPPED_NOTE = ("Some subtitles were skipped (they could "
                                   "not be downloaded).")
    # yt-dlp says this before it fetches one; a failure is the warning above.
    SUBTITLE_BEGUN = "[info] Writing video subtitles to:"
    ONLY_SUBTITLES_NOTE = ("The subtitles were saved. The rest was in the "
                           "folder already.")
    # The same, after SOME_SUBTITLES_SKIPPED_NOTE.
    ONLY_OTHER_SUBTITLES_NOTE = ("The others were saved. The rest was in the "
                                 "folder already.")
    PARTLY_THERE_NOTE = ("Some of its videos were in the folder already, so "
                         "they were not downloaded again.")
    HISTORY_NOT_SAVED_NOTE = "It could not be added to the history file."
    # Queue rows the current run leaves waiting (see _process_queue).
    _held_rows = ()
    # The rows this run has finished with, kept if the queue is cleared.
    _ended_rows = ()
    # Links that worked only without cookies, and the source each was for.
    _links_without_cookies = {}
    # The link self.formats is for, and the one last_download_title is for.
    formats_url = titled_url = ""

    THUMBNAIL_SIZE = (240, 135)
    # The thumbnail URL comes out of remote JSON, so its size is not ours to
    # trust and the 10 s timeout bounds latency rather than bytes. A YouTube
    # maxresdefault.jpg is well under 1 MB; 8 MB leaves room for an unusual
    # source. That bounds the bytes read, not the memory a decode takes: a
    # small compressed image can claim huge dimensions.
    MAX_THUMBNAIL_BYTES = 8 * 1024 * 1024
    # So the header's own width x height is checked before decoding. A
    # YouTube maxresdefault.jpg is 1280x720; 4096x4096 leaves room for an
    # unusual source without letting a hostile one decide our memory use.
    MAX_THUMBNAIL_PIXELS = 4096 * 4096
    # One metadata probe. Long enough for a slow extractor, short enough
    # that a wedged one does not look like a hung app.
    PROBE_TIMEOUT_SEC = 60
    # One HTTPS GET for the preview image, on a worker thread.
    THUMBNAIL_TIMEOUT_SEC = 10
    # True in a copy that found another running copy holding queue.json's
    # lock: it neither restores nor saves the queue (SNAT-0105).
    queue_locked_out = False
    # Cancellation ladder: ask, then insist. The download itself is
    # deliberately unbounded -- its duration is the user's file size --
    # so these two are what actually bound it.
    TERMINATE_GRACE_SEC = 3
    KILL_GRACE_SEC = 2
    # How long a worker waits for yt-dlp to exit once its output has closed.
    EXIT_WAIT_SEC = 30
    # Lines of yt-dlp output kept for the log when a download fails.
    FAILURE_TAIL_LINES = 8
    # The pause before the queue starts its next item.
    QUEUE_NEXT_ITEM_DELAY_MS = 500
    _last_queue_draw = 0.0
    # How many pieces of one video yt-dlp may fetch at once (SNAT-0040).
    # "1" is yt-dlp's own default and stays ours: measured 2026-08-20 on a
    # fast connection, 8 at once was not reliably faster than 1.
    FRAGMENT_CHOICES = ("1", "2", "4", "8")

    # yt-dlp groups these as Chromium-based. On Windows their cookie
    # stores are sealed by App-Bound Encryption and cannot be decrypted
    # at all (yt-dlp issue 10927), so a browser cookie fetch there fails
    # outright rather than returning less. Used ONLY to word a message;
    # nothing is blocked on it, because this is yt-dlp's limitation to
    # lift and a blocklist here would outlive the fix silently.
    CHROMIUM_BROWSERS = frozenset(
        ("brave", "chrome", "chromium", "edge", "opera", "vivaldi", "whale"))

    RESOLUTION_RANGES = {
        "480p": (0, 480),
        "720p": (481, 720),
        "1080p": (721, 1080),
        "1440p": (1081, 1440),
        "4K+": (1441, float('inf')),
    }

    @classmethod
    def _ensure_runtime_cache(cls):
        """Populate the JS runtime cache if not already done.

        Entries are yt-dlp --js-runtimes values: a bare name for a runtime on
        PATH, or "name:path" for the copy bundled inside a packaged build.

        Order carries no meaning here. --js-runtimes only ENABLES a runtime;
        yt-dlp picks by its own priority (deno > node > quickjs > bun) among
        the ones enabled and available. Each entry is passed as its own flag
        by _get_base_cmd.
        """
        if cls._cached_runtimes is None:
            runtimes = []
            bundled = find_jsruntime()
            if bundled:
                name, path = bundled
                runtimes.append(f"{name}:{path}")
            runtimes.extend(
                r for r in ("deno", "node", "bun") if shutil.which(r)
            )
            # QuickJS installs as qjs, upstream and on Tumbleweed alike;
            # yt-dlp's "quickjs" resolves to qjs on PATH (SNAT-0028).
            # Not beside a bundled copy: yt-dlp keeps the last of two, and one
            # on PATH may be too old for it.
            if shutil.which("qjs") and not (bundled and bundled[0] == "quickjs"):
                runtimes.append("quickjs")
            cls._cached_runtimes = runtimes

    @classmethod
    def _has_any_runtime(cls):
        """True when any JS runtime is available, bundled or on PATH."""
        cls._ensure_runtime_cache()
        return bool(cls._cached_runtimes)

    @staticmethod
    def _is_valid_url(url):
        """Check that URL uses a safe scheme (http/https) or is a search query"""
        if not url:
            return False
        if re.match(r'^ytsearch\w*:', url):
            return True
        return url.startswith("http://") or url.startswith("https://")

    def _url_is_usable(self, url, empty_message):
        """True when `url` can be handed to yt-dlp; else tell the user why.

        Main thread only: it shows a message box.
        """
        if not url:
            messagebox.showwarning("Warning", empty_message)
            return False
        if not self._is_valid_url(url):
            messagebox.showwarning("Warning", "Please enter a valid HTTP/HTTPS URL")
            return False
        return True

    def _get_base_cmd(self):
        """Build the base yt-dlp command with JS runtime + ffmpeg detection."""
        # Without --encoding, yt-dlp on Windows leaves out of what it prints
        # every character the computer's own codec has no place for.
        cmd = [find_ytdlp(), "--ignore-config", "--encoding", "utf-8",
               "--remote-components", "ejs:github"]
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            cmd.extend(["--ffmpeg-location", ffmpeg])
        self._ensure_runtime_cache()
        # One flag per runtime. --js-runtimes takes a single RUNTIME[:PATH]
        # and is repeatable; a comma-joined list is read as ONE runtime with
        # a nonsense path, which leaves yt-dlp with no JS runtime at all and
        # silently drops every format behind YouTube's n challenge.
        for runtime in self._cached_runtimes:
            cmd.extend(["--js-runtimes", runtime])
        return cmd

    def _cookie_state(self):
        """Snapshot the cookie Tk variables. Main thread only.

        STANDARDS.md 4.1 rule 2 forbids a worker touching a Tk variable, and
        depending on the _tkinter build a .get() from one either takes the
        Tcl lock or raises RuntimeError. _get_cookie_args is called from all
        three workers, so it takes this snapshot instead of reading the
        variables itself (SNAT-0048).
        """
        return (self.cookies_file_var.get().strip(), self.browser_var.get())

    def _download_options(self, parallel=False):
        """Snapshot every Tk variable a download worker needs. Main thread only.

        `parallel` says the job runs under a queue limit above 1.

        Passed in rather than read on the worker, for the reason above. One
        object keeps the worker's signature short.
        """
        return {
            "cookie_state": self._cookie_state(),
            "subtitles": self.subtitle_var.get() == 1,
            "sponsorblock": self.sponsorblock_var.get() == 1,
            "speed_limit": self.speed_limit_var.get(),
            "fragments": self.fragments_var.get(),
            "parallel": parallel,
        }

    @classmethod
    def _rate_args(cls, speed_limit, fragments):
        """yt-dlp arguments for the speed limit and parallel parts.

        yt-dlp applies --limit-rate to each fragment's connection on its
        own, so N parts under a limit would download at up to N times it.
        A set limit therefore wins, and the download runs one part at a
        time. A value the menus do not offer adds nothing.
        """
        if speed_limit in SPEED_LIMITS and speed_limit != "Unlimited":
            return ["--limit-rate", speed_limit]
        if fragments in cls.FRAGMENT_CHOICES and fragments != "1":
            return ["--concurrent-fragments", fragments]
        return []

    def _get_cookie_args(self, cookie_state, url=None):
        """Get the appropriate cookie arguments for yt-dlp.

        `cookie_state` is a (cookies_file, browser) pair from _cookie_state().
        It is required rather than optional so a new caller has to decide
        which thread reads the variables.

        A cookie source this session has already proved unreadable is
        dropped. Without that, a fetch could recover by retrying without
        cookies and the download that followed would rebuild the same
        failing arguments and die -- which is worse than not offering the
        source at all, because the format list looks healthy first.

        Keyed on the source itself rather than on a flag, so choosing a
        different browser, or changing the file, is tried afresh with no
        reset step. `url` is a video that may have done better without it.
        """
        cookies_file, browser = cookie_state
        args = get_cookie_args(cookies_file, browser)
        source = cookie_source(args)
        if args and source in (self.failed_cookie_args,
                               self._links_without_cookies.get(url)):
            return []
        return args

    def _skip_cookies(self, url, args, stderr=""):
        """`url` worked only without the cookies `args` names.

        The source is given up for everything only when the trouble was with
        reading it. Anything else, a passing network fault included, says
        something about this one link.
        """
        source = cookie_source(args)
        self._links_without_cookies = {**self._links_without_cookies,
                                       url: source}
        if cookies_unreadable(stderr):
            self.failed_cookie_args = source

    def check_js_runtime(self):
        """Warn only if NO JavaScript runtime is available at all.

        A packaged build bundles QuickJS, so this should never fire there:
        any runtime counts, not only deno or node.
        """
        if not self._has_any_runtime():
            self._warn_no_jsruntime()

    def _warn_no_jsruntime(self):
        """Show warning about missing JavaScript runtime."""
        self.status_var.set("No JS runtime found - required for YouTube downloads")
        # The per-platform install step comes from install_hint(), shared
        # with the two other install messages (SNAT-0053).
        body = (
            "No JavaScript runtime found.\n\n"
            "YouTube needs one to solve download challenges. Downloaded\n"
            "releases of Snatch include one, so if you are seeing this\n"
            "you are running from source.\n\n"
            f"{install_hint('jsruntime')}\n\n"
            "Then restart this app."
        )
        messagebox.showwarning("JavaScript Runtime Required", body)

    # ── Format fetching ─────────────────────────────────────────────

    def fetch_formats(self):
        url = self.url_var.get().strip()
        if not self._url_is_usable(url, "Please enter a video URL"):
            return

        clear_treeview(self.format_tree)
        self.formats = []
        self.formats_url = url
        self._hide_playlist()

        self.preview_title_var.set("")
        self.preview_uploader_var.set("")
        self.preview_duration_var.set("")
        self.thumb_label.config(image="", text="Loading...")
        self.video_thumbnail = None

        self.status_var.set("Fetching available formats...")
        # The bar belongs to a running download, if there is one.
        if not self.active_jobs:
            self.progress_var.set(0)
            self.progress_bar.config(mode="indeterminate")
            self.progress_bar.start(15)
        self.layout.fetch_started()

        self._fetch_generation += 1
        thread = threading.Thread(
            target=self._fetch_formats_thread,
            args=(url, self._cookie_state(), self._fetch_generation))
        thread.daemon = True
        thread.start()

    def abandon_fetch(self):
        """Drop a lookup whose link the user has since changed."""
        self._fetch_generation += 1
        self._end_fetch_progress()

    def _end_fetch_progress(self):
        """Give the bar back, unless a download has it."""
        if not self.active_jobs:
            self._stop_indeterminate()

    def _fetch_error(self, message):
        """Main thread: a lookup failed."""
        log.warning("Finding the video failed: %s", message)
        self.layout.fetch_failed()
        self._end_fetch_progress()
        self.thumb_label.config(text="No thumbnail")
        self.status_var.set("Error")
        messagebox.showerror("Error", message)

    def _probe_formats(self, url, cookie_args):
        """Dump one URL's metadata as JSON with the given cookie arguments.

        --ignore-no-formats-error is what keeps a probe alive: -J still runs
        yt-dlp's default format selection, so a video the site answers with
        audio-only streams aborts the whole dump with "Requested format is
        not available" and the user sees no formats at all rather than the
        audio ones that do exist.

        Warnings are deliberately NOT suppressed. A failed JS challenge is
        reported by yt-dlp as a warning -- it still exits 0 and still
        returns a payload, just without the video formats -- so the warning
        is the only account of why they are missing.
        """
        cmd = []
        # --flat-playlist: the probe only needs the entry list, and fully
        # extracting every video measured about 40 s against 3.3 s. A link
        # that names one video while carrying a list id is that video alone
        # (SNAT-0093).
        cmd.extend(["-J", "--flat-playlist", "--ignore-no-formats-error",
                    "--playlist-end", str(MAX_PLAYLIST_VIDEOS)])
        if is_single_video_link(url):
            cmd.append("--no-playlist")
        cmd.extend(["--", url])
        return run_lookup(self._get_base_cmd(), cookie_args, cmd,
                          self.PROBE_TIMEOUT_SEC)

    @staticmethod
    def _has_video_format(data):
        """True if a -J payload offers at least one format carrying video."""
        return any(stream_codecs(fmt)[0] != "none"
                   for fmt in (data.get("formats") or [])
                   if isinstance(fmt, dict))

    def _cookie_failure_note(self, browser):
        """Word the note for cookies the app tried, failed on, and skipped.

        The browser name only chooses the sentence. It decides nothing:
        the retry that produced this note was keyed on the exit code, so
        an unrecognised browser still recovers and still gets told.

        `browser` comes from the main-thread cookie snapshot: this runs on
        the fetch worker, which must not read browser_var itself (SNAT-0048).
        """
        if is_windows() and browser in self.CHROMIUM_BROWSERS:
            return (f" {browser.capitalize()} cookies cannot be read on "
                    "Windows, so they were skipped. Firefox is not affected.")
        return " Cookies could not be read, so they were skipped."

    @staticmethod
    def _no_video_note(stderr):
        """Say that nothing carrying video came back, and why when known.

        Triggered by the observable -- a payload with no video format --
        and never by yt-dlp's wording, because the source may genuinely
        offer audio only. yt-dlp's text merely SHARPENS the sentence, so
        a reworded release costs the detail and not the warning.
        """
        if "solving failed" in (stderr or "").lower():
            return (" No video formats came back: the site's JavaScript "
                    "challenge failed, so only audio is listed.")
        return (" No video formats came back, so only audio is listed. "
                "If you expected video, try again in a moment.")

    def _fetch_formats_thread(self, url, cookie_state, generation=None):
        """Probe one URL and hand the result to the main thread.

        `generation` is the token fetch_formats issued for this run. A
        fetch started later bumps the counter, and everything this run
        schedules is then dropped on the main thread, so two overlapping
        fetches cannot mix their formats, notes or preview (SNAT-0104).
        Nothing shared is written here except the cookie state, which is a
        fact about the browser and not about the video.
        """
        if generation is None:
            generation = self._fetch_generation

        def fresh(fn):
            """`fn`, made a no-op once a newer fetch has started."""
            return (lambda fn=fn, generation=generation:
                    fn() if generation == self._fetch_generation else None)

        try:
            lookup = FormatLookup(url, cookie_state[1],
                                  self._get_cookie_args(cookie_state, url),
                                  fresh)
            result = self._probe_or_drop_cookies(lookup)
            if result.returncode != 0:
                self._lookup_failed(lookup, result.stderr)
                return
            data, probe_stderr = self._video_before_cookies(
                lookup, json.loads(result.stdout), result.stderr)
            del result

            # A failed JS challenge is a WARNING in yt-dlp: it exits 0 and
            # simply leaves the video formats out, so a stripped answer was
            # indistinguishable from a complete one and the user was shown
            # audio and storyboards with nothing said. The trigger is the
            # observable -- a non-playlist payload carrying no video at all
            # -- so it holds however yt-dlp words the warning, and it stays
            # honest about a source that really does offer audio only.
            if (not is_playlist_data(data)
                    and not self._has_video_format(data)):
                lookup.notes.append(self._no_video_note(probe_stderr))

            thumbnail_url = data.get("thumbnail", "")
            title = self._show_preview_words(lookup, data)

            if is_playlist_data(data):
                # Same guard as the search parser: yt-dlp emits null for
                # entries with no listable children, and null elements for
                # deleted or private videos. _show_playlist runs on the main
                # thread with no try, so a null element there is an unhandled
                # traceback (SNAT-0050).
                entries = [e for e in (data.get("entries") or [])
                           if isinstance(e, dict)]
                if entries:
                    del data  # Free large JSON before scheduling UI updates
                    self._hand_over_playlist(lookup, entries, title)
                    self._load_preview_thumbnail(thumbnail_url, fresh)
                    return

            formats = [f for f in (data.get("formats") or [])
                       if isinstance(f, dict)]
            del data  # Free large JSON — extracted fields are kept above
            if self._hand_over_formats(lookup, formats, probe_stderr):
                self._load_preview_thumbnail(thumbnail_url, fresh)

        except subprocess.TimeoutExpired:
            self.root.after(0, fresh(lambda: self._fetch_error("Timeout while fetching formats")))
        except json.JSONDecodeError as e:
            log.warning("yt-dlp returned unparseable format data", exc_info=True)
            self.root.after(0, fresh(lambda e=e: self._fetch_error(f"Error parsing format data: {e}")))
        except Exception as e:
            log.exception("Fetching formats failed")
            self.root.after(0, fresh(lambda e=e: self._fetch_error(f"Error: {e}")))

    # The steps of _fetch_formats_thread, in its order. All run on its thread.

    def _probe_or_drop_cookies(self, lookup):
        """yt-dlp's answer, asked again without cookies if it failed with them."""
        if file_unreadable(lookup.cookie_args):
            lookup.unread_note = self._cookie_failure_note(lookup.browser)
            lookup.notes.append(lookup.unread_note)
            lookup.cookie_args = []

        self.root.after(0, lookup.fresh(lambda: self.status_var.set("Fetching formats...")))

        log.info("Finding %s, %s sign-in cookies", lookup.url,
                 "with" if lookup.cookie_args else "without")
        result = self._probe_formats(lookup.url, lookup.cookie_args)

        # A cookied probe that fails outright (Windows does this: it
        # cannot decrypt Chromium cookie stores) is retried without
        # cookies before anything is reported. Keyed on the exit code
        # and on whether cookies were sent, so no rewording of yt-dlp's
        # errors can stop it firing.
        if result.returncode == 0 or not lookup.cookie_args:
            return result
        log.info("Finding %s again without cookies: %s", lookup.url,
                 shown_error(result.stderr))
        self.root.after(0, lookup.fresh(lambda: self.status_var.set(
            "Cookies failed - retrying without them...")))
        try:
            retry = self._probe_formats(lookup.url, [])
        except subprocess.TimeoutExpired:
            return result  # The original failure is the one to report.
        if retry.returncode == 0:
            self._skip_cookies(lookup.url, lookup.cookie_args, result.stderr)
            lookup.cookie_args = []
            lookup.notes.append(self._cookie_failure_note(lookup.browser))
        elif cookies_unreadable(result.stderr):
            lookup.unread_note = self._cookie_failure_note(lookup.browser)
        # Its own failure, too, says more than the cookies' does.
        return retry

    def _lookup_failed(self, lookup, stderr):
        """Report a lookup yt-dlp gave up on."""
        # Only a MISSING runtime is fatal. A challenge that fails
        # with a runtime present is a warning and exits 0, so it
        # cannot be why this run failed; it is reported from the
        # success path instead.
        if any("JavaScript runtime" in line for line in stderr.splitlines()
               if line.startswith("ERROR:")):
            self.root.after(0, lookup.fresh(lambda: self._fetch_error(
                "YouTube JS challenge failed.\n\n"
                f"{install_hint('jsruntime')}\n\n"
                "Then restart this app and try again."
            )))
            return
        # There is no stable phrase to test for an age gate or
        # a sign-in wall: yt-dlp relays whatever the site said.
        # So the hint is keyed on what this app already knows
        # -- the fetch failed and no cookie source was set --
        # which covers age gates, sign-in walls and bot checks
        # alike and cannot rot when yt-dlp rewords an error.
        hint = SIGN_IN_HINT
        if lookup.cookies_requested:
            hint = (f"\n\n{lookup.unread_note.strip()}"
                    if lookup.unread_note else "")
        self.root.after(0, lookup.fresh(lambda e=shown_error(stderr), h=hint:
                        self._fetch_error(f"Error fetching formats:\n{e}{h}")))

    def _video_before_cookies(self, lookup, data, stderr):
        """The answer that carries video, and what yt-dlp said with it.

        YouTube answers some cookied requests with audio-only streams,
        which reads as "this video has no video". The cookies are worth
        nothing here, so probe once more without them and keep whichever
        answer actually carries video.
        """
        if (not lookup.cookie_args or is_playlist_data(data)
                or self._has_video_format(data)):
            return data, stderr
        log.info("Only sound came back, finding %s again without "
                 "cookies", lookup.url)
        self.root.after(0, lookup.fresh(lambda: self.status_var.set(
            "No video formats with cookies — retrying without them...")))
        try:
            retry = self._probe_formats(lookup.url, [])
            if retry.returncode != 0:
                return data, stderr
            retry_data = json.loads(retry.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            return data, stderr  # The cookied answer is all we have.
        if not self._has_video_format(retry_data):
            return data, stderr
        # As _probe_or_drop_cookies does: without this the
        # download rebuilds the same cookie arguments.
        self._skip_cookies(lookup.url, lookup.cookie_args)
        lookup.cookie_args = []
        lookup.notes.append(" Cookies returned audio only, so they were"
                            " skipped.")
        return retry_data, retry.stderr

    def _show_preview_words(self, lookup, data):
        """Show the title, uploader and length; returns the title."""
        fresh = lookup.fresh
        title = data.get("title") or ""
        uploader = data.get("uploader") or data.get("channel") or ""
        duration = data.get("duration")
        dur_str = f"Duration: {format_duration(duration)}" if duration else ""
        self.root.after(0, fresh(lambda: self._set_fetched_title(title)))
        self.root.after(0, fresh(lambda: self.preview_title_var.set(title)))
        self.root.after(0, fresh(lambda: self.preview_uploader_var.set(uploader)))
        self.root.after(0, fresh(lambda: self.preview_duration_var.set(dur_str)))
        return title

    def _hand_over_playlist(self, lookup, entries, title):
        """Show a playlist's videos, and how many there are."""
        fresh = lookup.fresh
        log.info("Found a playlist of %d videos", len(entries))
        self.root.after(0, fresh(lambda: self._show_playlist(
            entries, title or "Playlist")))
        self.root.after(0, fresh(self._end_fetch_progress))
        count = f"{len(entries)} videos found{''.join(lookup.notes)}"
        if len(entries) >= MAX_PLAYLIST_VIDEOS:
            count = f"only the first {len(entries)} videos are listed"
        self.root.after(0, fresh(lambda: self.status_var.set(f"Playlist: {count}")))

    def _hand_over_formats(self, lookup, formats, stderr):
        """Show the formats. False if there are none and the site said why,
        which is shown as an error."""
        parsed = self._parse_format_rows(formats)
        log.info("Found %d formats", len(parsed))
        reason = "" if parsed else nothing_found_reason(stderr)
        if reason:
            hint = "" if lookup.cookies_requested else SIGN_IN_HINT
            message = f"{reason}{''.join(lookup.notes)}{hint}"
            self.root.after(0, lookup.fresh(lambda: self._fetch_error(message)))
            return False
        self.root.after(0, lookup.fresh(lambda: self._update_format_list(
            parsed, lookup.notes)))
        return True

    def _load_preview_thumbnail(self, thumbnail_url, fresh):
        """Fetch the preview picture after the formats are on their way.

        The picture is a separate HTTPS round trip, 0.8 s measured and up to
        THUMBNAIL_TIMEOUT_SEC when the image host stalls, so the format list
        is scheduled first and never waits for it (SNAT-0127). Worker
        thread; `fresh` drops the result of a superseded fetch.
        """
        if thumbnail_url and HAS_PIL and thumbnail_url.startswith("https://"):
            try:
                img = self._fetch_thumbnail(thumbnail_url)
                # The PhotoImage itself is a Tk object, so it is built
                # on the main thread (STANDARDS.md 4.1); only the decode
                # and resize run here.
                self.root.after(0, fresh(lambda img=img: self._set_thumbnail(img)))
            except Exception:
                log.debug("Thumbnail could not be decoded", exc_info=True)
                self.root.after(0, fresh(lambda: self.thumb_label.config(
                    image="", text="No thumbnail")))
        else:
            # No URL, or nothing to decode it with: without this the
            # label stays at "Loading..." for ever.
            self.root.after(0, fresh(lambda: self.thumb_label.config(
                image="", text="No thumbnail")))

    @classmethod
    def _fetch_thumbnail(cls, thumbnail_url):
        """Download and decode a preview thumbnail. Worker thread; raises on failure."""
        # _open_https also refuses a redirect off HTTPS, which the caller's
        # prefix check cannot see (SNAT-0074).
        with _open_https(thumbnail_url, cls.THUMBNAIL_TIMEOUT_SEC) as resp:
            # Read one byte past the cap so an oversized response is detected
            # rather than silently truncated into a corrupt image
            # (STANDARDS.md 6.3, SNAT-0050).
            img_data = resp.read(cls.MAX_THUMBNAIL_BYTES + 1)
        if len(img_data) > cls.MAX_THUMBNAIL_BYTES:
            raise ValueError(
                f"thumbnail exceeds {cls.MAX_THUMBNAIL_BYTES} bytes")
        img = cls._decode_thumbnail(img_data)
        del img_data  # Free raw image bytes
        return img

    @staticmethod
    def _parse_format_rows(formats):
        """The rows the format list shows, from yt-dlp's `formats` entries.

        Pure (no Tk, no I/O), so it can run on the worker thread. Entries
        that carry no media are dropped.
        """
        parsed = []
        for fmt in formats:
            format_id = fmt.get("format_id", "N/A")
            ext = fmt.get("ext", "N/A")

            vcodec, acodec = stream_codecs(fmt)
            width = fmt.get("width")
            height = fmt.get("height")
            if width and height:
                resolution = f"{width}x{height}"
            else:
                resolution = fmt.get("resolution") or (
                    SOUND_ONLY if vcodec == "none" else "Unknown")

            # `or`, not a .get() default: yt-dlp sends "fps": null for an
            # audio stream, and the table printed it as "None" (SNAT-0076).
            fps = fmt.get("fps") or ""
            if fps:
                fps = f"{int(fps)}"

            filesize = fmt.get("filesize") or fmt.get("filesize_approx")
            size_str = format_filesize(filesize)

            if vcodec == "none":
                note = f"Audio: {acodec or 'unknown'}"
            elif acodec == "none":
                note = f"Video: {vcodec or 'unknown'}"
            else:
                note = f"V: {vcodec or 'unknown'}, A: {acodec or 'unknown'}"

            # Pre-compute type flags and parsed height for filtering.
            #
            # There are FOUR cases, not three. A format carrying neither
            # stream -- vcodec "none" AND acodec "none" -- is not media at
            # all: yt-dlp emits these on essentially every YouTube video
            # as the sb0/sb1 storyboard sheets, ext mhtml. Both flags below
            # come out False for it, so it must not be read as "muxed": it
            # would be tagged [V+A], kept by the Video+Audio filter and,
            # because it carries width and height, filed into a
            # resolution bucket as if it were video.
            is_media = not (vcodec == "none" and acodec == "none")
            if not is_media:
                continue
            is_video_only = vcodec != "none" and acodec == "none"
            is_audio_only = vcodec == "none" and acodec != "none"
            # The site's own words, "1920x1080" or "2160p", stand in for a
            # height it does not give as a number.
            named = re.fullmatch(r"(?:\d+x)?(\d+)p?", resolution)
            parsed_height = height or (int(named[1]) if named else None)

            parsed.append({
                "format_id": format_id,
                "ext": ext,
                "resolution": resolution,
                "fps": fps,
                "filesize": size_str,
                "size_bytes": filesize,
                "channels": fmt.get("audio_channels"),
                "note": note,
                "vcodec": vcodec,
                "acodec": acodec,
                "video_only": is_video_only,
                "audio_only": is_audio_only,
                "width": width,
                "height": parsed_height,
            })
        return parsed

    @classmethod
    def _decode_thumbnail(cls, img_data):
        """Decode and shrink thumbnail bytes to a PIL image. Worker thread."""
        from PIL import Image
        # Named types only: Pillow would hand an EPS file to Ghostscript, and
        # the site chooses what it sends. This reads the header only.
        img = Image.open(BytesIO(img_data), formats=THUMBNAIL_TYPES)
        width, height = img.size
        if width * height > cls.MAX_THUMBNAIL_PIXELS:
            raise ValueError(f"thumbnail is {width}x{height}, over "
                             f"{cls.MAX_THUMBNAIL_PIXELS} pixels")
        img.thumbnail(cls.THUMBNAIL_SIZE, Image.LANCZOS)
        img.load()  # Decode here, off the main thread
        return img

    def _set_thumbnail(self, img):
        """Show a decoded PIL image as the preview thumbnail. Main thread only."""
        try:
            from PIL import ImageTk
            # Kept on self: a local PhotoImage is garbage-collected while
            # the label still shows it (STANDARDS.md 6.3).
            self.video_thumbnail = ImageTk.PhotoImage(img)
        finally:
            img.close()
        self.thumb_label.config(image=self.video_thumbnail, text="")

    def _stop_indeterminate(self):
        """Stop indeterminate progress bar and reset to determinate mode"""
        self.progress_bar.stop()
        self.progress_bar.config(mode="determinate")
        self.progress_var.set(0)

    def _set_fetched_title(self, title):
        """Main thread: the title of the video the current fetch found."""
        self.video_title = title
        self._remember_title(self.formats_url, title)

    def _remember_title(self, url, title):
        """Keep a title with its link: the box may hold another link by the
        time a download starts."""
        self.last_download_title = title
        self.titled_url = url

    def _update_format_list(self, formats, notes):
        """Main thread: show what the current fetch found."""
        self.formats = formats
        self.fetch_notes = notes
        self._end_fetch_progress()
        self._populate_filter_options()
        self._apply_filters()
        self._auto_select_preferred()
        note = "".join(self.fetch_notes)
        self.status_var.set(self.layout.found_message(len(self.formats)) + note)
        self.layout.formats_ready()

    def _show_error(self, message):
        self._stop_indeterminate()
        self.status_var.set("Error")
        messagebox.showerror("Error", message)

    # ── Format filtering ────────────────────────────────────────────

    def _populate_filter_options(self):
        """Populate filter dropdowns from fetched formats"""
        resolutions = set()
        extensions = set()
        for fmt in self.formats:
            bucket = self._resolution_bucket(fmt.get("height"))
            if bucket:
                resolutions.add(bucket)
            ext = fmt.get("ext", "")
            if ext and ext != "N/A":
                extensions.add(ext)

        # RESOLUTION_RANGES is ordered low to high, so it is the sort order.
        res_vals = ["All"] + [r for r in self.RESOLUTION_RANGES
                              if r in resolutions]
        ext_vals = ["All"] + sorted(extensions)

        self.filter_res_combo.config(values=res_vals)
        self.filter_ext_combo.config(values=ext_vals)

        self.filter_res_var.set("All")
        self.filter_type_var.set("All")
        self.filter_ext_var.set("All")

    @classmethod
    def _resolution_bucket(cls, height):
        """Name the RESOLUTION_RANGES bucket a height falls in, or None."""
        if height is None:
            return None
        for name, (lo, hi) in cls.RESOLUTION_RANGES.items():
            if lo <= height <= hi:
                return name
        return None

    def _apply_filters(self):
        """Filter the format treeview based on dropdown selections"""
        res_filter = self.filter_res_var.get()
        type_filter = self.filter_type_var.get()
        ext_filter = self.filter_ext_var.get()

        clear_treeview(self.format_tree)

        for fmt in self.formats:
            is_video_only = fmt["video_only"]
            is_audio_only = fmt["audio_only"]

            if type_filter == "Video+Audio" and (is_video_only or is_audio_only):
                continue
            if type_filter == "Video Only" and not is_video_only:
                continue
            if type_filter == "Audio Only" and not is_audio_only:
                continue

            if ext_filter != "All" and fmt.get("ext", "") != ext_filter:
                continue

            if (res_filter != "All"
                    and self._resolution_bucket(fmt.get("height")) != res_filter):
                continue

            note = fmt["note"]
            if is_video_only:
                note = "[VIDEO ONLY] " + note
                tag = "video_only"
            elif is_audio_only:
                note = "[AUDIO ONLY] " + note
                tag = "audio_only"
            else:
                note = "[V+A] " + note
                tag = "muxed"

            self.format_tree.insert("", tk.END, values=(
                fmt["format_id"],
                fmt["ext"],
                fmt["resolution"],
                fmt["fps"],
                fmt["filesize"],
                note
            ), tags=(tag,))

    def _auto_select_preferred(self):
        """Auto-select the preferred resolution+ext in the format treeview"""
        if not self.preferred_resolution or not self.preferred_ext:
            return
        for item_id in self.format_tree.get_children():
            resolution = self.format_tree.set(item_id, "resolution")
            ext = self.format_tree.set(item_id, "ext")
            if resolution == self.preferred_resolution and ext == self.preferred_ext:
                self.format_tree.selection_set(item_id)
                self.format_tree.see(item_id)
                return

    def _preferred_format_label(self):
        """What History shows for a queue download: the saved preference
        as the Format table words it, or "best" when none is saved."""
        label = f"{self.preferred_resolution} {self.preferred_ext}".strip()
        return label or "best"

    def _preferred_format_spec(self):
        """Build a yt-dlp format selector from the saved resolution/ext preference.

        A queue item is a different video, so a stored format_id means nothing
        to it — the preference has to be re-expressed as a selector yt-dlp
        resolves per video. Returns (format_spec, merge), falling back to
        (best_spec(), False) when nothing usable is stored.
        """
        # As the format table words it: "1920x1080", or "1080p" from a site
        # that gives no width.
        size = re.fullmatch(r"(?:\d+x)?(\d+)p?", self.preferred_resolution or "")
        height = int(size[1]) if size else None

        ext = self.preferred_ext
        if not ext or not ext.isalnum():
            ext = None
        if self.preferred_resolution == SOUND_ONLY:
            wanted = f"bestaudio[ext={ext}]/" if ext else ""
            return f"{wanted}bestaudio/best", False

        if height is None and ext is None:
            return best_spec(), False

        h_filter = f"[height<={height}]" if height else ""
        e_filter = f"[ext={ext}]" if ext else ""

        # Widest match first, degrading to plain "best" so an unusual
        # preference never leaves a queue item with nothing to download.
        candidates = [
            f"bestvideo{h_filter}{e_filter}+bestaudio",
            f"best{h_filter}{e_filter}",
            f"bestvideo{h_filter}+bestaudio",
            f"best{h_filter}",
            "best",
        ]
        return "/".join(dict.fromkeys(candidates)), True

    # ── Download ────────────────────────────────────────────────────

    def _refuse_if_busy(self):
        """True, after telling the user, when a download is already running.

        Asked before the callers record a title or format for the download
        they are about to start, so a refused click cannot overwrite what
        the running one will be filed under (SNAT-0104).
        """
        if self.is_downloading or self.is_processing_queue:
            messagebox.showwarning("Busy", "A download is already in progress")
            return True
        return False

    def picked_format(self):
        """The marked row of the full list, for a queue row; None without one."""
        selection = self.format_tree.selection()
        if not selection:
            return None
        format_id = str(self.format_tree.set(selection[0], "format_id"))
        fmt = next((f for f in self.formats
                    if str(f["format_id"]) == format_id), None)
        if fmt is None:
            return None
        # Asking for a sound the site does not have would fail the download.
        merge = (fmt["video_only"] and self.merge_audio_var.get() == 1
                 and any(f["audio_only"] for f in self.formats))
        spec = exactly(format_id)
        return {"format_spec": f"{spec}+bestaudio" if merge else spec,
                "merge": merge,
                "label": f"{fmt['resolution']} {fmt['ext']}"}

    def remember_selected_format(self):
        """Make the selected row the format a queue item without a choice of
        its own downloads in."""
        selection = self.format_tree.selection()
        if selection:
            self.preferred_resolution = self.format_tree.set(selection[0], "resolution")
            self.preferred_ext = self.format_tree.set(selection[0], "ext")

    def download_selected(self):
        if self._refuse_if_busy():
            return
        picked = self.picked_format()
        if picked is None:
            messagebox.showwarning("Warning", "Please select a format to download")
            return
        if self.url_var.get().strip() != self.formats_url:
            messagebox.showwarning(
                "Warning", "The link has changed since this list was made. "
                           "Look it up again first.")
            return
        self.remember_selected_format()
        self.last_download_format = picked["label"]
        self._start_download(picked["format_spec"], merge=picked["merge"])

    def quick_download(self, format_spec, audio_only=False, merge=False,
                       label=None):
        """Start a download from a Quick Select button.

        `label` is what History shows for the format; the selector itself is
        yt-dlp syntax and means nothing to a reader.
        """
        if self._refuse_if_busy():
            return
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Warning", "Please enter a video URL")
            return
        self.last_download_format = label or format_spec[:30]
        self._start_download(format_spec, audio_only=audio_only, merge=merge)

    def download_choice(self, choice):
        """Download the video on screen in a plain quality (see quality.py)."""
        if self._refuse_if_busy():
            return
        self.last_download_format = history_label(choice, self.formats)
        self._start_download(**job_args(choice, self.formats))

    def _start_download(self, format_spec, audio_only=False, merge=False):
        # The disabled download_btn is not the control it looks like:
        # app.py binds <Control-d> to layout.download regardless of widget
        # state, and the Quick Select buttons are never stored on self and so
        # are never disabled. Without this guard a second download would run
        # alongside the first and fight over the progress bar. The queue
        # counts too: between two items no job is running, but it is not idle.
        if self._refuse_if_busy():
            return

        url = self.url_var.get().strip()
        save_path = self.save_path_var.get().strip()

        if not self._url_is_usable(url, "Please enter a video URL"):
            return
        if not save_path:
            messagebox.showwarning("Warning", "Please select a save location")
            return
        fault = folder_fault(save_path)
        if fault:
            messagebox.showerror("Error", f"{fault}:\n{save_path}")
            return

        self.progress_var.set(0)
        self.status_var.set("Starting download...")
        # Taken now: by the time the download ends the session-wide values
        # may describe a later fetch (SNAT-0104).
        self._launch_job(DownloadJob(
            url, save_path, format_spec, self._download_options(),
            audio_only=audio_only, merge=merge,
            history_title=(self.last_download_title
                           if url == self.titled_url else "") or url,
            history_format=self.last_download_format))

    def _launch_job(self, job):
        """Record a job as running and start its worker. Main thread only."""
        self._end_fetch_progress()  # a lookup may still have the bar
        self.active_jobs.append(job)
        self.is_downloading = True
        self.download_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.NORMAL)
        self.open_folder_btn.pack_forget()
        self.layout.downloads_started()
        self._spawn_worker(job)

    def _spawn_worker(self, job):
        thread = threading.Thread(target=self._download_thread, args=(job,))
        thread.daemon = True
        try:
            thread.start()
        except RuntimeError as exc:  # the system has no thread left to give
            log.exception("Could not start a download")
            self._download_failed(job, f"The download could not start: {exc}")

    def _download_cmd(self, job, look_only=False, cookie_args=None):
        """The yt-dlp command for a job. Raises ValueError on a bad URL.

        `look_only` prints the name before any ending is changed, and
        downloads nothing. `cookie_args` stands in for the job's own.

        Checked here as well as where the URL was entered: this is the last
        step before a subprocess, and a queue URL may come from remote
        playlist JSON.
        """
        if not self._is_valid_url(job.url):
            raise ValueError(f"not an HTTP/HTTPS URL: {job.url}")
        options = job.options
        template = (PARALLEL_OUTPUT_TEMPLATE if options["parallel"]
                    else OUTPUT_TEMPLATE)
        if job.name_note:
            template = template.replace(
                ".%(ext)s", f" ({job.name_note}).%(ext)s")

        cmd = self._get_base_cmd()
        if cookie_args is None:
            cookie_args = self._get_cookie_args(options["cookie_state"],
                                                job.url)
        if not file_unreadable(cookie_args):
            cmd.extend(cookie_args)

        # The folder goes through -P, not into -o: yt-dlp reads % in -o as
        # template syntax, so a folder named with one would change where the
        # file lands. "home:" names the path type, so a colon in the folder
        # is never read as one.
        cmd.extend([
            "-f", job.format_spec,
            "-P", "home:" + job.save_path,
            "-P", "temp:" + job.parts,
            "--no-overwrites",
            "-o", template,
            "--newline",
            "--progress"
        ])

        if job.audio_only:
            cmd.extend(["-x", "--audio-format", "mp3"])

        if job.merge:
            cmd.extend(["--merge-output-format", "mp4"])

        if options["subtitles"]:
            cmd.extend(["--write-sub", "--write-auto-sub", "--sub-lang", "en"])
            # Without this a subtitle failure (YouTube's HTTP 429) aborts the
            # whole video. With it yt-dlp only warns, and a real video
            # failure still exits non-zero (SNAT-0131).
            cmd.append("--ignore-errors")

        if options["sponsorblock"]:
            cmd.extend(["--sponsorblock-remove", "sponsor"])

        # Parallel parts inside parallel downloads multiply: three downloads
        # at 8 parts would open 24 connections to one site.
        fragments = "1" if options["parallel"] else options["fragments"]
        cmd.extend(self._rate_args(options["speed_limit"], fragments))

        if is_single_video_link(job.url):
            cmd.append("--no-playlist")

        # The finished file's path, which a history entry needs and the
        # progress text does not give reliably. --print-to-file, unlike
        # --print, does not imply --quiet, so the progress lines stay.
        if job.path_file:
            template = ("video:" + LOOK_TEMPLATE if look_only else 
                        "after_move:" + FINISHED_FILE_TEMPLATE)
            cmd.extend(["--print-to-file", template, job.path_file])
        if look_only:
            cmd.append("--simulate")
        elif job.items:
            cmd.extend(["--playlist-items", job.items])

        cmd.extend(["--", job.url])
        return cmd

    def _download_thread(self, job):
        """Worker: download a job, then hand the result to the main thread."""
        try:
            ended = None
            if job.audio_only or job.options["sponsorblock"]:
                ended = self._keep_saved_files(job)
            if ended is None:
                drop_half_made(job)
                ended = self._run_download(job)
                if ended and self._other_quality_is_there(job, ended[0]):
                    ended = self._run_download(job)
                if ended and ended[0] == 0 and job.look_failure:
                    ended = job.look_failure
            if ended is None or job.cancelled:
                log.info("Cancelled %s", job.url)
                return
            if ended[0] == 0 and not job.not_moved:
                # Before the report, which lets the same link start again.
                clear_parts(job.save_path, job.parts,
                            [other.parts for other in list(self.active_jobs)
                             if other is not job])
            self._report_ended(job, *ended)
        except Exception as e:
            log.exception("Download failed")
            # Whatever went wrong, do not leave yt-dlp running unseen.
            if job.proc is not None:
                stop_processes([job.proc], self.TERMINATE_GRACE_SEC,
                               self.KILL_GRACE_SEC)
            message = f"Download error: {e}"
            self.root.after(0, lambda job=job, message=message:
                            self._download_failed(job, message))
        finally:
            self._remove_path_file(job.path_file)

    def _finished_names(self, job):
        """The names of the files yt-dlp finished; a playlist has many."""
        return ({os.path.basename(path) for _size, path
                 in self._printed_files(job.path_file)}
                or {os.path.basename(job.final_path or "")})

    def _keep_saved_files(self, job):
        """Set a job up so that it changes no file saved before. Worker only.

        Making an MP3 deletes the file it was made from, also when that is a
        video saved before. Cutting out sponsors cuts a file saved before, and
        its subtitles. So yt-dlp is asked for the names first; the job then
        leaves out what is saved, and gets a name of its own where needed.
        Returns how the job ended if nothing is left to download, else None.
        """
        looked = self._run_download(job, look_only=True)
        if looked is None:
            return None
        printed = self._printed_files(job.path_file)
        if not printed:
            return looked if looked[0] else (1, [NAMES_UNKNOWN_TEXT])
        note = "sound" if job.audio_only else "no sponsors"
        there, left, met = [], [], set()
        for size, path in printed:
            size, _, index = size.partition("@")
            root, ending = os.path.splitext(path)
            ending = ".mp3" if job.audio_only else ending
            saved = [name for name in (f"{root}{ending}",
                                       f"{root} ({note}){ending}")
                     if os.path.isfile(name)]
            quality = ""
            if len(printed) == 1 and saved and not job.audio_only:
                quality = other_quality(size, saved[0])
                beside = f"{root} ({quality}){ending}"
                if quality and os.path.isfile(beside):
                    saved, quality = [beside], ""
            if quality:
                job.name_note = quality
            elif saved or path in met:  # two videos of a playlist, one name
                there.append(saved[0] if saved else path)
                continue
            elif would_be_changed(path, job):
                job.name_note = note
            met.add(path)
            left.append(index)
        if left:
            job.look_failure = looked if looked[0] else None
            job.left_out_some = bool(there)
            job.items = "" if left == ["NA"] else ",".join(left)
            return None
        # The names yt-dlp gave are not always the finished files'.
        self._remove_path_file(job.path_file)
        job.path_file = None
        job.final_path = there[-1]
        job.already_there = {os.path.basename(there[-1])}
        return looked

    def _other_quality_is_there(self, job, returncode):
        """Whether the file already there is this video in another quality.

        If so, the job is set to download again under a name with its quality.
        """
        printed = self._printed_files(job.path_file)
        if (returncode != 0 or job.name_note or job.audio_only
                or len(printed) != 1 or not job.final_path
                or not self._finished_names(job) <= job.already_there):
            return False
        job.name_note = other_quality(printed[0][0], job.final_path)
        return bool(job.name_note)

    def _run_download(self, job, look_only=False):
        """Run yt-dlp for a job until it ends; with `look_only`, only to
        have it print the file name it would use.

        Returns its exit code and last lines, or None if it was cancelled.
        """
        with unpack_folder() as own_folder:
            return self._run_ytdlp(job, look_only, own_folder)

    def _run_ytdlp(self, job, look_only, own_folder):
        """_run_download, with the Popen arguments from unpack_folder."""
        if job.cancelled:
            return None
        self._remove_path_file(job.path_file)
        job.path_file = job.final_path = None
        job.already_there = set()
        job.subtitles_begun = job.subtitles_failed = 0
        log.info("%s %s into %s, format %s",
                 "Asking the file name of" if look_only else "Downloading",
                 job.url, job.save_path, job.format_spec)
        job.path_file = self._make_path_file()
        cookie_args = self._get_cookie_args(
            job.options["cookie_state"], job.url)
        source = cookie_source(cookie_args)
        with download_cookies(cookie_args) as own_cookies:
            job.cookies_skipped = bool(cookie_args) and not own_cookies
            ended = self._run_to_end(
                job, self._download_cmd(job, look_only, own_cookies),
                own_folder)
        if job.cancelled:
            return None
        cookies_rewritten(cookie_args, source)
        job.final_path = self._read_final_path(job.path_file)
        return ended

    def _run_to_end(self, job, cmd, own_folder):
        """Run a job's yt-dlp command and follow what it prints, until it has
        ended or was cancelled. Returns its exit code and last lines."""
        proc = self._start_ytdlp(job, cmd, own_folder)
        try:
            tail = self._follow_output(job, proc)
        finally:
            # Always close the stdout pipe to release the file descriptor
            try:
                proc.stdout.close()
            except Exception:
                log.debug("Closing the yt-dlp stdout pipe failed",
                          exc_info=True)

        try:
            proc.wait(timeout=self.EXIT_WAIT_SEC)
        except subprocess.TimeoutExpired:
            log.warning("yt-dlp did not exit after closing its output")
            stop_processes([proc], self.TERMINATE_GRACE_SEC,
                           self.KILL_GRACE_SEC)
        return proc.returncode, tail

    def _start_ytdlp(self, job, cmd, own_folder):
        """Start a job's yt-dlp, and stop it again if the job was cancelled."""
        # Bound to a local as well as to the job: the local is this
        # thread's own handle, and cancel_download only reads job.proc.
        # A session of its own, so cancelling can stop yt-dlp's ffmpeg
        # children with it (SNAT-0105). utf-8 with replacement: the
        # locale's codec can raise on a title, which killed the reader.
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            **self._new_session_kwargs(),
            **own_folder,
            **no_window_kwargs()
        )
        job.proc = proc
        # A cancel that ran before job.proc was set could not reach this
        # process, so it is honoured here, with the kill step.
        if job.cancelled:
            stop_processes([proc], self.TERMINATE_GRACE_SEC,
                           self.KILL_GRACE_SEC)
        return proc

    def _follow_output(self, job, proc):
        """Read yt-dlp's lines until it closes its output or the job is
        cancelled, and pass its progress on. Returns the last lines."""
        # Throttle UI updates to avoid flooding the event loop
        last_ui_update = 0
        pending_progress = None
        pending_status = None
        tail = collections.deque(maxlen=self.FAILURE_TAIL_LINES)

        for line in proc.stdout:
            if job.cancelled:
                break

            line = line.strip()
            if line:
                tail.append(line)
                self._note_what_was_saved(job, line)

            progress_match = re.search(r'\[download\]\s+(\d+\.?\d*)%', line)
            if progress_match:
                pending_progress = float(progress_match.group(1))
                eta_match = re.search(r'\bETA (\d+(?::\d+){1,2})\b', line)
                job.eta = eta_match.group(1) if eta_match else None

            if "[Merger]" in line or "[ExtractAudio]" in line:
                self.root.after(0, lambda job=job: self._job_merging(job))
                last_ui_update = time.monotonic()
                pending_progress = None
                pending_status = None
                continue

            if line and not line.startswith(STATUS_HIDDEN_PREFIXES):
                pending_status = hide_cookie_path(line)[:80]

            # Flush pending updates at most every PROGRESS_THROTTLE_SEC
            now = time.monotonic()
            if (pending_progress is not None or pending_status is not None) and now - last_ui_update >= self.PROGRESS_THROTTLE_SEC:
                self._flush_job_updates(job, pending_progress, pending_status)
                pending_progress = None
                pending_status = None
                last_ui_update = now

        # Flush any remaining updates -- but not on the cancel path,
        # where they would land after cancel_download had written
        # "Download cancelled" and zeroed the bar.
        if not job.cancelled:
            self._flush_job_updates(job, pending_progress, pending_status)
        return tail

    def _note_what_was_saved(self, job, line):
        """Keep on the job what one line says of its files, for _report_ended."""
        if self.SUBTITLE_WARNING in line:
            job.subtitles_failed += 1
        if line.startswith(self.SUBTITLE_BEGUN):
            job.subtitles_begun += 1
        taken = NOT_MOVED_RE.search(line)
        if taken:
            job.not_moved.add(os.path.basename(taken[1]))
        there = ALREADY_THERE_RE.fullmatch(line)
        # A finished part waiting to be moved is not one.
        if there and PARTS_FOLDER not in re.split(r"[/\\]", there[1])[-3:]:
            job.already_there.add(os.path.basename(there[1]))

    def _report_ended(self, job, returncode, tail):
        """Worker: hand how a download ended to the main thread."""
        # yt-dlp says "already" of a part it had fetched before too, so
        # only a finished file's own name counts.
        name = os.path.basename(job.final_path or "")
        finished = self._finished_names(job)
        job.only_subtitles = (finished <= job.already_there
                              and job.subtitles_begun > job.subtitles_failed)
        job.partly_there = not job.only_subtitles and bool(
            job.left_out_some or finished & job.already_there)
        if returncode == 0 and finished & job.not_moved:
            self.root.after(0, lambda job=job, name=name:
                            self._download_failed(
                                job, NAME_TAKEN_TEXT.format(name)))
        elif (returncode == 0 and finished <= job.already_there
                and not job.only_subtitles):
            log.info("Not downloaded, the file is there: %s",
                     job.final_path)
            self.root.after(0, lambda job=job, name=name:
                            self._download_failed(
                                job, ALREADY_THERE_TEXT.format(name)))
        elif returncode == 0:
            log.info("Finished %s: %s", job.url, job.final_path)
            self.root.after(0, lambda job=job: self._download_complete(job))
        else:
            log.warning("yt-dlp exited with %s. Last output: %s",
                        returncode,
                        " | ".join(map(hide_cookie_path, tail)))
            reason = failure_reason(tail)
            if job.cookies_skipped:
                reason = f"{reason.rstrip('.')}.{self._cookies_note(job)}"
            self.root.after(0, lambda job=job, reason=reason:
                            self._download_failed(job, reason))

    def _cookies_note(self, job):
        return self._cookie_failure_note(job.options["cookie_state"][1])

    @staticmethod
    def _new_session_kwargs():
        """Popen arguments that put a download in its own process group."""
        return {"start_new_session": True} if os.name == "posix" else {}

    @staticmethod
    def _make_path_file():
        """An empty owner-only file for yt-dlp to write the final path into.

        None when one cannot be made: the download then records its folder.
        """
        try:
            fd, path = tempfile.mkstemp(prefix="snatch-path-")
            os.close(fd)
            return path
        except OSError:
            log.warning("Could not make the final-path file", exc_info=True)
            return None

    @staticmethod
    def _printed_files(path_file):
        """(size, path) of every file yt-dlp finished, in order."""
        if not path_file:
            return []
        try:
            with open(path_file, encoding="utf-8", errors="replace") as f:
                return [tuple(ln.strip().split(" ", 1)) for ln in f
                        if " " in ln.strip()]
        except OSError:
            return []

    def _read_final_path(self, path_file):
        """The last path yt-dlp printed, if it names a file that exists."""
        printed = self._printed_files(path_file)
        if printed and os.path.isfile(printed[-1][1]):
            return printed[-1][1]
        return None

    @staticmethod
    def _remove_path_file(path_file):
        if path_file:
            try:
                os.unlink(path_file)
            except OSError:
                log.debug("Removing the final-path file failed", exc_info=True)

    def _flush_job_updates(self, job, progress, status):
        """Schedule a worker's pending updates onto the main thread."""
        if progress is not None:
            self.root.after(0, lambda job=job, progress=progress:
                            self._job_progress(job, progress))
        if status is not None:
            self.root.after(0, lambda job=job, status=status:
                            self._job_status(job, status))

    def _job_progress(self, job, percent):
        if job.cancelled:
            return
        job.percent = percent
        job.merging = False
        if job.entry is None:
            # A link to a whole playlist downloads again after it has merged.
            if str(self.progress_bar.cget("mode")) == "indeterminate":
                self._stop_indeterminate()
            self.progress_var.set(percent)
            self._update_title_progress(percent=percent)
            self.layout.show_progress(progress_text(percent, job.eta))
            if not self.layout.shows_ytdlp_lines:
                self.status_var.set(f"Downloading {job.history_title or job.url}")
        else:
            job.entry["status"] = f"{percent:.0f}%"
            self._show_queue_progress()

    def _job_status(self, job, status):
        """yt-dlp's own line, for a single download. A queue shows its count."""
        if (job.entry is None and not job.cancelled
                and self.layout.shows_ytdlp_lines):
            self.status_var.set(status)

    def _job_merging(self, job):
        if job.cancelled:
            return
        job.merging = True
        if job.entry is None:
            self._show_merge_progress()
            self._update_title_progress(text="Merging...")
        else:
            self._set_row_status(job.entry, "Merging")

    def _show_merge_progress(self):
        """Switch to indeterminate progress for merge/extract phase"""
        self.progress_bar.config(mode="indeterminate")
        self.progress_bar.start(15)
        self.layout.show_progress("")
        self.status_var.set("Merging audio and video...")

    def _show_queue_progress(self, force=False):
        """Draw the queue's rows, bar, title and status line, at most every PROGRESS_THROTTLE_SEC."""
        now = time.monotonic()
        if not force and now - self._last_queue_draw < self.PROGRESS_THROTTLE_SEC:
            return
        self._last_queue_draw = now
        running = [job for job in self.active_jobs if job.entry is not None]
        for job in running:
            # Draws the percentage _job_progress stored without drawing it.
            self._set_row_status(job.entry, job.entry["status"])
        # "Clear" may have taken away rows this run has ended or still runs.
        rows = self._running_rows()
        listed = {id(entry) for entry in rows}
        rows += [entry for entry in (*self._ended_rows,
                                     *(job.entry for job in running))
                 if id(entry) not in listed]
        percent = queue_percent(rows,
                                [job.percent for job in running])
        self.progress_var.set(percent)
        self._update_title_progress(percent=percent)
        self.layout.show_progress(f"{percent:.0f}%")
        finished = sum(e["status"] in QUEUE_FINISHED_STATES for e in rows)
        total = len(rows)
        at_once = f" ({len(running)} at once)" if len(running) > 1 else "..."
        self.status_var.set(f"Downloading {min(finished + 1, total)} of {total}{at_once}")

    def _finish_job(self, job):
        """A job has ended. The buttons reset only when it was the last one."""
        if job in self.active_jobs:
            self.active_jobs.remove(job)
        if not self.active_jobs:
            self._reset_ui()

    def _download_complete(self, job):
        if job.cancelled:
            return
        self.last_download_path = job.save_path

        # What this download was started with, not the session-global
        # attributes or the URL box: those describe whatever was fetched or
        # typed last, and a queue never touches them.
        saved = self._add_history_entry(
            job.history_title or "",
            job.url,
            job.history_format or "",
            # The file when yt-dlp reported one; the folder otherwise, which
            # is also what entries from older versions hold.
            job.final_path or job.save_path
        )
        skipped, only = self.SUBTITLES_SKIPPED_NOTE, self.ONLY_SUBTITLES_NOTE
        if 0 < job.subtitles_failed < job.subtitles_begun:
            skipped = self.SOME_SUBTITLES_SKIPPED_NOTE
            only = self.ONLY_OTHER_SUBTITLES_NOTE
        note = " ".join(text for text, applies in (
            (skipped, job.subtitles_failed),
            (only, job.only_subtitles),
            (self.PARTLY_THERE_NOTE, job.partly_there),
            (self._cookies_note(job).strip(), job.cookies_skipped),
            (self.HISTORY_NOT_SAVED_NOTE, saved is False)) if applies)

        self.open_folder_btn.pack(side=tk.LEFT, padx=(10, 0))

        if job.entry is None:
            self._stop_indeterminate()
            self.progress_var.set(100)
            self._update_title_progress()
            self.status_var.set(f"Download complete! {note}".rstrip())
            # Before the box, which stays until the user answers it.
            self._finish_job(job)
            messagebox.showinfo(
                "Success",
                f"Download completed successfully!\n\n{note}".rstrip())
        else:
            if note:
                job.entry["reason"] = note
            self._queue_job_ended(job, "Done")

    def _download_failed(self, job, message):
        if job.cancelled:
            return
        if job.entry is None:
            # Before the box, which stays until the user answers it.
            self._finish_job(job)
            self._update_title_progress()
            self._show_error(message)
        else:
            self._queue_item_failed(job, message)

    def _queue_item_failed(self, job, message="Download failed"):
        """One row fails; the others carry on. The reason stays on the row."""
        job.entry["reason"] = message
        self._queue_job_ended(job, "Failed")

    def _row_ended(self, entry, status):
        """This run is done with the row, which "Clear" may take away."""
        iid = str(id(entry))
        if self.queue_tree.exists(iid):  # its words now give the reason
            self.queue_tree.set(iid, "url", self.layout.queue_row_text(entry))
        self._set_row_status(entry, status)
        if not any(e is entry for e in self._ended_rows):
            self._ended_rows = [*self._ended_rows, entry]

    def _queue_job_ended(self, job, status):
        self._row_ended(job.entry, status)
        self._save_queue()
        self._finish_job(job)
        self._show_queue_progress(force=True)
        self.root.after(self.QUEUE_NEXT_ITEM_DELAY_MS, self._fill_queue_slots)

    def _reset_ui(self):
        self.is_downloading = False
        self.download_btn.config(state=tk.NORMAL)
        self.cancel_btn.config(state=tk.DISABLED)
        self.layout.downloads_ended()

    def cancel_download(self):
        """Stop every running download, and the queue."""
        jobs = list(self.active_jobs)
        if not jobs and not self.is_processing_queue:
            return
        self.is_processing_queue = False
        for job in jobs:
            job.cancelled = True
            if job.entry is not None:
                self._set_row_status(job.entry, "Cancelled")
        stop_processes([job.proc for job in jobs if job.proc is not None],
                       self.TERMINATE_GRACE_SEC, self.KILL_GRACE_SEC)
        self.active_jobs.clear()
        self.status_var.set("Download cancelled")
        self._stop_indeterminate()
        self._update_title_progress()
        self._reset_ui()

    # ── Queue ───────────────────────────────────────────────────────

    def _add_to_queue(self, choice=None, title=None, picked=None):
        """Add the link in the box to the download queue.

        `title` is the video's, when it has been looked up.
        """
        url = self.url_var.get().strip()
        if not self._url_is_usable(url, "Please enter a URL to add to queue"):
            return
        if choice is None and picked is None and url == self.formats_url:
            picked = self.picked_format()
        if self._queue_video(url, title or url, choice, picked):
            self.url_var.set("")

    def _extend_queue(self, rows):
        """Add rows, up to what a saved queue brings back; those added."""
        room = max(0, MAX_SAVED_QUEUE_ROWS - len(self.download_queue))
        if len(rows) > room:
            messagebox.showwarning(
                "Queue full", f"The queue holds {MAX_SAVED_QUEUE_ROWS} videos."
                f"\n\n{len(rows) - room} could not be added.")
        self.download_queue.extend(rows[:room])
        return rows[:room]

    def _queue_video(self, url, title, choice, picked=None):
        """Add one video, already checked, to the end of the queue. Its row,
        or None when the queue is full."""
        added = self._extend_queue([queue_row(url, title, choice, picked)])
        self._refresh_queue_tree()
        self._save_queue()
        return added[0] if added else None

    def _load_queue(self):
        """Restore the saved queue. Nothing here may raise, or start a download."""
        if self.queue_locked_out:
            return
        data = read_json_file(self.queue_file, set_aside_as=list)
        if data is None:
            return
        self.download_queue = parse_saved_queue(data, self._is_valid_url)

    def _save_queue(self):
        """Keep the queue for next time. A failed save never stops the app."""
        if self.queue_locked_out:
            return
        try:
            write_private_json(self.queue_file,
                               rows_to_save(self.download_queue))
        except OSError:
            log.warning("Could not save %s", self.queue_file, exc_info=True)

    def _refresh_queue_tree(self):
        """Refresh the queue treeview display"""
        clear_treeview(self.queue_tree)
        for i, entry in enumerate(self.download_queue, 1):
            self.queue_tree.insert("", tk.END, iid=str(id(entry)), values=(
                i,
                self.layout.queue_row_text(entry),
                entry["status"]
            ))
        self.queue_status_label.config(text=f"{len(self.download_queue)} items in queue")
        self.layout.queue_changed()

    def _set_row_status(self, entry, status):
        """Change one row in place. A cleared queue no longer has the row."""
        entry["status"] = status
        iid = str(id(entry))
        if self.queue_tree.exists(iid):
            self.queue_tree.set(iid, "status", status)
        self.layout.queue_changed()

    def _clear_queue(self):
        """Clear the download queue. Running jobs keep their rows and finish."""
        self.download_queue = []
        self._refresh_queue_tree()
        self._save_queue()

    def _remove_from_queue(self, entries):
        """Take these rows out of the queue. None of them may be running."""
        gone = {id(entry) for entry in entries}
        self.download_queue = [e for e in self.download_queue
                               if id(e) not in gone]
        self._refresh_queue_tree()
        self._save_queue()

    def _running_rows(self):
        """The queue's rows, less those the current run leaves alone."""
        held = {id(entry) for entry in self._held_rows}
        return [e for e in self.download_queue if id(e) not in held]

    def _process_queue(self, only=None):
        """Download the queue's unfinished rows, as many at once as allowed.

        With `only`, a list of rows, the others now in the queue keep waiting.
        """
        if not self.download_queue:
            messagebox.showinfo("Queue Empty", "No items in the download queue")
            return
        if self.is_downloading or self.is_processing_queue:
            messagebox.showwarning("Busy", "A download is already in progress")
            return

        chosen = {id(entry) for entry in only or self.download_queue}
        self._held_rows = [e for e in self.download_queue if id(e) not in chosen]
        # A row that did not get done runs again; a Done one does not.
        for entry in self._running_rows():
            if entry["status"] != "Done":
                entry["status"] = "Pending"
                entry.pop("reason", None)
        self._refresh_queue_tree()

        self.is_processing_queue = True
        self._ended_rows = []
        self.progress_var.set(0)
        self._fill_queue_slots()

    def _announce_queue_end(self):
        """Say how the queue ended, by outcome: a queue that failed
        throughout is not "complete" (SNAT-0105)."""
        done = [e for e in self._ended_rows if e["status"] == "Done"]
        failed = [e for e in self._ended_rows if e["status"] == "Failed"]
        # A Done row has a reason when something about it was left out.
        notes = "".join(f"\n\n{note}" for note in dict.fromkeys(
            e["reason"] for e in done if e.get("reason")))
        left_alone = sum(e["status"] != "Done" for e in self.download_queue)
        if not failed and left_alone:
            # Only some rows were started. The others wait, or failed before.
            left = ("1 video is" if left_alone == 1
                    else f"{left_alone} videos are") + " still in the queue."
            self.status_var.set(f"Download complete! {left}")
            messagebox.showinfo("Download Complete",
                                f"Download completed successfully!\n\n{left}"
                                + notes)
            return
        if not failed:
            self.status_var.set("Queue complete!")
            messagebox.showinfo("Queue Complete",
                                "All queued downloads finished!" + notes)
            return
        self.status_var.set(f"Queue finished: {len(done)} done, "
                            f"{len(failed)} failed")
        reason = failed[0].get("reason") or "Download failed"
        messagebox.showwarning(
            "Queue Finished",
            f"{len(done)} downloaded, {len(failed)} failed.\n\n"
            f"First failure: {failed[0]['url'][:70]}\n{reason}{notes}")

    def _fill_queue_slots(self):
        """Start queue items up to the limit; end the queue once none remain.

        Safe to call at any time, and it is: every finish schedules it. A call
        left over from before a cancel finds is_processing_queue false, and
        one from before a restart only fills free slots.
        """
        if not self.is_processing_queue:
            return

        cookie_state = self._cookie_state()
        limit = queue_limit(self.queue_at_once_var.get(),
                            self.speed_limit_var.get(),
                            "--cookies" in self._get_cookie_args(cookie_state))
        save_path = self.save_path_var.get().strip()
        format_spec, merge = self._preferred_format_spec()
        format_label = self._preferred_format_label()

        while len(self.active_jobs) < limit:
            chosen = next_queue_entries(self._running_rows(),
                                        {job.url for job in self.active_jobs},
                                        limit - len(self.active_jobs))
            if not chosen:
                break
            for entry in chosen:
                # Marked Failed, not left waiting: a row that cannot start
                # would otherwise hold the queue open for ever.
                fault = folder_fault(save_path)
                if fault:
                    entry["reason"] = fault
                    log.warning("Did not start %s: %s: %s",
                                entry["url"], fault, save_path)
                    self._row_ended(entry, "Failed")
                    continue
                choice = entry.get("choice")
                if is_choice(choice):
                    # Known only for a video sent here straight from its
                    # own quality choice.
                    formats = entry.get("formats", ())
                    how = job_args(choice, formats)
                    label = history_label(choice, formats)
                elif entry.get("picked"):
                    how = {key: entry["picked"][key]
                           for key in ("format_spec", "merge")}
                    label = entry["picked"]["label"]
                else:
                    how = {"format_spec": format_spec, "merge": merge}
                    label = format_label
                self._set_row_status(entry, "Starting")
                self._launch_job(DownloadJob(
                    entry["url"], save_path,
                    options=self._download_options(parallel=limit > 1),
                    history_title=entry.get("title"),
                    history_format=label, entry=entry, **how))

        if self.active_jobs:
            self._show_queue_progress(force=True)
        elif not any(e["status"] == "Pending" for e in self._running_rows()):
            self.is_processing_queue = False
            self.progress_var.set(100)
            self._update_title_progress()
            self.layout.queue_changed()
            self._announce_queue_end()

    # ── Playlist ────────────────────────────────────────────────────

    def _show_playlist(self, entries, title):
        """Display playlist entries in the playlist treeview"""
        self.playlist_entries = entries
        clear_treeview(self.playlist_tree)

        for i, entry in enumerate(entries, 1):
            dur_str = format_duration(entry.get("duration"))
            # `or`, not .get() defaults: a flat playlist sends "title": null.
            etitle = entry.get("title") or entry.get("url") or f"Video {i}"
            self.playlist_tree.insert("", tk.END, iid=str(i),
                                      values=(PLAYLIST_CHECKED, i, etitle, dur_str))

        self.preview_title_var.set(f"Playlist: {title}")
        self.preview_uploader_var.set(f"{len(entries)} videos")
        self.preview_duration_var.set("")
        self.layout.show_playlist()

    def _hide_playlist(self):
        """Hide the playlist section"""
        self.playlist_entries = []
        self.layout.hide_playlist()

    def _toggle_playlist_select(self, event):
        """Toggle selection checkbox on click"""
        region = self.playlist_tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.playlist_tree.identify_column(event.x)
        if col != "#1":
            return
        item_id = self.playlist_tree.identify_row(event.y)
        if not item_id:
            return
        checked = self.playlist_tree.set(item_id, "select") == PLAYLIST_CHECKED
        self.playlist_tree.set(
            item_id, "select",
            PLAYLIST_UNCHECKED if checked else PLAYLIST_CHECKED)

    def _playlist_select_all(self):
        for item_id in self.playlist_tree.get_children():
            self.playlist_tree.set(item_id, "select", PLAYLIST_CHECKED)

    def _playlist_deselect_all(self):
        for item_id in self.playlist_tree.get_children():
            self.playlist_tree.set(item_id, "select", PLAYLIST_UNCHECKED)

    def _download_playlist_selected(self, choice=None, start=False):
        """Queue the marked playlist videos.

        With `start` they begin at once, if nothing else is downloading, and
        the rest of the queue keeps waiting. Otherwise the user is told how to
        start it.
        """
        selected_indices = []
        for item_id in self.playlist_tree.get_children():
            if self.playlist_tree.set(item_id, "select") == PLAYLIST_CHECKED:
                idx = int(self.playlist_tree.set(item_id, "index")) - 1
                selected_indices.append(idx)

        if not selected_indices:
            messagebox.showinfo("Info", "No videos selected")
            return

        added = []
        for idx in selected_indices:
            if idx < len(self.playlist_entries):
                entry = self.playlist_entries[idx]
                url = entry.get("url") or entry.get("webpage_url") or ""
                # `or`: a null title would raise TypeError on the slice.
                title = entry.get("title") or f"Video {idx + 1}"
                # Stricter than for a typed URL, which may be a search: these
                # come from remote JSON and are handed to yt-dlp as-is.
                if url.startswith(("http://", "https://")):
                    added.append(queue_row(url, title, choice))
        added = self._extend_queue(added)

        self._refresh_queue_tree()
        self._save_queue()
        if start and added:
            if self.is_downloading or self.is_processing_queue:
                self.status_var.set(f"Added {len(added)} videos to the queue")
            else:
                self._process_queue(only=added)
            return
        messagebox.showinfo("Queued", f"Added {len(added)} videos to queue.\n"
                                      f"Click 'Download Queue' to start.")
