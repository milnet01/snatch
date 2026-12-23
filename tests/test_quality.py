"""The plain quality choices, and what each asks yt-dlp for."""

from types import SimpleNamespace

import pytest

from snatch import quality
from snatch.downloader import DownloaderMixin, progress_text
from snatch.tabs.search import SearchTabMixin


@pytest.fixture
def ffmpeg(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: "/usr/bin/ffmpeg")


def test_best_joins_separate_picture_and_sound(ffmpeg):
    """Plain "best" is 640x360 on YouTube (SNAT-0136)."""
    assert quality.best_spec() == "bestvideo*+bestaudio/best"


def test_best_without_ffmpeg_asks_for_one_file(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    assert quality.best_spec() == "best"


def test_a_queue_with_no_saved_format_gets_the_best(ffmpeg):
    host = SimpleNamespace(preferred_resolution="", preferred_ext="")
    assert DownloaderMixin._preferred_format_spec(host) == (
        "bestvideo*+bestaudio/best", False)


def test_download_on_the_search_page_gets_the_best(ffmpeg):
    asked = []
    host = SimpleNamespace(
        _refuse_if_busy=lambda: False,
        _get_selected_search_url=lambda: ("https://example.com/v", "t"),
        url_var=SimpleNamespace(set=lambda v: None),
        notebook=SimpleNamespace(select=lambda t: None), download_tab=None,
        quick_download=lambda spec, **kw: asked.append(spec))
    SearchTabMixin._download_search_result(host)
    assert asked == ["bestvideo*+bestaudio/best"]


# ── The three plain choices ─────────────────────────────────────────


def fmt(format_id, ext, size=None, vcodec="none", acodec="none", bytes_=100,
        channels=None):
    width, height = size or (None, None)
    return {"format_id": format_id, "ext": ext, "width": width,
            "height": height, "vcodec": vcodec, "acodec": acodec,
            "filesize": bytes_, "audio_channels": channels,
            "resolution": None if size else "audio only"}


# What YouTube offers, cut down, in yt-dlp's order: worst first.
YOUTUBE = [
    fmt("sb0", "mhtml", (320, 180)),
    fmt("140", "m4a", acodec="mp4a.40.2", bytes_=10, channels=2),
    fmt("251", "webm", acodec="opus", bytes_=11, channels=2),
    fmt("258", "m4a", acodec="mp4a.40.2", bytes_=30, channels=6),
    fmt("18", "mp4", (640, 360), "avc1.42001E", "mp4a.40.2", 50, 2),
    fmt("299", "mp4", (1920, 1080), "avc1.64002A", bytes_=300),
    fmt("303", "webm", (1920, 1080), "vp9", bytes_=250),
    fmt("400", "mp4", (2560, 1440), "avc1.640032", bytes_=600),
    fmt("401", "mp4", (3840, 2160), "av01.0.13M.08", bytes_=700),
]


def rows(formats):
    return DownloaderMixin._parse_format_rows(formats)


@pytest.fixture(autouse=True)
def joins(ffmpeg):
    """These choose between separate pictures and sounds, which needs ffmpeg."""


def ids(choice, formats):
    return [r["format_id"] for r in quality.pick(choice, rows(formats))]


@pytest.mark.parametrize("choice,expected", [
    ("best", ["401", "258"]),
    # H.264 no larger than Full HD, with stereo AAC: not 400, 303 or 258.
    ("anywhere", ["299", "140"]),
    ("sound", ["251"]),
])
def test_each_choice_picks_its_formats(choice, expected):
    assert ids(choice, YOUTUBE) == expected


def test_an_upright_full_hd_video_plays_anywhere():
    upright = [YOUTUBE[1], fmt("7", "mp4", (1080, 1920), "avc1.64002A")]
    assert ids("anywhere", upright) == ["7", "140"]
    assert quality.describe("anywhere", rows(upright))[0].startswith("1080p ")


def test_a_site_with_one_plain_file_offers_everything():
    """A direct link: yt-dlp cannot tell the codecs or the size."""
    one = [{"format_id": "0", "ext": "mp4", "resolution": None,
            "vcodec": None, "acodec": None}]
    for choice in quality.CHOICES:
        assert ids(choice, one) == ["0"]
    assert quality.describe("best", rows(one)) == (
        "Video. For a big screen.", "")


def test_a_choice_the_site_cannot_meet_is_not_offered():
    sound_only = [YOUTUBE[1]]
    assert quality.describe("best", rows(sound_only)) is None
    assert quality.describe("anywhere", rows(sound_only)) is None
    assert quality.describe("sound", rows(sound_only)) is not None
    webm_only = [YOUTUBE[2], YOUTUBE[6]]
    assert quality.describe("anywhere", rows(webm_only)) is None


def test_the_size_shown_is_picture_and_sound_together():
    assert quality.describe("anywhere", rows(YOUTUBE)) == (
        "1080p MP4. For phones, TVs and older computers.", "310 B")


def test_no_size_is_shown_when_one_part_is_unknown():
    unknown = [YOUTUBE[1], fmt("9", "mp4", (1920, 1080), "avc1.6",
                               bytes_=None)]
    assert quality.describe("best", rows(unknown))[1] == ""


def test_the_formats_on_screen_are_asked_for_by_id_first(ffmpeg):
    how = quality.job_args("anywhere", rows(YOUTUBE))
    assert how["format_spec"].startswith("299+140/")
    assert how["merge"] and not how["audio_only"]


def test_an_id_that_would_change_the_selector_is_not_used(ffmpeg):
    odd = [fmt("a+b/c", "mp4", (1920, 1080), "avc1.6", "mp4a")]
    assert quality.job_args("best", rows(odd))["format_spec"] == (
        "bestvideo*+bestaudio/best")


def test_nothing_is_joined_without_ffmpeg(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    for choice in ("best", "anywhere"):
        assert "+" not in quality.job_args(choice, rows(YOUTUBE))["format_spec"]


def test_sound_only_is_turned_into_mp3(ffmpeg):
    how = quality.job_args("sound")
    assert how["audio_only"] and not how["merge"]
    assert quality.history_label("sound") == "mp3"


@pytest.mark.parametrize("eta,expected", [
    (None, "62%"), ("00:40", "62%, about 40 s left"),
    ("03:10", "62%, about 3 min left"),
    ("01:05:00", "62%, about 1 h 5 min left"),
])
def test_progress_is_said_in_words(eta, expected):
    assert progress_text(62.4, eta) == expected


def test_without_ffmpeg_only_what_can_be_fetched_is_offered(monkeypatch):
    """The row, the download and History must all name the same file."""
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    assert ids("best", YOUTUBE) == ["18"]
    assert ids("anywhere", YOUTUBE) == ["18"]
    assert ids("sound", YOUTUBE) == []  # an MP3 is made by ffmpeg
    assert quality.describe("best", rows(YOUTUBE))[0].startswith("360p")
    assert quality.history_label("best", rows(YOUTUBE)) == "360p"
