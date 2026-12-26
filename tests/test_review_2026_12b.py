"""More faults the 2026-12-23 code review found (SNAT-0150 to SNAT-0154)."""

import json
import os
import select
import subprocess
import sys
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import cookies, downloader, player, utils
from snatch.downloader import (DownloaderMixin, OUTPUT_TEMPLATE,
                               PARALLEL_OUTPUT_TEMPLATE, stop_processes)
from snatch.tabs import media_info, search
from test_download_queue import Host
from test_mpv_socket import _FakePopen, _Host as PlayerHost
from test_review_batch1 import FetchHost
from test_review_batch3 import SearchHost

LINK = "https://example.invalid/v"
CHROME = ["--cookies-from-browser", "chrome"]


def answer(code=0, stdout="null", stderr=""):
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


@pytest.fixture
def fetch():
    host = FetchHost()
    host.root = SimpleNamespace(after=lambda _ms, fn: fn())
    host.errors = []
    host._fetch_error = host.errors.append
    host._update_format_list = MagicMock()
    host._load_preview_thumbnail = MagicMock()
    host._set_fetched_title = MagicMock()
    return host


# -- The real reason -------------------------------------------------------

# yt-dlp's own words for an age-restricted video, 2026-12-24, shortened.
AGE = ("WARNING: [youtube] abc: This video is age-restricted; some (or all) "
       "formats may be missing without authentication. Use --cookies\n"
       "WARNING: [youtube] Sign in to confirm your age. This video may be "
       "inappropriate for some users. Use --cookies-from-browser or --cookies "
       "for the authentication\n"
       "WARNING: No video formats found!\n"
       "WARNING: Requested format is not available\n")


def test_a_video_with_nothing_to_download_says_why(fetch):
    fetch._probe_formats = lambda url, args: answer(
        stdout=json.dumps({"title": "A", "formats": []}), stderr=AGE)
    fetch._fetch_formats_thread(LINK, ("", "none"))
    said, = fetch.errors
    assert said.startswith("Sign in to confirm your age")
    assert "Private videos" in said
    fetch._update_format_list.assert_not_called()


def test_when_both_lookups_fail_the_second_reason_is_shown(fetch):
    fetch._probe_formats = lambda url, args: answer(
        1, stderr="ERROR: could not decrypt cookies" if args
        else "ERROR: [x] v: Video unavailable")
    fetch._fetch_formats_thread(LINK, ("", "chrome"))
    assert "Video unavailable" in fetch.errors[0]


@pytest.mark.parametrize("trouble,given_up", [
    ("ERROR: could not find chrome cookies database", True),
    ("ERROR: timed out", False)])
def test_only_unreadable_cookies_are_given_up_for_every_link(
        fetch, trouble, given_up):
    fetch._probe_formats = lambda url, args: answer(1, stderr=trouble) \
        if args else answer(stdout=json.dumps({"formats": []}))
    fetch._fetch_formats_thread(LINK, ("", "chrome"))
    assert fetch._get_cookie_args(("", "chrome"), LINK) == []
    assert fetch._get_cookie_args(("", "chrome"), LINK + "2") == (
        [] if given_up else CHROME)


def test_a_new_file_under_the_same_name_is_tried_again(fetch, tmp_path):
    file = tmp_path / "cookies.txt"
    file.write_text("old")
    state = (str(file), "none")
    fetch._skip_cookies(LINK, fetch._get_cookie_args(state), "bad cookies")
    assert fetch._get_cookie_args(state) == []
    file.write_text("new")
    os.utime(file, ns=(1, 1))
    assert fetch._get_cookie_args(state) == ["--cookies", str(file)]


@pytest.fixture
def searching(monkeypatch):
    host = SearchHost()
    host.root = SimpleNamespace(after=lambda _ms, fn: fn())
    host.shown, host.errors = [], []
    host._display_search_results = lambda entries, g=None: host.shown.append(entries)
    host._search_error = lambda message, g=None: host.errors.append(message)
    host._skip_cookies = MagicMock()
    return host


def test_a_failed_search_gives_its_reason(searching, monkeypatch):
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, **kw: answer(1, stderr="ERROR: no network"))
    searching._search_thread("ytsearch5:x", 5, "Any", ("", "none"))
    assert searching.errors == ["ERROR: no network"]


def test_a_search_is_tried_again_without_unreadable_cookies(searching, monkeypatch):
    searching._get_cookie_args = lambda state, url=None: CHROME
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: answer(
        1, "", "ERROR: no cookies database") if CHROME[0] in cmd else answer(
        stdout=json.dumps({"entries": [{"title": "A"}]})))
    searching._search_thread("ytsearch5:x", 5, "Any", ("", "chrome"))
    assert searching.shown == [[{"title": "A"}]] and not searching.errors


def test_media_info_reads_tags_that_are_not_utf8(monkeypatch, tmp_path):
    fake = tmp_path / "ffprobe"
    fake.write_text(f"#!{sys.executable}\nimport sys\n"
                    "sys.stdout.buffer.write(b'title=caf' + bytes([233]))\n")
    fake.chmod(0o755)
    done = utils.run_captured([str(fake)], 20)
    assert done.stdout.startswith("title=caf")
    assert media_info.run_captured is utils.run_captured
    assert search.run_lookup is downloader.run_lookup is cookies.run_lookup


def test_a_failed_check_is_not_up_to_date():
    from snatch.version import VersionMixin
    host = VersionMixin()
    host.ytdlp_update_btn = MagicMock()
    host._check_failed()
    host._refresh_idle_button()  # what a change of theme calls
    said = [c.kwargs["text"] for c in host.ytdlp_update_btn.config.call_args_list]
    assert said == ["Check failed", "Check failed"]


# -- Cookies during a download ---------------------------------------------

def test_a_lookup_uses_a_copy_of_the_cookies_file(tmp_path, monkeypatch):
    file = tmp_path / "cookies.txt"
    file.write_text("mine")
    used = []

    def run(cmd, **kw):
        used.append(cmd[cmd.index("--cookies") + 1])
        with open(used[0], "w") as f:
            f.write("written again on exit")
        return answer()
    monkeypatch.setattr(subprocess, "run", run)
    cookies.run_lookup(["yt-dlp"], ["--cookies", str(file)], [LINK], 5)
    assert file.read_text() == "mine"
    assert not os.path.exists(used[0])


# -- Stopping --------------------------------------------------------------

@pytest.mark.skipif(not hasattr(os, "killpg"), reason="POSIX process groups")
def test_a_helper_that_outlives_its_leader_is_stopped():
    helper = ("import signal, time; signal.signal(signal.SIGTERM, "
              "signal.SIG_IGN); print('ready', flush=True); time.sleep(60)")
    leader = subprocess.Popen(
        [sys.executable, "-c", "import subprocess, sys, time\n"
         f"p = subprocess.Popen([sys.executable, '-c', {helper!r}])\n"
         "print(p.pid, flush=True); time.sleep(60)"],
        stdout=subprocess.PIPE, text=True, start_new_session=True)
    lines = {leader.stdout.readline().strip(), leader.stdout.readline().strip()}
    pid = int((lines - {"ready"}).pop())
    stop_processes([leader], 0.5, 1)
    # The pipe closes when the last of the two is gone. The helper's pid can
    # outlive it: nothing reaps an orphan in the gate's container.
    if not select.select([leader.stdout], [], [], 2)[0]:
        os.kill(pid, 9)
        pytest.fail("the helper is still running")


@pytest.fixture
def playing(monkeypatch):
    monkeypatch.setattr(player.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    host = PlayerHost()
    host.play_pause_btn = MagicMock()
    yield host
    host._stop_player(blocking=True)


@pytest.mark.parametrize("ipc", [True, False])
def test_keys_over_the_video_reach_snatch_where_it_has_controls(
        playing, monkeypatch, ipc):
    monkeypatch.setattr(PlayerHost, "_ipc_supported", staticmethod(lambda: ipc))
    playing._play_in_mpv(LINK)
    assert ("--input-vo-keyboard=no" in _FakePopen.last_cmd) is ipc
    assert ("--input-cursor=no" in _FakePopen.last_cmd) is ipc


def test_the_button_follows_a_player_that_paused_by_itself(playing):
    playing._play_in_mpv(LINK)
    playing._apply_player_state(9.0, 9.0, playing.mpv_process, True, 0)
    playing.play_pause_btn.config.assert_called_with(text="Play")
    playing._toggle_play_pause()  # the user plays on
    playing._apply_player_state(9.0, 9.0, playing.mpv_process, True, 0)
    playing.play_pause_btn.config.assert_called_with(text="Pause")


def test_no_browser_is_claimed_before_anything_was_played():
    assert "opened" not in player._no_player_message()


# -- Names, runtimes, the queue --------------------------------------------

@pytest.mark.parametrize("template", [OUTPUT_TEMPLATE, PARALLEL_OUTPUT_TEMPLATE])
def test_a_long_title_still_makes_a_file_name(template):
    assert "%(title).180B" in template


def test_an_old_quickjs_does_not_replace_the_bundled_one(monkeypatch):
    monkeypatch.setattr(downloader, "find_jsruntime",
                        lambda: ("quickjs", "/app/qjs"))
    monkeypatch.setattr(downloader.shutil, "which",
                        lambda name: "/usr/bin/qjs" if name == "qjs" else None)
    monkeypatch.setattr(DownloaderMixin, "_cached_runtimes", None)
    DownloaderMixin._ensure_runtime_cache()
    assert DownloaderMixin._cached_runtimes == ["quickjs:/app/qjs"]


def test_a_full_queue_says_how_many_were_left_out(tmp_path, monkeypatch):
    boxes = MagicMock()
    monkeypatch.setattr(downloader, "messagebox", boxes)
    monkeypatch.setattr(downloader, "MAX_SAVED_QUEUE_ROWS", 3)
    host = Host(tmp_path)
    added = host._extend_queue([downloader.queue_row(LINK, "t")] * 5)
    assert len(added) == len(host.download_queue) == 3
    assert "2 could not be added" in boxes.showwarning.call_args[0][1]


# -- The file picker -------------------------------------------------------

class Root:
    def __init__(self):
        self.calls = []
        self.arrived = threading.Event()

    def after(self, _ms, fn):
        self.calls.append(fn)
        self.arrived.set()


@pytest.mark.parametrize("answered,used,asked_again", [
    ("/a/film.mp4", ["/a/film.mp4"], False),
    ("", [], False),            # Cancel
    (None, ["/from/tk"], True)])  # zenity could not ask
def test_the_picker_asks_once_and_not_on_the_windows_thread(
        monkeypatch, answered, used, asked_again):
    main, ran_on, fallback = threading.get_ident(), [], []

    def zenity(**kw):
        ran_on.append(threading.get_ident())
        return answered
    monkeypatch.setattr(utils.shutil, "which", lambda name: "/usr/bin/zenity")
    monkeypatch.setattr(utils, "zenity_file_dialog", zenity)
    root, chosen = Root(), []
    utils.choose_path(root, chosen.append,
                      lambda: fallback.append(1) or "/from/tk", title="t")
    assert root.arrived.wait(5)
    root.calls[0]()
    assert chosen == used and bool(fallback) is asked_again
    assert ran_on and ran_on[0] != main


@pytest.mark.parametrize("script,mode,expected", [
    ("echo /a", 0o755, "/a"), ("exit 1", 0o755, ""), ("exit 255", 0o755, None),
    ("", 0o644, None)])  # may not be run
def test_what_zenity_says_is_told_apart(
        monkeypatch, tmp_path, script, mode, expected):
    fake = tmp_path / "zenity"
    fake.write_text(f"#!/bin/sh\n{script}\n")
    fake.chmod(mode)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert utils.zenity_file_dialog(initial_dir="/", title="t") == expected
