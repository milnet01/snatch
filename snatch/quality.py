"""The plain quality choices: what each means, and what it asks yt-dlp for.

Pure functions over the rows DownloaderMixin._parse_format_rows makes, which
keep yt-dlp's own order, worst first.
"""

import re

from .platform_utils import find_ffmpeg
from .utils import format_filesize

BEST, ANYWHERE, SOUND = CHOICES = ("best", "anywhere", "sound")
TITLES = {BEST: "Best quality", ANYWHERE: "Plays anywhere", SOUND: "Sound only"}
# Older phones, TVs and computers stop at Full HD. Both sides are bounded, so
# an upright 1080x1920 video counts as Full HD too.
FULL_HD_LONG_SIDE = 1920
UHD_SHORT_SIDE = 2160

# "?" lets a format through when the site does not say; the last entries keep
# a choice from ever leaving a video with nothing to download.
_FULL_HD = f"[height<=?{FULL_HD_LONG_SIDE}][width<=?{FULL_HD_LONG_SIDE}]"
_ANYWHERE_SPEC = (
    f"bestvideo[ext=mp4][vcodec^=avc1]{_FULL_HD}"
    "+bestaudio[ext=m4a][audio_channels<=?2]"
    f"/best[ext=mp4][vcodec^=?avc1]{_FULL_HD}"
    f"/bestvideo{_FULL_HD}+bestaudio/best{_FULL_HD}/best")
_SOUND_SPEC = "bestaudio[audio_channels<=?2]/bestaudio/best"
# Format ids that mean only themselves inside a selector.
_PLAIN_ID_RE = re.compile(r"[\w.-]+")


def best_spec():
    """The selector for the best the site offers.

    Not plain "best": yt-dlp reads that as the best single file holding both
    picture and sound, which on YouTube is 640x360 (SNAT-0136). Joining a
    separate picture and sound needs ffmpeg, so without it "best" is all
    there is.
    """
    return "bestvideo*+bestaudio/best" if find_ffmpeg() else "best"


def _has_picture(row):
    return not row["audio_only"] and row["resolution"] != "audio only"


def _plays_anywhere(row):
    codec = row["vcodec"]
    return (_has_picture(row) and row["ext"] == "mp4"
            and (not codec or codec.startswith("avc1"))
            and max(row["width"] or 0, row["height"] or 0) <= FULL_HD_LONG_SIDE)


def _is_stereo(row):
    return (row["channels"] or 0) <= 2


def _last(rows, *tests):
    """The best row passing the first of `tests` any row passes, else None."""
    for test in tests:
        found = [row for row in rows if test(row)]
        if found:
            return found[-1]
    return None


def pick(choice, formats):
    """The rows `choice` would download from `formats`: one, two, or none.

    Without ffmpeg nothing can be joined or made into an MP3, so only files
    that already hold both picture and sound count.
    """
    if not find_ffmpeg():
        if choice == SOUND:
            return []
        formats = [row for row in formats if not row["video_only"]]
    sounds = [row for row in formats if row["audio_only"]]
    if choice == SOUND:
        sound = _last(sounds, _is_stereo, bool) or _last(
            formats, lambda row: not row["video_only"])
        return [sound] if sound else []
    if choice == ANYWHERE:
        picture = _last(formats, _plays_anywhere)
        sound = _last(sounds,
                      lambda row: row["ext"] == "m4a" and _is_stereo(row),
                      lambda row: row["ext"] == "m4a")
        # Any other sound inside an MP4 may not play on an old device.
        if picture and picture["video_only"] and sounds and not sound:
            return []
    else:
        picture, sound = _last(formats, _has_picture), _last(sounds, bool)
    if picture is None:
        return []
    return [picture, sound] if picture["video_only"] and sound else [picture]


def job_args(choice, formats=()):
    """How to download `choice`: keyword arguments for a DownloadJob.

    With the formats of the video on screen, their own ids come first, so the
    file is the one whose size was shown. A queued video has none yet.
    """
    if choice == SOUND:
        spec = _SOUND_SPEC
    elif not find_ffmpeg():
        spec = "best[ext=mp4]/best" if choice == ANYWHERE else "best"
    else:
        spec = _ANYWHERE_SPEC if choice == ANYWHERE else best_spec()
    ids = [str(row["format_id"]) for row in pick(choice, formats)]
    if ids and all(_PLAIN_ID_RE.fullmatch(i) for i in ids):
        spec = "+".join(ids) + "/" + spec
    return {"format_spec": spec, "audio_only": choice == SOUND,
            "merge": choice == ANYWHERE}


def picture_name(row):
    """"4K" or "1080p" for a row, or "" when the site gives no size."""
    sides = [side for side in (row["width"], row["height"]) if side]
    if not sides:
        return ""
    short = min(sides)
    return "4K" if short >= UHD_SHORT_SIDE else f"{short}p"


def describe(choice, formats):
    """(what you get, about how big) for a choice; None if not on offer."""
    rows = pick(choice, formats)
    if not rows:
        return None
    if choice == SOUND:
        text = "MP3. For music and podcasts."
    elif choice == ANYWHERE:
        text = (f"{picture_name(rows[0])} MP4. For phones, TVs and older "
                "computers.").strip()
    else:
        text = f"{picture_name(rows[0])} video. For a big screen.".strip()
        text = text[0].upper() + text[1:]
    sizes = [row["size_bytes"] for row in rows]
    return text, format_filesize(sum(sizes)) if all(sizes) else ""


def not_offered_text():
    """Why `describe` had nothing to say."""
    if not find_ffmpeg():
        return "Needs ffmpeg, which is not installed."
    return "This video is not offered this way."


# What each choice says when the formats are not known: a playlist's videos.
GENERAL_TEXT = {
    BEST: "The best each video has. For a big screen.",
    ANYWHERE: "MP4, up to 1080p. For phones, TVs and older computers.",
    SOUND: "MP3. For music and podcasts.",
}


def history_label(choice, formats=()):
    """What History shows in its Format column."""
    if choice == SOUND:
        return "mp3"
    rows = pick(choice, formats)
    name = picture_name(rows[0]) if rows else ""
    if choice == ANYWHERE:
        return f"{name} mp4".strip()
    return name or "best"
