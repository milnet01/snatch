"""SNAT-0131: a subtitle that fails must not cost the user the video.

No display and no network: fake hosts and fake processes.
"""

from unittest.mock import MagicMock

import pytest

from snatch import downloader

from test_download_queue import FakeProc, Host, URLS

WARNING = ("WARNING: Unable to download video subtitles for 'en': "
           "HTTP Error 429: Too Many Requests")


@pytest.fixture
def host(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    return Host(tmp_path)


def _cmd(host, subtitles):
    host.subtitle_var.value = 1 if subtitles else 0
    host.is_downloading = False
    host.started.clear()
    host._start_download("18")
    return host._download_cmd(host.started[-1])


def test_ignore_errors_only_with_subtitles_on(host):
    assert "--ignore-errors" in _cmd(host, True)
    assert "--ignore-errors" not in _cmd(host, False)


def _run_one(host, monkeypatch, proc):
    monkeypatch.setattr(downloader.subprocess, "Popen", lambda cmd, **kw: proc)
    host.download_queue = [{"url": URLS[0], "status": "Pending", "title": "t"}]
    host._process_queue()
    host._download_thread(host.started[0])
    host.root.pump()


def test_a_skipped_subtitle_still_succeeds_and_says_so(host, monkeypatch):
    _run_one(host, monkeypatch, FakeProc([WARNING], code=0))
    row = host.download_queue[0]
    assert row["status"] == "Done"
    assert "subtitles were skipped" in row["reason"].lower()


def test_a_single_download_says_subtitles_were_skipped(host, monkeypatch):
    host._start_download("18")
    job = host.started[0]
    monkeypatch.setattr(downloader.subprocess, "Popen",
                        lambda cmd, **kw: FakeProc([WARNING, "x"], code=0))
    host._download_thread(job)
    host.root.pump()
    assert "subtitles were skipped" in host.status_var.get().lower()
    assert "skipped" in downloader.messagebox.showinfo.call_args[0][1].lower()


def test_a_real_failure_still_fails_with_the_warning(host, monkeypatch):
    _run_one(host, monkeypatch, FakeProc([WARNING, "ERROR: gone"], code=1))
    assert host.download_queue[0]["status"] == "Failed"
