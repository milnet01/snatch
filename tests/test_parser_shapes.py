"""Parsers must survive the JSON yt-dlp actually emits, not the ideal shape.

SNAT-0050. `-J --flat-playlist` puts a JSON null under "entries" when a
playlist has no listable children, so a `.get("entries", [])` default never
fires and iterating raises TypeError. Individual elements are null for
deleted, private and region-blocked videos, and entry.get() then raises
AttributeError. In the search tab that lands in _display_search_results,
which runs on the main thread with no try -- an unhandled Tk traceback with
the results tree half-populated.

The guard is expressed as a comprehension over `... or []` filtered on dict,
so both shapes collapse to "skip it". These drive the real parsers
(_search_thread and _fetch_formats_thread) behind a stubbed yt-dlp, so a
change to the real guard fails them; the crash itself cannot be asserted once
the fix is in, but its absence can.

Also here: the two reads that had no size bound. The thumbnail URL comes out
of remote JSON and the ffprobe output grows with the stream count, so in
both cases the size is decided somewhere other than this codebase.
"""

import io
import json
import subprocess
from types import SimpleNamespace

import pytest

from snatch import downloader
from snatch.downloader import DownloaderMixin
from snatch.tabs import search
from snatch.tabs.media_info import MediaInfoTabMixin
from snatch.tabs.search import SearchTabMixin

GOOD = {"title": "kept", "url": "abc"}


class _Var:
    def __init__(self):
        self.value = None

    def set(self, value):
        self.value = value


class _InlineRoot:
    """Runs after() callbacks at once, on the calling thread."""

    def after(self, _ms, func=None):
        if func is not None:
            func()


class _SearchHost(SearchTabMixin):
    def __init__(self):
        self.root = _InlineRoot()
        self.shown = None
        self.errors = []

    def _get_base_cmd(self):
        return ["yt-dlp"]

    def _get_cookie_args(self, _state, _url=None):
        return []

    def _display_search_results(self, entries, generation=None):
        self.shown = entries

    def _search_error(self, message, generation=None):
        self.errors.append(message)


def _run_search(monkeypatch, payload, returncode=0):
    monkeypatch.setattr(
        search.subprocess, "run",
        lambda *a, **k: subprocess.CompletedProcess(
            a, returncode, stdout=json.dumps(payload), stderr="boom"))
    host = _SearchHost()
    host._search_thread("ytsearch5:cats", 5, "Any", ("", "none"))
    return host


class _FormatsHost(DownloaderMixin):
    def __init__(self, payload):
        self.root = _InlineRoot()
        self.payload = payload
        self.status_var = _Var()
        self.preview_title_var = _Var()
        self.preview_uploader_var = _Var()
        self.preview_duration_var = _Var()
        self.thumb_label = SimpleNamespace(config=lambda **_kw: None)
        self.playlist = None
        self.format_list_updated = False
        self.errors = []

    def _get_cookie_args(self, _state, _url=None):
        return []

    def _probe_formats(self, _url, _cookie_args):
        return SimpleNamespace(returncode=0, stderr="",
                               stdout=json.dumps(self.payload))

    def _show_playlist(self, entries, title):
        self.playlist = (entries, title)

    def _stop_indeterminate(self):
        pass

    def _update_format_list(self, formats, notes):
        # The worker hands the parsed list over instead of setting
        # self.formats itself (SNAT-0104); store it where the tests look.
        self.formats = formats
        self.format_list_updated = True

    def _fetch_error(self, message):
        self.errors.append(message)


def _fetch(payload):
    host = _FormatsHost(payload)
    host._fetch_formats_thread("https://example.com/v", ("", "none"))
    return host


# ── search results (tabs/search.py) ──────────────────────────────────

def test_search_with_null_entries_shows_an_empty_list(monkeypatch):
    # `.get("entries", [])` returns None here: the key is present, its value
    # is null, so the default never fires.
    host = _run_search(monkeypatch, {"entries": None})
    assert host.shown == []
    assert host.errors == []


def test_search_skips_null_and_non_dict_elements_and_keeps_the_rest(monkeypatch):
    host = _run_search(
        monkeypatch, {"entries": [None, GOOD, "a string", 5, [], None]})
    assert host.shown == [GOOD]


def test_search_passes_a_normal_list_through_unchanged(monkeypatch):
    entries = [{"title": "a"}, {"title": "b"}]
    assert _run_search(monkeypatch, {"entries": entries}).shown == entries


def test_search_with_only_null_elements_and_a_failed_exit_reports_the_error(
        monkeypatch):
    host = _run_search(monkeypatch, {"entries": [None, None]}, returncode=1)
    assert host.shown is None
    assert host.errors == ["boom"]


# ── playlist and format lists (downloader.py) ────────────────────────

def test_playlist_with_null_elements_shows_only_the_dicts():
    host = _fetch({"_type": "playlist", "title": "P",
                   "entries": [None, GOOD, "x", 7]})
    assert host.playlist == ([GOOD], "P")
    assert host.errors == []


def test_a_playlist_with_null_entries_falls_through_without_crashing():
    host = _fetch({"_type": "playlist", "title": "P", "entries": None,
                   "formats": None})
    assert host.playlist is None
    assert host.errors == []
    assert host.formats == []
    assert host.format_list_updated


def test_format_list_skips_null_and_non_dict_elements():
    video = {"format_id": "137", "ext": "mp4", "width": 1920, "height": 1080,
             "vcodec": "avc1", "acodec": "none"}
    host = _fetch({"title": "T", "formats": [None, video, "x", 3]})
    assert host.errors == []
    assert [f["format_id"] for f in host.formats] == ["137"]


def test_format_parser_filters_null_elements_itself():
    # "entries" present (and empty) keeps _has_video_format out of the way, so
    # this isolates the parser's own isinstance filter.
    video = {"format_id": "137", "ext": "mp4", "width": 1920, "height": 1080,
             "vcodec": "avc1", "acodec": "none"}
    host = _fetch({"title": "T", "entries": [], "formats": [None, video, 3]})
    assert host.errors == []
    assert [f["format_id"] for f in host.formats] == ["137"]


def test_null_formats_become_an_empty_list():
    host = _fetch({"title": "T", "formats": None})
    assert host.errors == []
    assert host.formats == []


# ── Reads whose size is decided elsewhere ────────────────────────────

def test_the_thumbnail_read_is_capped(monkeypatch):
    asked = []

    class Reply(io.BytesIO):
        def read(self, size=-1):
            asked.append(size)
            return super().read(size)

    monkeypatch.setattr(DownloaderMixin, "MAX_THUMBNAIL_BYTES", 8)
    monkeypatch.setattr(downloader, "_open_https",
                        lambda url, timeout: Reply(b"x" * 100))
    with pytest.raises(ValueError, match="exceeds 8 bytes"):
        DownloaderMixin._fetch_thumbnail("https://example.invalid/t.jpg")
    # One byte past the cap, to tell "fits" from "was cut short".
    assert asked == [9]


class _TextHost(MediaInfoTabMixin):
    def __init__(self):
        self.media_info_text = _FakeText()


class _FakeText:
    def __init__(self):
        self.content = ""

    def config(self, **kwargs):
        pass

    def delete(self, start, end):
        self.content = ""

    def insert(self, index, text):
        self.content = text


def test_oversized_ffprobe_output_is_truncated_before_the_widget():
    host = _TextHost()
    cap = MediaInfoTabMixin.MAX_MEDIA_INFO_CHARS

    host._set_media_info_text("x" * (cap * 2))

    content = host.media_info_text.content
    # Exactly `cap` characters of the input survive, then the notice.
    assert content.startswith("x" * cap)
    assert content[cap] != "x"
    assert "truncated" in content[cap:]


def test_ordinary_output_is_passed_through_unchanged():
    host = _TextHost()
    host._set_media_info_text("Duration: 00:03:12\nStreams: 2")
    assert host.media_info_text.content == "Duration: 00:03:12\nStreams: 2"
