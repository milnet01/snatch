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


# -- SNAT-0107: search tab ------------------------------------------------

from snatch.tabs import search as search_tab
from snatch.tabs.search import SearchTabMixin


class _Tree:
    def __init__(self, selected="1"):
        self.selected = selected
        self.cells = {}

    def selection(self):
        return (self.selected,)

    def set(self, iid, col, value):
        self.cells[(iid, col)] = value

    def exists(self, iid):
        return True

    def get_children(self):
        return ()

    def delete(self, *items):
        pass


class _TimerRoot:
    """after() queues, after_cancel() removes; run() fires what is left."""

    def __init__(self):
        self.timers = {}
        self.counter = 0

    def after(self, _ms, fn=None):
        self.counter += 1
        self.timers[self.counter] = fn
        return self.counter

    def after_cancel(self, token):
        self.timers.pop(token, None)

    def run(self):
        while self.timers:
            _, fn = self.timers.popitem()
            fn()


class SearchHost(SearchTabMixin):
    def __init__(self, n=5):
        self.root = _TimerRoot()
        self.search_tree = _Tree()
        self.search_results = [{"title": f"v{i}", "url": f"id{i:08d}"}
                               for i in range(n)]
        self.now_playing_var = FakeVar("")
        self.search_status_var = FakeVar("")
        self.search_var = FakeVar("x")
        self.search_channel_var = FakeVar("")
        self.is_searching = False
        self.fetched = []
        self._stop_search_anim = MagicMock()
        self._cookie_state = lambda: ("", "none")
        self._get_base_cmd = lambda: ["yt-dlp"]
        self._get_cookie_args = lambda state: []


def test_arrowing_through_rows_starts_one_date_fetch(monkeypatch):
    host = SearchHost()
    started = []
    monkeypatch.setattr(search_tab.threading, "Thread",
                        lambda **kw: MagicMock(start=lambda: started.append(kw)))
    for row in "12345":
        host.search_tree.selected = row
        host._on_search_select(None)
    host.root.run()
    assert len(started) == 1            # only the row left selected


def test_a_clicked_row_still_gets_its_date(monkeypatch):
    host = SearchHost()
    monkeypatch.setattr(search_tab.subprocess, "run", lambda cmd, **kw:
                        SimpleNamespace(stdout="20240131\n", returncode=0))
    monkeypatch.setattr(search_tab.threading, "Thread", lambda target, daemon:
                        SimpleNamespace(start=target))
    host.search_tree.selected = "2"
    host._on_search_select(None)
    host.root.run()
    host.root.run()
    assert host.search_results[1]["upload_date"] == "20240131"


def test_only_one_date_extraction_runs_at_a_time(monkeypatch):
    host = SearchHost()
    runs = []
    monkeypatch.setattr(search_tab.threading, "Thread",
                        lambda target, daemon: SimpleNamespace(
                            start=lambda: runs.append(target)))
    host._fetch_upload_date(0, host.search_results[0])
    host._fetch_upload_date(1, host.search_results[1])
    host._fetch_upload_date(2, host.search_results[2])
    assert len(runs) == 1               # the others wait; the last is wanted
    assert host._date_wanted == (2, host.search_results[2])


def test_a_cleared_search_drops_late_results():
    host = SearchHost()
    host._search_generation = 1
    host.search_tree.insert = MagicMock()
    host._clear_search()                # bumps the generation to 2
    host._display_search_results([{"title": "late"}], 1)
    host._search_error("late error", 1)
    assert host.search_results == [] and host.search_tree.insert.call_count == 0
    assert host.is_searching is False


def test_a_bare_video_id_gets_a_date(monkeypatch):
    host = SearchHost()
    started = []
    monkeypatch.setattr(search_tab.threading, "Thread",
                        lambda target, daemon: SimpleNamespace(
                            start=lambda: started.append(1)))
    host._fetch_upload_date(0, host.search_results[0])  # url is a bare id
    assert started == [1]
