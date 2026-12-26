"""A download never changes or deletes a file saved before.

yt-dlp makes an MP3 from the file it downloaded and deletes that file, and cuts
sponsors out of it. Both also happen to a video it finds there under the same
name. The stand-in below does what yt-dlp was seen to do on 2026-12-26.
"""

import os
import re
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from snatch import downloader
from snatch.downloader import (DownloaderMixin, PARTS_FOLDER, clear_parts,
                               cookies_unreadable, parts_folder)
from test_download_queue import FakeProc, Host

URL = "https://example.invalid/typed-in-the-box"


@pytest.fixture
def host(tmp_path, monkeypatch):
    for box in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(downloader.messagebox, box, MagicMock())
    host = Host(tmp_path)
    host._download_failed = MagicMock()
    host._download_complete = MagicMock()
    return host


@pytest.fixture
def ytdlp(tmp_path, monkeypatch):
    """Offers its `titles` as 1920x1080 webm files. `look_fails` is the error
    it gives when asked for their names."""
    def popen(cmd, **_kw):
        popen.commands.append(cmd)
        look = "--simulate" in cmd
        printed, lines, code = [], [], 0
        if look and popen.look_fails:
            lines, code = [popen.look_fails + "\n"], 1
        items = (cmd[cmd.index("--playlist-items") + 1].split(",")
                 if "--playlist-items" in cmd else None)
        parts = tmp_path / next(a for a in cmd if a.startswith("temp:"))[5:]
        for place, title in enumerate(popen.titles, 1):
            if items and str(place) not in items:
                continue
            name = (cmd[cmd.index("-o") + 1].replace("%(title).180B", title)
                    .replace(".%(ext)s", ""))
            raw, sound = tmp_path / f"{name}.webm", tmp_path / f"{name}.mp3"
            if look:
                place = place if len(popen.titles) > 1 else "NA"
                printed.append(f"1920x1080@{place} {raw}\n")
                continue
            final = sound if "-x" in cmd else raw
            half = parts / final.name
            there = next((p for p in (half, final, raw) if p.exists()), None)
            if there:
                lines.append(f"[download] {there} has already been downloaded\n")
            if there == half:
                half.rename(final)
            elif there != final:
                if not there:
                    raw.write_text("new")
                if final == sound:
                    sound.write_text("sound")
                    raw.unlink()
            if "--sponsorblock-remove" in cmd:
                for path in (final, tmp_path / f"{name}.en.vtt"):
                    if path.exists():
                        path.write_text(path.read_text() + ", cut")
            printed.append(f"1920x1080 {final}\n")
        Path(cmd[cmd.index("--print-to-file") + 2]).write_text("".join(printed))
        proc = FakeProc(lines)
        proc.returncode = code
        return proc

    popen.commands, popen.titles, popen.look_fails = [], ["A"], ""
    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    return popen


def _download(host, **kw):
    host.active_jobs.clear()  # nothing here ends a job
    host.is_downloading = False
    host._start_download("18", **kw)
    DownloaderMixin._download_thread(host, host.started[-1])
    host.root.pump()
    return host.started[-1]


def test_sound_leaves_a_video_of_that_name_alone(host, tmp_path, ytdlp):
    (tmp_path / "A.webm").write_text("saved video")
    job = _download(host, audio_only=True)
    assert (tmp_path / "A.webm").read_text() == "saved video"
    assert (tmp_path / "A (sound).mp3").read_text() == "sound"
    assert job.final_path == str(tmp_path / "A (sound).mp3")
    assert host._download_complete.called

    ytdlp.commands.clear()
    _download(host, audio_only=True)
    assert "A (sound).mp3" in host._download_failed.call_args[0][1]
    assert len(ytdlp.commands) == 1


def test_sound_keeps_its_plain_name_where_it_is_free(host, tmp_path, ytdlp):
    _download(host, audio_only=True)
    assert [p.name for p in tmp_path.glob("A*")] == ["A.mp3"]
    _download(host, audio_only=True)
    assert "A.mp3" in host._download_failed.call_args[0][1]


def test_a_playlist_leaves_every_saved_file_alone(host, tmp_path, ytdlp):
    ytdlp.titles = ["A", "B", "C"]
    (tmp_path / "A.webm").write_text("saved video")
    (tmp_path / "B.mp3").write_text("saved sound")
    job = _download(host, audio_only=True)
    assert (tmp_path / "A.webm").read_text() == "saved video"
    assert (tmp_path / "B.mp3").read_text() == "saved sound"
    assert (tmp_path / "A (sound).mp3").exists()
    assert not (tmp_path / "B (sound).mp3").exists()
    assert job.partly_there and host._download_complete.called

    ytdlp.commands.clear()
    _download(host, audio_only=True)
    assert len(ytdlp.commands) == 1  # all three are there


def test_cutting_sponsors_in_a_playlist_cuts_only_new_files(
        host, tmp_path, ytdlp):
    ytdlp.titles = ["A", "B", "B"]
    host.sponsorblock_var.set(1)
    (tmp_path / "A.webm").write_text("saved video")
    _download(host)
    assert (tmp_path / "A.webm").read_text() == "saved video"
    assert (tmp_path / "B.webm").read_text() == "new, cut"


def test_saved_subtitles_are_not_cut(host, tmp_path, ytdlp):
    host.sponsorblock_var.set(1)
    host.subtitle_var.set(1)
    (tmp_path / "A.en.vtt").write_text("saved")
    _download(host)
    assert (tmp_path / "A.en.vtt").read_text() == "saved"
    assert (tmp_path / "A (no sponsors).webm").exists()


def test_without_the_names_nothing_is_downloaded(host, tmp_path, ytdlp):
    ytdlp.titles, ytdlp.look_fails = [], "ERROR: no network"
    _download(host, audio_only=True)
    assert len(ytdlp.commands) == 1
    assert "no network" in host._download_failed.call_args[0][1]


def test_a_playlist_video_that_could_not_be_seen_is_reported(
        host, tmp_path, ytdlp):
    ytdlp.titles, ytdlp.look_fails = ["A", "B"], "ERROR: private video"
    _download(host, audio_only=True)
    assert (tmp_path / "B.mp3").exists()
    assert "private video" in host._download_failed.call_args[0][1]


@pytest.mark.parametrize("there,name", [(1080, None), (720, "A (1080p).webm")])
def test_cutting_sponsors_leaves_a_saved_file_uncut(
        host, tmp_path, ytdlp, monkeypatch, there, name):
    monkeypatch.setattr(downloader, "file_short_side", lambda path: there)
    host.sponsorblock_var.set(1)
    (tmp_path / "A.webm").write_text("saved video")
    _download(host)
    assert (tmp_path / "A.webm").read_text() == "saved video"
    assert host._download_failed.called is (name is None)
    if name:
        assert (tmp_path / name).read_text() == "new, cut"


def test_a_cancel_while_the_name_is_asked_downloads_nothing(
        host, tmp_path, ytdlp, monkeypatch):
    def look(cmd, **kw):
        host.started[-1].cancelled = True
        return ytdlp(cmd, **kw)

    monkeypatch.setattr(downloader.subprocess, "Popen", look)
    monkeypatch.setattr(downloader, "stop_processes", MagicMock())
    _download(host, audio_only=True)
    assert len(ytdlp.commands) == 1
    assert not host._download_failed.called and not host._download_complete.called


# -- Unfinished files ------------------------------------------------------

def test_two_formats_never_share_an_unfinished_file(host, tmp_path, ytdlp):
    job = _download(host)
    other = parts_folder(URL, "22", False)
    assert "temp:" + parts_folder(URL, "18", False) in ytdlp.commands[0]
    assert other != parts_folder(URL, "18", False)
    assert other != parts_folder(URL + "2", "22", False)
    assert re.fullmatch(r"\.snatch[/\\][0-9a-f]{8}", other)
    assert job.final_path


def test_a_finished_file_waiting_to_be_moved_is_a_download(
        host, tmp_path, monkeypatch):
    part = tmp_path / parts_folder(URL, "18", False) / "A.mp4"

    def popen(cmd, **_kw):
        Path(cmd[cmd.index("--print-to-file") + 2]).write_text(
            f"NAxNA {tmp_path / 'A.mp4'}\n")
        (tmp_path / "A.mp4").write_text("new")
        return FakeProc([f"[download] {part} has already been downloaded\n"])

    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    _download(host)
    assert host._download_complete.called


def test_a_half_made_mp3_is_not_taken_for_a_finished_one(host, tmp_path, ytdlp):
    parts = tmp_path / parts_folder(URL, "18", True)
    parts.mkdir(parents=True)
    (parts / "A.mp3").write_text("half")
    (parts / "A.webm.part").write_text("resumed")
    job = _download(host, audio_only=True)
    assert (tmp_path / "A.mp3").read_text() == "sound"
    downloader.os.makedirs(parts)
    (parts / "A.webm.part").write_text("resumed")
    downloader.drop_half_made(job)
    assert (parts / "A.webm.part").exists()


def test_a_name_taken_meanwhile_is_a_failure_and_loses_nothing(
        host, tmp_path, monkeypatch):
    part = tmp_path / parts_folder(URL, "18", False) / "A.mp4"
    part.parent.mkdir(parents=True)
    part.write_text("new")
    (tmp_path / "A.mp4").write_text("other")

    def popen(cmd, **_kw):
        Path(cmd[cmd.index("--print-to-file") + 2]).write_text(
            f"NAxNA {tmp_path / 'A.mp4'}\n")
        return FakeProc([f'WARNING: Cannot move file "{part}" out of temporary '
                         f'directory since "{tmp_path / "A.mp4"}" already '
                         'exists. \n'])

    monkeypatch.setattr(downloader.subprocess, "Popen", popen)
    _download(host)
    assert "A.mp4 appeared" in host._download_failed.call_args[0][1]
    assert part.read_text() == "new"


def test_only_finished_and_old_parts_are_deleted(tmp_path):
    parts = tmp_path / PARTS_FOLDER
    old = time.time() - 30 * 24 * 60 * 60
    for name, when in (("aaaaaaaa", None), ("bbbbbbbb", None),
                       ("cccccccc", old), ("dddddddd", old), ("my films", old)):
        (parts / name).mkdir(parents=True)
        (parts / name / "A.part").write_text("x")
        if when:
            os.utime(parts / name / "A.part", (when, when))
    clear_parts(str(tmp_path), os.path.join(PARTS_FOLDER, "aaaaaaaa"),
                [os.path.join(PARTS_FOLDER, "dddddddd")])
    assert sorted(p.name for p in parts.iterdir()) == [
        "bbbbbbbb", "dddddddd", "my films"]


def test_the_parts_folder_goes_once_empty(tmp_path):
    (tmp_path / PARTS_FOLDER / "aaaaaaaa").mkdir(parents=True)
    clear_parts(str(tmp_path), os.path.join(PARTS_FOLDER, "aaaaaaaa"))
    assert list(tmp_path.iterdir()) == []


def test_two_links_to_one_video_do_not_run_together():
    one = "https://youtu.be/dQw4w9WgXcQ?t=3"
    for same in ("https://www.youtube.com/watch?list=x&v=dQw4w9WgXcQ",
                 "https://m.youtube.com/shorts/dQw4w9WgXcQ"):
        row = {"url": same, "status": "Pending"}
        assert downloader.next_queue_entries([row], [one], 2) == []
    others = [{"url": f"https://example.invalid/{n}", "status": "Pending"}
              for n in "ab"]
    assert downloader.next_queue_entries(others, [one], 3) == others


# -- Other faults from the review of 2026-12-26 ----------------------------

@pytest.mark.parametrize("line,unread", [
    ("ERROR: [facebook] 1: Log in. If it is not, then use "
     "--cookies-from-browser or --cookies", False),
    ("ERROR: could not find firefox cookies database", True)])
def test_advice_in_mid_sentence_is_not_an_unreadable_file(line, unread):
    assert cookies_unreadable(line) is unread


def test_no_sound_is_asked_of_a_site_without_one(host):
    host.format_tree = MagicMock()
    host.format_tree.selection.return_value = ["row"]
    host.format_tree.set.return_value = "7"
    host.merge_audio_var = MagicMock(get=lambda: 1)
    row = {"format_id": "7", "video_only": True, "audio_only": False,
           "resolution": "720p", "ext": "mp4"}
    host.formats = [row]
    assert host.picked_format()["merge"] is False
    assert "bestaudio" not in host.picked_format()["format_spec"]
    host.formats = [row, {**row, "format_id": "8", "video_only": False,
                          "audio_only": True}]
    assert host.picked_format()["format_spec"].endswith("+bestaudio")


def test_a_list_made_for_another_link_downloads_nothing(host):
    host.picked_format = lambda: {"format_spec": "7", "merge": False,
                                  "label": "x"}
    host.formats_url = "https://example.invalid/before"
    host.download_selected()
    assert not host.started
    assert "changed" in downloader.messagebox.showwarning.call_args[0][1]


def test_a_failed_download_has_ended_before_its_box_opens(host):
    host._start_download("18")
    host._show_error = MagicMock(
        side_effect=lambda message: running.append(list(host.active_jobs)))
    running = []
    DownloaderMixin._download_failed(host, host.started[0], "gone")
    assert running == [[]]


def test_classic_names_the_format_and_the_reason(make_app):
    app = make_app(layout="classic")
    row = {"url": URL, "picked": {"label": "720p mp4"}, "reason": "Gone"}
    assert app.layout.queue_row_text(row) == f"{URL}, 720p mp4, Gone"


def test_no_line_is_left_above_a_full_screen_video(make_app):
    app = make_app(layout="one_step")
    app.root.update()
    app.layout.fullscreen_changed(True)
    app.root.update()
    assert not app.layout._header_line.winfo_ismapped()


def test_trouble_with_saved_data_is_said_in_a_box(make_app, monkeypatch):
    from snatch import app as app_module
    box = MagicMock()
    monkeypatch.setattr(app_module, "messagebox", box)
    monkeypatch.setattr(app_module, "unread_files", lambda: ["config.json"])
    app = make_app()
    app.root.update()
    assert "config.json" in box.showwarning.call_args[0][1]


def test_a_dropped_link_may_start_with_a_capital(make_app):
    app = make_app()
    app._on_url_drop(MagicMock(data="Https://example.invalid/V"))
    assert app.url_var.get() == "https://example.invalid/V"


def test_a_chosen_quality_box_can_be_read(make_app):
    from snatch import theme
    from snatch.layouts.one_list import Chip
    app = make_app(layout="one_list", theme="Solarized")
    box = Chip(app.root, "720p", "about 90 MB", lambda: None)
    box.mark(True)
    for label in box._labels:
        assert theme.contrast(label.cget("fg"), label.cget("bg")) >= 4.5
