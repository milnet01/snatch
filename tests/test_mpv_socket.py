"""The mpv IPC socket must not be reachable by another user on the machine.

SNAT-0052. mpv's IPC accepts every input command, `loadfile` and `run`
included, so whoever can connect owns the player's command surface. The
socket used to be placed at `snatch-mpv-<pid>` -- fully predictable -- inside
XDG_RUNTIME_DIR, or, where that is unset (a non-systemd box, an su session, a
container), inside a shared world-writable /tmp. CLAUDE.md requires ownership
validation for this path without qualification, and the /tmp branch was never
checked at all. The check that did run tested st_uid but not mode, so a
self-owned 0777 runtime dir passed it.

tempfile.mkdtemp answers both: 0700 by construction, and an unpredictable
name. These tests assert the mode and the cleanup, because those are the two
properties an attacker's access depends on.

Nothing here launches mpv. _play_in_mpv is driven with a stubbed Popen, so
the tests run wherever the suite does.
"""

import os
import shlex
import shutil
import stat

import pytest

from snatch import player
from snatch.downloader import DownloaderMixin
from snatch.player import PlayerMixin


class _Silent:
    def place_forget(self):
        pass

    def place(self, **kwargs):
        pass

    def config(self, **kwargs):
        pass

    def winfo_id(self):
        return 0


class _Var:
    def __init__(self, value=""):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _Root:
    def after(self, ms, func=None):
        return "id"

    def after_cancel(self, token):
        pass


class _Host(PlayerMixin):
    failed_cookie_args = None
    _links_without_cookies = {}
    _cookie_state = DownloaderMixin._cookie_state
    _get_cookie_args = DownloaderMixin._get_cookie_args

    def __init__(self):
        self.root = _Root()
        self.player_frame = _Silent()
        self.player_status_label = _Silent()
        self.play_pause_btn = _Silent()
        self.now_playing_var = _Var()
        self.player_time_var = _Var()
        self.seek_var = _Var(0)
        self.volume_var = _Var(80)
        self.cookies_file_var = _Var("")
        self.browser_var = _Var("none")
        self.mpv_process = None
        self.mpv_socket_path = ""
        self._mpv_socket_dir = None
        self.player_update_id = None
        self.player_paused = False
        self._user_seeking = False
        self._cached_runtimes = []

    def _ensure_runtime_cache(self):
        pass

    @staticmethod
    def _is_valid_url(url):
        return True


class _FakePopen:
    """Records the argv instead of starting mpv."""

    last_cmd = None

    def __init__(self, cmd, **kwargs):
        _FakePopen.last_cmd = cmd

    def poll(self):
        return None

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


@pytest.fixture
def host(monkeypatch):
    monkeypatch.setattr(player.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player, "find_ytdlp", lambda: None)
    monkeypatch.setattr(player, "is_windows", lambda: False)
    h = _Host()
    yield h
    h._stop_player(blocking=True)


def test_the_socket_lives_in_a_private_directory(host):
    host._play_in_mpv("https://example.com/v.mp4")

    mode = stat.S_IMODE(os.stat(host._mpv_socket_dir).st_mode)
    assert mode == 0o700, f"directory is {oct(mode)}, reachable by others"
    assert os.path.dirname(host.mpv_socket_path) == host._mpv_socket_dir
    assert f"--input-ipc-server={host.mpv_socket_path}" in _FakePopen.last_cmd


def test_the_directory_name_is_not_predictable(host):
    host._play_in_mpv("https://example.com/v.mp4")
    first = host._mpv_socket_dir
    host._stop_player()
    host._play_in_mpv("https://example.com/v.mp4")

    # The old name was snatch-mpv-<pid>, identical for the life of the
    # process, so a squatter needed only the pid.
    assert host._mpv_socket_dir != first
    assert os.path.basename(host._mpv_socket_dir) != f"snatch-mpv-{os.getpid()}"


def test_the_fallback_branch_is_private_too(host, monkeypatch, tmp_path):
    """The case CLAUDE.md's rule covered and the code did not.

    With XDG_RUNTIME_DIR unset the old path went straight into a shared
    /tmp, on a branch the ownership check never reached.
    """
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.setattr(player.tempfile, "gettempdir", lambda: str(tmp_path))

    host._play_in_mpv("https://example.com/v.mp4")

    assert host._mpv_socket_dir.startswith(str(tmp_path))
    assert stat.S_IMODE(os.stat(host._mpv_socket_dir).st_mode) == 0o700


def test_stopping_removes_the_directory(host):
    host._play_in_mpv("https://example.com/v.mp4")
    directory = host._mpv_socket_dir

    host._stop_player(blocking=True)

    assert not os.path.exists(directory)
    assert host.mpv_socket_path == ""
    assert host._mpv_socket_dir is None


def test_stopping_survives_a_directory_that_cannot_be_removed(host):
    """The old unguarded os.unlink raised PermissionError out of the caller."""
    host._play_in_mpv("https://example.com/v.mp4")
    host._mpv_socket_dir = "/proc/1/definitely-not-removable"

    host._stop_player(blocking=True)  # must not raise

    assert host._mpv_socket_dir is None


# Windows has no geteuid, and the module must still import there.
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0,
                    reason="root can remove anything")
def test_stopping_survives_a_directory_that_exists_but_cannot_be_removed(
        host, tmp_path):
    """The case above is a missing folder; this one is present and refused."""
    locked = tmp_path / "locked"
    locked.mkdir()
    stuck = locked / "snatch-mpv-stuck"
    stuck.mkdir()
    locked.chmod(0o500)  # a child of a read-only folder cannot be removed
    try:
        host._play_in_mpv("https://example.com/v.mp4")
        real = host._mpv_socket_dir
        host._mpv_socket_dir = str(stuck)

        host._stop_player(blocking=True)  # must not raise

        assert stuck.exists(), "the fixture was not actually unremovable"
        assert host._mpv_socket_dir is None
    finally:
        locked.chmod(0o700)
        shutil.rmtree(real, ignore_errors=True)


def test_the_cookie_path_is_passed_as_a_single_pair(host, tmp_path):
    """--ytdl-raw-options is a comma-separated LIST.

    A comma anywhere in the path splits it into nonsense and the cookies are
    dropped with no error. The -append form takes one pair.
    """
    cookies = tmp_path / "my,cookies.txt"
    cookies.write_text("# netscape", encoding="utf-8")
    host.cookies_file_var.set(str(cookies))

    host._play_in_mpv("https://example.com/v.mp4")

    passed = [a for a in _FakePopen.last_cmd if "cookies=" in a]
    option, _, copy = passed[0].partition("=cookies=")
    assert option == "--ytdl-raw-options-append"
    # A copy: mpv's yt-dlp writes the file again as it exits.
    assert copy != str(cookies)
    with open(copy, encoding="utf-8") as f:
        assert f.read() == "# netscape"
    host._stop_player(blocking=True)
    assert not os.path.exists(copy) and cookies.exists()


def test_a_selected_browser_wins_over_cookies_txt(host, tmp_path):
    """The player follows get_cookie_args' order (STANDARDS.md 12.3, SNAT-0075).

    It used to pass cookies.txt whenever the file existed, so after a
    "refresh cookies" with Firefox selected, playback used that snapshot
    while every download used the browser's live cookies.
    """
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# netscape", encoding="utf-8")
    host.cookies_file_var.set(str(cookies))
    host.browser_var.set("firefox")

    host._play_in_mpv("https://example.com/v.mp4")

    passed = [a for a in _FakePopen.last_cmd if "cookies" in a]
    assert passed == ["--ytdl-raw-options-append=cookies-from-browser=firefox"]


def test_the_player_leaves_out_a_browser_known_to_fail(host):
    host.browser_var.set("chrome")
    host.failed_cookie_args = ["--cookies-from-browser", "chrome"]
    host._play_in_mpv("https://example.com/v.mp4")
    assert not [a for a in _FakePopen.last_cmd if "cookies" in a]


def test_the_log_does_not_name_the_browsers_cookie_folder(host, monkeypatch):
    said = []
    monkeypatch.setattr(player.log, "warning",
                        lambda text, *args: said.append(text % args))
    host.mpv_process = type("Ended", (), {"poll": lambda self: 2})()
    host._mpv_errors = lambda: ["could not find cookies in '/home/me/.mozilla'"]
    monkeypatch.setattr(host, "_stop_player", lambda **_kw: None)
    host._player_exited()
    assert "exited with code 2" in said[0] and "/home/me" not in said[0]


def test_the_player_gets_every_javascript_runtime(host):
    """YouTube offers a signed-in viewer no video without one.

    Downloads passed --js-runtimes and the player did not, so with a browser
    selected for cookies nothing played. mpv keeps one value per option, so
    the runtimes go in a file that yt-dlp reads.
    """
    host._cached_runtimes = ["quickjs:/opt/my apps/qjs", "node"]

    host._play_in_mpv("https://example.com/v.mp4")

    option = "--ytdl-raw-options-append=config-locations="
    conf, = [a[len(option):] for a in _FakePopen.last_cmd if a.startswith(option)]
    with open(conf, encoding="utf-8") as f:
        given = shlex.split(f.read(), comments=True)
    assert given == ["--remote-components", "ejs:github",
                     "--js-runtimes", "quickjs:/opt/my apps/qjs",
                     "--js-runtimes", "node"]

    host._stop_player(blocking=True)
    assert not os.path.exists(conf)


def test_a_starting_video_says_loading(host):
    host._play_in_mpv("https://example.com/v.mp4")
    assert host.player_time_var.get() == "Loading…"
    host._apply_player_state(1.0, 10.0, host.mpv_process)
    assert host.player_time_var.get() == "0:01 / 0:10"


@pytest.mark.parametrize("notice", ["poll", "late reply"])
@pytest.mark.parametrize("code, failed", [(2, True), (-6, True), (0, False)])
def test_a_video_that_will_not_play_says_so(host, monkeypatch, notice, code, failed):
    """The panel went back to "No video loaded", as if nothing was clicked."""
    shown = []
    monkeypatch.setattr(host.player_status_label, "config",
                        lambda **kw: shown.append(kw.get("text")), raising=False)
    host._play_in_mpv("https://example.com/v.mp4")
    proc = host.mpv_process
    monkeypatch.setattr(proc, "poll", lambda: code, raising=False)

    if notice == "poll":
        host._update_player_state()
    else:
        host._apply_player_state(None, None, proc)

    assert host.mpv_process is None
    assert ("could not be played" in shown[-1]) is failed


@pytest.mark.parametrize("windows, macos, opengl", [
    (False, False, True), (True, False, False), (False, True, False)])
def test_linux_draws_the_video_with_opengl(host, monkeypatch, windows, macos, opengl):
    """Vulkan ran mpv out of open files before a slow video's first picture."""
    monkeypatch.setattr(player, "is_windows", lambda: windows)
    monkeypatch.setattr(player, "is_macos", lambda: macos)
    host._play_in_mpv("https://example.com/v.mp4")

    assert ("--gpu-api=opengl" in _FakePopen.last_cmd) is opengl


def test_the_log_follows_a_play_step_by_step(host, monkeypatch, caplog):
    caplog.set_level("INFO", logger="snatch")
    host._play_in_mpv("https://example.com/v.mp4")
    proc = host.mpv_process
    host._apply_player_state(None, None, proc)
    host._apply_player_state(0.0, 60.0, proc)
    host._apply_player_state(1.0, 60.0, proc)
    with open(host._mpv_log, "w", encoding="utf-8") as f:
        f.write("[   9.1][e][vo] Failed\n" * 3)
    monkeypatch.setattr(proc, "poll", lambda: -6, raising=False)
    host._update_player_state()

    steps = [r.getMessage() for r in caplog.records]
    assert [s.split()[0] for s in steps] == ["Starting", "Playing,", "mpv"]
    assert steps[-1] == "mpv exited with code -6: Failed"


def test_a_failed_play_gives_the_sites_own_reason(host, monkeypatch):
    shown = []
    monkeypatch.setattr(host.player_status_label, "config",
                        lambda **kw: shown.append(kw.get("text")), raising=False)
    host._play_in_mpv("https://example.com/v.mp4")
    mpv_log = host._mpv_log
    assert f"--log-file={mpv_log}" in _FakePopen.last_cmd
    with open(mpv_log, "w", encoding="utf-8") as f:
        f.write("[   8.2][e][ytdl_hook] ERROR: [youtube] abc: This video is private\n"
                "[   8.25][v][cplayer] ERROR: not an error line\n"
                "[   8.3][e][ytdl_hook] youtube-dl failed: unexpected error\n")
    monkeypatch.setattr(host.mpv_process, "poll", lambda: 2, raising=False)

    host._update_player_state()

    assert shown[-1].endswith("\nThis video is private")
    host._stop_player(blocking=True)  # wait for the files to go
    assert not os.path.exists(mpv_log)
