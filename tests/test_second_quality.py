"""A second quality of a video is saved beside the first (SNAT-0159)."""

import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from snatch import downloader
from snatch.downloader import DownloaderMixin, file_short_side, short_side
from test_download_queue import FakeProc, Host

FFMPEG_TIMEOUT_SEC = 60


@pytest.fixture
def host(tmp_path, monkeypatch):
    for box in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(downloader.messagebox, box, MagicMock())
    return Host(tmp_path)


def _ytdlp(monkeypatch, folder, size):
    """A stand-in for yt-dlp offering "A" in `size`; returns its commands."""
    commands = []

    def popen(cmd, **_kw):
        commands.append(cmd)
        name = (cmd[cmd.index("-o") + 1].replace("%(title).180B", "A")
                .replace("%(id)s", "1").replace("%(ext)s", "mp4"))
        path = Path(folder) / name
        lines = []
        if path.exists():
            lines = [f"[download] {path} has already been downloaded\n"]
        else:
            path.write_text("new")
        Path(cmd[cmd.index("--print-to-file") + 2]).write_text(
            f"{size} {path}\n", encoding="utf-8")
        return FakeProc(lines)

    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    return commands


def _download(host, **options):
    host._download_failed = MagicMock()
    host._download_complete = MagicMock()
    host._start_download("18", **options)
    DownloaderMixin._download_thread(host, host.started[-1])
    host.root.pump()


@pytest.mark.parametrize("size", ["1920x1080", "1080x1920"])
def test_another_quality_is_saved_beside_the_first(
        host, tmp_path, monkeypatch, size):
    (tmp_path / "A.mp4").write_text("old")
    monkeypatch.setattr(downloader, "file_short_side", lambda path: 720)
    commands = _ytdlp(monkeypatch, tmp_path, size)
    _download(host)
    assert (tmp_path / "A.mp4").read_text() == "old"
    assert (tmp_path / "A (1080p).mp4").read_text() == "new"
    assert host.started[-1].final_path == str(tmp_path / "A (1080p).mp4")
    assert host._download_complete.called and not host._download_failed.called
    assert len(commands) == 2


@pytest.mark.parametrize("there,size", [(1080, "1920x1080"), (None, "1920x1080"),
                                        (720, "NAxNA")])
def test_the_same_or_an_unknown_quality_is_not_saved_again(
        host, tmp_path, monkeypatch, there, size):
    (tmp_path / "A.mp4").write_text("old")
    monkeypatch.setattr(downloader, "file_short_side", lambda path: there)
    commands = _ytdlp(monkeypatch, tmp_path, size)
    _download(host)
    assert [p.name for p in tmp_path.glob("*.mp4")] == ["A.mp4"]
    assert "A.mp4" in host._download_failed.call_args[0][1]
    assert len(commands) == 1


def test_a_third_try_names_the_file_with_the_quality(
        host, tmp_path, monkeypatch):
    (tmp_path / "A.mp4").write_text("old")
    (tmp_path / "A (1080p).mp4").write_text("second")
    monkeypatch.setattr(downloader, "file_short_side", lambda path: 720)
    commands = _ytdlp(monkeypatch, tmp_path, "1920x1080")
    _download(host)
    assert "A (1080p).mp4" in host._download_failed.call_args[0][1]
    assert len(commands) == 2


def test_a_cancel_between_the_two_runs_is_kept(host, tmp_path, monkeypatch):
    (tmp_path / "A.mp4").write_text("old")
    _ytdlp(monkeypatch, tmp_path, "1920x1080")
    stopped = MagicMock()
    monkeypatch.setattr(downloader, "stop_processes", stopped)

    def cancel(path):
        host.started[-1].cancelled = True
        return 720

    monkeypatch.setattr(downloader, "file_short_side", cancel)
    _download(host)
    assert not host._download_complete.called
    assert not host._download_failed.called


@pytest.mark.parametrize("size,side", [("1920x1080", 1080), ("1080x1920", 1080),
                                       ("NAxNA", None), ("NAx1080", None)])
def test_a_quality_is_the_shorter_side(size, side):
    assert short_side(size) == side


def test_the_quality_of_a_real_file_is_read(tmp_path):
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        pytest.skip("needs ffmpeg and ffprobe")
    film = tmp_path / "film.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=s=64x36:d=0.2", str(film)], check=True,
                   timeout=FFMPEG_TIMEOUT_SEC)
    assert file_short_side(str(film)) == 36
    (tmp_path / "words.mp4").write_text("not a film")
    assert file_short_side(str(tmp_path / "words.mp4")) is None
