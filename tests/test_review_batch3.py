"""Review fixes SNAT-0104 to SNAT-0110 (2026-11-23 review, batch 3).

No display and no network: fake hosts, fake processes, fake probes.
"""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import downloader
from snatch.downloader import DownloaderMixin

from test_download_queue import FakeProc, FakeRoot, FakeVar, Host, URLS


@pytest.fixture
def host(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    return Host(tmp_path)


# -- SNAT-0104: a stale fetch cannot overwrite the current one -----------

class FetchHost(DownloaderMixin):
    def __init__(self):
        self.root = FakeRoot()
        self.status_var = FakeVar("")
        self.preview_title_var = FakeVar("")
        self.preview_uploader_var = FakeVar("")
        self.preview_duration_var = FakeVar("")
        self.thumb_label = MagicMock()
        self.failed_cookie_args = None
        self.cookie_fallback_used = False
        self.formats = []
        self.fetch_notes = []
        self.video_title = ""
        self.last_download_title = ""
        self._get_base_cmd = lambda: ["yt-dlp"]
        self._show_error = MagicMock()
        self._update_format_list_ui = MagicMock()
        for name in ("_populate_filter_options", "_apply_filters",
                     "_auto_select_preferred", "_stop_indeterminate"):
            setattr(self, name, MagicMock())

    def probe_returns(self, title, fmt_id):
        data = {"title": title, "formats": [
            {"format_id": fmt_id, "vcodec": "avc1", "acodec": "mp4a",
             "ext": "mp4", "width": 640, "height": 360}]}
        self._probe_formats = lambda url, args: SimpleNamespace(
            returncode=0, stdout=json.dumps(data), stderr="")


def test_a_stale_fetch_is_dropped():
    host = FetchHost()
    host.probe_returns("old video", "old")
    host._fetch_generation = 2           # a newer fetch has started
    host._fetch_formats_thread("https://example.invalid/a", ("", "none"), 1)
    host.root.pump()
    assert host.formats == [] and host.video_title == ""
    assert host.fetch_notes == []


def test_the_current_fetch_is_applied():
    host = FetchHost()
    host.probe_returns("new video", "new")
    host._fetch_generation = 2
    host._fetch_formats_thread("https://example.invalid/a", ("", "none"), 2)
    host.root.pump()
    assert [f["format_id"] for f in host.formats] == ["new"]
    assert host.video_title == "new video"


def test_no_thumbnail_is_said_when_none_is_offered():
    host = FetchHost()
    host.probe_returns("t", "x")         # the payload carries no thumbnail
    host._fetch_generation = 1
    host._fetch_formats_thread("https://example.invalid/a", ("", "none"), 1)
    host.root.pump()
    host.thumb_label.config.assert_called_with(image="", text="No thumbnail")


# -- SNAT-0104: history records what the download started with -----------

def _record_history(host):
    host.history = []
    host._add_history_entry = lambda title, url, fmt, path: \
        host.history.append((title, fmt))


def test_history_keeps_the_title_and_format_the_download_started_with(host):
    _record_history(host)
    host.last_download_title = "first"
    host.last_download_format = "640x360 mp4"
    host._start_download("18")
    job = host.started[0]
    host.last_download_title = "second"      # a later fetch finishes
    host.video_title = "second"
    host.last_download_format = "best"
    host._download_complete(job)
    assert host.history == [("first", "640x360 mp4")]


def test_a_refused_click_does_not_overwrite_the_running_titles(host):
    host.is_downloading = True
    host.last_download_title = "running"
    host.last_download_format = "640x360 mp4"
    host.quick_download("bestaudio", audio_only=True, label="audio")
    assert host.last_download_format == "640x360 mp4"
    assert host.started == []


def test_a_queue_download_is_filed_under_a_readable_format(host):
    _record_history(host)
    host._preferred_format_spec = lambda: ("bestvideo[height<=360]+bestaudio/best", True)
    host.preferred_resolution, host.preferred_ext = "640x360", "mp4"
    host.download_queue = [{"url": URLS[0], "status": "Pending", "title": "q"}]
    host._process_queue()
    host._download_complete(host.started[0])
    assert host.history == [("q", "640x360 mp4")]
