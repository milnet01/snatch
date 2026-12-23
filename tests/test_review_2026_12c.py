"""Small faults from the December 2026 code review (SNAT-0156)."""

import json
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from snatch import (downloader, player, quality, self_update, theme, utils,
                    version)
from snatch.downloader import DownloadJob, queue_row
from snatch.instance_lock import InstanceLock
from snatch.layouts.plain import fit_lines
from snatch.tabs import download as download_tab
from snatch.tabs.search import build_search_target

URL = "https://example.invalid/watch"


# ── Settings and the window ─────────────────────────────────────────

def test_settings_of_the_wrong_kind_fall_back(make_app):
    app = make_app(theme=[], layout={}, browser=None, speed_limit="fast",
                   preferred_resolution=1080, preferred_ext=["mp4"])
    assert app.theme_var.get() == "Dark"
    assert app.browser_var.get() == "none"
    assert app.speed_limit_var.get() == "Unlimited"
    assert (app.preferred_resolution, app.preferred_ext) == ("", "")


def test_a_missing_cookies_file_is_remembered(make_app, tmp_path):
    missing = str(tmp_path / "unplugged" / "cookies.txt")
    app = make_app(cookies_file=missing)
    app._save_config()
    with open(app.config_file, encoding="utf-8") as handle:
        assert json.load(handle)["cookies_file"] == missing
    assert app._get_cookie_args(app._cookie_state()) == []


@pytest.mark.parametrize("saved,kept", [
    ("400x300+-50+20", "400x300+-50+20"), ("400x300+20+-8", "400x300+20+-8"),
    ("400x300+-400+20", "400x300"), ("400x300+20+-200", "400x300")])
def test_a_window_partly_off_an_edge_keeps_its_place(make_app, saved, kept):
    assert make_app()._sanitize_geometry(saved) == kept


def test_fullscreen_is_not_saved_as_the_normal_size(make_app, monkeypatch):
    app = make_app()
    monkeypatch.setattr(app.root, "geometry", lambda *a: "1100x800+50+50")
    app._toggle_fullscreen()
    monkeypatch.setattr(app.root, "geometry", lambda *a: "1600x1200+0+0")
    app._save_config()
    with open(app.config_file, encoding="utf-8") as handle:
        assert json.load(handle)["window_geometry"] == "1100x800+50+50"


def test_a_new_layout_starts_outside_fullscreen(make_app):
    app = make_app(layout="classic")
    app._toggle_fullscreen()
    app.change_layout("one_step")
    assert not app._fullscreen
    assert app.fullscreen_btn.cget("text") == "Fullscreen"


def test_choosing_the_theme_or_layout_in_use_changes_nothing(make_app):
    app = make_app(layout="one_step", theme="Dark")
    frame = app.main_frame
    app._change_theme()
    app.change_layout("one_step")
    assert app.main_frame is frame


def test_an_open_menu_takes_the_themes_colours(make_app):
    app = make_app(layout="classic", theme="Dark")
    popdown = app.root.tk.call("ttk::combobox::PopdownWindow", app.theme_combo)
    assert app.root.tk.call(f"{popdown}.f.l", "cget", "-background") \
        == theme.THEMES["Dark"].BG_LIGHT


def test_a_link_typed_with_a_capital_works(make_app):
    app = make_app()
    app.url_var.set(" HTTPS://youtu.be/AbC")
    assert app.url_var.get() == " https://youtu.be/AbC"


def test_a_yt_dlp_update_runs_once_across_a_layout_change(make_app, monkeypatch):
    app = make_app(layout="classic")
    started = []
    monkeypatch.setattr(version.threading, "Thread",
                        lambda **kw: SimpleNamespace(
                            start=lambda: started.append(kw)))
    app.ytdlp_current_version = "2026.01.01"
    app.ytdlp_latest_version = "2026.02.02"
    app._do_update()
    app.change_layout("one_step")
    assert app.ytdlp_update_btn.cget("text") == "Updating..."
    app._do_update()
    assert len(started) == 1
    monkeypatch.setattr(version, "messagebox", MagicMock())
    app._update_failed("no")
    app._do_update()
    assert len(started) == 2


def test_refreshed_cookies_survive_a_layout_change(make_app):
    app = make_app(layout="classic")
    app.change_layout("one_step")
    app._refresh_cookies_done("firefox", "/new/cookies.txt")
    assert app.cookies_file_var.get() == "/new/cookies.txt"


def test_a_missing_save_folder_is_named(make_app, monkeypatch, tmp_path):
    box = MagicMock()
    monkeypatch.setattr(download_tab, "messagebox", box)
    app = make_app()
    app.last_download_path = ""
    app.save_path_var.set(str(tmp_path / "gone"))
    app._open_download_folder()
    assert "gone" in box.showwarning.call_args[0][1]


# ── Looking up and downloading ──────────────────────────────────────

def test_a_failed_lookup_stops_saying_loading(make_app, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    app = make_app(layout="classic")
    app.thumb_label.config(text="Loading...")
    app._fetch_error("no")
    assert app.thumb_label.cget("text") == "No thumbnail"


def test_the_download_is_over_before_its_success_box(make_app, monkeypatch):
    app = make_app()
    seen = []
    monkeypatch.setattr(downloader, "messagebox", SimpleNamespace(
        showinfo=lambda *a, **k: seen.append(app.is_downloading)))
    job = DownloadJob(URL, "/tmp", "best", app._download_options())
    app.active_jobs, app.is_downloading = [job], True
    app._download_complete(job)
    assert seen == [False]


def test_the_bar_leaves_busy_mode_when_the_next_video_starts(make_app):
    app = make_app()
    app._show_merge_progress()
    app._job_progress(DownloadJob(URL, "/tmp", "best",
                                  app._download_options()), 40.0)
    assert str(app.progress_bar.cget("mode")) == "determinate"
    assert app.progress_var.get() == 40.0


def test_a_download_that_cannot_start_fails_its_row(make_app, monkeypatch):
    app = make_app()

    def refuse(self):
        raise RuntimeError("can't start new thread")
    row = queue_row(URL, "x")
    app.download_queue = [row]
    monkeypatch.setattr(threading.Thread, "start", refuse)
    app._launch_job(DownloadJob(URL, "/tmp", "best", app._download_options(),
                                entry=row))
    assert row["status"] == "Failed" and not app.active_jobs


def test_a_folder_yt_dlp_would_misread_is_refused(
        make_app, monkeypatch, tmp_path):
    box = MagicMock()
    monkeypatch.setattr(downloader, "messagebox", box)
    folder = tmp_path / "a$HOME"
    folder.mkdir()
    app = make_app()
    app._spawn_worker = MagicMock()
    app.url_var.set(URL)
    app.save_path_var.set(str(folder))
    app._start_download("best")
    app._spawn_worker.assert_not_called()
    assert "system variable" in box.showerror.call_args[0][1]
    assert downloader.folder_fault(str(tmp_path)) is None


def test_a_playlist_may_not_hold_a_search(make_app, monkeypatch):
    monkeypatch.setattr(downloader, "messagebox", MagicMock())
    app = make_app()
    app._show_playlist([{"url": "ytsearchall:x", "title": "bad"},
                        {"url": URL, "title": "good"}], "p")
    app._playlist_select_all()
    app._download_playlist_selected()
    assert [row["title"] for row in app.download_queue] == ["good"]


def test_a_long_title_is_kept_whole_and_listed_short(make_app):
    app = make_app(layout="one_step")
    row = queue_row(URL, "t" * 80)
    assert row["title"] == "t" * 80
    assert app.layout.queue_row_text(row).startswith("t" * 60 + "…")


# ── A change of layout during a download ────────────────────────────

def _running(app, **state):
    job = DownloadJob(URL, "/tmp", "best", app._download_options())
    vars(job).update(state)
    app.active_jobs, app.is_downloading = [job], True
    return job


def test_a_new_layout_shows_how_far_the_download_is(make_app):
    app = make_app(layout="classic")
    _running(app, percent=45.0)
    app.change_layout("one_list")
    assert app.layout._progress.startswith("45%")


def test_a_new_layout_still_shows_the_joining(make_app):
    app = make_app(layout="classic")
    app._job_merging(_running(app))
    app.change_layout("one_step")
    assert str(app.progress_bar.cget("mode")) == "indeterminate"


def test_a_new_layout_keeps_open_folder(make_app):
    app = make_app(layout="classic")
    app.last_download_path = "/tmp"
    app.change_layout("one_step")
    assert app.open_folder_btn.winfo_manager()


# ── What fits, and what blinks ──────────────────────────────────────

def test_one_long_word_is_broken_over_the_lines():
    lines = fit_lines("あ" * 12 + " abc", 5, len, 3)
    assert lines == ["あ" * 5, "あ" * 5, "ああ…"]


def test_a_long_save_path_leaves_the_change_button(make_app):
    app = make_app(layout="one_list")
    app.root.deiconify()
    app.root.geometry("1000x750")
    app.save_path_var.set("/home/someone/" + "a long folder/" * 12)
    app.root.update()
    button = app.layout._change_folder
    assert button.winfo_ismapped() and button.winfo_width() > 20
    right = button.winfo_rootx() + button.winfo_width()
    assert right <= app.root.winfo_rootx() + app.root.winfo_width()


def test_the_update_button_fits_the_sidebar(make_app):
    app = make_app(layout="side_by_side")
    app.root.deiconify()
    app._show_app_update("10.20.30", None)
    app.root.update()
    assert app.app_update_btn.winfo_reqwidth() <= app.app_update_btn.winfo_width()


def test_the_lists_buttons_stay_put_while_it_downloads(make_app, monkeypatch):
    app = make_app(layout="one_list")
    app.download_queue = [queue_row(URL, "x"), queue_row(URL + "2", "y")]
    app.layout._draw_tools()
    button = app.layout._forget_all
    assert button.winfo_manager()
    monkeypatch.setattr(button, "pack_forget", MagicMock())
    app.layout._draw_tools()
    button.pack_forget.assert_not_called()


# ── The player ──────────────────────────────────────────────────────

def test_a_player_that_cannot_be_prepared_says_so(make_app, monkeypatch):
    def full(*a, **k):
        raise OSError("No space left on device")
    app = make_app()
    monkeypatch.setattr(player, "find_mpv", lambda: "/usr/bin/mpv")
    monkeypatch.setattr(player.tempfile, "mkstemp", full)
    app._play_in_mpv(URL)
    assert "No space left" in app.player_status_label.cget("text")
    assert app._mpv_socket_dir is None


def test_stopping_keeps_the_note_on_missing_controls(make_app, monkeypatch):
    app = make_app()
    monkeypatch.setattr(app, "_ipc_supported", lambda: False)
    app.player_time_var.set("transport controls unavailable")
    app._stop_player()
    assert app.player_time_var.get() == "transport controls unavailable"


# ── What is said about a fault ──────────────────────────────────────

def test_an_error_names_no_cookie_folder_and_is_bounded():
    said = downloader.shown_error(
        "WARNING: noise\nERROR: could not find firefox cookies database in "
        "'/home/someone/.mozilla/firefox'\n")
    assert said.startswith("ERROR: could not find firefox cookies")
    assert "someone" not in said and "noise" not in said
    assert len(downloader.shown_error("ERROR: " + "x" * 9000)) == 500
    kept = "ERROR: unable to open '/home/someone/film.mp4'"
    assert downloader.shown_error(kept) == kept


def test_an_unusable_folder_is_not_another_window(tmp_path):
    lock = InstanceLock(str(tmp_path / "gone" / "snatch.lock"))
    assert not lock.acquire() and lock.unusable
    first = InstanceLock(str(tmp_path / "snatch.lock"))
    second = InstanceLock(first.path)
    assert first.acquire() and not second.acquire() and not second.unusable
    first.release()


# ── The plain quality choices ───────────────────────────────────────

def _row(format_id="1", width=1920, height=1080):
    return {"format_id": format_id, "ext": "mp4", "vcodec": "avc1",
            "width": width, "height": height, "audio_only": False,
            "video_only": False, "resolution": f"{width}x{height}",
            "channels": 2, "size_bytes": 1}


def test_plays_anywhere_is_never_above_full_hd(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: "ffmpeg")
    assert quality.pick("anywhere", [_row(height=1440)]) == []
    assert quality.pick("anywhere", [_row(width=1080, height=1920)])
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    first = quality.job_args("anywhere")["format_spec"].split("/")[0]
    assert "height<=" in first and "avc1" in first


def test_an_id_that_is_a_word_to_yt_dlp_is_spelled_out(monkeypatch):
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: "ffmpeg")
    for name, start in (("mp4", "best*[format_id=mp4]/"), ("18", "18/")):
        spec = quality.job_args("best", [_row(name)])["format_spec"]
        assert spec.startswith(start)


# ── The search page, updates and pages ──────────────────────────────

@pytest.mark.parametrize("typed,page", [
    ("bob", "@bob"), ("@bob", "@bob"),
    ("https://www.youtube.com/@bob/videos", "@bob"),
    ("youtube.com/channel/UCabc", "channel/UCabc"), ("a b/c", "@a%20b/c")])
def test_the_channel_box_takes_a_link(typed, page):
    assert build_search_target("", typed, 10, "Relevance", "Any") \
        == f"https://www.youtube.com/{page}/videos"


def test_a_cut_signature_is_a_failed_download_not_a_forgery(monkeypatch):
    answer = MagicMock()
    answer.__enter__.return_value = SimpleNamespace(
        read=lambda n: b"short", headers={"Content-Length": "64"})
    monkeypatch.setattr(self_update, "_open_https", lambda *a, **k: answer)
    with pytest.raises(self_update.UpdateDownloadError, match="5 of 64"):
        self_update._fetch_small("https://x.invalid/s", 64)


def test_an_asset_with_an_odd_name_is_passed_over():
    release = {"tag_name": "v99.0.0", "assets": [{"name": ["x"]}]}
    assert self_update.find_offer(release, "1.0.0", "a") is None


def test_text_value():
    assert utils.text_value("a", "d") == "a"
    assert utils.text_value("a", "d", ("b",)) == "d"
    assert utils.text_value(None, "d") == "d"
