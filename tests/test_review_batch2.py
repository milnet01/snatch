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
        browser_var=FakeVar("firefox"), script_dir=str(tmp_path),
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
    from io import BytesIO
    from PIL import Image
    from snatch.downloader import DownloaderMixin
    buf = BytesIO()
    Image.new("RGB", (1280, 720)).save(buf, "PNG")
    img = DownloaderMixin._decode_thumbnail(buf.getvalue())
    assert max(img.size) <= max(DownloaderMixin.THUMBNAIL_SIZE)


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
    assert vhost.update_btn.text == "Check failed"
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
    assert vhost.update_btn.text == "Check failed"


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
