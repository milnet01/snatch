"""One copy owns queue.json (SNAT-0105).

Two running copies that each save the queue would overwrite one another, so
the first copy locks a file and holds it for as long as it runs. A second copy
finds it locked and leaves the queue alone. The system itself drops the lock
when its owner ends, however it ends, so none is ever left behind (SNAT-0146).
"""

import os

from .logging_setup import get_logger
from .platform_utils import is_windows

log = get_logger(__name__)


def _lock_now(fd):
    """Lock an open file without waiting; BlockingIOError if it is taken."""
    if is_windows():
        import msvcrt
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except PermissionError as exc:
            raise BlockingIOError(*exc.args) from exc
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


class InstanceLock:
    """A locked file. The file itself stays; only the lock means anything."""

    def __init__(self, path):
        self.path = path
        self._fd = None
        # Whether acquire() failed though no other copy holds the lock.
        self.unusable = False

    @property
    def held(self):
        return self._fd is not None

    def acquire(self):
        """Take the lock. False when another live copy holds it.

        A file that cannot be opened or locked for any other reason (a
        read-only folder) counts as taken: the copy then neither loads nor
        saves the queue, which is what it could not do safely anyway.
        """
        fd = None
        try:
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
            _lock_now(fd)
        except OSError as exc:
            if fd is not None:
                os.close(fd)
            if not isinstance(exc, BlockingIOError):
                log.warning("Could not lock %s", self.path, exc_info=True)
                self.unusable = True
            return False
        self._fd = fd
        return True

    def release(self):
        """Give the lock up. Does nothing for a copy that never held it."""
        if self._fd is not None:
            os.close(self._fd)  # closing the file drops its lock
            self._fd = None
