"""Which yt-dlp formats "best" and the other plain choices stand for."""

from .platform_utils import find_ffmpeg


def best_spec():
    """The selector for the best the site offers.

    Not plain "best": yt-dlp reads that as the best single file holding both
    picture and sound, which on YouTube is 640x360 (SNAT-0136). Joining a
    separate picture and sound needs ffmpeg, so without it "best" is all
    there is.
    """
    return "bestvideo*+bestaudio/best" if find_ffmpeg() else "best"
