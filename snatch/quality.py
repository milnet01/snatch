"""The plain quality choices: what each means, and what it asks yt-dlp for.

Pure functions over the rows DownloaderMixin._parse_format_rows makes, which
keep yt-dlp's own order, worst first.
"""

import re

from .platform_utils import find_ffmpeg
from .utils import format_filesize

# A choice is one of these three words, or a height such as "720p".
BEST, ANYWHERE, SOUND = CHOICES = ("best", "anywhere", "sound")
_HEIGHT_RE = re.compile(r"[1-9]\d{1,4}p")
HEIGHT_NAMES = {2160: "2160p (4K)", 1080: "1080p (Full HD)", 720: "720p (HD)"}
TITLES = {BEST: "Best quality", ANYWHERE: "Plays anywhere", SOUND: "Sound only"}
# Older phones, TVs and computers stop at Full HD. Both sides are bounded, so
# an upright 1080x1920 video counts as Full HD too.
FULL_HD_LONG_SIDE = 1920
# yt-dlp's selectors cannot name the shorter side, so only _plays_anywhere
# checks it.
FULL_HD_SHORT_SIDE = 1080
UHD_SHORT_SIDE = 2160

# "?" lets a format through when the site does not say; the last entries keep
# a choice from ever leaving a video with nothing to download.
_FULL_HD = f"[height<=?{FULL_HD_LONG_SIDE}][width<=?{FULL_HD_LONG_SIDE}]"
_PLAIN_VIDEO = f"bestvideo[ext=mp4][vcodec^=avc1]{_FULL_HD}"
_PLAIN_AUDIO = "bestaudio[ext=m4a][audio_channels<=?2]"
_ANYWHERE_FILE = f"best[ext=mp4][vcodec^=?avc1]{_FULL_HD}"
_ANYWHERE_SPEC = (
    f"{_PLAIN_VIDEO}+{_PLAIN_AUDIO}/{_ANYWHERE_FILE}"
    f"/bestvideo{_FULL_HD}+bestaudio/best{_FULL_HD}/best")
_SOUND_SPEC = "bestaudio[audio_channels<=?2]/bestaudio/best"
# Format ids that mean only themselves inside a selector.
_PLAIN_ID_RE = re.compile(r"[\w.-]+")
# Ids yt-dlp would read as a word of its own ("best", "all") or a file type.
_WORD_ID_RE = re.compile(r"[a-z]+|3gp|mp[34]|m4a")


# How the format table words a row without a picture.
SOUND_ONLY = "audio only"


def exactly(format_id):
    """The yt-dlp selector for this one format and nothing else."""
    return (f"best*[format_id={format_id}]" if _WORD_ID_RE.fullmatch(format_id)
            else format_id)


def is_choice(value):
    return isinstance(value, str) and (
        value in CHOICES or bool(_HEIGHT_RE.fullmatch(value)))


def _height(choice):
    """720 for "720p"; None for the three plain words."""
    return None if choice in CHOICES else int(choice[:-1])


def choice_title(choice):
    return TITLES.get(choice, choice)


def _height_spec(height):
    """The selector for one height, or the nearest a video has, lower first.

    A height names a picture's shorter side. An upright picture is tried
    first: its smaller copies can be exactly as tall as the height asked for.
    """
    parts = []
    for size in (f"[width={height}][height>{height}]", f"[height={height}]",
                 f"[width<={height}][height>{height}]",
                 f"[height<=?{height}]"):
        if find_ffmpeg():
            parts += [f"{_PLAIN_VIDEO}{size}+{_PLAIN_AUDIO}",
                      f"bestvideo{size}+bestaudio"]
        parts.append(f"best{size}")
    # Every copy is larger: the smallest of them.
    if find_ffmpeg():
        parts.append("worstvideo+bestaudio")
    return "/".join(parts + ["worst", "best"])


def best_spec():
    """The selector for the best the site offers.

    Not plain "best": yt-dlp reads that as the best single file holding both
    picture and sound, which on YouTube is 640x360 (SNAT-0136). Joining a
    separate picture and sound needs ffmpeg, so without it "best" is all
    there is.
    """
    return "bestvideo*+bestaudio/best" if find_ffmpeg() else "best"


def _has_picture(row):
    return not row["audio_only"] and row["resolution"] != SOUND_ONLY


def _plays_anywhere(row):
    codec = row["vcodec"]
    return (_has_picture(row) and row["ext"] == "mp4"
            and (not codec or codec.startswith("avc1"))
            and max(row["width"] or 0, row["height"] or 0) <= FULL_HD_LONG_SIDE
            and (_short_side(row) or 0) <= FULL_HD_SHORT_SIDE)


def _is_stereo(row):
    return (row["channels"] or 0) <= 2


def _short_side(row):
    return min((side for side in (row["width"], row["height"]) if side),
               default=None)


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
    # With no separate sound to join, only a file holding both is heard.
    with_sound = [row for row in formats if not row["video_only"]]
    if not sounds and with_sound:
        formats = with_sound
    plain_sound = _last(sounds,
                        lambda row: row["ext"] == "m4a" and _is_stereo(row),
                        lambda row: row["ext"] == "m4a")
    if choice == SOUND:
        sound = _last(sounds, _is_stereo, bool) or _last(
            formats, lambda row: not row["video_only"])
        return [sound] if sound else []
    if choice == ANYWHERE:
        picture, sound = _last(formats, _plays_anywhere), plain_sound
        # Any other sound inside an MP4 may not play on an old device.
        if picture and picture["video_only"] and sounds and not sound:
            return []
    elif choice == BEST:
        picture, sound = _last(formats, _has_picture), _last(sounds, bool)
    else:
        picture = _last([row for row in formats if _has_picture(row)
                         and _short_side(row) == _height(choice)],
                        _plays_anywhere, bool)
        sound = _last(sounds, bool)
        # Other sound inside an MP4 may not play on an old device.
        if picture and _plays_anywhere(picture):
            sound = plain_sound or sound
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
    elif choice not in CHOICES:
        spec = _height_spec(_height(choice))
    elif not find_ffmpeg():
        spec = (f"{_ANYWHERE_FILE}/best[ext=mp4]/best" if choice == ANYWHERE
                else "best")
    else:
        spec = _ANYWHERE_SPEC if choice == ANYWHERE else best_spec()
    ids = [str(row["format_id"]) for row in pick(choice, formats)]
    if ids and all(_PLAIN_ID_RE.fullmatch(i) for i in ids):
        spec = "+".join(map(exactly, ids)) + "/" + spec
    return {"format_spec": spec, "audio_only": choice == SOUND,
            "merge": choice == ANYWHERE}


def picture_name(row):
    """"4K" or "1080p" for a row, or "" when the site gives no size."""
    short = _short_side(row)
    if short is None:
        return ""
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


def _file_type(rows):
    """The kind of file yt-dlp makes from `rows`, the ones `pick` gave."""
    if len(rows) == 1:
        return rows[0]["ext"]
    picture, sound = rows
    if sound["ext"] == "m4a" and picture["ext"] == "mp4":
        return "mp4"
    if (sound["ext"] == "webm"
            and (picture["vcodec"] or "").startswith(("vp9", "vp09", "vp8", "av01"))):
        return "webm"
    return "mkv"


def heights(formats):
    """One line per picture height on offer, largest first:
    (choice, name, file type, frames a second, about how big)."""
    found = {_short_side(row) for row in formats if _has_picture(row)}
    lines = []
    for height in sorted(found - {None}, reverse=True):
        choice = f"{height}p"
        rows = pick(choice, formats)
        if rows:
            sizes = [row["size_bytes"] for row in rows]
            lines.append((choice, HEIGHT_NAMES.get(height, choice),
                          _file_type(rows), rows[0]["fps"],
                          format_filesize(sum(sizes)) if all(sizes) else ""))
    return lines


def nearest_choice(choice, offered):
    """Which of `offered`, best first, stands for a remembered `choice`.

    Never a larger picture than the one remembered, unless all are larger or
    it was 4K, which the best on offer stands for.
    """
    sizes = [each for each in offered if each not in CHOICES]
    if choice in offered or choice in (BEST, SOUND) or not sizes:
        return choice if choice in offered else offered[0]
    limit = FULL_HD_SHORT_SIDE if choice == ANYWHERE else _height(choice)
    if BEST in offered and limit >= UHD_SHORT_SIDE:
        return BEST
    return next((each for each in sizes if _height(each) <= limit), sizes[-1])


def without_heights(choice):
    """The one of the three plain words nearest to `choice`."""
    if choice in CHOICES:
        return choice
    return ANYWHERE if _height(choice) <= FULL_HD_SHORT_SIDE else BEST


def not_offered_text():
    """Why `describe` had nothing to say."""
    if not find_ffmpeg():
        return "Needs ffmpeg, which is not installed."
    return "This video is not offered this way."


def held_back_text(formats):
    """What a missing ffmpeg keeps out of reach for this video, or ""."""
    if find_ffmpeg() or not any(row["video_only"] or row["audio_only"]
                                for row in formats):
        return ""
    return "Sound only and some sizes need ffmpeg, which is not installed."


# What each choice says when the formats are not known: a playlist's videos.
GENERAL_TEXT = {
    BEST: "The best each video has. For a big screen.",
    ANYWHERE: (f"MP4, up to {FULL_HD_SHORT_SIDE}p. For phones, TVs and older "
               "computers."),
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
    # Unseen, a video may turn out not to have the height asked for.
    return name or (choice if choice in CHOICES else f"up to {choice}")
