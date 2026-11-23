"""History storage and ffprobe summary logic, headless (SNAT-0115).

These are the parts of the History and Media Info tabs that hold no widgets:
loading a history file that may be damaged, the 200-entry cap, a failed save,
and turning ffprobe's text into the summary the tab shows. Driven on stub
hosts; no Tk root is made.
"""

import json
import os
import stat

import pytest

from snatch.tabs.history import HistoryTabMixin
from snatch.tabs.media_info import MediaInfoTabMixin


class _Var:
    def __init__(self):
        self.value = None

    def set(self, value):
        self.value = value


class _History(HistoryTabMixin):
    def __init__(self, path):
        self.history_file = str(path)
        self._history_cache = None
        self.status_var = _Var()


@pytest.fixture
def host(tmp_path):
    return _History(tmp_path / "history.json")


# ── loading ──────────────────────────────────────────────────────────

def test_a_missing_history_file_is_an_empty_history(host):
    assert host._load_history() == []


@pytest.mark.parametrize("content", [
    b"not json at all", b"\xff\xfe\x00", b"5", b'{"a": 1}', b'"text"', b"",
], ids=["garbage", "not-utf8", "number", "object", "string", "empty"])
def test_a_damaged_or_wrong_shaped_file_is_an_empty_history(host, content):
    with open(host.history_file, "wb") as f:
        f.write(content)
    assert host._load_history() == []


def test_non_dict_elements_are_dropped_and_the_rest_kept(host):
    entry = {"title": "kept"}
    with open(host.history_file, "w", encoding="utf-8") as f:
        json.dump([None, entry, "x", 3, []], f)
    assert host._load_history() == [entry]


def test_a_directory_in_place_of_the_file_is_an_empty_history(host):
    os.mkdir(host.history_file)
    assert host._load_history() == []


def test_the_second_load_comes_from_the_cache(host):
    with open(host.history_file, "w", encoding="utf-8") as f:
        json.dump([{"title": "a"}], f)
    first = host._load_history()
    os.unlink(host.history_file)
    assert host._load_history() is first


# ── adding and saving ────────────────────────────────────────────────

def test_a_new_entry_goes_first_and_is_saved_privately(host):
    host._add_history_entry("Old", "https://e/1", "mp4", "/d/1")
    host._add_history_entry("New", "https://e/2", "mkv", "/d/2")

    with open(host.history_file, encoding="utf-8") as f:
        saved = json.load(f)
    assert [e["title"] for e in saved] == ["New", "Old"]
    assert saved[0]["url"] == "https://e/2"
    assert saved[0]["format"] == "mkv"
    assert saved[0]["path"] == "/d/2"
    assert stat.S_IMODE(os.stat(host.history_file).st_mode) == 0o600


def test_an_empty_title_is_recorded_as_unknown(host):
    host._add_history_entry("", "https://e/1", "mp4", "/d/1")
    assert host._load_history()[0]["title"] == "Unknown"


def test_history_is_capped_and_the_oldest_entry_falls_off(host):
    cap = host.MAX_HISTORY_ENTRIES
    for n in range(cap + 5):
        host._add_history_entry(f"t{n}", "https://e", "mp4", "/d")

    saved = json.loads(open(host.history_file, encoding="utf-8").read())
    assert len(saved) == cap
    assert saved[0]["title"] == f"t{cap + 4}"
    assert saved[-1]["title"] == "t5"


def test_a_failed_save_is_reported_and_leaves_the_cache_alone(host, monkeypatch):
    host._add_history_entry("kept", "https://e", "mp4", "/d")
    cached = host._load_history()

    def refuse(path, data):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("snatch.tabs.history.write_private_json", refuse)
    host._add_history_entry("lost", "https://e", "mp4", "/d")

    assert "Could not save history" in host.status_var.value
    assert host._load_history() == cached
    assert [e["title"] for e in cached] == ["kept"]


# ── ffprobe summary ──────────────────────────────────────────────────

FFPROBE_OUT = """[STREAM]
codec_name=h264
width=1920
bit_rate=N/A
language=unknown
r_frame_rate=30/1
[/STREAM]
[STREAM]
codec_name=aac
[/STREAM]
[FORMAT]
format_name=mov,mp4
duration=192.5
[/FORMAT]
"""


def test_ffprobe_output_is_turned_into_labelled_sections():
    text = MediaInfoTabMixin._format_ffprobe_output(FFPROBE_OUT, "")

    assert "--- Stream #1 ---" in text
    assert "--- Stream #2 ---" in text
    assert "--- Container Format ---" in text
    assert "  Codec Name: h264" in text
    assert "  R Frame Rate: 30/1" in text
    assert "  Duration: 192.5" in text


def test_placeholder_values_are_left_out():
    text = MediaInfoTabMixin._format_ffprobe_output(FFPROBE_OUT, "")
    assert "N/A" not in text
    assert "Language" not in text
    assert "Bit Rate" not in text


def test_lines_outside_a_section_are_ignored():
    text = MediaInfoTabMixin._format_ffprobe_output("stray=1\n[STREAM]\na=2\n[/STREAM]\nb=3\n", "")
    assert "Stray" not in text
    assert "  A: 2" in text
    assert "  B: 3" not in text


def test_stderr_is_shown_first_without_the_input_banner():
    text = MediaInfoTabMixin._format_ffprobe_output(
        "", "Input #0, mov, from 'x.mp4':\n  warning: odd timestamps\n")
    assert text.startswith("warning: odd timestamps")
    assert "Input #0" not in text
