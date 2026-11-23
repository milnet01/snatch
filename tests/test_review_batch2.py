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
