"""One copy owns queue.json (SNAT-0105).

Two running copies that each save the queue would overwrite one another, so
the first copy takes a lock file holding its process id. A second copy finds
the lock, sees its owner is alive, and leaves the queue alone. A lock whose
owner has died is stale and is taken over.
"""

import os

from .logging_setup import get_logger
from .platform_utils import is_windows

log = get_logger(__name__)

# Windows API values for asking whether a process id is still running.
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_STILL_ACTIVE = 259


def pid_alive(pid):
    """True if a process with this id is running."""
    if pid <= 0:
        return False
    if is_windows():
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION,
                                      False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            return (bool(kernel32.GetExitCodeProcess(handle,
                                                     ctypes.byref(code)))
                    and code.value == _STILL_ACTIVE)
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # exists, owned by someone else
    return True


class InstanceLock:
    """A lock file created with O_EXCL, released by deleting it."""

    def __init__(self, path):
        self.path = path
        self.held = False

    def acquire(self):
        """Take the lock. False when another live copy holds it.

        A lock that cannot be created for any other reason (a read-only
        folder) counts as taken: the copy then neither loads nor saves the
        queue, which is what it could not do safely anyway.
        """
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                             0o600)
            except FileExistsError:
                if self._owner_alive():
                    return False
                self._remove()  # stale: its owner is gone; try once more
                continue
            except OSError:
                log.warning("Could not create %s", self.path, exc_info=True)
                return False
            with os.fdopen(fd, "w") as handle:
                handle.write(str(os.getpid()))
            self.held = True
            return True
        return False

    def release(self):
        """Give the lock up. Does nothing for a copy that never held it."""
        if self.held:
            self.held = False
            self._remove()

    def _owner_alive(self):
        try:
            with open(self.path, "r", encoding="ascii") as handle:
                return pid_alive(int(handle.read().strip()))
        except (OSError, ValueError):
            return False  # unreadable or garbage: treat as stale

    def _remove(self):
        try:
            os.remove(self.path)
        except OSError:
            log.debug("Could not remove %s", self.path, exc_info=True)
