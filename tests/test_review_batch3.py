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


# -- SNAT-0105: download process and queue lifecycle ---------------------

def _run_one(host, monkeypatch, proc, kw_sink=None):
    def popen(cmd, **kw):
        if kw_sink is not None:
            kw_sink.update(kw)
        return proc

    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    host.download_queue = [{"url": URLS[0], "status": "Pending", "title": "t"}]
    host._process_queue()
    host._download_thread(host.started[0])
    host.root.pump()


def test_the_download_is_started_in_its_own_session_with_utf8(host, monkeypatch):
    kw = {}
    _run_one(host, monkeypatch, FakeProc([]), kw)
    assert kw["encoding"] == "utf-8" and kw["errors"] == "replace"
    assert kw["start_new_session"] is True


def test_an_error_after_popen_stops_the_process(host, monkeypatch):
    proc = FakeProc([])

    def boom(_self):
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")

    proc.stdout.__iter__ = boom
    _run_one(host, monkeypatch, proc)
    assert proc.terminated


def test_stopping_a_download_reaches_its_ffmpeg_child(tmp_path):
    import os
    import subprocess
    import time
    pidfile = tmp_path / "child.pid"
    proc = subprocess.Popen(
        ["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"],
        start_new_session=True)
    for _ in range(100):
        if pidfile.exists() and pidfile.read_text().strip():
            break
        time.sleep(0.02)
    child = int(pidfile.read_text())
    downloader.stop_processes([proc], 3, 2)
    for _ in range(100):          # the child is reaped by init, not by us
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        os.kill(child, 9)
        pytest.fail("the sleep child outlived its parent's stop")


def test_a_failed_exit_is_logged_with_the_last_output(host, monkeypatch, caplog):
    import logging
    with caplog.at_level(logging.WARNING):
        _run_one(host, monkeypatch, FakeProc(["ERROR: no such video"], code=1))
    assert "exited with 1" in caplog.text and "no such video" in caplog.text


def test_a_failed_row_keeps_its_reason_and_the_end_says_so(host, monkeypatch):
    host.download_queue = [{"url": URLS[0], "status": "Pending", "title": "t"}]
    host._process_queue()
    host._download_failed(host.started[0], "Download failed")
    host.root.pump()
    assert host.download_queue[0]["reason"] == "Download failed"
    assert "failed" in host.status_var.get()
    assert "complete" not in host.status_var.get().lower()
    downloader.messagebox.showinfo.assert_not_called()
    downloader.messagebox.showwarning.assert_called()


def test_a_damaged_queue_file_is_set_aside_not_overwritten(host, tmp_path):
    host.queue_file = str(tmp_path / "queue.json")
    (tmp_path / "queue.json").write_text("{not json")
    host._load_queue()
    assert (tmp_path / "queue.json.bad").read_text() == "{not json"
    assert host.download_queue == []
