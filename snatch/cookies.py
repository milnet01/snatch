"""Which cookies yt-dlp is given, and private copies of a cookies file"""

import contextlib
import os
import shutil
import tempfile

from .utils import run_captured
from .logging_setup import get_logger

log = get_logger(__name__)

# The browsers yt-dlp can read cookies from, as config.json stores them.
BROWSERS = ["none", "firefox", "chrome", "chromium", "brave", "edge", "opera",
            "vivaldi"]

# Folders of the copies in use now, one copy in each.
_copy_folders = set()


def copy_cookies(path):
    """A private copy of a cookies file, for drop_cookies later; or None.

    yt-dlp writes its --cookies file again as it exits. A lookup or a preview
    that ends during a download would put back the older cookies it read.

    In a folder of its own (0700), so that once the folder is gone a yt-dlp
    that outlives Snatch cannot write the copy again.
    """
    folder = None
    try:
        folder = tempfile.mkdtemp(prefix="snatch-cookies-")
        _copy_folders.add(folder)
        return shutil.copyfile(path, os.path.join(folder, "cookies.txt"))
    except OSError:
        log.warning("Could not copy the cookies file", exc_info=True)
        if folder:
            drop_cookies(folder)
        return None


def drop_cookies(*folders):
    """Delete these copies' folders; without any, every copy there is."""
    for folder in folders or tuple(_copy_folders):
        shutil.rmtree(folder, ignore_errors=True)
        _copy_folders.discard(folder)


@contextlib.contextmanager
def lookup_cookies(args):
    """`args` from get_cookie_args, naming a copy of a cookies file."""
    if args[:1] != ["--cookies"]:
        yield args
        return
    copy = copy_cookies(args[1])
    try:
        yield ["--cookies", copy] if copy else []
    finally:
        if copy:
            drop_cookies(os.path.dirname(copy))


def run_lookup(base_cmd, cookie_args, query, timeout):
    """Run yt-dlp to ask something, not to download. For a worker thread."""
    with lookup_cookies(cookie_args) as own_cookies:
        return run_captured([*base_cmd, *own_cookies, *query], timeout)


# The age a cookies file got from a download, and the age it had before.
_rewritten = {}


def cookie_source(args):
    """What identifies the cookie source `args` names: for a file, its age
    as well, so that a new file under an old name is a new source."""
    if args[:1] != ["--cookies"]:
        return list(args)
    try:
        age = os.stat(args[1]).st_mtime_ns
    except OSError:
        return list(args)
    return [*args, _rewritten.get((args[1], age), age)]


def cookies_rewritten(args, source):
    """A download using `args` has ended, and yt-dlp wrote the file again.
    It is still the `source` it was when the download began."""
    now = cookie_source(args)
    # Three parts: cookie_source could read the file's age both times.
    if now != source and len(now) == len(source) == 3:
        _rewritten[args[1], now[2]] = source[2]


def file_unreadable(args):
    """True if `args` names a cookies file that cannot be opened.

    yt-dlp does not say so. After a download it then fails to save the file.
    Tried, not asked of os.access: on Windows that does not look at a file's
    access list.
    """
    if args[:1] != ["--cookies"]:
        return False
    try:
        with open(args[1], "rb"):
            return False
    except OSError:
        return True


def download_cookies(args):
    """A `with` that gives `args` from get_cookie_args as a download needs them.

    yt-dlp keeps the user's own file fresh. It cannot do that to one that may
    only be read, and then calls a finished download failed, so such a file
    is given as a copy. One that cannot be read at all is left out: [].
    """
    if file_unreadable(args):
        return contextlib.nullcontext([])
    if args[:1] == ["--cookies"]:
        try:
            with open(args[1], "r+b"):  # as yt-dlp will, but changing nothing
                pass
        except OSError:
            return lookup_cookies(args)
    return contextlib.nullcontext(args)


def get_cookie_args(cookies_file, browser):
    """Get the appropriate cookie arguments for yt-dlp."""
    # Prefer yt-dlp's built-in browser cookie handling — it decrypts properly
    if browser and browser != "none":
        return ["--cookies-from-browser", browser]

    if cookies_file and os.path.isfile(cookies_file):
        return ["--cookies", cookies_file]
    return []
