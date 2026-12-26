"""Small faults the December reviews left over (SNAT-0165, 0171, 0172)."""

import json
import os
import sys
import tempfile
import time
from unittest.mock import MagicMock

import pytest

from snatch import cookies, downloader, player, utils
from snatch.downloader import queue_row
from snatch.tabs.search import build_search_target
from test_download_queue import FakeProc, Host
from test_mpv_socket import _Host as PlayerHost
from test_mpv_socket import _FakePopen
from test_review_2026_12b import answer, fetch  # noqa: F401

LINK = "https://example.invalid/v"


def all_widgets(widget):
    yield widget
    for child in widget.winfo_children():
        yield from all_widgets(child)


# -- One progress step with a long queue -----------------------------------

def test_a_font_used_to_measure_is_held_open_by_a_widget(make_app):
    """Tk opens a font no widget uses again for every single measure."""
    app = make_app(layout="side_by_side")
    held = {str(widget.cget("font")) for widget in all_widgets(app.root)
            if "font" in (widget.keys() or ())}
    assert str(app.layout._queue_font) in held
    assert str(app.layout._result_font) in held


def test_a_progress_step_is_quick_with_a_long_queue(make_app):
    app = make_app(layout="side_by_side")
    app.queue_tree.winfo_width = lambda: 270  # a hidden window has no width
    app.download_queue = [
        queue_row(f"{LINK}{i}", f"An ordinary title of a usual length, part {i}")
        for i in range(50)]
    app._refresh_queue_tree()
    began = time.process_time()
    app._set_row_status(app.download_queue[0], "42%")
    assert time.process_time() - began < 0.2


# -- Subtitles for a video that is there already ---------------------------

# yt-dlp's own lines, 2026.12.12.
SUBTITLES = "[info] Writing video subtitles to: Film.en.vtt"
NO_SUBTITLES = "WARNING: Unable to download video subtitles for 'en': HTTP Error 429"
THERE = "[download] Film.mp4 has already been downloaded"


@pytest.fixture
def host(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    return Host(tmp_path)


def run_again(host, tmp_path, monkeypatch, lines, queued=False):
    """Download a video whose file is there already; yt-dlp prints `lines`."""
    film = tmp_path / "Film.mp4"
    film.write_text("the film")
    monkeypatch.setattr(host, "_printed_files",
                        lambda path_file: [("NAxNA", str(film))])
    monkeypatch.setattr(downloader.subprocess, "Popen",
                        lambda cmd, **kw: FakeProc(lines))
    if queued:
        host.download_queue = [queue_row(LINK, "Film")]
        host._process_queue()
    else:
        host._start_download("18")
    host._download_thread(host.started[0])
    host.root.pump()


@pytest.mark.parametrize("queued", [False, True])
def test_subtitles_added_to_a_saved_video_are_not_a_failure(
        host, tmp_path, monkeypatch, queued):
    run_again(host, tmp_path, monkeypatch, [SUBTITLES, THERE], queued)
    host._show_error.assert_not_called()
    said = (host.download_queue[0]["reason"] if queued
            else host.status_var.get())
    assert said.endswith(host.ONLY_SUBTITLES_NOTE)
    assert host.PARTLY_THERE_NOTE not in said
    if queued:
        assert host.download_queue[0]["status"] == "Done"


@pytest.mark.parametrize("lines", [
    [THERE], [SUBTITLES, NO_SUBTITLES, THERE]])
def test_nothing_new_is_still_called_nothing(host, tmp_path, monkeypatch, lines):
    run_again(host, tmp_path, monkeypatch, lines)
    said, = host._show_error.call_args[0]
    assert said.startswith("Nothing was downloaded")


@pytest.mark.parametrize("lines, saved", [
    ([SUBTITLES, SUBTITLES, NO_SUBTITLES, THERE], True),
    ([SUBTITLES, NO_SUBTITLES, SUBTITLES, NO_SUBTITLES, THERE], False)])
def test_a_playlists_subtitles_are_counted(
        host, tmp_path, monkeypatch, lines, saved):
    """One video's subtitles arrived and another's did not."""
    run_again(host, tmp_path, monkeypatch, lines)
    assert host._show_error.called is not saved
    if saved:
        assert host.status_var.get() == (
            "Download complete! Some subtitles were skipped (they could not "
            "be downloaded). The others were saved. The rest was in the "
            "folder already.")


# -- A cookies file that cannot be read ------------------------------------

COOKIES_NOTE = "Cookies could not be read, so they were skipped."


@pytest.fixture
def locked_cookies(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root ignores file permissions")
    file = tmp_path / "cookies.txt"
    file.write_text("secret")
    file.chmod(0o000)
    return str(file)


@pytest.mark.parametrize("said_by_ytdlp", [
    answer(1, stderr="ERROR: [x] 1: Private video. Sign in"),
    answer(stdout=json.dumps({"formats": []}),
           stderr="WARNING: [x] 1: Private video. Sign in")])
def test_a_failed_lookup_names_the_unread_cookies(
        fetch, locked_cookies, said_by_ytdlp):  # noqa: F811
    asked = []
    fetch._probe_formats = lambda url, args: asked.append(args) or said_by_ytdlp
    fetch._fetch_formats_thread(LINK, (locked_cookies, "none"))
    said, = fetch.errors
    assert "Private video" in said and said.count(COOKIES_NOTE) == 1
    assert asked == [[]]  # asking twice without cookies helps nobody


def test_a_lookup_that_works_names_them_too(fetch, locked_cookies):  # noqa: F811
    fetch._probe_formats = lambda url, args: answer(stdout=json.dumps(
        {"formats": [{"format_id": "18", "vcodec": "avc1", "ext": "mp4"}]}))
    fetch._fetch_formats_thread(LINK, (locked_cookies, "none"))
    _, notes = fetch._update_format_list.call_args[0]
    assert [note.strip() for note in notes] == [COOKIES_NOTE]


def test_the_player_names_the_unread_cookies(monkeypatch, locked_cookies):
    monkeypatch.setattr(player.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    playing = PlayerHost()
    playing._cookie_failure_note = Host._cookie_failure_note.__get__(playing)
    playing.CHROMIUM_BROWSERS = Host.CHROMIUM_BROWSERS
    playing.status_var = MagicMock()
    playing.cookies_file_var.set(locked_cookies)
    playing._play_in_mpv(LINK)
    playing._stop_player(blocking=True)
    playing.status_var.set.assert_called_once_with(COOKIES_NOTE)
    assert not [arg for arg in _FakePopen.last_cmd if "cookies=" in arg]


def test_a_download_leaves_unread_cookies_out(host, locked_cookies):
    """yt-dlp fetches the video and then fails to save that file again."""
    host._cookie_state = lambda: (locked_cookies, "none")
    host._start_download("18")
    assert "--cookies" not in host._download_cmd(host.started[0])
    os.chmod(locked_cookies, 0o600)
    assert "--cookies" in host._download_cmd(host.started[0])


@pytest.mark.parametrize("queued", [False, True])
@pytest.mark.parametrize("code", [0, 1])
def test_a_download_names_the_unread_cookies(
        host, monkeypatch, locked_cookies, queued, code):
    monkeypatch.setattr(downloader.subprocess, "Popen", lambda cmd, **kw:
                        FakeProc(["ERROR: [x] 1: Private video"] * code, code))
    host._cookie_state = lambda: (locked_cookies, "none")
    if queued:
        host.download_queue = [queue_row(LINK, "Film")]
        host._process_queue()
    else:
        host._start_download("18")
    host._download_thread(host.started[0])
    host.root.pump()
    said = (host.download_queue[0]["reason"] if queued else
            host._show_error.call_args[0][0] if code else
            host.status_var.get())
    assert said.endswith(COOKIES_NOTE)
    assert said.startswith("Private video. Cookies" if code else
                           "Cookies" if queued else "Download complete! ")


def test_a_file_the_system_only_says_can_be_read(locked_cookies, monkeypatch):
    """os.access on Windows does not look at a file's access list."""
    monkeypatch.setattr(os, "access", lambda path, mode: True)
    assert cookies.file_unreadable(["--cookies", locked_cookies])
    os.chmod(locked_cookies, 0o400)
    assert not cookies.file_unreadable(["--cookies", locked_cookies])


# -- A cookies file that can be read but not written -----------------------

# Ends as yt-dlp was seen to on 2026-12-26: it writes its cookies file again.
SAVES_COOKIES = """
import sys, time
cookies = sys.argv[sys.argv.index("--cookies") + 1]
print("signed in as", open(cookies).read(), flush=True)
while "wait" in sys.argv[-1]:
    time.sleep(0.05)
open(cookies, "w").write("newer cookies")
"""


@pytest.fixture
def signed_in(host, tmp_path, monkeypatch):
    """Downloads with a cookies file and a stand-in yt-dlp that saves it."""
    if os.geteuid() == 0:
        pytest.skip("root ignores file permissions")
    ytdlp = tmp_path / "ytdlp.py"
    ytdlp.write_text(SAVES_COOKIES)
    host._get_base_cmd = lambda: [sys.executable, str(ytdlp)]
    host.cookies = tmp_path / "cookies.txt"
    host.cookies.write_text("somebody")
    host._cookie_state = lambda: (str(host.cookies), "none")
    host.temp = tmp_path / "temp"
    host.temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(host.temp))
    host._report_ended = MagicMock()
    return host


def test_a_cookies_file_that_cannot_be_written_still_signs_in(signed_in):
    signed_in.cookies.chmod(0o400)
    signed_in._start_download("18")
    signed_in._download_thread(signed_in.started[0])
    _job, code, said = signed_in._report_ended.call_args[0]
    assert (code, list(said)) == (0, ["signed in as somebody"])
    assert signed_in.cookies.read_text() == "somebody"
    assert not list(signed_in.temp.iterdir())


def test_a_cookies_file_that_can_be_written_is_still_kept_fresh(signed_in):
    signed_in._start_download("18")
    signed_in._download_thread(signed_in.started[0])
    assert signed_in._report_ended.call_args[0][1] == 0
    assert signed_in.cookies.read_text() == "newer cookies"


def test_a_cancelled_download_leaves_no_copy_of_the_cookies(signed_in):
    signed_in.cookies.chmod(0o400)
    signed_in._start_download("18")
    job = signed_in.started[0]
    job.url += "?wait"
    seen = []
    flush = signed_in._flush_job_updates

    def cancel(job, progress, status):  # runs once yt-dlp has read the file
        seen.extend(signed_in.temp.glob("snatch-cookies-*/cookies.txt"))
        job.cancelled = True
        downloader.stop_processes([job.proc], 3, 2)
        flush(job, progress, status)
    signed_in._flush_job_updates = cancel
    signed_in._download_thread(job)
    assert len(seen) == 1
    signed_in._report_ended.assert_not_called()
    assert not list(signed_in.temp.iterdir())


# -- Clear pressed while the queue runs ------------------------------------

def test_a_cleared_queue_still_shows_the_running_download(host):
    host.queue_at_once_var.set("1")
    host.download_queue = [queue_row(f"{LINK}{i}", "") for i in range(3)]
    host._process_queue()
    host._download_complete(host.started[0])
    host._fill_queue_slots()
    host._clear_queue()
    job = host.started[1]
    job.percent = 40.0
    host._show_queue_progress(force=True)
    assert host.status_var.get() == "Downloading 2 of 2..."
    assert host.progress_var.get() == 70  # one done, and 40% of the other
    host._download_complete(job)  # shown for a moment, before the end message
    assert host.status_var.get() == "Downloading 2 of 2..."
    assert host.progress_var.get() == 100


def test_a_video_added_after_clear_joins_the_count(host):
    host.queue_at_once_var.set("1")
    host.download_queue = [queue_row(f"{LINK}{i}", "") for i in range(3)]
    host._process_queue()
    host._download_complete(host.started[0])
    host._fill_queue_slots()
    host._clear_queue()
    host._queue_video(f"{LINK}9", "", None)
    host._show_queue_progress(force=True)
    # One done, one running, one new.
    assert host.status_var.get() == "Downloading 2 of 3..."


# -- The Channel box -------------------------------------------------------

@pytest.mark.parametrize("link", [
    "https://www.youtube.com/PewDiePie", "youtube.com/PewDiePie/videos",
    "https://m.youtube.com/PewDiePie?app=desktop"])
def test_the_channel_box_takes_an_old_channel_link(link):
    assert build_search_target("", link, 10, "Relevance", "Any") \
        == "https://www.youtube.com/PewDiePie/videos"
    assert build_search_target("cats", link, 10, "Relevance", "Any") \
        == "https://www.youtube.com/PewDiePie/search?query=cats"


@pytest.mark.parametrize("link", [
    "https://www.youtube.com/watch?v=abc", "https://youtu.be/abc",
    "youtube.com/shorts/abc", "https://www.youtube.com/playlist?list=PLx",
    "https://www.youtube.com/", "https://www.youtube.com/channel/",
    "youtube.com/explore", "youtube.com/oops", "youtube.com/oembed?url=x",
    "youtube.com/get_video_info?video_id=x", "youtube.com/iframe_api",
    "youtube.com/s/player/x",
    "https://vimeo.com/somebody", "https://notyoutube.com/somebody"])
def test_the_channel_box_refuses_another_link(link):
    with pytest.raises(ValueError, match="not a link to a YouTube channel"):
        build_search_target("", link, 10, "Relevance", "Any")


def test_a_channel_named_like_a_page_keeps_its_link():
    assert build_search_target("", "youtube.com/watchmen", 10, "Relevance",
                               "Any") == "https://www.youtube.com/watchmen/videos"


# -- The file picker -------------------------------------------------------

def wait_until(true, root):
    """Run the window until `true()`: the picker's thread answers only then."""
    until = time.monotonic() + 10

    def look():
        if true() or time.monotonic() > until:
            root.quit()
        else:
            root.after(10, look)
    root.after(0, look)
    root.mainloop()
    return true()


@pytest.fixture
def picking(make_app, tmp_path, monkeypatch):
    """The window, with a stand-in zenity that never answers by itself."""
    fake = tmp_path / "bin" / "zenity"
    fake.parent.mkdir()
    fake.write_text(f"#!/bin/sh\necho $$ > '{tmp_path}/pid'\nexec sleep 60\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    app = make_app()
    app.asked_again = MagicMock(return_value="")
    monkeypatch.setattr("tkinter.filedialog.askdirectory", app.asked_again)
    return app


def test_closing_snatch_closes_its_file_picker(picking, tmp_path):
    pid = tmp_path / "pid"
    picking.browse_folder()
    assert wait_until(lambda: pid.exists() and pid.read_text(), picking.root)
    picking._shutdown_state()
    # Snatch can stay open, when an update fails: a picker opens again then.
    assert wait_until(lambda: not picking.root._choosing_path, picking.root)
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text()), 0)
    picking.asked_again.assert_not_called()


def test_a_folder_name_no_program_can_take_does_not_lock_the_picker(picking):
    picking.save_path_var.set("/a\0b")
    picking.browse_folder()
    assert wait_until(lambda: picking.asked_again.called, picking.root)
    assert picking.root._choosing_path is False


# -- Quitting on a Mac -----------------------------------------------------

def test_quitting_from_the_macs_menu_saves_like_closing(
        make_app, tmp_path, monkeypatch):
    """Tk runs ::tk::mac::Quit for Cmd+Q, the Dock and logging out."""
    monkeypatch.setattr("snatch.app.is_macos", lambda: True, raising=False)
    app = make_app()
    app.root.destroy = MagicMock()  # the fixture still needs the window
    app.save_path_var.set("/changed")
    app.root.tk.eval("::tk::mac::Quit")
    app.root.destroy.assert_called_once_with()
    del app.root.destroy
    saved = json.loads((tmp_path / "config.json").read_text())
    assert saved["save_path"] == "/changed"


def test_quitting_on_a_mac_asks_about_a_running_download(make_app, monkeypatch):
    monkeypatch.setattr("snatch.app.is_macos", lambda: True, raising=False)
    app = make_app()
    app.is_downloading = True
    app.root.tk.eval("::tk::mac::Quit")  # the message box answers no
    assert app.root.winfo_exists()
    assert app.said[-1][0] == "askyesno"
