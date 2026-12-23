"""The plain quality choices, and what each asks yt-dlp for."""

from types import SimpleNamespace

import pytest

from snatch import quality
from snatch.downloader import DownloaderMixin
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
