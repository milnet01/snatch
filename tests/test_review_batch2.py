"""Review fixes SNAT-0098 to SNAT-0103 (2026-11-23 review, security batch).

No display and no network: fake hosts, fake responses, crafted bytes.
"""

import os
import sqlite3
import stat
import tempfile
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import cookies
from snatch.tabs.download import DownloadTabMixin

from test_download_queue import FakeVar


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


# -- SNAT-0098: cookie copies in a private directory, off the Tk thread ----

def test_cookie_copies_go_in_a_private_directory(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    shared.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(shared))
    profile = tmp_path / "profile"
    profile.mkdir()
    db = profile / "cookies.sqlite"
    _firefox_db(db, [".youtube.com"])
    monkeypatch.setattr(cookies, "find_firefox_cookies_db", lambda: str(db))

    seen = {}
    real_connect = sqlite3.connect

    def spy(path, *args, **kwargs):
        folder = os.path.dirname(path)
        seen["folder"] = folder
        seen["mode"] = stat.S_IMODE(os.stat(folder).st_mode)
        return real_connect(path, *args, **kwargs)

    monkeypatch.setattr(cookies.sqlite3, "connect", spy)
    out = tmp_path / "cookies.txt"
    assert cookies.extract_browser_cookies("firefox", str(out))
    assert seen["folder"] != str(shared)
    assert os.path.dirname(seen["folder"]) == str(shared)
    assert seen["mode"] == 0o700
    assert os.listdir(shared) == []


class _QueuedRoot:
    """Holds after() callbacks so the test runs them on its own thread."""

    def __init__(self):
        self.calls = []
        self.called = threading.Event()

    def after(self, ms, func=None):
        self.calls.append(func)
        self.called.set()
        return "id"


def _refresh_host(tmp_path, extract):
    h = SimpleNamespace(
        browser_var=FakeVar("firefox"), data_dir=str(tmp_path),
        cookies_path=str(tmp_path / "cookies.txt"),
        cookies_file_var=FakeVar(""), status_var=FakeVar(""),
        refresh_cookies_btn=MagicMock(), root=_QueuedRoot(),
        _extract_browser_cookies=extract)
    for name in ("_refresh_cookies_thread", "_refresh_cookies_done"):
        method = getattr(DownloadTabMixin, name, None)
        if method is not None:
            setattr(h, name, lambda *a, m=method: m(h, *a))
    return h


def test_firefox_refresh_reads_the_database_off_the_tk_thread(
        tmp_path, monkeypatch):
    monkeypatch.setattr("snatch.tabs.download.messagebox", MagicMock())
    ran_on = []
    out = str(tmp_path / "cookies.txt")

    def extract(browser):
        ran_on.append(threading.current_thread())
        return out

    host = _refresh_host(tmp_path, extract)
    DownloadTabMixin._refresh_cookies(host)
    assert host.root.called.wait(5)
    assert ran_on and ran_on[0] is not threading.main_thread()
    # Nothing on the Tk side changed until the callback runs here.
    assert host.cookies_file_var.get() == ""
    for func in host.root.calls:
        func()
    assert host.cookies_file_var.get() == out
    assert "refreshed" in host.status_var.get()


# -- SNAT-0099: the decoded size of a thumbnail is bounded -----------------

def _png_header(width, height):
    """A PNG whose header claims width x height; no real pixel data."""
    import struct
    import zlib

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xffffffff))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(b"\x00" * 64)) + chunk(b"IEND", b""))


def test_a_thumbnail_claiming_huge_dimensions_is_refused_before_decoding(
        monkeypatch):
    pytest.importorskip("PIL", reason="Pillow absent: Snatch shows no thumbnails")
    from PIL import Image, ImageFile
    from snatch.downloader import DownloaderMixin
    decoded = []
    monkeypatch.setattr(Image.Image, "thumbnail",
                        lambda self, *a, **k: decoded.append(self.size))
    monkeypatch.setattr(ImageFile.ImageFile, "load",
                        lambda self, *a, **k: decoded.append(self.size))
    # Small on the wire, under Pillow's own bomb limit, far over ours.
    data = _png_header(8000, 8000)
    assert len(data) < DownloaderMixin.MAX_THUMBNAIL_BYTES
    with pytest.raises(ValueError, match="pixels"):
        DownloaderMixin._decode_thumbnail(data)
    assert decoded == []


def test_a_normal_thumbnail_still_decodes():
    pytest.importorskip("PIL", reason="Pillow absent: Snatch shows no thumbnails")
    from io import BytesIO
    from PIL import Image
    from snatch.downloader import DownloaderMixin
    buf = BytesIO()
    Image.new("RGB", (1280, 720)).save(buf, "PNG")
    img = DownloaderMixin._decode_thumbnail(buf.getvalue())
    assert img.size == (240, 135)


# -- SNAT-0100: bounded release-API reads, every failure handled ------------

import http.client  # noqa: E402

from snatch import self_update, version as version_module  # noqa: E402
from test_version_check_errors import _Host, _probe_ok  # noqa: E402


class _Response:
    """A context-manager response whose read() honours its size argument."""

    def __init__(self, body=b"", raise_on_read=None):
        self.body = body
        self.raise_on_read = raise_on_read
        self.asked = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, amt=-1):
        self.asked.append(amt)
        if self.raise_on_read is not None:
            raise self.raise_on_read
        return self.body if amt is None or amt < 0 else self.body[:amt]


def _serve(monkeypatch, response):
    monkeypatch.setattr(version_module, "_open_https",
                        lambda url, timeout: response)


@pytest.fixture
def vhost(monkeypatch):
    _probe_ok(monkeypatch)
    # Machine state: a fetched yt-dlp would make a failure show Revert.
    monkeypatch.setattr(version_module, "updated_ytdlp_path", lambda: None)
    h = _Host()
    h._show_update_available = MagicMock()
    h._refresh_idle_button = MagicMock()
    return h


def test_an_oversized_release_reply_is_refused(vhost, monkeypatch):
    cap = version_module.YTDLP_RELEASE_API_MAX_BYTES
    body = b'{"tag_name": "2099.01.01"}' + b" " * cap
    response = _Response(body)
    _serve(monkeypatch, response)
    vhost._check_version_thread()
    assert response.asked == [cap + 1]
    assert vhost.ytdlp_update_btn.text == "Check failed"
    assert not vhost._show_update_available.called


@pytest.mark.parametrize("body, raised", [
    (b"", http.client.IncompleteRead(b"partial")),
    (b"", ConnectionResetError("reset mid-read")),
    (b'{"tag_name": null}', None),
    (b'["not", "an", "object"]', None),
    (b"[" * 100000, None),
    (b'{"tag_name": ""}', None),
], ids=["incomplete-read", "reset-mid-read", "null-tag", "not-an-object",
        "deeply-nested", "empty-tag"])
def test_a_bad_release_reply_sets_a_defined_state(vhost, monkeypatch,
                                                  body, raised):
    _serve(monkeypatch, _Response(body, raise_on_read=raised))
    vhost._check_version_thread()
    assert vhost.ytdlp_update_btn.text == "Check failed"


def test_a_deeply_nested_app_release_reply_is_silent(monkeypatch):
    _serve(monkeypatch, _Response(b"[" * 100000))
    h = _Host()
    h._show_app_update = MagicMock()
    h._check_app_update_thread()
    assert not h._show_app_update.called


def test_a_deeply_nested_release_list_falls_back_to_the_offer_notes(
        monkeypatch):
    monkeypatch.setattr(self_update, "_open_https",
                        lambda url, timeout: _Response(b"[" * 100000))
    offer = self_update.UpdateOffer("9.9.9", "a", "https://x/a",
                                    "https://x/m", "https://x/s", "notes")
    result = self_update.with_notes(offer, "1.0.0")
    assert "notes" in result.notes


# -- SNAT-0102: durable, private writes ------------------------------------

import hashlib  # noqa: E402
import io  # noqa: E402
import time  # noqa: E402

from snatch import logging_setup, platform_utils, utils  # noqa: E402


def _record(monkeypatch, module, name, order):
    real = getattr(module, name)

    def spy(*args, **kwargs):
        order.append(name)
        return real(*args, **kwargs)

    monkeypatch.setattr(module, name, spy)


def test_atomic_write_syncs_before_it_replaces(tmp_path, monkeypatch):
    order = []
    _record(monkeypatch, utils.os, "fsync", order)
    _record(monkeypatch, utils.os, "replace", order)
    utils.write_private_json(str(tmp_path / "config.json"), {"a": 1})
    assert "fsync" in order
    assert order.index("fsync") < order.index("replace")


def test_atomic_write_closes_its_file_when_fchmod_fails(tmp_path, monkeypatch):
    fds = []
    real = platform_utils.create_private_file

    def spy(*args, **kwargs):
        fd, path = real(*args, **kwargs)
        fds.append(fd)
        return fd, path

    def refuse(fd, mode):
        raise PermissionError("fchmod refused")

    monkeypatch.setattr(utils, "create_private_file", spy)
    monkeypatch.setattr(utils.os, "fchmod", refuse, raising=False)
    with pytest.raises(OSError):
        utils.write_private_json(str(tmp_path / "config.json"), {})
    with pytest.raises(OSError):
        os.fstat(fds[0])
    assert os.listdir(tmp_path) == []


def test_tightening_does_not_follow_a_symlink(tmp_path):
    outside = tmp_path / "outside"
    outside.write_text("x")
    os.chmod(outside, 0o644)
    data = tmp_path / "data"
    data.mkdir()
    os.symlink(outside, data / "config.json")
    (data / "history.json").write_text("[]")
    os.chmod(data / "history.json", 0o644)
    assert utils.tighten_user_data_permissions(str(data)) == ["history.json"]
    assert stat.S_IMODE(os.stat(outside).st_mode) == 0o644
    assert stat.S_IMODE(os.stat(data / "history.json").st_mode) == 0o600


def test_the_log_file_is_created_owner_only(tmp_path, monkeypatch):
    # With the after-the-fact chmod disabled, only the create mode is left.
    monkeypatch.setattr(logging_setup.os, "chmod", lambda *a, **k: None)
    old = os.umask(0o022)
    try:
        handler = logging_setup._PrivateRotatingFileHandler(
            str(tmp_path / "snatch.log"), maxBytes=1000, backupCount=1)
        handler.close()
    finally:
        os.umask(old)
    assert stat.S_IMODE(os.stat(tmp_path / "snatch.log").st_mode) == 0o600


def _ytdlp_update_host(monkeypatch, target, body=b"new yt-dlp"):
    monkeypatch.setattr(version_module, "user_bin_dir", lambda: str(target))
    monkeypatch.setattr(version_module, "_ytdlp_expected_digest",
                        lambda tag, asset: hashlib.sha256(body).hexdigest())
    monkeypatch.setattr(version_module, "_open_https",
                        lambda url, timeout: io.BytesIO(body))
    h = _Host()
    h.ytdlp_latest_version = "2026.09.01.000000"
    h._probe_version = lambda path: "2026.09.01"
    h._update_complete = MagicMock()
    h._update_failed = MagicMock()
    return h


def test_a_promoted_ytdlp_is_synced_before_it_replaces(tmp_path, monkeypatch):
    h = _ytdlp_update_host(monkeypatch, tmp_path)
    order = []
    _record(monkeypatch, version_module.os, "fsync", order)
    _record(monkeypatch, version_module.os, "replace", order)
    h._update_ytdlp_thread()
    assert h._update_complete.called, h._update_failed.call_args
    assert "fsync" in order
    assert order.index("fsync") < order.index("replace")


def test_an_old_ytdlp_temp_file_is_swept(tmp_path, monkeypatch):
    old = tmp_path / ".yt-dlp-new-abandoned"
    old.write_bytes(b"half")
    hours_ago = time.time() - 2 * 3600
    os.utime(old, (hours_ago, hours_ago))
    fresh = tmp_path / ".yt-dlp-new-running"
    fresh.write_bytes(b"in use")
    h = _ytdlp_update_host(monkeypatch, tmp_path)
    h._update_ytdlp_thread()
    assert not old.exists()
    assert fresh.exists()


def test_the_write_probe_does_not_follow_a_planted_link(tmp_path):
    folder = tmp_path / "bin"
    folder.mkdir()
    outside = tmp_path / "outside"
    os.symlink(outside, folder / ".snatch-write-probe")
    assert platform_utils._is_writable_dir(str(folder))
    assert not outside.exists()


def test_a_folder_that_refuses_writes_is_tried_once(tmp_path, monkeypatch):
    """On Windows, Python 3.12's mkstemp tries again almost for ever in a
    folder that looks writable and is not, so Snatch never opened."""
    tries = []

    def refuse(path, *_args, **_kwargs):
        tries.append(path)
        raise PermissionError("refused")

    monkeypatch.setattr(platform_utils.os, "open", refuse)
    assert not platform_utils._is_writable_dir(str(tmp_path))
    assert len(tries) == 1
    with pytest.raises(PermissionError):
        utils.write_private_json(str(tmp_path / "config.json"), {})
    assert len(tries) == 2


# -- SNAT-0103: paths and options cannot change what a command does --------

import subprocess  # noqa: E402

from snatch import downloader, player  # noqa: E402
from snatch.tabs import media_info  # noqa: E402
from test_download_queue import FakeProc, Host, URLS  # noqa: E402
import test_mpv_socket  # noqa: E402


@pytest.fixture
def dhost(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    return Host(tmp_path)


def test_a_percent_in_the_save_folder_is_not_template_syntax(dhost, tmp_path):
    folder = tmp_path / "100%(id)s music"
    folder.mkdir()
    dhost.save_path_var.set(str(folder))
    dhost.url_var.set(URLS[0])
    dhost._start_download("best")
    cmd = dhost._download_cmd(dhost.started[0])
    assert cmd[cmd.index("-o") + 1] == downloader.OUTPUT_TEMPLATE
    assert cmd[cmd.index("-P") + 1] == "home:" + str(folder)


def test_cookie_store_lines_never_reach_the_status_bar(dhost, monkeypatch):
    dhost.url_var.set(URLS[0])
    dhost._start_download("best")
    job = dhost.started[0]
    shown = []
    dhost._job_status = lambda job, text: shown.append(text)
    lines = ['[Cookies] Extracting cookies from: "/home/u/.mozilla/p/x.sqlite"',
             "[download] Destination: video.mp4"]
    monkeypatch.setattr(subprocess, "Popen",
                        lambda *a, **k: FakeProc(lines))
    dhost._download_thread(job)
    dhost.root.pump()
    assert shown and not any("Cookies" in text for text in shown)


def test_media_info_resolves_the_path_before_ffprobe(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a:b.mkv").write_bytes(b"x")
    started = []

    class _Thread:
        def __init__(self, target=None, args=()):
            started.append(args)
            self.daemon = False

        def start(self):
            pass

    monkeypatch.setattr(media_info.threading, "Thread", _Thread)
    h = SimpleNamespace(media_file_var=FakeVar("a:b.mkv"),
                        _set_media_info_text=lambda text: None,
                        _analyze_media_thread=None)
    media_info.MediaInfoTabMixin.analyze_media_file(h)
    assert started == [(str(tmp_path / "a:b.mkv"), 1)]  # path, generation


def test_a_relative_xdg_data_home_is_ignored(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_HOME", "relative/share")
    got = platform_utils._xdg_data_dir()
    assert got == str(tmp_path / "home" / ".local" / "share" / "snatch")
    assert not (tmp_path / "relative").exists()


def test_windows_mpv_gets_no_ipc_endpoint(monkeypatch):
    monkeypatch.setattr(player.subprocess, "Popen", test_mpv_socket._FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "mpv.exe")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    monkeypatch.setattr(player, "is_windows", lambda: True)
    monkeypatch.setattr(test_mpv_socket._FakePopen, "last_cmd", None)
    h = test_mpv_socket._Host()
    h._play_in_mpv("https://example.com/v.mp4")
    try:
        cmd = test_mpv_socket._FakePopen.last_cmd
        assert cmd is not None
        assert not any(a.startswith("--input-ipc-server") for a in cmd)
        assert h._mpv_socket_dir is None
    finally:
        h._stop_player()
