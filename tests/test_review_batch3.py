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
    host._remember_title(host.url_var.get(), "first")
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


def _running(pid):
    """True while `pid` exists and is not a zombie.

    The orphaned child is reaped by whatever is PID 1. A container with no
    init (the act runner) never reaps it, so it stays a zombie: killed, yet
    still answering kill(pid, 0). A zombie has stopped, so it counts as gone.
    """
    import os
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:          # no /proc (macOS): kill(pid, 0) is all we have
        return True


def test_stopping_a_download_reaches_its_ffmpeg_child(tmp_path):
    import os
    import subprocess
    import time
    pidfile = tmp_path / "child.pid"
    proc = subprocess.Popen(
        ["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"],
        start_new_session=True)
    for _ in range(500):
        if pidfile.exists() and pidfile.read_text().strip():
            break
        time.sleep(0.02)
    else:
        os.killpg(proc.pid, 9)
        pytest.fail("the shell never wrote its child's pid")
    child = int(pidfile.read_text())
    downloader.stop_processes([proc], 3, 2)
    for _ in range(100):
        if not _running(child):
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


@pytest.mark.parametrize("line,reason", [
    ("ERROR: [youtube] aaaaaaaaaaa: This video is unavailable",
     "This video is unavailable"),
    ("ERROR: [generic] nothing: Unable to download webpage: HTTP Error 404: "
     "Not Found (caused by <HTTPError 404: Not Found>)",
     "Unable to download webpage: HTTP Error 404: Not Found"),
    ("ERROR: [generic] x: Unable to download webpage: HTTPSConnection("
     "host='h.invalid', port=443): Failed to resolve 'h.invalid' ([Errno -2])",
     "The site could not be reached. Check your internet connection."),
    ("ERROR: [vimeo] 1: The web client only works when logged-in. Use "
     "--cookies, --cookies-from-browser", "The web client only works when "
     "logged-in"),
    ("ERROR: unable to write data: [Errno 28] No space left on device",
     "The disk is full. Free some space, then try again."),
    ("ERROR: could not find firefox cookies database in '/home/me/.mozilla'",
     "Download failed"),
    ("ERROR: ", "Download failed"), ("[download] 100%", "Download failed")])
def test_a_failed_download_gives_the_sites_own_reason(line, reason):
    """The lines are yt-dlp's own, seen 2026-12-23, some cut short."""
    assert downloader.failure_reason(["[youtube] x", line]) == reason


def test_the_reason_reaches_the_failed_row(host, monkeypatch):
    _run_one(host, monkeypatch, FakeProc(
        ["ERROR: [youtube] a: This video is unavailable"], code=1))
    assert host.download_queue[0]["reason"] == "This video is unavailable"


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
        self._get_cookie_args = lambda state, url=None: []


def test_arrowing_through_rows_starts_one_date_fetch(monkeypatch):
    host = SearchHost()
    started = []
    monkeypatch.setattr(search_tab.threading, "Thread",
                        lambda **kw: MagicMock(start=lambda: started.append(kw)))
    for row in "12345":
        host.search_tree.selected = row
        host._on_search_select(None)
    assert started == [] and len(host.root.timers) == 1
    host.root.run()
    assert len(started) == 1            # only the row left selected
    assert host.search_results[4].get("_date_pending")
    assert host._date_wanted is None


def test_a_clicked_row_still_gets_its_date(monkeypatch):
    host = SearchHost()
    monkeypatch.setattr(search_tab.subprocess, "run", lambda cmd, **kw:
                        SimpleNamespace(stdout="20240131\n", stderr="",
                                        returncode=0))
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
    host.is_searching = True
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


# -- SNAT-0108: player ---------------------------------------------------

import os
import shutil
import socket
import tempfile
import threading

from snatch import platform_utils, player, selftest

import test_mpv_socket as mpv_fixtures


@pytest.fixture
def phost(monkeypatch):
    monkeypatch.setattr(player.subprocess, "Popen", mpv_fixtures._FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    monkeypatch.setattr(player, "is_windows", lambda: False)
    h = mpv_fixtures._Host()
    yield h
    h._stop_player(blocking=True)


def test_a_late_poll_reply_cannot_start_a_second_loop(phost):
    phost._play_in_mpv("https://example.com/a.mp4")
    old = phost.mpv_process
    phost._stop_player()
    phost._play_in_mpv("https://example.com/b.mp4")   # a new player
    phost.player_update_id = None
    phost._apply_player_state(1.0, 10.0, old)         # reply for the old one
    assert phost.player_update_id is None             # no loop scheduled
    phost._apply_player_state(1.0, 10.0, phost.mpv_process)
    assert phost.player_update_id is not None


def test_ytdlp_path_goes_through_script_opts_append(phost, monkeypatch):
    monkeypatch.setattr(player, "find_ytdlp", lambda: "/opt/a,b/yt-dlp")
    monkeypatch.setattr(player.os.path, "isfile", lambda p: True)
    phost._play_in_mpv("https://example.com/a.mp4")
    cmd = mpv_fixtures._FakePopen.last_cmd
    assert "--script-opts-append=ytdl_hook-ytdl_path=/opt/a,b/yt-dlp" in cmd
    assert not any(a.startswith("--script-opts=") for a in cmd)


def test_a_refused_launch_undoes_the_ui(phost, monkeypatch):
    def refuse(cmd, **kw):
        raise PermissionError("not executable")

    monkeypatch.setattr(player.subprocess, "Popen", refuse)
    phost.play_pause_btn = MagicMock()
    phost._play_in_mpv("https://example.com/a.mp4")
    assert phost._mpv_socket_dir is None and phost.mpv_socket_path == ""
    phost.play_pause_btn.config.assert_called_with(text="Play")


def test_stopping_does_not_wait_for_mpv_on_the_main_thread(phost):
    release = threading.Event()
    waited = threading.Event()
    waited_on = []

    class Slow(mpv_fixtures._FakePopen):
        def wait(self, timeout=None):
            waited_on.append(threading.current_thread())
            waited.set()
            release.wait(5)
            return 0

    phost._play_in_mpv("https://example.com/a.mp4")
    phost.mpv_process = Slow(["mpv"])
    phost._stop_player()                 # must return while wait() blocks
    assert phost.mpv_process is None
    assert waited.wait(2)
    release.set()
    assert waited_on[0] is not threading.main_thread()


def _serve(path, lines):
    """One-shot server: reads a request, answers with `lines`."""
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    srv.listen(1)

    def run():
        conn, _ = srv.accept()
        req = json.loads(conn.recv(4096).decode())
        for line in lines(req["request_id"]):
            conn.sendall((json.dumps(line) + "\n").encode())
        conn.close()
        srv.close()

    threading.Thread(target=run, daemon=True).start()


def test_the_reply_is_matched_by_request_id(monkeypatch):
    class Patient(socket.socket):
        def settimeout(self, _seconds):
            super().settimeout(5)   # a loaded machine must not time it out

    monkeypatch.setattr(player, "is_windows", lambda: False)
    host = mpv_fixtures._Host()
    # A socket path has a short limit, which pytest's folders can pass.
    folder = tempfile.mkdtemp(prefix="sn-")
    try:
        host.mpv_socket_path = os.path.join(folder, "ipc")
        _serve(host.mpv_socket_path, lambda rid: [
            {"event": "property-change", "data": 99},   # an event, with data
            {"request_id": rid + 100, "data": 7},      # someone else's reply
            {"request_id": rid, "error": "success", "data": 42}])
        monkeypatch.setattr(player.socket, "socket", Patient)
        assert host._mpv_command(["get_property", "time-pos"])["data"] == 42
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# SNAT-0108 platform half

def test_the_windows_install_hint_does_not_say_restart_twice():
    text = player._no_player_message()
    for system in ("windows", "macos", "linux"):
        hint = platform_utils._INSTALL_HINTS["mpv"][system]
        assert "restart" not in hint
    assert text.count("restart the app") == 1


def test_find_mpv_uses_the_shared_bundled_lookup(tmp_path, monkeypatch):
    exe = tmp_path / "bin" / "mpv" / "mpv"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    monkeypatch.setattr(platform_utils, "is_windows", lambda: False)
    monkeypatch.setattr(platform_utils, "is_frozen", lambda: False)
    monkeypatch.setattr(platform_utils, "is_package_install", lambda: False)
    monkeypatch.setattr(platform_utils.shutil, "which", lambda n: None)
    monkeypatch.setattr(platform_utils.os.path, "abspath", lambda p: str(
        tmp_path / "snatch" / "platform_utils.py"))
    assert platform_utils.find_mpv() == str(exe)            # a source run
    monkeypatch.setattr(platform_utils, "is_package_install", lambda: True)
    assert platform_utils.find_mpv() is None                # a distro package


def test_the_bundled_mpv_self_test_ignores_a_path_mpv(monkeypatch):
    monkeypatch.setattr(platform_utils, "is_frozen", lambda: True)
    monkeypatch.setattr(platform_utils, "_find_bundled_mpv", lambda: None)
    monkeypatch.setattr(platform_utils.shutil, "which", lambda n: "/usr/bin/mpv")
    with pytest.raises(RuntimeError, match="not in the bundle"):
        selftest._check_binary("mpv")()


# -- SNAT-0109: Revert survives a failed probe or check ------------------

import urllib.error

from snatch import version as version_module
from snatch.version import VersionMixin


class _Btn:
    text = state = None

    def config(self, text=None, state=None):
        self.text, self.state = text, state


class _VHost(VersionMixin):
    def __init__(self):
        self.root = SimpleNamespace(after=lambda _ms, fn: fn())
        self.version_var = FakeVar("")
        self.ytdlp_update_btn = _Btn()
        self.ytdlp_current_version = "2024.01.01"
        self.ytdlp_latest_version = None


def _check_with(monkeypatch, fetched, probe_ok=True):
    monkeypatch.setattr(version_module, "updated_ytdlp_path",
                        lambda: "/x/updated/yt-dlp" if fetched else None)
    monkeypatch.setattr(version_module, "find_ytdlp", lambda: "/x/yt-dlp")

    def run(*a, **kw):
        if not probe_ok:
            raise PermissionError("will not run")
        return SimpleNamespace(returncode=0, stdout="2024.01.01\n")

    monkeypatch.setattr(version_module.subprocess, "run", run)

    def offline(*a, **kw):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(version_module, "_open_https", offline)
    host = _VHost()
    host._check_version_thread()
    return host


def test_offline_with_a_fetched_copy_still_offers_revert(monkeypatch):
    host = _check_with(monkeypatch, fetched=True)
    assert host.ytdlp_update_btn.text.startswith("Revert")
    assert host.ytdlp_update_btn.state == "normal"


def test_a_fetched_copy_that_will_not_run_still_offers_revert(monkeypatch):
    host = _check_with(monkeypatch, fetched=True, probe_ok=False)
    assert host.version_var.get() == "yt-dlp will not run"
    assert host.ytdlp_update_btn.text.startswith("Revert")


def test_offline_without_a_fetched_copy_is_unchanged(monkeypatch):
    host = _check_with(monkeypatch, fetched=False)
    assert host.ytdlp_update_btn.text == "No connection"
    assert host.ytdlp_update_btn.state == "disabled"


# -- SNAT-0110: UI state and release-on-close ----------------------------

from snatch import app as app_module
from snatch.tabs.history import HistoryTabMixin
from snatch.tabs.media_info import MediaInfoTabMixin
from snatch import widgets


@pytest.mark.parametrize("raw, default, expected", [
    (1, 0, 1), (0, 1, 0), (True, 0, 1), (False, 1, 0),
    ("yes", 0, 0), ("abc", 1, 1), (None, 1, 1), ([], 0, 0), (7, 1, 1),
    (2.5, 0, 0),
])
def test_a_hand_edited_toggle_becomes_zero_or_one(raw, default, expected):
    assert app_module.toggle_value(raw, default) == expected


def test_a_theme_switch_keeps_cancel_usable_during_a_download():
    host = SimpleNamespace(is_downloading=True, download_btn=MagicMock(),
                           cancel_btn=MagicMock(), layout=MagicMock(),
                           active_jobs=[])
    app_module.SnatchApp._restore_running_download_buttons(host)
    host.download_btn.config.assert_called_with(state="disabled")
    host.cancel_btn.config.assert_called_with(state="normal")
    idle = SimpleNamespace(is_downloading=False, download_btn=MagicMock(),
                           cancel_btn=MagicMock(), active_jobs=[],
                           last_download_path="")
    app_module.SnatchApp._restore_running_download_buttons(idle)
    idle.cancel_btn.config.assert_not_called()


def test_the_close_path_clears_the_instance_history_cache(monkeypatch):
    monkeypatch.setattr(HistoryTabMixin, "_history_cache", ["kept"])
    host = MagicMock()
    host._history_cache = [{"title": "film"}]
    app_module.SnatchApp._on_close(host)
    assert host._history_cache is None
    assert HistoryTabMixin._history_cache == ["kept"]


class _MHost(MediaInfoTabMixin):
    def __init__(self):
        self.root = FakeRoot()
        self.shown = []
        self._set_media_info_text = self.shown.append


def test_a_slow_earlier_analysis_cannot_overwrite_a_newer_one(monkeypatch):
    from snatch.tabs import media_info
    host = _MHost()
    host._media_generation = 2                       # a newer run started
    monkeypatch.setattr(media_info, "find_ffprobe", lambda: "ffprobe")
    monkeypatch.setattr(media_info.subprocess, "run", lambda *a, **k:
                        SimpleNamespace(returncode=0, stdout="old", stderr=""))
    host._analyze_media_thread("/x", 1)
    host.root.pump()
    assert host.shown == []
    host._analyze_media_thread("/x", 2)
    host.root.pump()
    assert len(host.shown) == 1


def test_the_wheel_filter_does_not_match_a_sibling_frame():
    cls = [c for _, c in vars(widgets).items()
           if isinstance(c, type) and hasattr(c, "_contains")][0]
    frame = type("F", (), {"__str__": lambda self: ".main.frame"})()
    sibling = type("S", (), {"__str__": lambda self: ".main.frame2.btn"})()
    child = type("C", (), {"__str__": lambda self: ".main.frame.canvas.x"})()
    assert cls._contains(frame, child) is True
    assert cls._contains(frame, frame) is True
    assert cls._contains(frame, sibling) is False


# -- SNAT-0106 follow-up: a failed open_path says so ---------------------

def test_a_failed_open_shows_an_error(monkeypatch):
    from snatch import utils
    shown = MagicMock()
    monkeypatch.setattr("tkinter.messagebox.showerror", shown)

    def no_opener(path):
        raise FileNotFoundError(2, "No such file or directory: 'xdg-open'")

    monkeypatch.setattr("snatch.platform_utils.open_path", no_opener)
    assert utils.open_or_report("/some/folder", "the folder") is False
    shown.assert_called_once()
    assert "/some/folder" in shown.call_args.args[1]


def test_a_successful_open_is_silent(monkeypatch):
    from snatch import utils
    shown = MagicMock()
    monkeypatch.setattr("tkinter.messagebox.showerror", shown)
    monkeypatch.setattr("snatch.platform_utils.open_path", lambda p: None)
    assert utils.open_or_report("/some/folder") is True
    shown.assert_not_called()


# -- SNAT-0127: the format list does not wait for the thumbnail ----------

@pytest.mark.parametrize("playlist", [False, True])
def test_formats_are_shown_before_the_thumbnail_is_fetched(monkeypatch, playlist):
    monkeypatch.setattr(downloader, "HAS_PIL", True)
    host = FetchHost()
    host._show_playlist = MagicMock()
    data = {"title": "t", "thumbnail": "https://example.invalid/t.jpg",
            "formats": [{"format_id": "x", "vcodec": "avc1", "ext": "mp4",
                         "height": 360}]}
    if playlist:
        data = {"title": "t", "_type": "playlist",
                "thumbnail": data["thumbnail"],
                "entries": [{"url": "https://example.invalid/v", "title": "v"}]}
    host._probe_formats = lambda url, args: SimpleNamespace(
        returncode=0, stdout=json.dumps(data), stderr="")
    shown_when_fetching = []

    def fake_fetch(url):
        host.root.pump()   # what the main loop would have run by now
        shown_when_fetching.append(
            bool(host.formats) or host._show_playlist.called)
        return MagicMock()

    host._fetch_thumbnail = fake_fetch
    host._set_thumbnail = MagicMock()
    host._fetch_generation = 1
    host._fetch_formats_thread("https://example.invalid/a", ("", "none"), 1)
    host.root.pump()
    assert shown_when_fetching == [True]
