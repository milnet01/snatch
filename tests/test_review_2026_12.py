"""Faults found by the 2026-12-23 code review (SNAT-0145 to SNAT-0149)."""

import json
import os
import tkinter as tk
from io import BytesIO
from unittest.mock import MagicMock

import pytest

from snatch import __main__, downloader, utils
from snatch.downloader import DownloaderMixin, parse_saved_queue, rows_to_save
from snatch.instance_lock import InstanceLock
from snatch.tabs.history import HistoryTabMixin
from test_download_queue import FakeProc, FakeVar, Host

URL_A = "https://example.invalid/a"
PICKED = {"format_spec": "251", "merge": False, "label": "audio only webm"}


# -- What was chosen is what is downloaded ---------------------------------

@pytest.mark.parametrize("fmt,height", [
    ({"height": 2160}, 2160), ({"resolution": "2160p"}, 2160),
    ({"width": 1920, "height": 1080}, 1080),
    ({"resolution": "audio only", "vcodec": "none"}, None),
    ({"resolution": "360p, high"}, None),
])
def test_a_height_is_kept_however_the_site_gives_it(fmt, height):
    row, = DownloaderMixin._parse_format_rows(
        [{"format_id": "1", "ext": "mp4", "vcodec": "avc1", "acodec": "mp4a",
          **fmt}])
    assert row["height"] == height


@pytest.fixture
def host(tmp_path, monkeypatch):
    for box in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(downloader.messagebox, box, MagicMock())
    return Host(tmp_path)


def test_each_queued_row_keeps_the_format_picked_for_it(host):
    host._queue_video(URL_A, "Sound", None, PICKED)
    host._queue_video(URL_A + "2", "Film", None, {
        "format_spec": "299+bestaudio", "merge": True, "label": "1080p"})
    host._process_queue()
    assert [(j.format_spec, j.merge) for j in host.started] == [
        ("251", False), ("299+bestaudio", True)]


def test_a_picked_format_survives_a_restart_but_only_a_plain_one():
    rows = [{"url": URL_A, "status": "Pending", "title": "A", "picked": PICKED}]
    saved = json.loads(json.dumps(rows_to_save(rows)))
    assert parse_saved_queue(saved, lambda url: True)[0]["picked"] == PICKED
    saved[0]["picked"] = {**PICKED, "format_spec": "best[height>1] --exec x"}
    assert "picked" not in parse_saved_queue(saved, lambda url: True)[0]


def test_clearing_the_queue_mid_run_does_not_hide_a_failure(host):
    host._queue_video(URL_A, "A", "best")
    host._process_queue()
    host.download_queue.clear()
    host._queue_item_failed(host.started[0], "gone")
    host.active_jobs.clear()
    host._announce_queue_end()
    assert "gone" in downloader.messagebox.showwarning.call_args[0][1]


def test_a_queue_says_when_subtitles_were_skipped(host):
    host._queue_video(URL_A, "A", "best")
    host._process_queue()
    host.download_queue[0]["reason"] = host.SUBTITLES_SKIPPED_NOTE
    host._queue_job_ended(host.started[0], "Done")
    host._announce_queue_end()
    assert "subtitles" in downloader.messagebox.showinfo.call_args[0][1]


def test_a_title_is_not_given_to_another_link(host):
    host._remember_title("https://example.invalid/a", "Video A")
    host.url_var.set("https://example.invalid/b")
    host._start_download("18")
    assert host.started[0].history_title == "https://example.invalid/b"


@pytest.mark.parametrize("there,failed", [("A [1].mp4", True),
                                          ("A [1].f299.mp4", False)])
def test_a_file_already_there_is_not_called_a_download(
        host, tmp_path, monkeypatch, there, failed):
    final = tmp_path / "A [1].mp4"
    lines = [f"[download] {tmp_path / there} has already been downloaded\n"]
    monkeypatch.setattr(downloader.subprocess, "Popen",
                        lambda cmd, **kw: FakeProc(lines))
    host._read_final_path = lambda path: str(final)
    host._download_failed, host._download_complete = MagicMock(), MagicMock()
    host._start_download("18")
    DownloaderMixin._download_thread(host, host.started[0])
    host.root.pump()
    assert host._download_failed.called is failed
    assert host._download_complete.called is not failed


def test_a_lookup_reads_utf8_and_only_so_many_videos(host, monkeypatch):
    run = MagicMock()
    monkeypatch.setattr(downloader.subprocess, "run", run)
    host._probe_formats("https://example.invalid/list", [])
    argv = run.call_args[0][0]
    assert int(argv[argv.index("--playlist-end") + 1]) <= 10_000
    assert run.call_args[1]["encoding"] == "utf-8"
    assert run.call_args[1]["errors"] == "replace"


# -- Thumbnails ------------------------------------------------------------

def test_a_thumbnail_of_an_unusual_type_is_never_opened(monkeypatch):
    image = pytest.importorskip("PIL.Image")
    data = BytesIO()
    image.new("RGB", (4, 4)).save(data, "EPS")
    seen = MagicMock(side_effect=AssertionError("Ghostscript was asked"))
    monkeypatch.setattr("PIL.EpsImagePlugin.Ghostscript", seen)
    try:
        DownloaderMixin._decode_thumbnail(data.getvalue())
    except OSError:
        pass  # "cannot identify image file", which its callers handle
    seen.assert_not_called()


# -- Starting --------------------------------------------------------------

def test_a_lock_left_by_a_crash_does_not_count(tmp_path):
    path = tmp_path / "snatch.lock"
    path.write_text(str(os.getppid()))  # that number now belongs to another
    lock = InstanceLock(str(path))
    assert lock.acquire() is True
    lock.release()


def test_a_library_that_cannot_load_only_costs_drag_and_drop(monkeypatch):
    dnd = pytest.importorskip("tkinterdnd2")
    plain = MagicMock()
    monkeypatch.setattr(__main__, "HAS_DND", True)
    monkeypatch.setattr(dnd.TkinterDnD, "Tk", MagicMock(
        side_effect=RuntimeError("Unable to load tkdnd library.")))
    monkeypatch.setattr(tk, "Tk", plain)
    assert __main__.make_root() is plain.return_value


def test_a_failed_start_and_a_failed_button_are_logged(monkeypatch, caplog):
    root = MagicMock()
    monkeypatch.setattr(__main__, "HAS_DND", False)
    monkeypatch.setattr(tk, "Tk", MagicMock(return_value=root))
    __main__.make_root()
    exc = ValueError("button broke")
    root.report_callback_exception(ValueError, exc, None)
    assert "button broke" in caplog.text

    monkeypatch.setattr(__main__, "make_root",
                        MagicMock(side_effect=ValueError("start broke")))
    monkeypatch.setattr(__main__, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr("sys.argv", ["snatch"])
    with pytest.raises(ValueError):
        __main__.main()
    assert "start broke" in caplog.text


# -- History and settings --------------------------------------------------

class HistoryHost(HistoryTabMixin):
    def __init__(self, path):
        self.history_file = str(path)
        self.status_var = FakeVar("")
        self._history_cache = None
        self._load_history_into_tree = lambda: None


def titles(path):
    return [e["title"] for e in json.loads(path.read_text(encoding="utf-8"))]


def test_two_windows_keep_each_others_history(tmp_path):
    path = tmp_path / "history.json"
    one, two = HistoryHost(path), HistoryHost(path)
    one._load_history(), two._load_history()
    one._add_history_entry("A", "https://e/1", "", "/d")
    two._add_history_entry("B", "https://e/2", "", "/d")
    assert titles(path) == ["B", "A"]


@pytest.mark.parametrize("text", ['[{"title": "old"', '{"title": "old"}'])
def test_a_damaged_history_is_kept_beside_the_new_one(tmp_path, text):
    path = tmp_path / "history.json"
    path.write_text(text)
    (tmp_path / "history.json.bad").write_text("an earlier one")
    HistoryHost(path)._add_history_entry("new", "https://e/1", "", "/d")
    assert titles(path) == ["new"]
    assert (tmp_path / "history.json.bad").read_text() == "an earlier one"
    assert (tmp_path / "history.json.bad2").read_text() == text


def test_a_file_that_can_be_neither_read_nor_moved_is_not_saved_over(
        tmp_path, monkeypatch):
    path = tmp_path / "history.json"
    path.write_text("[broken")
    monkeypatch.setattr(utils, "_kept_unread", set(), raising=False)
    host = HistoryHost(path)
    real_replace = os.replace

    def replace(src, dst):
        if src == str(path):
            raise OSError("cannot be moved")
        real_replace(src, dst)
    monkeypatch.setattr(utils.os, "replace", replace)
    host._add_history_entry("new", "https://e/1", "", "/d")
    assert path.read_text() == "[broken"
    assert "history" in host.status_var.get().lower()


def test_a_history_that_was_not_saved_is_mentioned(host):
    host._add_history_entry = lambda *args: False
    host._start_download("18")
    host._download_complete(host.started[0])
    assert "history" in host.status_var.get().lower()


def test_open_folder_still_works_once_the_video_has_moved(tmp_path, monkeypatch):
    from snatch.tabs import history
    opened, warned = MagicMock(), MagicMock()
    monkeypatch.setattr(history, "open_or_report", opened)
    monkeypatch.setattr(history.messagebox, "showwarning", warned)
    host = HistoryHost(tmp_path / "history.json")
    host._open_history_folder(str(tmp_path / "gone.mp4"))
    opened.assert_called_once_with(str(tmp_path), "the folder")
    warned.assert_not_called()
