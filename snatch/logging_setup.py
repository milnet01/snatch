"""Diagnostic logging — off unless asked for, owner-only when on.

SNAT-0045: the app imported no logging module anywhere, so every
`except Exception: pass` site had nothing to record to and ruff's own
suggestion ("consider logging the exception") could not be followed. The
handlers were individually defensible -- best-effort cleanup, optional
feature paths -- but collectively they meant a failure that showed no
dialog left no trace at all.

Off by default is the whole point: the item required no change to anything
a user sees. Unconfigured, the package logger holds a NullHandler and every
call site costs a discarded record. Settings turns it on, now and for later
starts (SNAT-0143). SNATCH_LOG, when set, decides for one start instead:

    SNATCH_LOG=1 python3 snatch.py        # everything, DEBUG and up
    SNATCH_LOG=warning python3 snatch.py  # only what went wrong

The file lands beside config.json and history.json in app_data_dir(), at
0o600 like them -- it carries the URLs being downloaded and the text of
whatever failed, which is the same class of user data. It rotates, because
a log a user forgets they enabled must not grow without bound.
"""

import contextlib
import logging
import logging.handlers
import os
import platform

from . import __version__

# Environment variable that enables logging, and the values that do not.
LOG_ENV = "SNATCH_LOG"
_OFF_VALUES = frozenset({"0", "false", "off", "no"})

LOGGER_NAME = "snatch"
LOG_FILENAME = "snatch.log"

# One megabyte per file, two old files kept: enough to cover a session that
# went wrong, bounded enough to leave behind unattended.
MAX_LOG_BYTES = 1024 * 1024
LOG_BACKUP_COUNT = 2

PRIVATE_MODE = 0o600

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# Silence by default. Without this, Python's last-resort handler prints
# WARNING and above to stderr, which is a user-visible change on the
# terminal and a write to a stream a frozen GUI build may not have.
logging.getLogger(LOGGER_NAME).addHandler(logging.NullHandler())


class _PrivateRotatingFileHandler(logging.handlers.RotatingFileHandler):
    """RotatingFileHandler that keeps every file it opens owner-only.

    The mode has to be applied on each open rather than once at setup: a
    rollover creates a fresh file, and that one would otherwise be born at
    whatever the umask allows. A new file is created 0o600 by the opener; the
    chmod after it tightens one that already existed with looser bits.
    """

    def _open(self):
        stream = open(self.baseFilename, self.mode, encoding=self.encoding,
                      errors=self.errors,
                      opener=lambda path, flags: os.open(path, flags,
                                                         PRIVATE_MODE))
        # Nowhere to report this to -- we are the reporting mechanism, and a
        # log whose permissions could not be tightened is still better than
        # an app that would not start. Windows reaches here too, where mode
        # bits are not the access control.
        with contextlib.suppress(OSError):
            os.chmod(self.baseFilename, PRIVATE_MODE)
        return stream


def _resolve_level(value):
    """Map the environment value to a level, or None for "stay off"."""
    if value.lower() in _OFF_VALUES:
        return None
    named = logging.getLevelName(value.upper())
    # getLevelName returns the string "Level FOO" for anything it does not
    # know, so a truthy value that is not a level name means "on, verbose".
    return named if isinstance(named, int) else logging.DEBUG


def configure_logging(data_dir, keep_log=False):
    """Start the log if SNATCH_LOG, or else the saved setting, asks for it.

    `keep_log` is the saved setting. Returns True when logging is on.
    """
    asked = os.environ.get(LOG_ENV, "").strip()
    level = _resolve_level(asked) if asked else (
        logging.DEBUG if keep_log else None)
    return level is not None and start_logging(data_dir, level)


def _file_handlers():
    return [h for h in logging.getLogger(LOGGER_NAME).handlers
            if isinstance(h, _PrivateRotatingFileHandler)]


def is_logging():
    return bool(_file_handlers())


def start_logging(data_dir, level=logging.DEBUG):
    """Install the log file handler. Returns True when logging is on.

    Never raises: a diagnostic must not be the reason the app fails to start,
    so an unwritable directory leaves logging off rather than propagating.
    """
    if is_logging():
        # Already configured. Stacking a second handler would double every
        # line rather than add anything.
        return True

    try:
        handler = _PrivateRotatingFileHandler(
            log_path(data_dir),
            maxBytes=MAX_LOG_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
    except OSError:
        return False

    handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    logger = logging.getLogger(LOGGER_NAME)
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.info("Log started: Snatch %s, Python %s, %s", __version__,
                platform.python_version(), platform.platform())
    return True


def stop_logging():
    """Close the log file. What it already holds stays."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in _file_handlers():
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(logging.NOTSET)


def log_path(data_dir):
    """Where the log for `data_dir` is written."""
    return os.path.join(data_dir, LOG_FILENAME)


def describe_log(data_dir):
    """Say where the log is, for the GUI. Returns (text, folder_or_None).

    SNAT-0022: nothing in the app named the path, so a bug report could not
    carry the log without someone first explaining app_data_dir(). Off is the
    default and an empty file is normal until something fails, so neither is
    worded as a fault. `folder` is set only when logging is on -- then the
    directory exists, because the handler just opened a file in it.
    """
    path = log_path(data_dir)
    if not is_logging():
        return (f"The log is off.\n\n"
                f"To turn it on, open Settings and tick the box beside "
                f"Keep a log. The log is then written to:\n{path}", None)
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return (f"The log is at:\n{path}", data_dir)
    return (f"The log is on. Nothing has been recorded yet; "
            f"it will be written to:\n{path}", data_dir)


def get_logger(name):
    """The module logger for `name` -- call as get_logger(__name__)."""
    return logging.getLogger(name)
