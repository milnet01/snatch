"""Windows: a yt-dlp that is stopped takes everything of its own with it.

yt-dlp.exe is two processes: a launcher, and the one it unpacks and starts.
Ending only the launcher leaves the other holding the output pipes.
"""

import os
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from snatch import downloader, utils
from snatch import version as version_module
from test_version_check_errors import _Host as VersionHost


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(utils, "is_windows", lambda: True)


def _popen(monkeypatch, *answers):
    """A Popen whose communicate() gives these answers in turn."""
    proc = MagicMock(returncode=0)
    proc.communicate.side_effect = answers
    popen = MagicMock(return_value=proc)
    monkeypatch.setattr(utils.subprocess, "Popen", popen)
    return popen, proc


def test_a_helper_past_its_limit_is_stopped_with_its_children(
        windows, monkeypatch):
    _, proc = _popen(monkeypatch, subprocess.TimeoutExpired("yt-dlp", 5),
                     ("", ""))
    stopped = MagicMock()
    monkeypatch.setattr(downloader, "stop_processes", stopped)
    with pytest.raises(subprocess.TimeoutExpired):
        utils.run_captured(["yt-dlp"], 5)
    assert stopped.call_args[0][0] == [proc]


def test_a_helper_that_answers_gives_what_run_gives(windows, monkeypatch):
    _popen(monkeypatch, ("out", "err"))
    done = utils.run_captured(["yt-dlp"], 5)
    assert (done.returncode, done.stdout, done.stderr) == (0, "out", "err")


@pytest.fixture
def host(monkeypatch):
    monkeypatch.setattr(version_module, "updated_ytdlp_path", lambda: None)
    return VersionHost()


def test_a_version_check_survives_bytes_that_are_not_text(
        host, monkeypatch, tmp_path):
    fake = tmp_path / "yt-dlp"
    fake.write_text(f"#!{sys.executable}\nimport sys\n"
                    "sys.stdout.buffer.write(bytes([233]))\n"
                    "sys.stderr.buffer.write(bytes([233]))\nsys.exit(1)\n")
    fake.chmod(0o755)
    monkeypatch.setattr(version_module, "find_ytdlp", lambda: str(fake))
    host._check_version_thread()
    assert host.version_var.value == "Version unknown"
    assert host.ytdlp_update_btn.text == "Check failed"
    assert host._probe_version(str(fake)) is None


def test_the_version_check_waits_as_long_as_the_update_does(host, monkeypatch):
    # 10 s was too short for yt-dlp.exe to unpack on a busy PC.
    limits = []

    def run(cmd, timeout, **kw):
        limits.append(timeout)
        raise subprocess.TimeoutExpired(cmd, timeout)
    monkeypatch.setattr(version_module.subprocess, "run", run)
    monkeypatch.setattr(version_module, "find_ytdlp", lambda: "yt-dlp")
    host._check_version_thread()
    host._probe_version("yt-dlp")
    assert limits == [30, 30]
