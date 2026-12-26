"""Faults the 2026-12-24 review found in the December fixes (SNAT-0163)."""

import json
import os
import subprocess
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import cookies, downloader, player, utils
from snatch.downloader import DownloaderMixin, is_picked, queue_row
from snatch.layouts.plain import fit_lines
from test_download_queue import FakeProc, Host
from test_mpv_socket import _FakePopen, _Host as PlayerHost
from test_review_2026_12b import CHROME, LINK, answer, fetch, searching  # noqa: F401

# yt-dlp's own advice, from its extractor/common.py.
SIGN_IN = ("ERROR: [youtube] abc: Sign in to confirm your age. Use "
           "--cookies-from-browser or --cookies for the authentication")
PICKED = {"format_spec": "299+bestaudio", "merge": True, "label": "1080p mp4"}


@pytest.fixture
def host(tmp_path, monkeypatch):
    for box in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(downloader.messagebox, box, MagicMock())
    return Host(tmp_path)


# -- Sign-in cookies -------------------------------------------------------

def test_closing_during_a_lookup_leaves_no_cookies_behind(
        make_app, tmp_path, monkeypatch):
    file = tmp_path / "cookies.txt"
    file.write_text("secret")
    started, closed = threading.Event(), threading.Event()
    used = []

    def run(cmd, **kw):
        used.append(cmd[cmd.index("--cookies") + 1])
        started.set()
        closed.wait(10)
        try:  # yt-dlp outlives the window, and saves its cookies as it exits
            with open(used[0], "w") as f:
                f.write("secret")
        except OSError:
            pass
        return answer()
    monkeypatch.setattr(cookies, "run_captured", lambda cmd, timeout: run(cmd))
    app = make_app()
    lookup = threading.Thread(target=cookies.run_lookup, args=(
        ["yt-dlp"], ["--cookies", str(file)], [LINK], 5))
    lookup.start()
    assert started.wait(10)
    app._shutdown_state()
    left = os.path.exists(used[0])
    closed.set()
    lookup.join(10)
    assert not left and not os.path.exists(used[0])


def test_advice_about_cookies_does_not_turn_sign_in_off(fetch):  # noqa: F811
    fetch._skip_cookies(LINK, CHROME, SIGN_IN)
    assert fetch._get_cookie_args(("", "chrome"), LINK) == []
    assert fetch._get_cookie_args(("", "chrome"), LINK + "2") == CHROME


def test_a_link_stays_without_cookies_after_a_download(host, tmp_path, monkeypatch):
    file = tmp_path / "cookies.txt"
    file.write_text("old")
    state = (str(file), "none")
    host._skip_cookies(LINK, ["--cookies", str(file)])

    class Rewrites(FakeProc):
        def wait(self, timeout=None):
            file.write_text("written by yt-dlp")
            os.utime(file, ns=(5, 5))
            return super().wait(timeout)
    monkeypatch.setattr(downloader.subprocess, "Popen",
                        lambda cmd, **kw: Rewrites([]))
    host._cookie_state = lambda: state
    host.url_var.set(LINK + "2")
    host._start_download("18")
    DownloaderMixin._download_thread(host, host.started[0])
    assert host._get_cookie_args(state, LINK) == []
    os.utime(file, ns=(9, 9))  # now the user's own new file
    assert host._get_cookie_args(state, LINK) == ["--cookies", str(file)]


def test_unread_cookies_are_mentioned_when_both_lookups_fail(fetch):  # noqa: F811
    fetch._probe_formats = lambda url, args: answer(
        1, stderr="ERROR: could not find chrome cookies database" if args
        else SIGN_IN)
    fetch._fetch_formats_thread(LINK, ("", "chrome"))
    said, = fetch.errors
    assert "Sign in to confirm" in said and "could not be read" in said


def test_a_search_that_times_out_again_gives_the_first_reason(
        searching, monkeypatch):  # noqa: F811
    searching._get_cookie_args = lambda state, url=None: CHROME

    def run(cmd, **kw):
        if CHROME[0] in cmd:
            return answer(1, "", "ERROR: no cookies database")
        raise subprocess.TimeoutExpired(cmd, 1)
    monkeypatch.setattr(subprocess, "run", run)
    searching._search_thread("ytsearch5:x", 5, "Any", ("", "chrome"))
    assert searching.errors == ["ERROR: no cookies database"]


# -- Saved data ------------------------------------------------------------

@pytest.fixture
def unread(monkeypatch):
    monkeypatch.setattr(utils, "_kept_unread", set())


def test_a_file_that_cannot_be_opened_once_is_kept(tmp_path, monkeypatch, unread):
    path = tmp_path / "history.json"
    path.write_text('[{"title": "old"}]')
    real, failing = open, [True]

    def flaky(name, *args, **kw):
        if name == str(path) and failing:
            raise OSError(24, "Too many open files")
        return real(name, *args, **kw)
    monkeypatch.setattr(utils, "open", flaky, raising=False)
    assert utils.read_json_file(str(path), set_aside_as=list) is None
    with pytest.raises(OSError):
        utils.write_private_json(str(path), [])
    assert utils.unread_files() == ["history.json"]
    failing.clear()
    assert utils.read_json_file(str(path), set_aside_as=list) == [{"title": "old"}]
    utils.write_private_json(str(path), ["saved"])
    assert json.loads(path.read_text()) == ["saved"]


# -- Files that were there already -----------------------------------------

@pytest.mark.parametrize("there,failed,noted", [
    (("B.mp4",), False, True), (("A.mp4", "B.mp4"), True, False),
    ((), False, False)])
def test_a_playlist_is_judged_by_all_its_files(
        host, tmp_path, monkeypatch, there, failed, noted):
    paths = tmp_path / "paths"
    paths.write_text(f"NAxNA {tmp_path / 'A.mp4'}\nNAxNA {tmp_path / 'B.mp4'}\n")
    (tmp_path / "B.mp4").write_text("")
    monkeypatch.setattr(downloader.subprocess, "Popen", lambda cmd, **kw: FakeProc(
        [f"[download] {tmp_path / name} has already been downloaded\n"
         for name in there]))
    host._make_path_file = lambda: str(paths)
    host._download_failed = MagicMock()
    host._start_download("18")
    DownloaderMixin._download_thread(host, host.started[0])
    host.root.pump()
    assert host._download_failed.called is failed
    said = str(downloader.messagebox.showinfo.call_args)
    assert (host.PARTLY_THERE_NOTE in said) is noted


def test_yt_dlp_prints_names_whole_on_windows(host):
    # Into a pipe yt-dlp.exe uses the computer's own codec, and leaves out
    # what that cannot say. Seen on Windows 2026-12-24.
    cmd = DownloaderMixin._get_base_cmd(host)
    assert cmd[cmd.index("--encoding") + 1] == "utf-8"


# -- The queue -------------------------------------------------------------

def test_a_full_queue_does_not_start_another_video(make_app, monkeypatch):
    monkeypatch.setattr(downloader, "MAX_SAVED_QUEUE_ROWS", 1)
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    app = make_app(layout="one_list")
    app.download_queue = [queue_row(LINK, "Mine")]
    app._process_queue = MagicMock()
    app.formats = [{"format_id": "18"}]
    app.url_var.set(LINK + "2")
    app.layout._found_url = LINK + "2"
    app.layout._plain_choice = lambda: "best"
    app.layout.download()
    app._process_queue.assert_not_called()
    assert app.url_var.get() == LINK + "2"
    assert "formats" not in app.download_queue[0]


@pytest.mark.parametrize("layout", ["side_by_side", "one_list"])
def test_a_picked_format_is_named_in_every_list(make_app, layout):
    app = make_app(layout=layout)
    entry = queue_row(LINK, "Film", None, PICKED)
    app.download_queue = [entry]
    app._refresh_queue_tree()
    app.layout.queue_changed()
    if layout == "one_list":
        shown = str(app.layout._queue_item(entry, None))
    else:
        shown = app.queue_tree.item(str(id(entry)), "text")
    assert "1080p mp4" in shown


def test_a_stopped_row_says_why_at_once(make_app):
    app = make_app(layout="one_step")
    entry = queue_row(LINK, "Film")
    app.download_queue = [entry]
    app._refresh_queue_tree()
    entry["reason"] = "The disk is full"
    app._row_ended(entry, "Failed")
    assert "The disk is full" in app.queue_tree.set(str(id(entry)), "url")


def test_a_picked_format_named_like_a_word_means_itself(make_app):
    app = make_app()
    app.formats = [{"format_id": "mp4", "video_only": False,
                    "resolution": "720p", "ext": "mp4"}]
    app.format_tree = MagicMock()
    app.format_tree.selection.return_value = ["row"]
    app.format_tree.set.return_value = "mp4"
    picked = app.picked_format()
    assert picked["format_spec"] == "best*[format_id=mp4]"
    assert is_picked(picked)


# -- The player ------------------------------------------------------------

def test_the_players_files_go_after_the_player(monkeypatch):
    monkeypatch.setattr(player.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    release, there = threading.Event(), []

    def slow_stop(procs, *grace):
        release.wait(10)
        there.append(os.path.exists(log))
    monkeypatch.setattr(downloader, "stop_processes", slow_stop)
    host = PlayerHost()
    host._play_in_mpv("https://example.com/a.mp4")
    log = host._mpv_log
    host._stop_player()
    threading.Timer(0.2, release.set).start()
    host._stop_player(blocking=True)  # closing the window right after Stop
    assert there == [True] and not os.path.exists(log)


# -- What it looks like ----------------------------------------------------

def test_a_long_word_is_measured_only_a_few_times():
    measured = []

    def measure(text):
        measured.append(text)
        return len(text)
    assert fit_lines("あ" * 300, 20, measure, 1) == ["あ" * 19 + "…"]
    assert len(measured) < 40


def test_the_chosen_qualitys_words_are_not_dim(make_app):
    app = make_app(layout="one_step")
    from snatch.layouts import one_step
    from snatch.theme import get_theme
    rows = [w for w in _all(app.root) if isinstance(w, one_step.ChoiceRow)]
    chosen = [w for w in rows if w._variable.get() == w._value]
    assert chosen
    for row in chosen:
        row.redraw()
        assert str(row._text.cget("fg")) == get_theme().FG


def _all(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _all(child)


# -- Found by the readability review ---------------------------------------

def _mark(app, format_id, **fmt):
    app.formats = [{"format_id": format_id, "video_only": False,
                    "resolution": "720p", "ext": "mp4", "audio_only": False,
                    **fmt},
                   {"format_id": "sound", "video_only": False,
                    "audio_only": True}]
    app.format_tree = MagicMock()
    app.format_tree.selection.return_value = ["row"]
    app.format_tree.set.side_effect = lambda row, column: str(
        app.formats[0][column])


@pytest.mark.parametrize("fmt,spec,merge", [
    ({}, "best*[format_id=mp4]", False),
    ({"video_only": True}, "best*[format_id=mp4]+bestaudio", True)])
def test_download_selected_means_the_marked_row(make_app, fmt, spec, merge):
    app = make_app()
    _mark(app, "mp4", **fmt)
    app._start_download = MagicMock()
    app.download_selected()
    app._start_download.assert_called_once_with(spec, merge=merge)
    assert app.last_download_format == "720p mp4"
    assert (app.preferred_resolution, app.preferred_ext) == ("720p", "mp4")


@pytest.mark.parametrize("size,ext,begins,merge", [
    ("audio only", "m4a", "bestaudio[ext=m4a]/bestaudio/", False),
    ("1080p", "mp4", "bestvideo[height<=1080][ext=mp4]+", True),
    ("1920x1080", "mp4", "bestvideo[height<=1080][ext=mp4]+", True)])
def test_a_remembered_format_is_asked_for_again(size, ext, begins, merge):
    host = SimpleNamespace(preferred_resolution=size, preferred_ext=ext)
    spec, joins = DownloaderMixin._preferred_format_spec(host)
    assert spec.startswith(begins) and joins is merge


def test_side_by_side_says_why_a_download_stopped(make_app):
    app = make_app(layout="side_by_side")
    app.root.deiconify()
    entry = queue_row(LINK, "Film")
    app.download_queue = [entry]
    app._refresh_queue_tree()
    app.root.update()
    entry["reason"] = "ERROR: Disk full"
    app._row_ended(entry, "Failed")
    assert ": Disk" in app.queue_tree.item(str(id(entry)), "text")


def test_one_step_leaves_no_buttons_beside_a_fullscreen_video(make_app):
    app = make_app(layout="one_step")
    app.notebook.select(app.search_tab)
    app.root.deiconify()
    app.root.update()

    def shown():
        return {w.cget("text") for w in _all(app.layout._search_page)
                if w.winfo_class() == "TButton" and w.winfo_ismapped()}
    before = shown()
    assert {"Choose quality", "Add to queue"} <= before
    app._toggle_fullscreen()
    app.root.update()
    assert not {"Choose quality", "Add to queue"} & shown()
    app._toggle_fullscreen()
    app.root.update()
    assert shown() == before


def test_two_troubles_at_the_start_are_both_told(make_app, monkeypatch):
    from snatch import app as app_module
    monkeypatch.setattr(app_module, "unread_files", lambda: ["config.json"])
    monkeypatch.setattr(app_module, "set_aside_files", ["/x/history.json.bad"])
    said = make_app().status_var.get()
    assert "history.json.bad" in said and "config.json" in said


def test_a_full_disk_is_an_update_error(monkeypatch, tmp_path):
    from snatch import self_update
    monkeypatch.setattr(self_update, "_snatch_expected_digest", lambda offer: "0")
    monkeypatch.setattr(self_update.tempfile, "mkstemp",
                        MagicMock(side_effect=OSError("no space")))
    with pytest.raises(self_update.UpdateDownloadError):
        self_update.download_verified(None, str(tmp_path), None, None)
