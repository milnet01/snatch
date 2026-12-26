"""Embedded mpv player control via IPC socket"""

import contextlib
import itertools
import os
import json
import re
import shlex
import shutil
import socket
import subprocess
import tempfile
import threading

from .theme import get_theme
from .utils import format_duration, unpack_folder
from .cookies import copy_cookies, drop_cookies
from .platform_utils import (open_path, no_window_kwargs, is_windows,
                             is_macos, find_mpv, find_ytdlp, install_hint)
from .logging_setup import get_logger

log = get_logger(__name__)


def _no_player_message(
        outcome="Videos open in your browser instead."):
    """Explain how to get in-app playback, in terms of THIS platform.

    The embedded player shells out to mpv. Only the Windows build bundles it;
    elsewhere mpv comes from the system. Without one, Snatch falls back to
    opening the video in the default browser.

    The per-platform install step comes from platform_utils.install_hint,
    which two other messages share (SNAT-0053).
    """
    return ("No in-app player.\n\n"
            f"{outcome}\n\n"
            "For playback inside Snatch:\n"
            f"{install_hint('mpv')}\n\n"
            "Then restart the app.")


def _embedding_env():
    """Environment for the mpv child so --wid embedding actually works.

    On a Wayland session tkinter still runs under XWayland, so
    player_frame.winfo_id() is an X11 window id. mpv, seeing WAYLAND_DISPLAY,
    picks its Wayland backend instead -- which cannot embed into an X11 window
    -- and opens a SEPARATE window rather than playing inside the app.
    Reported on KDE Plasma Wayland 2026-08-19; Windows was unaffected because
    it has no such split.

    Dropping WAYLAND_DISPLAY for the child makes mpv fall back to X11 through
    XWayland, where --wid works. Only done when there is a DISPLAY to fall
    back to, so a pure-Wayland box with no XWayland is left alone rather than
    handed a broken environment.
    """
    env = os.environ.copy()
    if not is_windows() and not is_macos():
        if env.get("WAYLAND_DISPLAY") and env.get("DISPLAY"):
            env.pop("WAYLAND_DISPLAY", None)
    return env


class PlayerMixin:
    """Mixin providing embedded mpv player functionality.
    Expects the host class to have: root, player_frame, player_status_label,
    play_pause_btn, fullscreen_btn, now_playing_var, player_time_var,
    seek_var, volume_var, cookies_file_var, browser_var, mpv_process,
    mpv_socket_path, player_update_id, player_paused, _user_seeking,
    layout, _bind_escape(), _is_valid_url(), _play_search_result(),
    _ensure_runtime_cache() and _cached_runtimes.
    """

    POLL_PLAYING_MS = 500
    POLL_PAUSED_MS = 1000
    SOCKET_RECV_CAP = 65536
    SOCKET_CHUNK_SIZE = 4096
    # A Scale `command` callback fires once per drag increment. Coalescing
    # a drag into one send is both fewer round-trips and fewer threads.
    VOLUME_DEBOUNCE_MS = 120
    # How long mpv gets to exit on terminate() before it is killed.
    TERMINATE_GRACE_SEC = 3
    # How long a killed mpv gets to be reaped (STANDARDS.md 6.3 item 3).
    KILL_GRACE_SEC = 2
    # Ids for IPC requests. next() on a count is atomic under the GIL, and
    # commands are sent from several worker threads.
    _request_ids = itertools.count(1)
    # The yt-dlp options file of the running player, if any.
    _mpv_ytdlp_conf = None
    # Its log, read when it fails; only the end, which holds the reason.
    _mpv_log = None
    # The running player's own copy of the cookies file.
    _mpv_cookies = None
    # An ExitStack holding the unpack_folder of its yt-dlp.
    _mpv_unpacked = None
    # Threads ending a player, which closing the window waits for. Longer than
    # stop_processes takes, taskkill's own limit on Windows included.
    _stopping = ()
    STOP_WAIT_SEC = 30
    # Whether the window is fullscreen, and its geometry from before it was.
    _fullscreen = False
    _windowed_geometry = None
    # How often Pause was pressed, so a late answer cannot undo a press.
    _pause_clicks = 0
    # Whether the running player has given a position yet, for the log.
    _play_began = False
    MPV_LOG_TAIL_BYTES = 65536

    def _make_ipc_socket_dir(self):
        """Make the private socket folder; the mpv arguments that use it.

        The socket goes inside a directory of its own. tempfile.mkdtemp is
        0700 by construction and names it unpredictably, so no other local
        user can reach the socket or squat the path ahead of us -- and
        mpv's IPC accepts every input command, loadfile and run included,
        so whoever can connect owns the player's command surface.

        The parent is XDG_RUNTIME_DIR when it is ours, else the system
        temp dir. The st_uid test below only picks that parent: it does
        not make a directory safe (it ignores mode), and it need not,
        because the mkdtemp directory is private wherever it is made
        (SNAT-0052).

        Where Snatch has no IPC client (Windows, where the path would name
        a pipe), no server is asked for: an endpoint nothing here uses is
        one more thing another process could reach. The list is then empty.
        """
        if not self._ipc_supported():
            return []
        runtime_dir = os.path.realpath(
            os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
        if (not os.path.isdir(runtime_dir)
                or os.stat(runtime_dir).st_uid != os.getuid()):
            runtime_dir = tempfile.gettempdir()
        self._mpv_socket_dir = tempfile.mkdtemp(prefix="snatch-mpv-",
                                                dir=runtime_dir)
        self.mpv_socket_path = os.path.join(self._mpv_socket_dir, "ipc")
        return [f"--input-ipc-server={self.mpv_socket_path}"]

    def _forget_player_files(self):
        """Forget this player's files and return the function that deletes them.

        Apart, because Windows cannot delete a file that mpv still has open.
        rmtree(ignore_errors) does not raise on a squatted path in a sticky
        /tmp, which once left no player at all (SNAT-0052).
        """
        socket_dir = getattr(self, "_mpv_socket_dir", None)
        cookies = self._mpv_cookies
        used = self._mpv_ytdlp_conf, self._mpv_log
        unpacked = self._mpv_unpacked
        self._mpv_socket_dir = self._mpv_unpacked = None
        self.mpv_socket_path = ""
        self._mpv_ytdlp_conf = self._mpv_log = self._mpv_cookies = None

        def delete():
            if unpacked:
                unpacked.close()
            if socket_dir:
                shutil.rmtree(socket_dir, ignore_errors=True)
            if cookies:
                drop_cookies(os.path.dirname(cookies))
            for path in filter(None, used):
                try:
                    os.unlink(path)
                except OSError:
                    log.debug("Removing %s failed", path, exc_info=True)
        return delete

    def _mpv_errors(self):
        """The error lines of the running player's log, without their tags."""
        try:
            with open(self._mpv_log, "rb") as f:
                size = f.seek(0, os.SEEK_END)
                f.seek(max(0, size - self.MPV_LOG_TAIL_BYTES))
                text = f.read().decode("utf-8", "replace")
        except (OSError, TypeError):  # TypeError: there is no log
            return []
        # "[   8.296][e][ytdl_hook] ERROR: [youtube] id: reason"
        # One line can repeat hundreds of times; each is wanted once.
        return list(dict.fromkeys(re.findall(
            r"^\[[ \d.]+\]\[[ef]\]\[[^\]]*\] (.+?)\r?$", text, re.M)))

    def _write_ytdlp_conf(self):
        """Write the yt-dlp options mpv cannot pass itself; the file's path.

        Without a JavaScript runtime YouTube offers a signed-in viewer no
        video at all (STANDARDS.md 12.2). Every runtime has to be named, as
        a download names them, because one may be too old or slow, and mpv
        keeps a single value per yt-dlp option.
        """
        self._ensure_runtime_cache()
        lines = ["# coding: utf-8", "--remote-components ejs:github"]
        lines += [f"--js-runtimes {shlex.quote(r)}" for r in self._cached_runtimes]
        fd, path = tempfile.mkstemp(prefix="snatch-ytdlp-", suffix=".conf")
        self._mpv_ytdlp_conf = path  # before the write, which may fail
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return path

    @staticmethod
    def _open_in_browser(url):
        """Hand `url` to the system. False if that failed."""
        try:
            open_path(url)
        except OSError:
            # open_path is os.startfile or a Popen of open/xdg-open, so a
            # missing opener or a refused exec both arrive as OSError.
            log.warning("Handing %s to the browser failed", url, exc_info=True)
            return False
        return True

    def _show_player_message(self, text):
        """Say something in the middle of the empty player."""
        self.player_status_label.config(text=text)
        self.player_status_label.place(relx=0.5, rely=0.5, anchor="center")

    def _play_in_mpv(self, url, title=""):
        """Launch mpv embedded in the player frame"""
        from tkinter import messagebox

        if not url or not self._is_valid_url(url):
            messagebox.showwarning("Warning", "Invalid URL for playback")
            return

        # find_mpv() is the single authority on whether there is a player. The
        # old gate here read HAS_MPV, which is shutil.which("mpv") evaluated at
        # import — blind to the copy bundled inside a packaged build, so a
        # release shipping its own mpv would still have fallen back to a
        # browser.
        mpv_bin = find_mpv()
        if not mpv_bin:
            if not self._open_in_browser(url):
                messagebox.showerror("Error", _no_player_message(
                    "The video could not be opened in your browser either."))
            return

        self._stop_player()

        try:
            ipc_args = self._make_ipc_socket_dir()
            self._write_ytdlp_conf()
            fd, self._mpv_log = tempfile.mkstemp(prefix="snatch-mpv-",
                                                 suffix=".log")
            os.close(fd)
        except OSError as exc:  # a full or read-only temporary folder
            log.warning("Could not prepare the player", exc_info=True)
            self._forget_player_files()()
            self._show_player_message(f"Could not start the player:\n{exc}")
            return

        wid = str(self.player_frame.winfo_id())

        cmd = [
            mpv_bin,
            f"--wid={wid}",
            *ipc_args,
            "--keep-open=yes",
            "--force-window=yes",
            "--no-terminal",
            f"--volume={self.volume_var.get()}",
        ]
        # Left to mpv, a key pressed or a double-click made over the video
        # never reaches Snatch, and Escape did not leave fullscreen. Without
        # IPC Snatch's own controls are off, so mpv's have to stay.
        if ipc_args:
            cmd += ["--input-vo-keyboard=no", "--input-cursor=no"]
        # With Vulkan, mpv rebuilds its drawing surface over and over until
        # the first picture arrives. A slow video then runs it out of open
        # files, and it goes black or crashes (SNAT-0142).
        if not is_windows() and not is_macos():
            cmd.append("--gpu-api=opengl")

        # mpv resolves YouTube links with its OWN yt-dlp through ytdl_hook,
        # so it never sees the command this app builds. Without this it would
        # look for yt-dlp on PATH and find nothing on a clean machine, even
        # though the app ships one.
        ytdlp_bin = find_ytdlp()
        if ytdlp_bin and os.path.isfile(ytdlp_bin):
            # -append for the reason given at the cookie option below: a
            # comma in the path would split plain --script-opts.
            cmd.append(f"--script-opts-append=ytdl_hook-ytdl_path={ytdlp_bin}")

        # Pass cookies to mpv's yt-dlp in the same order every download uses
        # (STANDARDS.md 12.3): a selected browser wins over cookies.txt. This
        # passed cookies.txt whenever it existed, so playback could use a
        # stale snapshot while downloads used the browser (SNAT-0075).
        # A source already known to fail is left out here too.
        cookie_args = self._get_cookie_args(self._cookie_state(), url)
        if cookie_args:
            flag, value = cookie_args
            if flag == "--cookies":
                value = self._mpv_cookies = copy_cookies(value)
                if not value:
                    self.status_var.set(
                        self._cookie_failure_note("none").strip())
        if cookie_args and value:
            # -append rather than plain --ytdl-raw-options: that option is
            # a comma-separated key/value LIST, so a comma anywhere in the
            # path silently corrupts the parse and the cookies are lost
            # with no error. The append form takes one pair (SNAT-0052).
            cmd.append(f"--ytdl-raw-options-append={flag.lstrip('-')}={value}")

        # The user's own yt-dlp settings stay out, as they do for a download.
        cmd.append("--ytdl-raw-options-append=ignore-config=")
        cmd.append("--ytdl-raw-options-append=config-locations="
                   + self._mpv_ytdlp_conf)
        cmd.append(f"--log-file={self._mpv_log}")

        cmd.extend(["--", url])

        self.player_status_label.place_forget()
        self.now_playing_var.set(title[:50] if title else "")
        self.play_pause_btn.config(text="Pause")
        self.player_paused = False
        # Finding the video can take many seconds of black panel. The first
        # position replaces this; with no IPC none ever comes.
        if self._ipc_supported():
            self.player_time_var.set("Loading…")
        self._play_began = False
        log.info("Starting %s", url)

        # mpv passes this on to its yt-dlp, and may start one at any time.
        self._mpv_unpacked = contextlib.ExitStack()
        own_folder = self._mpv_unpacked.enter_context(unpack_folder())
        try:
            self.mpv_process = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env={**_embedding_env(), **own_folder.get("env", {})},
                start_new_session=not is_windows(),
                **no_window_kwargs())
        except OSError as exc:
            # mpv never started (missing, not executable, refused), so
            # nothing will use the socket directory, and the controls go
            # back to where they were.
            log.warning("Could not start mpv", exc_info=True)
            self._forget_player_files()()
            self.play_pause_btn.config(text="Play")
            self.now_playing_var.set("")
            if self._ipc_supported():
                self.player_time_var.set("--:-- / --:--")
            if isinstance(exc, FileNotFoundError):
                text = _no_player_message(
                    "Snatch opened the video in your browser instead."
                    if self._open_in_browser(url) else
                    "The video could not be opened in your browser either.")
            else:
                text = f"Could not start the player:\n{exc}"
            self._show_player_message(text)
            return

        # Stored so _stop_player can cancel it. Unstored, playing a second
        # video within this first second left the first poll pending, and
        # the two loops then both rescheduled themselves for good.
        self.player_update_id = self.root.after(1000, self._update_player_state)

    def _toggle_fullscreen(self):
        """Toggle the window between fullscreen and normal.

        The video is embedded in a Tk frame via --wid, so it cannot go
        fullscreen independently of the window that owns it -- mpv's own
        fullscreen is not available to an embedded surface. Making the window
        fullscreen grows the player frame with it (it packs with expand=True),
        and the embedded video follows the frame.

        Escape leaves fullscreen, which is what every player does and what a
        user will try first when the title bar is gone.
        """
        if not self._fullscreen:
            self._windowed_geometry = self.root.geometry()
        self._fullscreen = not self._fullscreen
        self.root.attributes("-fullscreen", self._fullscreen)
        self.layout.fullscreen_changed(self._fullscreen)
        if hasattr(self, "fullscreen_btn"):
            self.fullscreen_btn.config(
                text="Exit Full" if self._fullscreen else "Fullscreen")
        # Rebinds, never unbinds: root.unbind("<Escape>") removes EVERY Escape
        # binding, including cancel_download, which STANDARDS.md section 9
        # documents as a shortcut (see SnatchApp._bind_escape).
        self._bind_escape()

    @staticmethod
    def _ipc_supported():
        """True where this app can talk to mpv's IPC server.

        mpv's own options.rst: "On Windows, named pipes are used, so the path
        refers to the pipe namespace." So --input-ipc-server creates no
        filesystem object there, os.path.exists is False forever, and every
        _mpv_command returned None — leaving play/pause, volume, seek and the
        position readout inert on a platform this project builds and ships,
        silently, because _mpv_command returns None on any failure.

        Reaching Windows means a named-pipe client rather than AF_UNIX, which
        is a feature and not this fix. Where this is False, the player
        controls are disabled with a visible reason (see
        Layout.build_player in layouts/base.py).
        """
        return not is_windows() and hasattr(socket, "AF_UNIX")

    def _mpv_command(self, command):
        """Send a command to mpv via IPC socket.

        Returns the first reply that carries this request's id, or None when
        there is no socket, no reply in time, or any socket error."""
        if not self._ipc_supported():
            return None
        if not self.mpv_socket_path or not os.path.exists(self.mpv_socket_path):
            return None
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                sock.settimeout(0.5)
                sock.connect(self.mpv_socket_path)
                # mpv interleaves event lines with replies on one stream, so
                # the reply is the line that carries this request's id.
                request_id = next(self._request_ids)
                msg = json.dumps({"command": command,
                                  "request_id": request_id}) + "\n"
                sock.sendall(msg.encode())
                data = b""
                while len(data) < self.SOCKET_RECV_CAP:
                    try:
                        chunk = sock.recv(self.SOCKET_CHUNK_SIZE)
                    except socket.timeout:
                        break
                    if not chunk:
                        break
                    data += chunk
                    resp = self._find_reply(data, request_id)
                    if resp is not None:
                        return resp
            finally:
                sock.close()
            return None
        except (OSError, ValueError):
            # socket.timeout, ConnectionRefusedError and every other socket
            # failure are OSError; a reply that is not decodable UTF-8 raises
            # UnicodeDecodeError, which is a ValueError. json.JSONDecodeError
            # is already handled per line above.
            log.debug("mpv IPC command failed", exc_info=True)
            return None

    @staticmethod
    def _find_reply(data, request_id):
        """The complete line in `data` answering `request_id`, or None."""
        for line in data.decode(errors="replace").split("\n")[:-1]:
            try:
                resp = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(resp, dict) and resp.get("request_id") == request_id:
                return resp
        return None

    def _mpv_command_async(self, command, on_result=None):
        """Run one IPC round-trip off the GUI thread.

        _mpv_command connects, sends and waits on a socket with a 0.5 s
        timeout. Every caller used to run it on the main thread, so against a
        wedged mpv the window froze for half a second per event -- and the
        poller does two round-trips every 500 ms (STANDARDS.md 4.1 rule 1,
        SNAT-0048).

        `on_result` is called back on the MAIN thread through root.after, per
        rule 2. Omit it for a write, which has nothing to marshal back.
        """
        def worker():
            resp = self._mpv_command(command)
            if on_result is not None:
                self.root.after(0, lambda: on_result(resp))

        threading.Thread(target=worker, daemon=True).start()

    def _mpv_get_property(self, prop):
        """Get a property value from mpv. Blocks -- call from a worker."""
        resp = self._mpv_command(["get_property", prop])
        if resp and "data" in resp:
            return resp["data"]
        return None

    def _mpv_set_property(self, prop, value):
        """Set a property in mpv. Returns immediately; the send is threaded."""
        self._mpv_command_async(["set_property", prop, value])

    def _toggle_play_pause(self):
        """Toggle play/pause on the embedded player"""
        if not self.mpv_process or self.mpv_process.poll() is not None:
            self._play_search_result()
            return
        self._pause_clicks += 1
        self.player_paused = not self.player_paused
        self._mpv_set_property("pause", self.player_paused)
        self.play_pause_btn.config(text="Play" if self.player_paused else "Pause")

    def _stop_player(self, blocking=False):
        """Stop mpv, and the yt-dlp it may have running, and clean up.

        Asking, waiting and insisting happen on a worker: that is up to
        3 + 2 s, and more on Windows. `blocking=True` waits here, for the
        app's own shutdown, where a daemon thread would be cut off: for this
        player, and for any stopped just before.
        """
        if self.player_update_id:
            self.root.after_cancel(self.player_update_id)
            self.player_update_id = None

        # A volume send debounced by _on_volume_change would otherwise fire
        # after the player is gone.
        if getattr(self, "_volume_send_id", None) is not None:
            self.root.after_cancel(self._volume_send_id)
            self._volume_send_id = None

        proc = self.mpv_process
        self.mpv_process = None
        delete_files = self._forget_player_files()

        def stop():
            # Here because downloader imports layouts.base, which imports this.
            from .downloader import stop_processes
            stop_processes([proc], self.TERMINATE_GRACE_SEC,
                           self.KILL_GRACE_SEC)
            delete_files()

        if proc:
            stopping = threading.Thread(target=stop, daemon=True)
            stopping.start()
            self._stopping = [t for t in self._stopping if t.is_alive()]
            self._stopping.append(stopping)
        else:
            delete_files()
        if blocking:
            for thread in self._stopping:
                thread.join(self.STOP_WAIT_SEC)

        self.player_paused = False
        self.play_pause_btn.config(text="Play")
        self.now_playing_var.set("")
        if self._ipc_supported():  # else it says why the controls are off
            self.player_time_var.set("--:-- / --:--")
        self.seek_var.set(0)
        self.player_status_label.config(text="No video loaded",
                                        fg=get_theme().FG_DIM)
        self.player_status_label.place(relx=0.5, rely=0.5, anchor="center")

    def _on_volume_change(self, value):
        """Update mpv volume, coalescing a drag into a single send.

        This is the Scale's `command` callback, so it fires once per drag
        increment -- dozens per drag, each formerly a blocking round-trip on
        the GUI thread. Only the value the user settled on matters, so the
        send is deferred and any pending one replaced (SNAT-0048).
        """
        self._pending_volume = int(float(value))
        if getattr(self, "_volume_send_id", None) is not None:
            self.root.after_cancel(self._volume_send_id)
        self._volume_send_id = self.root.after(self.VOLUME_DEBOUNCE_MS,
                                               self._send_pending_volume)

    def _send_pending_volume(self):
        """Send the volume the drag settled on."""
        self._volume_send_id = None
        if self.mpv_process and self.mpv_process.poll() is None:
            self._mpv_set_property("volume", self._pending_volume)

    def _on_seek_press(self):
        """Mark that the user is dragging the seek bar"""
        self._user_seeking = True

    def _on_seek_release(self, event):
        """Seek to position when user releases the seek bar.

        The duration lookup and the seek both go on a worker; the seek bar is
        already where the user put it, so there is nothing to marshal back.
        seek_var is read here, on the main thread, per 4.1 rule 2.
        """
        self._user_seeking = False
        if not (self.mpv_process and self.mpv_process.poll() is None):
            return
        fraction = self.seek_var.get() / 100

        def seek():
            duration = self._mpv_get_property("duration")
            if duration:
                self._mpv_command(["seek", fraction * duration, "absolute"])

        threading.Thread(target=seek, daemon=True).start()

    def _update_player_state(self):
        """Poll mpv for position and duration, off the GUI thread.

        The two round-trips run on a worker and the result is applied back on
        the main thread, so a wedged mpv delays the next poll instead of
        freezing the window twice every 500 ms (SNAT-0048).
        """
        if not self.mpv_process:
            return
        if self.mpv_process.poll() is not None:
            self._player_exited()
            return

        proc = self.mpv_process
        clicks = self._pause_clicks

        def poll():
            pos = self._mpv_get_property("time-pos")
            dur = self._mpv_get_property("duration")
            paused = self._mpv_get_property("pause")
            self.root.after(0, lambda: self._apply_player_state(
                pos, dur, proc, paused, clicks))

        threading.Thread(target=poll, daemon=True).start()

    def _player_exited(self):
        """mpv ended by itself: reset the panel, and say so if it failed."""
        # Here because downloader imports layouts.base, which imports this.
        from .downloader import NO_REASON, failure_reason, hide_cookie_path
        code = self.mpv_process.poll()
        errors = self._mpv_errors()
        self._stop_player()
        # Below 0 is a crash: _stop_player's own terminate() never gets here.
        if code != 0:
            log.warning("mpv exited with code %s: %s", code,
                        " | ".join(map(hide_cookie_path, errors)))
            reason = failure_reason(errors)
            if reason == NO_REASON:
                reason = "You can still try to download it."
            self.player_status_label.config(
                text=f"This video could not be played here.\n{reason}")

    def _apply_player_state(self, pos, dur, proc=None, paused=None,
                            clicks=None):
        """Update the seek bar and schedule the next poll. Main thread.

        The next poll is scheduled from here rather than from
        _update_player_state, so only one is ever in flight. The guard below
        is what stops a reply that was already on its way from restarting the
        loop after _stop_player, which sets mpv_process to None. `proc` is
        the player the poll was asked about: a reply that outlived it, and
        arrives after another player has started, would otherwise schedule
        a second permanent loop beside the new player's own (SNAT-0108).
        """
        if not self.mpv_process:
            return
        if proc is not None and proc is not self.mpv_process:
            return
        if self.mpv_process.poll() is not None:
            self._player_exited()
            return

        # mpv pauses by itself at the end of a video. An answer asked for
        # before the user's last click is out of date.
        if (isinstance(paused, bool) and clicks == self._pause_clicks
                and paused != self.player_paused):
            self.player_paused = paused
            self.play_pause_btn.config(text="Play" if paused else "Pause")

        if pos is not None and not self._play_began:
            self._play_began = True
            log.info("Playing, %s s long", dur)

        if pos is not None and dur is not None and dur > 0:
            if not self._user_seeking:
                self.seek_var.set((pos / dur) * 100)

            self.player_time_var.set(
                # format_duration reads 0 as "unknown" and prints "?", but
                # here 0 is a real position: the start of the video.
                f"{format_duration(pos) if pos >= 1 else '0:00'}"
                f" / {format_duration(dur)}")

        interval = self.POLL_PAUSED_MS if self.player_paused else self.POLL_PLAYING_MS
        self.player_update_id = self.root.after(interval, self._update_player_state)
