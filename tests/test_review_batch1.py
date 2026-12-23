"""Review fixes SNAT-0091, 0092, 0093, 0106 and 0117 (2026-11-23 review).

No display and no network: fake hosts, fake processes, a fake probe.
"""

import json
import sqlite3
import subprocess
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import cookies, downloader
from snatch.downloader import DownloaderMixin
from snatch.tabs.download import DownloadTabMixin
from snatch.tabs.history import HistoryTabMixin

from test_download_queue import FakeProc, Host, FakeVar, URLS

WATCH_IN_LIST = "https://www.youtube.com/watch?v=abc123&list=PLxyz"
PLAYLIST_PAGE = "https://www.youtube.com/playlist?list=PLxyz"


# -- SNAT-0093: a watch link with a list names one video ---------------

@pytest.fixture
def host(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    return Host(tmp_path)


def _cmd(host, url):
    host.download_queue = [{"url": url, "status": "Pending", "title": "t"}]
    host._process_queue()
    return host._download_cmd(host.started[0])


def test_watch_link_with_a_list_downloads_only_that_video(host):
    assert "--no-playlist" in _cmd(host, WATCH_IN_LIST)


def test_short_link_with_a_list_downloads_only_that_video(host):
    assert "--no-playlist" in _cmd(host, "https://youtu.be/abc123?list=PLxyz")


def test_playlist_page_still_gets_the_playlist(host):
    assert "--no-playlist" not in _cmd(host, PLAYLIST_PAGE)


def test_plain_video_link_unchanged(host):
    assert "--no-playlist" not in _cmd(host, URLS[0])


def _probe_cmd(url, monkeypatch):
    seen = {}

    def run(cmd, **_kw):
        seen["cmd"] = cmd
        return SimpleNamespace(returncode=0, stdout="{}", stderr="")

    monkeypatch.setattr(downloader.subprocess, "run", run)
    h = SimpleNamespace(_get_base_cmd=lambda: ["yt-dlp"], PROBE_TIMEOUT_SEC=5)
    DownloaderMixin._probe_formats(h, url, [])
    return seen["cmd"]


def test_probe_is_flat_and_single_for_a_watch_link(monkeypatch):
    cmd = _probe_cmd(WATCH_IN_LIST, monkeypatch)
    assert "--flat-playlist" in cmd and "--no-playlist" in cmd
    assert cmd[-2:] == ["--", WATCH_IN_LIST]


def test_probe_of_a_playlist_page_is_flat_but_not_single(monkeypatch):
    cmd = _probe_cmd(PLAYLIST_PAGE, monkeypatch)
    assert "--flat-playlist" in cmd and "--no-playlist" not in cmd


# -- SNAT-0117: sponsor reads only -------------------------------------

def test_sponsorblock_cuts_only_sponsor_reads(host):
    host.sponsorblock_var = FakeVar(1)
    host.cookies_file_var = FakeVar("")
    host.browser_var = FakeVar("none")
    host.download_queue = [{"url": URLS[0], "status": "Pending", "title": "t"}]
    host._process_queue()
    job = host.started[0]
    job.options = dict(job.options, sponsorblock=True)
    job_cmd = host._download_cmd(job)
    i = job_cmd.index("--sponsorblock-remove")
    assert job_cmd[i + 1] == "sponsor"


# -- SNAT-0092: the audio-only fallback remembers the failed cookies ----

class FetchHost(DownloaderMixin):
    def __init__(self):
        self.root = SimpleNamespace(after=lambda _ms, fn: None)
        self.status_var = FakeVar("")
        self.preview_title_var = FakeVar("")
        self.preview_uploader_var = FakeVar("")
        self.preview_duration_var = FakeVar("")
        self.failed_cookie_args = None
        self._get_base_cmd = lambda: ["yt-dlp"]
        self._show_error = MagicMock()


def test_audio_only_cookie_fallback_skips_the_cookies_for_that_link():
    audio = {"formats": [{"format_id": "1", "vcodec": "none",
                          "acodec": "opus", "ext": "webm"}]}
    video = {"formats": [{"format_id": "2", "vcodec": "avc1",
                          "acodec": "none", "ext": "mp4"}]}
    ok = lambda d: SimpleNamespace(returncode=0, stdout=json.dumps(d),
                                   stderr="")
    host = FetchHost()
    host._probe_formats = lambda url, args: ok(audio if args else video)
    state = ("", "chrome")
    host._fetch_formats_thread("https://example.invalid/v", state)
    # so the download that follows does not rebuild the same cookies
    assert host._get_cookie_args(state, "https://example.invalid/v") == []
    # and another video, which may need them, still gets them (SNAT-0150)
    assert host._get_cookie_args(state, "https://example.invalid/w") == [
        "--cookies-from-browser", "chrome"]


# -- SNAT-0106: history records the file ---------------------------------

def test_download_records_the_final_file_path(host, tmp_path, monkeypatch):
    final = tmp_path / "A Video [abc].mp4"
    final.write_bytes(b"x")

    def popen(cmd, **_kw):
        out = cmd[cmd.index("--print-to-file") + 2]
        assert cmd[cmd.index("--print-to-file") + 1] == "after_move:filepath"
        with open(out, "w", encoding="utf-8") as f:
            f.write(f"{final}\n")
        return FakeProc([])

    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    paths = []
    host._add_history_entry = lambda t, u, f, p: paths.append(p)
    host.download_queue = rows_one(URLS[0])
    host._process_queue()
    job = host.started[0]
    host._download_thread(job)
    host.root.pump()
    assert paths == [str(final)]


def test_download_without_a_printed_path_falls_back_to_the_folder(
        host, tmp_path, monkeypatch):
    monkeypatch.setattr(downloader.subprocess, "Popen",
                        lambda cmd, **_kw: FakeProc([]))
    paths = []
    host._add_history_entry = lambda t, u, f, p: paths.append(p)
    host.download_queue = rows_one(URLS[0])
    host._process_queue()
    host._download_thread(host.started[0])
    host.root.pump()
    assert paths == [str(tmp_path)]


def rows_one(url):
    return [{"url": url, "status": "Pending", "title": "t"}]


class _Tree:
    def __init__(self, path):
        self.path = path

    def selection(self):
        return ["i"]

    def set(self, _i, column):
        assert column == "path"
        return self.path


def _open_with(monkeypatch, path):
    opened = []
    monkeypatch.setattr("snatch.platform_utils.open_path", opened.append)
    monkeypatch.setattr("snatch.tabs.history.messagebox", MagicMock())
    h = HistoryTabMixin()
    h.history_tree = _Tree(str(path))
    return h, opened


def test_open_file_opens_the_file_and_open_folder_its_folder(
        tmp_path, monkeypatch):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x")
    h, opened = _open_with(monkeypatch, f)
    HistoryTabMixin._history_open_file(h)
    HistoryTabMixin._history_open_folder(h)
    assert opened == [str(f), str(tmp_path)]


def test_old_entry_holding_a_folder_still_opens(tmp_path, monkeypatch):
    h, opened = _open_with(monkeypatch, tmp_path)
    HistoryTabMixin._history_open_file(h)
    assert opened == [str(tmp_path)]


# -- SNAT-0091: cookies ---------------------------------------------------

def test_refresh_for_a_non_firefox_browser_keeps_cookies_txt(
        tmp_path, monkeypatch):
    saved = tmp_path / "cookies.txt"
    saved.write_text("keep me")
    info = MagicMock()
    monkeypatch.setattr("snatch.tabs.download.messagebox", info)
    h = SimpleNamespace(
        browser_var=FakeVar("chrome"), data_dir=str(tmp_path),
        cookies_path=str(tmp_path / "cookies.txt"),
        cookies_file_var=FakeVar(str(saved)), status_var=FakeVar(""),
        _extract_browser_cookies=lambda: None)
    DownloadTabMixin._refresh_cookies(h)
    assert saved.read_text() == "keep me"
    assert h.cookies_file_var.get() == str(saved)
    assert not info.showwarning.called
    assert "directly" in h.status_var.get()


def test_failed_firefox_refresh_keeps_cookies_txt(tmp_path, monkeypatch):
    saved = tmp_path / "cookies.txt"
    saved.write_text("keep me")
    monkeypatch.setattr("snatch.tabs.download.messagebox", MagicMock())
    h = SimpleNamespace(
        browser_var=FakeVar("firefox"), data_dir=str(tmp_path),
        cookies_path=str(tmp_path / "cookies.txt"),
        cookies_file_var=FakeVar(str(saved)), status_var=FakeVar(""),
        refresh_cookies_btn=MagicMock())
    # The worker's result, as it reaches the main thread (SNAT-0098).
    DownloadTabMixin._refresh_cookies_done(h, "firefox", None)
    assert saved.read_text() == "keep me"
    assert h.cookies_file_var.get() == str(saved)


def test_chrome_is_offered():
    from snatch.cookies import BROWSERS
    assert "chrome" in BROWSERS


def _firefox_db(path, hosts):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE moz_cookies (host TEXT, name TEXT, value TEXT,"
                 " path TEXT, expiry INTEGER, isSecure INTEGER,"
                 " isHttpOnly INTEGER)")
    for h in hosts:
        conn.execute("INSERT INTO moz_cookies VALUES (?, 'n', 'v', '/', 0, 1, 0)",
                     (h,))
    conn.commit()
    conn.close()


def test_host_match_is_the_domain_or_a_subdomain(tmp_path, monkeypatch):
    db = tmp_path / "cookies.sqlite"
    _firefox_db(db, [".youtube.com", "www.youtube.com", "youtube.com",
                     "notyoutube.com", "evilgoogle.com", ".google.com"])
    monkeypatch.setattr(cookies, "find_firefox_cookies_db", lambda: str(db))
    out = tmp_path / "out.txt"
    assert cookies.extract_browser_cookies("firefox", str(out))
    hosts = {l.split("\t")[0] for l in out.read_text().splitlines()
             if l and not l.startswith("#")}
    assert hosts == {".youtube.com", "www.youtube.com", "youtube.com",
                     ".google.com"}


def test_malformed_profiles_ini_does_not_raise(tmp_path, monkeypatch):
    base = tmp_path / ".mozilla" / "firefox"
    base.mkdir(parents=True)
    (base / "profiles.ini").write_bytes(b"[Install1]\nDefault=100%\xff\n[bad")
    monkeypatch.setenv("HOME", str(tmp_path))
    assert cookies.find_firefox_cookies_db() is None
