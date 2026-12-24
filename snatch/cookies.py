"""Browser cookie extraction and management"""

import contextlib
import os
import shutil
import sqlite3
import tempfile
import configparser

from .utils import atomic_private_write, run_captured
from .logging_setup import get_logger

log = get_logger(__name__)

# The browsers yt-dlp can read cookies from, as config.json stores them.
BROWSERS = ["none", "firefox", "chrome", "chromium", "brave", "edge", "opera",
            "vivaldi"]


# Where Firefox keeps profiles.ini: on Linux, as a Flatpak and as a Snap, on a
# Mac, and on Windows.
FIREFOX_FOLDERS = (
    "~/.mozilla/firefox", "~/.config/mozilla/firefox",
    "~/.var/app/org.mozilla.firefox/config/mozilla/firefox",
    "~/.var/app/org.mozilla.firefox/.mozilla/firefox",
    "~/snap/firefox/common/.mozilla/firefox",
    "~/Library/Application Support/Firefox",
    "~/AppData/Roaming/Mozilla/Firefox")
# From this version of its database on, Firefox writes expiry times in
# milliseconds; a cookies.txt holds seconds.
FIREFOX_MS_SCHEMA = 16


def find_firefox_cookies_db():
    """Find Firefox's cookies.sqlite by reading profiles.ini"""
    for base in FIREFOX_FOLDERS:
        profiles_ini = os.path.expanduser(os.path.join(base, "profiles.ini"))
        if not os.path.isfile(profiles_ini):
            continue
        base_expanded = os.path.expanduser(base)
        # Raw: a % in a path is not an interpolation. A malformed or
        # non-UTF-8 profiles.ini means no Firefox profile, not a crash.
        config = configparser.RawConfigParser()
        try:
            config.read(profiles_ini, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError, OSError):
            log.warning("Could not read %s", profiles_ini, exc_info=True)
            continue

        # Check [Install*] sections first — this is the actively used profile
        for section in config.sections():
            if section.startswith("Install"):
                path = config.get(section, "Default", fallback="")
                if path:
                    db = os.path.join(base_expanded, path, "cookies.sqlite")
                    if os.path.isfile(db):
                        return db

        # Then check [Profile*] sections with Default=1
        for section in config.sections():
            if not section.startswith("Profile"):
                continue
            if config.get(section, "Default", fallback="0") != "1":
                continue
            path = config.get(section, "Path", fallback="")
            is_relative = config.get(section, "IsRelative", fallback="1") == "1"
            if is_relative:
                profile_dir = os.path.join(base_expanded, path)
            else:
                profile_dir = path
            db = os.path.join(profile_dir, "cookies.sqlite")
            if os.path.isfile(db):
                return db

        # Fallback: find any profile with cookies.sqlite
        if os.path.isdir(base_expanded):
            for entry in os.listdir(base_expanded):
                db = os.path.join(base_expanded, entry, "cookies.sqlite")
                if os.path.isfile(db):
                    return db
    return None


def extract_browser_cookies(browser, cookies_out):
    """Extract cookies from browser's DB and save as cookies.txt.
    Only Firefox is extracted here. Returns the output path on success, or
    None on failure or for any other browser (yt-dlp reads those itself).
    """
    if not browser or browser == "none":
        return None

    if browser == "firefox":
        db_path = find_firefox_cookies_db()
        if not db_path:
            return None
        try:
            # Copied so a running Firefox's lock does not block the read. The
            # copies hold login cookies, so they go in a directory of their
            # own: mkdtemp makes it 0700 with an unpredictable name, and no
            # other user can list, read or pre-create anything inside it
            # (STANDARDS.md 5.5).
            tmp_dir = tempfile.mkdtemp(prefix="snatch-cookies-")
            try:
                tmp_path = os.path.join(tmp_dir, "cookies.sqlite")
                shutil.copyfile(db_path, tmp_path)
                for ext in ["-wal", "-shm"]:
                    src_file = db_path + ext
                    if os.path.isfile(src_file):
                        shutil.copyfile(src_file, tmp_path + ext)

                # Read cookies from the copy
                with contextlib.closing(sqlite3.connect(tmp_path)) as conn:
                    schema, = conn.execute("PRAGMA user_version").fetchone()
                    rows = conn.execute(
                        "SELECT host, name, value, path, expiry, isSecure, isHttpOnly "
                        "FROM moz_cookies WHERE host IN ('youtube.com', 'google.com') "
                        "OR host LIKE '%.youtube.com' OR host LIKE '%.google.com'"
                    ).fetchall()

                if not rows:
                    return None

                # Netscape cookie format, owner-only and written atomically.
                # A plain os.open(..., O_CREAT, 0o600) would leave an existing
                # cookies.txt on whatever mode it already had.
                with atomic_private_write(cookies_out) as f:
                    f.write("# Netscape HTTP Cookie File\n")
                    f.write("# Extracted from Firefox by Snatch\n\n")
                    for host, name, value, path, expiry, secure, _httponly in rows:
                        if schema >= FIREFOX_MS_SCHEMA and expiry:
                            expiry //= 1000
                        domain_flag = "TRUE" if host.startswith(".") else "FALSE"
                        secure_flag = "TRUE" if secure else "FALSE"
                        f.write(f"{host}\t{domain_flag}\t{path}\t{secure_flag}\t{expiry}\t{name}\t{value}\n")

                return cookies_out
            finally:
                # Best effort: a failed cleanup must not turn a good write
                # into None.
                shutil.rmtree(tmp_dir, ignore_errors=True)
        except (OSError, sqlite3.Error):
            # The temp directory, the copy and the write raise OSError;
            # a locked, encrypted or corrupt cookies.sqlite raises
            # sqlite3.Error. Those are the two things that go wrong here.
            #
            # Logged rather than printed: a windowed build has no stdout.
            log.warning("Cookie extraction failed", exc_info=True)
            return None
    else:
        # Other browsers are not extracted here: yt-dlp's
        # --cookies-from-browser reads them.
        return None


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


def get_cookie_args(cookies_file, browser):
    """Get the appropriate cookie arguments for yt-dlp."""
    # Prefer yt-dlp's built-in browser cookie handling — it decrypts properly
    if browser and browser != "none":
        return ["--cookies-from-browser", browser]

    if cookies_file and os.path.isfile(cookies_file):
        return ["--cookies", cookies_file]
    return []
