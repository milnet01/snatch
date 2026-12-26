"""Every layout serves the same logic, and what "One step at a time" adds.

These build the real window, so they need a display and skip without one.
"""

import ast
import json
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace

import pytest

import snatch
from snatch import logging_setup, quality
from snatch.downloader import DownloadJob, queue_row
from snatch.layouts.plain import PlainLayout, fit_lines, picture_link
from snatch.layouts.registry import DEFAULT_LAYOUT, LAYOUT_NAMES, LAYOUTS
from snatch.tabs import search as search_tab
from snatch.theme import THEMES, get_theme

URL = "https://example.invalid/watch"
FORMATS = [
    {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
     "filesize": 10, "audio_channels": 2, "resolution": "audio only"},
    {"format_id": "299", "ext": "mp4", "vcodec": "avc1.6", "acodec": "none",
     "width": 1920, "height": 1080, "filesize": 300},
]


@pytest.fixture(autouse=True)
def ffmpeg(monkeypatch):
    """Most of these ask for a joined or converted file, whatever this
    machine has."""
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: "ffmpeg")


# The layouts built on PlainLayout, which answer alike to what these ask.
PLAIN = sorted(name for name, layout in LAYOUTS.items()
               if issubclass(layout, PlainLayout))


@pytest.fixture(params=PLAIN)
def app(request, make_app):
    return ready(make_app(layout=request.param))


@pytest.fixture
def one_step(make_app):
    return ready(make_app(layout="one_step"))


@pytest.fixture
def side_by_side(make_app):
    return ready(make_app(layout="side_by_side"))


@pytest.fixture
def one_list(make_app):
    return ready(make_app(layout="one_list"))


def ready(app):
    """Record what would start a lookup or a download, and start neither."""
    app.fetches, app.started = [], []
    app._fetch_formats_thread = lambda *args: None
    app._spawn_worker = app.started.append
    return app


def find(app, url=URL, formats=FORMATS):
    """Look up `url` and hand the window what yt-dlp would have found."""
    app.url_var.set(url)
    app.fetch_formats()
    app._set_fetched_title("A film")
    app._update_format_list(app._parse_format_rows(formats), [])
    app.root.update()


def showing(widget):
    return widget.winfo_manager() != ""


def on_screen(widget):
    """Managed, and so is every frame around it."""
    while widget.winfo_class() != "Tk":
        if not showing(widget):
            return False
        widget = widget.master
    return True


def buttons(widget, text):
    found = ([widget] if widget.winfo_class() == "TButton"
             and widget.cget("text") == text else [])
    for child in widget.winfo_children():
        found += buttons(child, text)
    return found


# ── All layouts ─────────────────────────────────────────────────────


def _widgets_the_logic_uses():
    """Names the logic calls Tk methods on: self.NAME.config(...) and so on."""
    calls = {"config", "configure", "pack", "pack_forget", "place",
             "selection", "get_children", "insert", "start", "stop",
             "select", "focus_set", "place_forget", "winfo_id"}
    names = set()
    package = Path(snatch.__file__).parent
    logic = [package / f"{name}.py" for name in
             ("app", "downloader", "player", "version")]
    for path in logic + list((package / "tabs").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Attribute) and node.attr in calls
                    and isinstance(node.value, ast.Attribute)
                    and isinstance(node.value.value, ast.Name)
                    and node.value.value.id == "self"):
                names.add(node.value.attr)
    return names - {"root", "main_frame"}


@pytest.mark.parametrize("name", sorted(LAYOUTS))
def test_a_layout_makes_every_widget_the_logic_uses(make_app, name):
    needed = _widgets_the_logic_uses()
    assert {"format_tree", "progress_bar", "player_frame"} <= needed
    app = make_app(layout=name)
    assert app.layout_name == name
    assert [n for n in sorted(needed) if not hasattr(app, n)] == []


def test_an_unknown_layout_becomes_the_default_and_is_saved_so(make_app, tmp_path):
    app = make_app(layout="no-such-layout")
    assert app.layout_name == DEFAULT_LAYOUT == "one_step"
    app._save_config()
    saved = json.loads((tmp_path / "config.json").read_text())
    assert saved["layout"] == "one_step"


@pytest.mark.parametrize("name", sorted(LAYOUTS))
def test_the_four_pages_keep_their_order(make_app, name):
    app = make_app(layout=name, last_tab=2)
    assert app._current_tab_position() == 2
    assert app.notebook.select() == str(app.media_tab)
    assert list(app.notebook.tabs()) == [str(page) for page in (
        app.download_tab, app.search_tab, app.media_tab, app.history_tab)]


@pytest.mark.parametrize("name", sorted(LAYOUTS))
def test_a_playlist_shows_its_list_and_the_next_video_hides_it(make_app, name):
    app = make_app(layout=name)
    app._fetch_formats_thread = lambda *args: None
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL}], "Films")
    assert showing(app.playlist_frame)
    app.fetch_formats()
    assert not showing(app.playlist_frame)


# ── The plain layouts ──────────────────────────────────────────────


def test_the_choices_appear_only_once_a_video_is_found(app):
    layout = app.layout
    assert showing(layout._prompt) and not showing(layout._found)
    find(app)
    assert showing(layout._found) and not showing(layout._prompt)


def test_a_changed_link_puts_the_old_choices_away(app):
    """Otherwise Download would pair the old video's format with a new link."""
    find(app)
    lookups = app._fetch_generation
    app.url_var.set(URL + "2")
    assert not showing(app.layout._found)
    assert app._fetch_generation > lookups  # a late answer is dropped too


def test_download_uses_the_chosen_quality(app, tmp_path):
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.layout._chosen("sound")
    app.layout.download()
    job, = app.started
    assert job.url == URL and job.audio_only
    assert job.format_spec.startswith("140/")
    assert job.history_title == "A film"


def test_download_before_finding_looks_the_video_up(app):
    app.url_var.set(URL)
    app.layout.download()
    assert app.started == []
    assert "Finding" in app.layout._prompt.cget("text")


def test_a_row_of_the_full_list_replaces_the_plain_choice(app, tmp_path):
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.format_tree.selection_set(app.format_tree.get_children()[1])
    app.root.update()
    assert app.layout._plain_choice() is None
    app.layout.download()
    assert app.started[0].format_spec == "299+bestaudio"


def test_picking_a_plain_choice_again_unmarks_the_list(app):
    find(app)
    app.format_tree.selection_set(app.format_tree.get_children()[1])
    app.root.update()
    app.layout._chosen("anywhere")
    app.root.update()
    assert app.format_tree.selection() == ()
    assert app.layout._plain_choice() == "anywhere"


# Only One step has a row for "anywhere"; the others show the nearest height.
@pytest.mark.parametrize("name,shown", [
    ("one_step", "anywhere"), ("side_by_side", "1080p"), ("one_list", "1080p")])
def test_a_saved_format_does_not_override_the_saved_quality(make_app, name,
                                                            shown):
    app = make_app(layout=name, quality="anywhere",
                   preferred_resolution="1920x1080",
                   preferred_ext="mp4")
    app._fetch_formats_thread = lambda *args: None
    find(app)
    assert app.layout._plain_choice() == shown and app.quality == "anywhere"


def test_a_choice_not_on_offer_cannot_be_picked_but_is_remembered(one_step):
    app = one_step
    app.quality = "anywhere"
    find(app, formats=FORMATS[:1])
    rows = app.layout._rows
    assert not rows["anywhere"].available and rows["sound"].available
    assert app.layout._plain_choice() == "sound"
    rows["anywhere"]._clicked(None)
    assert app.layout._plain_choice() == "sound"
    assert app.quality == "anywhere"


def test_the_queue_keeps_each_videos_title_and_quality(one_step, tmp_path):
    app = one_step
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.layout._chosen("sound")
    app.layout.add_to_queue()
    row, = app.queue_tree.get_children()
    assert app.queue_tree.set(row, "url") == "A film, sound only"
    assert app.layout._queue_btn.cget("text") == "1 waiting. Show queue"
    saved = json.loads((tmp_path / "queue.json").read_text())
    assert saved == [{"url": URL, "title": "A film", "choice": "sound"}]
    app._process_queue()
    assert app.started[0].audio_only
    assert app.started[0].history_format == "mp3"


def test_download_on_a_playlist_starts_the_marked_videos(app, tmp_path):
    app.save_path_var.set(str(tmp_path))
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"},
                        {"title": "two", "url": URL + "2"}], "Films")
    app.playlist_tree.set("1", "select", "[ ]")
    app.layout.download()
    assert [job.url for job in app.started] == [URL + "2"]


@pytest.mark.parametrize("name", ["one_step", "side_by_side"])
def test_the_bar_and_cancel_show_only_while_downloading(
        make_app, name, tmp_path):
    app = ready(make_app(layout=name))
    app.save_path_var.set(str(tmp_path))
    find(app)
    assert not showing(app.layout._running)
    app.layout.download()
    app._job_progress(app.started[0], 62.0)
    assert showing(app.layout._running)
    assert app.status_var.get() == "Downloading A film"
    assert app.layout._progress_text.cget("text") == "62%"
    app.theme_var.set("Nord")
    app._change_theme()
    assert showing(app.layout._running)
    app.cancel_download()
    assert not showing(app.layout._running)


def test_looking_up_a_video_leaves_a_running_downloads_bar_alone(app, tmp_path):
    app.PROGRESS_THROTTLE_SEC = 0
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.layout.download()
    app._job_progress(app.started[0], 62.0)
    find(app, URL + "2")
    assert app.progress_var.get() == 62.0
    assert str(app.progress_bar.cget("mode")) == "determinate"


def test_fullscreen_leaves_only_the_player_and_escape_brings_all_back(one_step):
    app = one_step
    layout = app.layout
    others = (layout._header, layout._footer, layout._disclaimer,
              *layout._beside_player)
    # Named here too: the layout's own list could miss one.
    named = (app.search_entry, app.search_channel_entry, app.search_tree)
    app.root.deiconify()
    app._toggle_fullscreen()
    app.root.update()
    assert not any(showing(w) for w in others)
    assert not any(on_screen(w) for w in named)
    assert on_screen(app.player_frame)
    app.root.focus_force()
    app.root.event_generate("<Escape>")
    app.root.update()
    assert all(showing(w) for w in others)
    assert all(on_screen(w) for w in named)


def test_a_playlist_hides_the_picture_and_a_video_brings_it_back(app):
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"}], "Films")
    assert not showing(app.layout._picture)
    find(app, URL + "2")
    assert showing(app.layout._picture)


def test_a_search_result_shows_its_title_details_and_later_its_date(app):
    app.layout._load_pictures = lambda: None
    app.layout._results_width = 600  # a hidden window has no real width
    app._display_search_results([{"title": "Spring", "duration": 465,
                                  "channel": "Blender", "view_count": 5}])
    assert app.search_tree.item("1", "text") == "Spring\n7:45, 5 views, Blender"
    app.search_tree.set("1", "uploaded", "2019-04-04")
    app.layout.result_dated("1")
    assert "2019-04-04" in app.search_tree.item("1", "text")


def test_add_to_queue_from_search_uses_the_last_quality(app):
    app.layout._load_pictures = lambda: None
    app.quality = "anywhere"
    app._display_search_results([{"title": "Spring", "url": URL}])
    app.search_tree.selection_set("1")
    add, = buttons(app.search_tab, "Add to queue")
    add.invoke()
    row, = app.download_queue
    assert (row["title"], row["choice"]) == ("Spring", "anywhere")


# ── Found by the cold review of SNAT-0133 ───────────────────────────


def test_download_on_a_playlist_leaves_other_waiting_videos_alone(app, tmp_path):
    """A restored queue never starts by itself; nor does a failed row."""
    app.save_path_var.set(str(tmp_path))
    app.queue_at_once_var.set("3")
    app.download_queue = [queue_row(URL + "old", "old"),
                          dict(queue_row(URL + "bad", "bad"), status="Failed")]
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"}], "Films")
    app.layout.download()
    assert [job.url for job in app.started] == [URL + "1"]
    app._download_complete(app.started[0])
    app._fill_queue_slots()
    assert len(app.started) == 1 and not app.is_processing_queue
    assert [e["status"] for e in app.download_queue] == [
        "Pending", "Failed", "Done"]
    app._process_queue()
    assert {job.url for job in app.started[1:]} == {URL + "old", URL + "bad"}


def test_a_theme_change_drops_a_running_lookup(app):
    """Its answer would otherwise be shown for whatever link is there then."""
    app.url_var.set(URL)
    app.fetch_formats()
    lookup = app._fetch_generation
    app.theme_var.set("Nord")
    app._change_theme()
    assert app._fetch_generation > lookup
    assert app.status_var.get() == "Ready"


def test_a_changed_link_forgets_the_playlist(app, tmp_path):
    app.save_path_var.set(str(tmp_path))
    app.url_var.set(URL)
    app.fetch_formats()
    app._show_playlist([{"title": "one", "url": URL + "1"}], "Films")
    app.url_var.set(URL + "2")
    app.layout.download()  # what Ctrl+D does
    assert app.started == [] and app.download_queue == []


def test_a_link_with_nothing_to_download_says_so(app):
    find(app, formats=[])
    assert not showing(app.layout._found)
    assert "Nothing to download" in app.layout._prompt.cget("text")
    assert "found." not in app.status_var.get().lower().replace(
        "nothing to download was found.", "")


def test_a_download_takes_the_bar_from_a_running_lookup(app, tmp_path):
    app.save_path_var.set(str(tmp_path))
    app.url_var.set(URL)
    app.fetch_formats()
    assert str(app.progress_bar.cget("mode")) == "indeterminate"
    app._launch_job(DownloadJob(URL + "2", str(tmp_path), "best", {}))
    assert str(app.progress_bar.cget("mode")) == "determinate"


def test_a_second_search_does_not_point_at_the_first_ones_pictures(app):
    app.layout._load_pictures = lambda: None
    old = tk.PhotoImage(master=app.root, width=5, height=5)
    app._display_search_results([{"title": "a"}])
    app.layout._result_images["1"] = old
    app._display_search_results([{"title": "b"}])
    assert tuple(app.search_tree.item("1", "image")) == (
        str(app.layout._no_picture),)


def test_a_playlist_gets_its_picture_after_the_videos(app, monkeypatch):
    """A search names no picture for a playlist, so its page is asked."""
    Image = pytest.importorskip("PIL.Image")
    link = "https://i.example/%s"
    video = {"title": "v", "url": URL, "thumbnails": [{"url": link % "video"}]}
    playlist = {"title": "p", "ie_key": "YoutubeTab",
                "url": "https://www.youtube.com/playlist?list=PL1"}
    asked, fetched = [], []

    def run(cmd, **kwargs):
        asked.append(cmd[-1])
        return subprocess.CompletedProcess(cmd, 0, json.dumps(
            {"thumbnails": [{"url": link % "playlist", "width": 336}]}), "")

    def fetch(url):
        fetched.append(url)
        return Image.new("RGB", (336, 188))

    monkeypatch.setattr(search_tab.subprocess, "run", run)
    app._fetch_thumbnail = fetch
    layout = app.layout
    started = []
    monkeypatch.setattr(threading, "Thread", lambda target, args, daemon:
                        started.append(args) or SimpleNamespace(start=lambda: None))
    app._display_search_results([playlist, video])
    layout._pictures_thread(*started[-1])
    layout._pictures_thread(*started[-1])  # drawn again: not asked again

    assert fetched[:2] == [link % "video", link % "playlist"]
    assert asked == [playlist["url"]]
    app.root.update()
    assert set(layout._result_images) == {"1", "2"}


def test_without_ffmpeg_sound_only_says_what_is_missing(one_step, monkeypatch):
    app = one_step
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    find(app)
    row = app.layout._rows["sound"]
    assert not row.available and "ffmpeg" in row._text.cget("text")


@pytest.mark.parametrize("saved", [None, "", "/no/such/file"])
def test_turning_the_cookies_file_off_lasts(make_app, tmp_path, saved):
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("made up")
    config = {} if saved is None else {"cookies_file": saved}
    app = make_app(**config)
    assert app.cookies_file_var.get() == (
        str(cookies) if saved is None else saved)


def test_a_chosen_cookies_file_is_remembered(make_app, tmp_path):
    chosen = tmp_path / "mine.txt"
    chosen.write_text("made up")
    app = make_app()
    app.cookies_file_var.set(str(chosen))
    app._save_config()
    saved = json.loads((tmp_path / "config.json").read_text())
    assert saved["cookies_file"] == str(chosen)
    assert make_app(**saved).cookies_file_var.get() == str(chosen)


# ── Side by side ─────────────────────────────────────────────────────

HEIGHTS = FORMATS + [
    {"format_id": "136", "ext": "mp4", "vcodec": "avc1.4", "acodec": "none",
     "width": 1280, "height": 720, "filesize": 150},
    {"format_id": "401", "ext": "mp4", "vcodec": "av01.0", "acodec": "none",
     "width": 3840, "height": 2160, "filesize": 900}]


def lines(app):
    tree = app.layout._quality_tree
    return [(iid, *tree.item(iid, "values")) for iid in tree.get_children()]


def test_it_lists_one_line_for_each_height(side_by_side):
    app = side_by_side
    find(app, formats=HEIGHTS)
    assert [line[0] for line in lines(app)] == ["2160p", "1080p", "720p"]
    assert lines(app)[1][1:3] == ("1080p (Full HD)", "mp4")


@pytest.mark.parametrize("quality_, shown", [
    ("best", "2160p"), ("anywhere", "1080p"), ("720p", "720p"),
    ("1440p", "1080p"), ("240p", "720p"), ("sound", "sound")])
def test_the_remembered_quality_is_marked_and_not_rewritten(
        side_by_side, quality_, shown):
    app = side_by_side
    app.quality = quality_
    find(app, formats=HEIGHTS)
    assert app.layout._quality_tree.selection() == (shown,)
    assert app.quality == quality_


def test_clicking_a_height_is_remembered_and_downloads_it(side_by_side, tmp_path):
    app = side_by_side
    app.save_path_var.set(str(tmp_path))
    find(app, formats=HEIGHTS)
    app.layout._quality_tree.selection_set("720p")
    app.root.update()
    assert app.quality == "720p"
    assert app.download_btn.cget("text") == "Download 720p"
    app.layout.download()
    assert app.started[0].format_spec.startswith("136+140/")
    assert app.started[0].history_format == "720p"


def test_the_sound_and_all_formats_groups(side_by_side, tmp_path):
    app = side_by_side
    app.save_path_var.set(str(tmp_path))
    find(app, formats=HEIGHTS)
    app.layout._pick_group("sound")
    app.root.update()
    assert app.quality == "sound" and [x[0] for x in lines(app)] == ["sound"]
    app.layout._pick_group("video")
    app.root.update()
    assert app.quality == "best" and app.layout._choice.get() == "2160p"
    app.layout._pick_group("all")
    app.root.update()
    assert showing(app.layout._formats_box)
    assert app.layout._plain_choice() is None


def test_a_file_of_unknown_size_can_still_be_downloaded(side_by_side):
    """A direct link: no codecs, no size."""
    app = side_by_side
    find(app, formats=[{"format_id": "mp4", "ext": "mp4", "vcodec": None,
                        "resolution": None}])
    assert [line[0] for line in lines(app)] == ["best"]
    assert app.layout._plain_choice() == "best"


def test_the_downloads_list_words_each_row(side_by_side):
    app = side_by_side
    app.queue_tree.winfo_width = lambda: 400  # a hidden window has no width
    app.download_queue = [queue_row(URL, "Sintel", "720p"),
                          queue_row(URL + "2", "Spring")]
    app._refresh_queue_tree()
    rows = app.queue_tree.get_children()
    assert [app.queue_tree.item(r, "text") for r in rows] == [
        "Sintel\n720p, waiting", "Spring\nWaiting"]
    app._set_row_status(app.download_queue[0], "42%")
    assert app.queue_tree.item(rows[0], "text") == "Sintel\n720p, 42%"


def test_a_nightly_version_fits_the_side_column_on_one_line(side_by_side):
    app = side_by_side
    app.version_var.set("Ready")
    app.root.deiconify()
    app.root.update()
    label = app.layout._version_label
    one_line = label.winfo_reqheight()
    app.version_var.set("v2026.12.22.232701")
    app.root.update()
    assert label.winfo_reqheight() == one_line
    assert label.winfo_width() >= label.winfo_reqwidth()


def test_fullscreen_hides_the_side_columns(side_by_side):
    app = side_by_side
    app._toggle_fullscreen()
    assert not any(showing(w) for w in app.layout._around_player)
    app._toggle_fullscreen()
    assert len(app.layout._around_player) == 8
    assert all(showing(w) for w in app.layout._around_player)


# ── Settings ────────────────────────────────────────────────────────


def test_settings_change_the_apps_own_values_and_done_saves(app, tmp_path):
    app.open_settings()
    window = app._settings_window
    menus = {str(c.cget("values")[0]): c for c in _combos(window)}
    speed = menus["None"]
    speed.current(1)
    speed.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert app.speed_limit_var.get() == "1M"
    window.done_btn.invoke()
    assert app._settings_window is None
    assert json.loads((tmp_path / "config.json").read_text())["speed_limit"] == "1M"


def _combos(widget):
    found = [widget] if widget.winfo_class() == "TCombobox" else []
    for child in widget.winfo_children():
        found += _combos(child)
    return found


def test_settings_opens_once_and_outlives_a_theme_change(app):
    app.open_settings()
    window = app._settings_window
    app.open_settings()
    assert app._settings_window is window
    app.theme_var.set("Nord")
    app._change_theme()
    app.root.update()
    assert app._settings_window is window and window.winfo_exists()
    assert window.theme_combo.get() == "Nord"


@pytest.mark.parametrize("place", ["classic", "one_list", "side_by_side",
                                   "settings"])
def test_a_choice_in_any_theme_menu_changes_the_theme(make_app, place):
    app = make_app(layout="one_step" if place == "settings" else place)
    if place == "settings":
        app.open_settings()
    menu, = [combo for combo in _combos(app.root)
             if "Nord" in combo.cget("values")]
    menu.set("Nord")
    menu.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert get_theme() is THEMES["Nord"]


def test_settings_follows_the_ytdlp_button(app):
    app.open_settings()
    app._set_ytdlp_button("Update to 2026.12.31", "normal")
    button = app._settings_window._ytdlp_btn
    assert button.cget("text") == "Update to 2026.12.31"
    assert str(button.cget("state")) == "normal"


def test_choosing_a_browser_drops_the_cookies_file(app):
    app.cookies_file_var.set("/somewhere/cookies.txt")
    app.open_settings()
    window = app._settings_window
    assert window._cookies_file.cget("text") == "cookies.txt"
    window._browser.current(1)
    window._browser.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert app.browser_var.get() == "firefox"
    assert window._cookies_file.cget("text") == "None chosen"


@pytest.fixture
def no_log_after():
    yield
    logging_setup.stop_logging()


def test_the_log_is_turned_on_and_off_from_settings(app, tmp_path, no_log_after):
    saved = tmp_path / "config.json"
    app.open_settings()
    box = app._settings_window._log_box
    box.invoke()
    assert logging_setup.is_logging()
    assert json.loads(saved.read_text())["keep_log"] == 1
    logging_setup.get_logger("snatch.probe").info("a step")
    assert "a step" in (tmp_path / "snatch.log").read_text()
    box.invoke()
    assert not logging_setup.is_logging()
    assert json.loads(saved.read_text())["keep_log"] == 0


def test_a_log_that_cannot_be_written_says_so_and_stays_off(app, tmp_path):
    app.data_dir = str(tmp_path / "missing")
    app.open_settings()
    app._settings_window._log_box.invoke()
    assert app.said[-1][0] == "showerror"
    assert app.log_var.get() == 0 and app.keep_log == 0


def test_a_log_asked_for_by_the_environment_is_not_saved(
        make_app, tmp_path, monkeypatch, no_log_after):
    monkeypatch.setenv(logging_setup.LOG_ENV, "1")
    logging_setup.configure_logging(str(tmp_path))
    app = make_app()
    assert app.log_var.get() == 1
    app._save_config()
    assert json.loads((tmp_path / "config.json").read_text())["keep_log"] == 0


# ── Helpers, no display needed ──────────────────────────────────────


@pytest.mark.parametrize("text,lines", [
    ("short", ["short"]),
    ("one two three", ["one two", "three"]),
    ("one two three four", ["one two", "three…"]),
    ("extraordinarily", ["extraord", "inarily"]),
    ("extraordinarilyextra", ["extraord", "inarily…"]),
    ("", []),
])
def test_fit_lines(text, lines):
    assert fit_lines(text, 8, len, 2) == lines


def test_picture_link_is_the_smallest_big_enough_https_one():
    def picture(width, scheme="https"):
        return {"url": f"{scheme}://i.example/{width}", "width": width}
    entry = {"thumbnails": [picture(720), picture(360), picture(200, "http"),
                            picture(40), None]}
    assert picture_link(entry) == "https://i.example/360"
    assert picture_link({"thumbnails": [picture(40)]}).endswith("/40")
    assert picture_link({"thumbnails": None}) == ""


def test_an_unknown_saved_quality_is_ignored():
    from snatch.downloader import parse_saved_queue
    rows = parse_saved_queue(
        [{"url": URL, "title": "t", "choice": ["x"]},
         {"url": URL, "title": "t", "choice": "sound"}], lambda url: True)
    assert [row.get("choice") for row in rows] == [None, "sound"]


def test_choosing_a_layout_rebuilds_the_window_and_is_saved(one_step, tmp_path):
    app = one_step
    app.open_settings()
    window = app._settings_window
    window.layout_combo.current(list(LAYOUTS).index("side_by_side"))
    window.layout_combo.event_generate("<<ComboboxSelected>>")
    app.root.update()
    assert isinstance(app.layout, LAYOUTS["side_by_side"])
    assert window.winfo_exists() and window.layout_combo.get() == "Side by side"
    saved = json.loads((tmp_path / "config.json").read_text())
    assert saved["layout"] == "side_by_side"


def test_settings_names_every_layout():
    assert list(LAYOUT_NAMES) == list(LAYOUTS)


def test_two_menus_over_one_setting_agree(side_by_side):
    """Speed limit is in Settings and beside the downloads."""
    app = side_by_side
    app.open_settings()
    app.speed_limit_var.set("5M")
    shown = [c.get() for c in _combos(app.root) if c.cget("values")[0] == "None"]
    assert shown == ["5 MB/s", "5 MB/s"]


# ── Found by the cold review of SNAT-0134 ───────────────────────────


def test_a_closed_settings_window_leaves_no_menu_behind(side_by_side):
    app = side_by_side
    before = len(app.speed_limit_var.trace_info())
    app.open_settings()
    app._settings_window.destroy()
    assert len(app.speed_limit_var.trace_info()) == before


def test_looking_at_another_group_keeps_the_remembered_height(side_by_side):
    app = side_by_side
    app.quality = "480p"
    find(app, formats=HEIGHTS)
    for group in ("sound", "video", "all", "video"):
        app.layout._pick_group(group)
        app.root.update()
    assert app.quality == "480p"
    assert app.layout._plain_choice() == "720p"


@pytest.mark.parametrize("remembered,shown", [
    ("1440p", "1080p"), ("360p", "480p"), ("720p", "720p"), ("best", "best")])
def test_a_playlist_goes_by_the_nearest_height(side_by_side, remembered, shown):
    app = side_by_side
    app.quality = remembered
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"}], "Films")
    assert app.layout._plain_choice() == shown


@pytest.mark.parametrize("remembered,shown", [
    ("720p", "anywhere"), ("2160p", "best"), ("sound", "sound")])
def test_one_step_shows_and_queues_the_same_choice(one_step, remembered, shown):
    """A height is remembered from Side by side; this layout has none."""
    app = one_step
    app.quality = remembered
    find(app, formats=HEIGHTS)
    assert app.layout._plain_choice() == shown
    assert app.layout.search_choice() == shown


def test_a_missing_ffmpeg_is_named_where_it_costs_a_choice(app, monkeypatch):
    find(app, formats=HEIGHTS)
    assert app.status_var.get() == "Video found."
    monkeypatch.setattr(quality, "find_ffmpeg", lambda: None)
    find(app, URL + "2", formats=HEIGHTS)
    assert "ffmpeg" in app.status_var.get()


def test_add_to_queue_with_no_format_picked_says_so(app):
    find(app)
    app.layout._set_choice("list")
    app.layout.add_to_queue()
    assert not app.download_queue
    assert app.said[-1] == ("showwarning", "Add to queue",
                            "Please select a format first")


def test_add_to_queue_keeps_the_picked_sound_only_format(app):
    find(app)
    item = next(i for i in app.format_tree.get_children()
                if app.format_tree.set(i, "format_id") == "140")
    app.format_tree.selection_set(item)
    app.layout._set_choice("list")
    app.layout.add_to_queue()
    row, = app.download_queue
    assert row["picked"]["format_spec"] == "140"
    assert "audio only m4a" in app.layout.queue_row_text(row)


def test_add_to_queue_on_a_new_link_does_not_keep_the_last_choice(app):
    find(app, formats=FORMATS[:1])  # sound only
    app.url_var.set(URL + "2")
    app.layout.add_to_queue()
    assert app.download_queue[0]["choice"] == app.layout.search_choice()


def test_add_to_queue_on_a_playlist_takes_only_the_marked(app):
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"},
                        {"title": "two", "url": URL + "2"}], "Films")
    app.playlist_tree.set("1", "select", "[ ]")
    app.layout.add_to_queue()
    assert [row["url"] for row in app.download_queue] == [URL + "2"]


@pytest.mark.parametrize("name", sorted(LAYOUT_NAMES))
def test_the_download_keys_leave_the_link_alone(make_app, name, monkeypatch):
    done = []
    monkeypatch.setattr(LAYOUTS[name], "download",
                        lambda self: done.append("download"))
    monkeypatch.setattr("snatch.app.SnatchApp.fetch_formats",
                        lambda self: done.append("look up"))
    app = ready(make_app(layout=name))
    app.root.deiconify()  # keys reach only a window that is on screen
    app.root.wait_visibility(app.url_entry)
    app.url_var.set(URL)
    app.url_entry.focus_force()
    app.url_entry.selection_range(0, "end")
    app.root.update()
    app.url_entry.event_generate("<Control-d>")
    app.url_entry.event_generate("<Control-Return>")
    app.root.update()
    assert app.url_var.get() == URL
    assert done == ["download", "look up"]


def test_a_change_of_theme_frees_the_search(app):
    app.is_searching = True
    generation = getattr(app, "_search_generation", 0)
    app.theme_var.set("Nord")
    app._change_theme()
    assert not app.is_searching
    assert app._stale_search(generation)


def test_classics_status_line_wraps(make_app):
    app = ready(make_app(layout="classic"))
    app.root.deiconify()
    app.root.geometry("1200x900")
    app.root.wait_visibility(app.status_label)
    app.status_var.set("No video formats came back, so only audio is listed. " * 4)
    app.root.update()
    assert app.status_label.winfo_reqwidth() <= app.status_label.winfo_width()


def test_enter_in_channel_uses_the_words_in_the_one_box(one_list, monkeypatch):
    asked = []
    monkeypatch.setattr(one_list, "_perform_search",
                        lambda: asked.append(one_list.search_var.get()))
    one_list.url_var.set("piano")
    one_list.layout._search_channel(None)
    one_list.url_var.set(URL)
    one_list.layout._search_channel(None)
    assert asked == ["piano", "piano"]


# ── One box, one list ────────────────────────────────────────────────


def listed(app):
    """(title, detail, [buttons]) for each video in the list."""
    app.layout._draw_list()
    rows = []
    for row in app.layout._list.winfo_children():
        words = next(w for w in row.winfo_children()
                     if w.winfo_class() == "TFrame")
        texts = [label.cget("text") for label in words.winfo_children()]
        buttons = [w.cget("text") for w in row.winfo_children()
                   if w.winfo_class() == "TButton"]
        rows.append((*texts, buttons[::-1]))
    return rows


def press(app, title, text):
    at = [row[0] for row in listed(app)].index(title)
    row = app.layout._list.winfo_children()[at]
    next(w for w in row.winfo_children()
         if w.winfo_class() == "TButton" and w.cget("text") == text).invoke()


def test_the_one_box_takes_a_link_or_a_search(one_list):
    app = one_list
    asked = []
    app.fetch_formats = lambda: asked.append("link")
    app._perform_search = lambda: asked.append(app.search_var.get())
    for text, page in ((URL, 0), ("spring blender", 1),
                       ("AC/DC", 1), ("example.com/watch", 0)):
        app.url_var.set(text)
        app.layout._go()
        assert app._current_tab_position() == page
    assert asked == ["link", "spring blender", "AC/DC", "link"]
    assert app.url_entry is app.search_entry


def test_the_filters_give_way_to_a_button_back(one_list):
    app = one_list
    assert showing(app.layout._filters) and not showing(app.layout._back)
    app._select_tab_at(1)
    app.root.update()
    assert showing(app.layout._back) and not showing(app.layout._filters)


def test_the_list_follows_the_queue_and_history_by_itself(one_list, tmp_path):
    app = one_list
    app._queue_video(URL, "Sintel", "best")
    app.root.update()
    assert len(app.layout._rows) == 1 and showing(app.layout._start_all)
    app._add_history_entry("Spring", URL, "mp4", str(tmp_path))
    app.root.update()
    assert len(app.layout._rows) == 2
    app._select_tab_at(1)
    app.root.update()
    assert not showing(app.layout._start_all)


def test_waiting_and_finished_videos_are_one_list(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.download_queue = [
        queue_row(URL, "Sintel", "720p"),
        dict(queue_row(URL + "2", "Spring"), status="Failed",
             reason="ERROR: The disk is full"),
        dict(queue_row(URL + "3", "Done already"), status="Done")]
    app._add_history_entry("Big Buck Bunny", URL, "1080p mp4", str(tmp_path))
    waiting = [("Sintel", "Waiting, 720p", ["Start now", "Remove"]),
               ("Spring", "Stopped: The disk is full", ["Try again", "Remove"])]
    rows = listed(app)
    assert rows[:2] == waiting
    assert rows[2][0] == "Big Buck Bunny" and len(rows) == 3
    assert rows[2][1].endswith(", 1080p mp4")
    app.layout._pick("Not finished")
    assert listed(app) == waiting
    app.layout._pick("Finished")
    assert [row[0] for row in listed(app)] == ["Big Buck Bunny"]


def test_a_finished_video_names_its_quality_in_words(one_list, tmp_path):
    app = one_list
    app._add_history_entry("Spring", URL, "best", str(tmp_path))
    assert listed(app)[0][1].endswith(", Best quality")
    row = app.history_tree.get_children()[0]
    assert app.history_tree.set(row, "format") == "Best quality"


def test_one_video_starts_alone_and_can_be_removed(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.download_queue = [queue_row(URL, "one"), queue_row(URL + "2", "two")]
    press(app, "two", "Start now")
    job, = app.started
    assert job.url == URL + "2"
    app._job_progress(job, 40.0)
    assert listed(app) == [("one", "Waiting", ["Remove"]),
                           ("two", "Downloading, 40%", ["Cancel"])]
    app._job_merging(job)
    assert listed(app)[1][1] == "Joining picture and sound"
    press(app, "one", "Remove")
    assert [e["title"] for e in app.download_queue] == ["two"]
    saved = json.loads((tmp_path / "queue.json").read_text())
    assert "one" not in str(saved)


def test_all_waiting_leaves_the_stopped_ones_alone(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.download_queue = [queue_row(URL, "one"),
                          dict(queue_row(URL + "2", "two"), status="Failed")]
    app.layout._draw_list()
    assert app.layout._start_all.cget("text") == "Download the one waiting"
    app.layout._forget_all.invoke()
    assert [e["title"] for e in app.download_queue] == ["two"]
    app.download_queue.append(queue_row(URL + "3", "three"))
    app.layout._start_all.invoke()
    assert [job.url for job in app.started] == [URL + "3"]


def test_a_download_moves_from_the_box_into_the_list(one_list, tmp_path):
    """Also when it stops, so that it can be tried again."""
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.quality = "1080p"
    app.download_queue = [queue_row(URL + "old", "old")]
    app.queue_at_once_var.set("3")
    find(app, formats=HEIGHTS)
    app.layout.download()
    assert app.url_var.get() == "" and showing(app.layout._prompt)
    job, = app.started  # and not the video already waiting
    assert job.format_spec.startswith("299+140/")
    assert job.history_format == "1080p"
    job.eta = "00:40"
    app._job_progress(job, 62.0)
    assert listed(app)[1] == ("A film", "Downloading, 62%, about 40 s left",
                              ["Cancel"])
    press(app, "A film", "Cancel")
    assert listed(app)[1:] == [("A film", "Stopped before it finished",
                            ["Try again", "Remove"])]
    assert "formats" not in (tmp_path / "queue.json").read_text()


def test_a_format_from_the_full_list_is_listed_while_it_runs(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.format_tree.selection_set(app.format_tree.get_children()[0])
    app.root.update()
    app.layout.download()
    job, = app.started
    app._job_progress(job, 62.0)
    assert listed(app)[0][1] == "Downloading, 62%"
    app._job_merging(job)
    assert listed(app)[0][1] == "Joining picture and sound"


def test_a_long_history_is_shown_in_parts(one_list):
    app = one_list
    app._history_cache = [{"title": f"film {i}"} for i in range(50)]
    assert len(listed(app)) == 40 and showing(app.layout._older)
    app.layout._show_older()
    assert len(listed(app)) == 50 and not showing(app.layout._older)


def test_progress_rewords_a_row_and_does_not_make_it_again(one_list, tmp_path):
    """Remaking the list at every update would lose a click on it."""
    app = one_list
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.layout.download()
    app.layout._draw_list()
    before = list(app.layout._rows.values())
    app._job_progress(app.started[0], 62.0)
    app.layout._draw_list()
    assert list(app.layout._rows.values()) == before
    assert "62%" in listed(app)[0][1]


def test_the_chips_offer_the_main_sizes(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.quality = "anywhere"
    find(app, formats=HEIGHTS)
    chips = app.layout._chips
    assert list(chips) == ["2160p", "1080p", "720p", "sound", "more"]
    assert app.layout._plain_choice() == "1080p" and app.quality == "anywhere"
    app.layout._chip_clicked("720p")
    assert app.quality == "720p"
    app.layout._chip_clicked("more")
    assert showing(app.layout._all_formats)
    assert app.layout._plain_choice() == "720p"
    app.layout.download()
    assert app.started[0].format_spec.startswith("136+140/")


def test_whats_inside_opens_that_file(one_list, monkeypatch):
    app = one_list
    seen = []
    app.analyze_media_file = lambda: seen.append(app.media_file_var.get())
    app._history_cache = [{"title": "film", "path": "/made/up.mp4"},
                          {"title": "old", "path": "/made/folder"},
                          {"title": "older"}]
    assert [row[2] for row in listed(app)[1:]] == [
        ["Open file", "Open folder"], []]
    press(app, "film", "What's inside")
    assert seen == ["/made/up.mp4"] and app._current_tab_position() == 2


def test_fullscreen_from_one_list_and_back(one_list):
    app = one_list
    layout = app.layout
    others = (*layout._around_player, layout._search_side)
    # Named here too: the layout's own list could miss one.
    named = (app.search_channel_entry, app.search_tree)
    app._toggle_fullscreen()
    assert not any(showing(w) for w in others)
    assert not any(on_screen(w) for w in named)
    app._toggle_fullscreen()
    assert all(showing(w) for w in others)
    assert all(on_screen(w) for w in named)
    assert layout._search_side.pack_info()["side"] == "right"


# ── Found by the cold review of SNAT-0135 ───────────────────────────


def test_a_stopped_video_can_be_tried_again_once_the_queue_ends(
        one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.QUEUE_NEXT_ITEM_DELAY_MS = 5
    app.download_queue = [queue_row(URL, "one")]
    app._process_queue()
    app._download_failed(app.started[0], "The disk is full")
    app.root.update()  # drawn once while the queue still counts as busy
    app.root.after(60, app.root.quit)
    app.root.mainloop()
    app.root.update()
    row, = app.layout._rows.values()
    assert "Try again" in [w.cget("text") for w in row.winfo_children()
                           if w.winfo_class() == "TButton"]


@pytest.mark.parametrize("remembered,shown", [
    ("2160p", "best"), ("1080p", "1080p"), ("480p", "720p")])
def test_a_playlist_in_one_list_keeps_the_size(one_list, remembered, shown):
    app = one_list
    app.quality = remembered
    app.url_var.set(URL)
    app._show_playlist([{"title": "one", "url": URL + "1"}], "Films")
    assert app.layout._plain_choice() == shown


def test_the_remembered_size_has_a_chip_when_the_video_has_it(one_list):
    app = one_list
    app.quality = "480p"
    small = dict(HEIGHTS[-2], format_id="135", width=854, height=480)
    find(app, formats=HEIGHTS + [small])
    assert "480p" in app.layout._chips
    assert app.layout._plain_choice() == "480p"


def test_a_hand_edited_history_still_lists_the_rest(one_list):
    app = one_list
    app._history_cache = [{"title": ["x"], "date": {}, "path": 5}, {},
                          {"title": "film", "path": "/made/up.mp4"}]
    assert [row[0] for row in listed(app)] == ["['x']", "Unknown", "film"]
    press(app, "['x']", "Open file")
    assert app.said[-1][:2] == ("showwarning", "Not Found")


def test_progress_shows_where_the_list_does_not(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    app.download_queue = [queue_row(URL, "one"), queue_row(URL + "2", "two")]
    app._process_queue()
    app.root.update()
    assert not showing(app.layout._running)
    assert listed(app)[0][2] == ["Cancel all"]  # it stops the other as well
    app.layout._pick("Finished")
    assert showing(app.layout._running)
    app.layout._pick("Everything")
    assert not showing(app.layout._running)
    app._select_tab_at(1)
    app.root.update()
    assert showing(app.layout._running)


def test_an_emptied_list_leaves_no_gap(one_list):
    app = one_list
    app._history_cache = [{"title": f"film {i}"} for i in range(20)]
    app.layout._draw_list()
    app.root.update()
    app.layout._pick("Not finished")
    app.root.update()
    assert app.layout._list.winfo_reqheight() <= 1


def test_a_missing_folder_is_the_reason_given(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path / "gone"))
    app.download_queue = [queue_row(URL, "one")]
    app._process_queue()
    assert listed(app)[0][1] == "Stopped: The folder to save to is not there"


def test_a_theme_change_keeps_a_running_download_in_the_list(one_list, tmp_path):
    app = one_list
    app.save_path_var.set(str(tmp_path))
    find(app)
    app.layout.download()
    app._job_progress(app.started[0], 62.0)
    app.theme_var.set("Nord")
    app._change_theme()
    assert listed(app) == [("A film", "Downloading, 62%", ["Cancel"])]
