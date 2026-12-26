"""Small faults the December reviews left over (SNAT-0165, 0171, 0172)."""

import time
from unittest.mock import MagicMock

import pytest

from snatch import downloader
from snatch.downloader import queue_row
from test_download_queue import FakeProc, Host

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
