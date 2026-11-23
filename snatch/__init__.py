"""Snatch — a yt-dlp frontend package"""

import shutil

try:
    import tkinterdnd2  # noqa: F401 -- a presence probe, nothing is used here
    HAS_DND = True
except ImportError:
    HAS_DND = False

HAS_MPV = shutil.which("mpv") is not None

__version__ = "1.5.0"
