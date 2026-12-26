"""Windows: a yt-dlp that is stopped takes everything of its own with it.

yt-dlp.exe is two processes: a launcher, and the one it unpacks and starts.
Ending only the launcher leaves the other holding the output pipes.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from snatch import downloader, player, utils
from snatch import version as version_module
from test_mpv_socket import _FakePopen, _Host as PlayerHost
from test_review_batch2 import _ytdlp_update_host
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


def _refused_replace(monkeypatch, times):
    """os.replace that Windows refuses this many times, then works."""
    real, tries = os.replace, []

    def replace(src, dst):
        tries.append(src)
        if len(tries) <= times:
            raise PermissionError(13, "Access is denied")
        real(src, dst)
    monkeypatch.setattr(version_module.os, "replace", replace)
    monkeypatch.setattr(time, "sleep", lambda s: None)


def test_an_update_waits_for_a_scanner_to_let_go(tmp_path, monkeypatch):
    h = _ytdlp_update_host(monkeypatch, tmp_path)
    _refused_replace(monkeypatch, 2)
    h._update_ytdlp_thread()
    assert h._update_complete.called, h._update_failed.call_args


def test_an_update_over_a_running_ytdlp_says_what_to_do(tmp_path, monkeypatch):
    h = _ytdlp_update_host(monkeypatch, tmp_path)
    monkeypatch.setattr(version_module, "is_windows", lambda: True)
    _refused_replace(monkeypatch, 99)
    h._update_ytdlp_thread()
    assert "downloads finish" in h._update_failed.call_args[0][0]


# -- What a stopped yt-dlp.exe had unpacked --------------------------------

@pytest.fixture
def temp(windows, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(time, "sleep", lambda s: None)
    return tmp_path


def _unpacked(folder, hours_old=0):
    mei = folder / "_MEI1"
    mei.mkdir(parents=True)
    (mei / "python.dll").write_bytes(b"x")
    when = time.time() - hours_old * 3600
    os.utime(folder, (when, when))
    return mei


def _in_use(monkeypatch, *folders):
    """Windows refuses to rename a folder a program is running from."""
    real = os.rename

    def rename(src, dst):
        if str(src) in map(str, folders):
            raise PermissionError(13, "Access is denied")
        real(src, dst)
    monkeypatch.setattr(utils.os, "rename", rename)


def test_what_ytdlp_unpacked_goes_when_it_is_stopped(temp, monkeypatch):
    def popen(cmd, env, **kw):
        assert env["TMP"] == env["TEMP"] and env["PATH"] == os.environ["PATH"]
        folder, = temp.iterdir()
        assert env["TMP"] == str(folder)
        _unpacked(folder)
        proc = MagicMock()
        proc.communicate.side_effect = subprocess.TimeoutExpired(cmd, 5)
        return proc
    monkeypatch.setattr(utils.subprocess, "Popen", popen)
    monkeypatch.setattr(downloader, "stop_processes", MagicMock())
    with pytest.raises(subprocess.TimeoutExpired):
        utils.run_captured(["yt-dlp"], 5)
    assert not list(temp.iterdir())


def test_files_still_held_after_a_stop_are_tried_again(temp, monkeypatch):
    real, tries = utils.shutil.rmtree, []

    def rmtree(path):
        tries.append(path)
        if len(tries) < 3:
            raise PermissionError(13, "Access is denied")
        real(path)
    monkeypatch.setattr(utils.shutil, "rmtree", rmtree)
    with utils.unpack_folder() as own:
        _unpacked(temp / os.path.basename(own["env"]["TMP"]))
    assert len(tries) == 3 and not list(temp.iterdir())


def test_a_download_has_a_temp_folder_of_its_own(temp, monkeypatch):
    seen = []

    class Host(downloader.DownloaderMixin):
        def _run_ytdlp(self, job, look_only, own_folder):
            seen.append(own_folder["env"]["TMP"])
            _unpacked(temp / os.path.basename(seen[0]))
            return None
    assert Host()._run_download(MagicMock()) is None
    assert os.path.dirname(seen[0]) == str(temp)
    assert not list(temp.iterdir())


@pytest.fixture
def player_host(temp, monkeypatch):
    """The player on Windows, with a stand-in mpv whose env is `h.env`."""
    h = PlayerHost()

    class Mpv(_FakePopen):
        def __init__(self, cmd, env, **kw):
            super().__init__(cmd)
            h.env = env
            _unpacked(Path(env["TMP"]))  # its yt-dlp.exe at work
    monkeypatch.setattr(player, "is_windows", lambda: True)
    monkeypatch.setattr(player, "find_mpv", lambda: "mpv.exe")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    monkeypatch.setattr(player.subprocess, "Popen", Mpv)
    monkeypatch.setattr(downloader, "stop_processes", MagicMock())
    yield h
    h._stop_player(blocking=True)


def test_what_the_players_ytdlp_unpacked_goes_with_the_player(
        temp, player_host):
    player_host._play_in_mpv("https://example.com/v.mp4")
    folder = Path(player_host.env["TMP"])
    assert folder.parent == temp and folder.name.startswith(utils.UNPACK_PREFIX)
    assert player_host.env["TEMP"] == str(folder)
    assert player_host.env["PATH"] == os.environ["PATH"]
    player_host._play_in_mpv("https://example.com/next.mp4")
    player_host._stop_player(blocking=True)
    assert not list(temp.iterdir())


def test_a_long_video_keeps_its_folder_for_the_next_one(temp, player_host):
    """A playlist in the player runs yt-dlp again for each video, and none
    runs from the folder in between."""
    player_host._play_in_mpv("https://example.com/playlist")
    folder = Path(player_host.env["TMP"])
    os.utime(folder, (0, 0))
    with utils.unpack_folder():
        assert folder.is_dir()


def test_only_old_unused_folders_of_snatch_are_cleared(temp, monkeypatch):
    prefix = utils.UNPACK_PREFIX
    _unpacked(temp / f"{prefix}crashed", hours_old=2)
    running = _unpacked(temp / f"{prefix}running", hours_old=2)
    starting = temp / f"{prefix}starting"
    starting.mkdir()
    _unpacked(temp / "_MEI99", hours_old=2)
    _unpacked(temp / "other", hours_old=2)
    (temp / f"{prefix}file").write_bytes(b"x")
    os.utime(temp / f"{prefix}file", (0, 0))
    _in_use(monkeypatch, running.parent)
    with utils.unpack_folder():
        pass
    assert {p.name for p in temp.iterdir()} == {
        f"{prefix}running", f"{prefix}starting", f"{prefix}file",
        "_MEI99", "other"}
    assert (running / "python.dll").exists()


def test_other_systems_keep_their_temp_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(utils, "is_windows", lambda: False)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    with utils.unpack_folder() as own:
        assert own == {}
    assert not list(tmp_path.iterdir())
