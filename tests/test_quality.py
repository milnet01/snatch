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
        _remember_title=lambda url, title: None,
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


@pytest.mark.parametrize("choice", ["best", "anywhere", "1080p"])
def test_a_silent_picture_is_not_chosen_over_one_with_sound(choice):
    formats = [fmt("both", "mp4", (640, 360), "avc1", "mp4a"),
               fmt("silent", "mp4", (1920, 1080), "avc1")]
    assert "silent" not in ids(choice, formats)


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
    for choice in ("best", "anywhere", "720p"):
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


# ── Heights ─────────────────────────────────────────────────────────


def test_a_height_prefers_the_copy_that_plays_anywhere():
    """1080p is on offer as H.264 (299) and as VP9 (303), which is later."""
    assert ids("1080p", YOUTUBE) == ["299", "140"]
    assert ids("2160p", YOUTUBE) == ["401", "258"]
    assert ids("480p", YOUTUBE) == []


def test_an_upright_video_goes_by_its_shorter_side(ffmpeg):
    upright = [YOUTUBE[1], fmt("5", "mp4", (608, 1080), "avc1.6"),
               fmt("7", "mp4", (1080, 1920), "avc1.6")]
    assert [line[0] for line in quality.heights(rows(upright))] == [
        "1080p", "608p"]
    assert ids("1080p", upright) == ["7", "140"]
    # A queued one has no ids: the upright size must come first.
    first = quality.job_args("1080p")["format_spec"].split("/")[0]
    assert "[width=1080][height>1080]" in first


def test_file_types_are_the_ones_the_joined_file_gets():
    formats = [YOUTUBE[2], YOUTUBE[6]]  # opus and VP9 only
    assert quality.heights(rows(formats))[0][2] == "webm"
    formats = [YOUTUBE[2], fmt("8", "mp4", (640, 360), "avc1.6")]
    assert quality.heights(rows(formats))[0][2] == "mkv"


@pytest.mark.parametrize("value,known", [
    ("best", True), ("720p", True), ("0p", False), ("720p/best", False),
    ("720", False), (720, False), (None, False), ([], False)])
def test_what_counts_as_a_choice(value, known):
    """These come from config.json and queue.json, then go in a selector."""
    assert quality.is_choice(value) is known


# ── Sites that do not name the codecs ───────────────────────────────
# yt-dlp says "none" for a stream that is not there, and nothing (or null)
# for one it knows nothing about. Both shapes below are real answers.

ARCHIVE_ORG = [{"format_id": "0", "ext": "ogv", "width": 533, "height": 300,
                "resolution": "533x300", "filesize": 46935223},
               {"format_id": "1", "ext": "mp4", "width": 640, "height": 360,
                "resolution": "640x360", "filesize": 61878609}]
DIRECT_LINK = [{"format_id": "mp4", "ext": "mp4", "vcodec": None,
                "resolution": None}]


def test_formats_with_unnamed_codecs_are_kept_as_video_with_sound():
    for row in rows(ARCHIVE_ORG) + rows(DIRECT_LINK):
        assert not row["video_only"] and not row["audio_only"]
    assert ids("best", ARCHIVE_ORG) == ["1"]
    assert [line[0] for line in quality.heights(rows(ARCHIVE_ORG))] == [
        "360p", "300p"]
    assert DownloaderMixin._has_video_format({"formats": ARCHIVE_ORG})
    assert rows(DIRECT_LINK)[0]["resolution"] == "Unknown"


def test_storyboards_are_still_dropped():
    assert rows([YOUTUBE[0]]) == []


def test_an_unnamed_codec_can_be_downloaded_without_ffmpeg(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    assert ids("best", DIRECT_LINK) == ["mp4"]


@pytest.mark.parametrize("fields", [
    {"ext": "mp3", "acodec": "mp3", "width": 0, "height": 0, "resolution": None},
    {"ext": "ogg", "vcodec": None, "resolution": None}])
def test_a_sound_file_with_no_named_picture_is_sound(fields):
    """archive.org and a direct .ogg link, as yt-dlp gives them."""
    found = [{"format_id": "1", **fields}]
    row, = rows(found)
    assert row["audio_only"] and row["resolution"] == "audio only"
    assert ids("best", found) == [] and ids("sound", found) == ["1"]
    assert not DownloaderMixin._has_video_format({"formats": found})


def test_a_picture_size_means_a_picture_whatever_is_named():
    named = [{"format_id": "1", "ext": "mp4", "acodec": "aac", "width": 640,
              "height": 360}]
    assert ids("best", named) == ["1"]


def test_a_queued_height_never_gets_a_larger_upright_copy(ffmpeg):
    """480x854 is what a 720p choice means when the next size is 1080x1920."""
    spec = quality.job_args("720p")["format_spec"]
    lower = spec.index("[width<=720][height>720]")
    assert spec.index("[height=720]") < lower < spec.index("[height<=?720]")
    # Where every copy is larger, the smallest, as the screen would mark.
    assert spec.endswith("/worstvideo+bestaudio/worst/best")


def test_history_does_not_promise_a_height_it_has_not_seen():
    assert quality.history_label("1080p") == "up to 1080p"
    assert quality.history_label("best") == "best"
    assert quality.history_label("1080p", rows(YOUTUBE)) == "1080p"


@pytest.mark.parametrize("choice,offered,expected", [
    ("1440p", ["best", "anywhere", "1080p", "720p"], "1080p"),
    ("360p", ["best", "720p", "480p"], "480p"),
    ("2160p", ["best", "1080p", "720p"], "best"),
    ("2160p", ["1080p", "720p"], "1080p"),
    ("720p", ["best", "sound"], "best"),
    ("sound", ["1080p", "720p"], "1080p"),
    ("anywhere", ["2160p", "1080p"], "1080p")])
def test_a_remembered_choice_stands_for_the_nearest_on_offer(
        choice, offered, expected):
    assert quality.nearest_choice(choice, offered) == expected


def test_what_a_missing_ffmpeg_keeps_away_is_said(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    assert "ffmpeg" in quality.held_back_text(rows(YOUTUBE))
    assert quality.held_back_text(rows(ARCHIVE_ORG)) == ""
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: "x")
    assert quality.held_back_text(rows(YOUTUBE)) == ""
