"""The helpers that replaced repeated code (SNAT-0122, SNAT-0168)."""
import hashlib
import io
import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import platform_utils
from snatch.downloader import (QUEUE_TITLE_CHARS, DownloaderMixin,
                               is_playlist_data, queue_row)
from snatch.tabs.search import SearchTabMixin
from snatch.utils import read_json_file
from snatch.version import (YTDLP_CHUNK_BYTES, newer_app_version,
                            save_and_hash, tag_version, version_tuple)


def test_read_json_file_returns_contents_and_none_otherwise(tmp_path):
    good = tmp_path / "a.json"
    good.write_text('{"k": 1}')
    assert read_json_file(str(good)) == {"k": 1}
    assert read_json_file(str(tmp_path / "missing.json")) is None
    assert read_json_file(str(tmp_path)) is None  # a folder: OSError


def test_damaged_file_is_set_aside_only_when_asked(tmp_path):
    bad = tmp_path / "q.json"
    bad.write_text("{nope")
    assert read_json_file(str(bad)) is None
    assert bad.exists()
    assert read_json_file(str(bad), set_aside_as=list) is None
    assert not bad.exists() and (tmp_path / "q.json.bad").exists()


def test_queue_row_is_pending_and_cuts_the_title():
    row = queue_row("https://x/y", "t" * (QUEUE_TITLE_CHARS + 1))
    assert row == {"url": "https://x/y", "status": "Pending",
                   "title": "t" * QUEUE_TITLE_CHARS}


def test_is_playlist_data():
    assert is_playlist_data({"_type": "playlist"})
    assert is_playlist_data({"entries": []})
    assert not is_playlist_data({"_type": "video", "formats": []})


def test_url_is_usable_says_why_not(monkeypatch):
    box = MagicMock()
    monkeypatch.setattr("snatch.downloader.messagebox", box)
    host = SimpleNamespace(_is_valid_url=DownloaderMixin._is_valid_url)
    use = lambda url: DownloaderMixin._url_is_usable(host, url, "EMPTY")
    assert not use("")
    box.showwarning.assert_called_with("Warning", "EMPTY")
    assert not use("ftp://x")
    box.showwarning.assert_called_with(
        "Warning", "Please enter a valid HTTP/HTTPS URL")
    assert use("https://x") and use("ytsearch3:cats")


def test_nothing_selected_in_search_shows_the_message(monkeypatch):
    box = MagicMock()
    monkeypatch.setattr("snatch.tabs.search.messagebox", box)
    host = SimpleNamespace(search_tree=SimpleNamespace(selection=lambda: []),
                           search_results=[])
    assert SearchTabMixin._get_selected_search_url(host) == (None, None)
    box.showinfo.assert_called_once_with("Info", "Select a search result first")


def test_version_helpers():
    assert version_tuple("1.10.0") > version_tuple("1.9.0")
    assert tag_version("v1.4.0") == "1.4.0"
    assert tag_version("1.4.0") is None and tag_version(None) is None
    assert newer_app_version("v1.6.0", "1.5.0") == "1.6.0"
    assert newer_app_version("v1.5.0", "1.5.0") is None


def test_exe_name_and_project_root(monkeypatch):
    monkeypatch.setattr(platform_utils, "is_windows", lambda: True)
    assert platform_utils.exe_name("yt-dlp") == "yt-dlp.exe"
    monkeypatch.setattr(platform_utils, "is_windows", lambda: False)
    assert platform_utils.exe_name("yt-dlp") == "yt-dlp"
    assert os.path.isdir(os.path.join(platform_utils.project_root(), "snatch"))


def test_escape_cancels_the_download_and_leaves_fullscreen_in_it():
    from snatch.app import SnatchApp
    bound = []
    host = SimpleNamespace(
        root=SimpleNamespace(bind=lambda key, fn: bound.append((key, fn))),
        cancel_download=lambda: "cancel", _toggle_fullscreen=lambda: "full",
        _fullscreen=False)
    SnatchApp._bind_escape(host)
    assert bound[-1][0] == "<Escape>" and bound[-1][1](None) == "cancel"
    host._fullscreen = True
    SnatchApp._bind_escape(host)
    assert bound[-1][1](None) == "full"


def test_format_rows_drop_storyboards_and_name_the_kind():
    rows = DownloaderMixin._parse_format_rows([
        {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none"},
        {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a"},
        {"format_id": "137", "ext": "mp4", "width": 1920, "height": 1080,
         "fps": 30.0, "vcodec": "avc1", "acodec": "none"},
    ])
    assert [r["format_id"] for r in rows] == ["140", "137"]
    assert rows[0]["audio_only"] and rows[0]["height"] is None
    assert rows[1]["video_only"] and rows[1]["height"] == 1080
    assert rows[1]["fps"] == "30" and rows[1]["note"] == "Video: avc1"


def test_oversized_thumbnail_is_refused(monkeypatch):
    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, size):
            return b"x" * size

    monkeypatch.setattr("snatch.downloader._open_https",
                        lambda url, timeout: _Resp())
    import pytest
    with pytest.raises(ValueError):
        DownloaderMixin._fetch_thumbnail("https://example.invalid/t.jpg")


def test_save_and_hash_writes_counts_and_stops_at_the_limit():
    body = b"x" * (YTDLP_CHUNK_BYTES + 5)
    out, seen = io.BytesIO(), []
    assert save_and_hash(io.BytesIO(body), out, len(body), OSError(),
                         seen.append) == (
        len(body), hashlib.sha256(body).hexdigest())
    assert out.getvalue() == body
    assert seen == [YTDLP_CHUNK_BYTES, len(body)]
    with pytest.raises(OSError, match="too much"):
        save_and_hash(io.BytesIO(body), io.BytesIO(), len(body) - 1,
                      OSError("too much"))


def test_only_a_web_address_is_a_web_link():
    link = platform_utils.is_web_link
    assert link("https://x") and link("http://x")
    assert not any(map(link, ("", "ftp://x", "file:///x", "x https://y",
                              "ytsearch:cats", "-https://x")))
