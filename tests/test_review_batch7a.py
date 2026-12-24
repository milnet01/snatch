"""Review fixes SNAT-0130 and SNAT-0105 leftovers (2026-11-23, batch 7a).

No display, no network, no real Windows: the platform is mocked.
"""

import ast
import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from snatch import platform_utils

SNATCH = Path(__file__).resolve().parent.parent / "snatch"


# -- xdg-open: no `--`, an absolute path instead ---------------------------

def _opened_argv(monkeypatch, target, macos=False):
    popen = MagicMock()
    monkeypatch.setattr(platform_utils.subprocess, "Popen", popen)
    monkeypatch.setattr(platform_utils, "is_windows", lambda: False)
    monkeypatch.setattr(platform_utils, "is_macos", lambda: macos)
    platform_utils.open_path(target)
    return popen.call_args[0][0]


def test_xdg_open_gets_no_double_dash(monkeypatch, tmp_path):
    argv = _opened_argv(monkeypatch, str(tmp_path))
    assert argv == ["xdg-open", str(tmp_path.resolve())]


def test_xdg_open_dash_target_becomes_absolute(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    argv = _opened_argv(monkeypatch, "-rf")
    assert argv[0] == "xdg-open" and "--" not in argv
    assert argv[1].startswith("/")


def test_xdg_open_url_passes_unchanged(monkeypatch):
    url = "https://example.com/a?b=1"
    assert _opened_argv(monkeypatch, url) == ["xdg-open", url]


def test_macos_open_keeps_double_dash(monkeypatch):
    assert _opened_argv(monkeypatch, "-x", macos=True) == ["open", "--", "-x"]


# -- Windows: no console window for console programs -----------------------

def test_no_window_kwargs_windows(monkeypatch):
    monkeypatch.setattr(platform_utils, "is_windows", lambda: True)
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000,
                        raising=False)
    assert platform_utils.no_window_kwargs() == {"creationflags": 0x08000000}


def test_no_window_kwargs_elsewhere(monkeypatch):
    monkeypatch.setattr(platform_utils, "is_windows", lambda: False)
    assert platform_utils.no_window_kwargs() == {}


# Files whose subprocess calls are exempt, with the reason.
_NO_WINDOW_EXEMPT = {
    "utils.py": "zenity, Linux only",
    "update_installer.py": "relaunches Snatch itself, a GUI program",
    "platform_utils.py": "xdg-open / open, never on Windows",
}


_LAUNCHERS = ("run", "Popen", "call", "check_call", "check_output",
              "getoutput", "getstatusoutput")


def _subprocess_calls(path):
    tree = ast.parse(path.read_text())
    src = path.read_text()
    for node in ast.walk(tree):
        # A launcher imported by name would slip past the match below.
        if isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            yield node.lineno, ast.get_source_segment(src, node)
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in _LAUNCHERS
                and getattr(node.func.value, "id", "") == "subprocess"):
            yield node.lineno, ast.get_source_segment(src, node)


def test_the_subprocess_scan_sees_a_known_call():
    assert list(_subprocess_calls(SNATCH / "selftest.py"))


@pytest.mark.parametrize(
    "path", sorted(SNATCH.rglob("*.py")), ids=lambda p: str(p.relative_to(SNATCH)))
def test_every_console_subprocess_call_hides_the_window(path):
    if path.name in _NO_WINDOW_EXEMPT:
        pytest.skip(_NO_WINDOW_EXEMPT[path.name])
    for lineno, text in _subprocess_calls(path):
        assert "no_window_kwargs()" in text, f"{path.name}:{lineno}"


# -- Windows: cancelling stops yt-dlp's children too (SNAT-0105) -----------

def test_windows_stop_kills_the_whole_tree(monkeypatch):
    from snatch import downloader
    run = MagicMock(return_value=subprocess.CompletedProcess([], 0))
    monkeypatch.setattr(downloader.subprocess, "run", run)
    monkeypatch.setattr(downloader, "is_windows", lambda: True)
    monkeypatch.setattr(platform_utils, "is_windows", lambda: True)
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000,
                        raising=False)
    monkeypatch.setenv("SystemRoot", "D:\\Win")
    proc = MagicMock(pid=4321)
    downloader._signal_tree(proc, 15, proc.terminate)
    argv = run.call_args[0][0]
    assert argv[0] == os.path.join("D:\\Win", "System32", "taskkill.exe")
    assert argv[1:] == ["/T", "/F", "/PID", "4321"]
    assert run.call_args[1]["timeout"] > 0
    assert run.call_args[1]["creationflags"] == 0x08000000
    proc.terminate.assert_not_called()


def test_windows_never_runs_a_zenity_it_finds(monkeypatch):
    from snatch import utils
    monkeypatch.setattr(utils, "is_windows", lambda: True)
    monkeypatch.setattr(utils.shutil, "which", lambda name: "zenity.exe")
    ran = MagicMock(return_value="")
    monkeypatch.setattr(utils, "zenity_file_dialog", ran)
    chosen = MagicMock()
    utils.choose_path(MagicMock(_choosing_path=False), chosen, lambda: "C:/v")
    chosen.assert_called_once_with("C:/v")
    ran.assert_not_called()


def test_windows_does_not_look_for_programs_in_the_current_folder(monkeypatch):
    from snatch import __main__ as entry, selftest
    monkeypatch.setattr(entry, "is_windows", lambda: True, raising=False)
    monkeypatch.setattr(entry, "restore_child_library_path", lambda: None)
    monkeypatch.setattr(entry, "use_system_ca_bundle", lambda: None)
    monkeypatch.setattr(entry.sys, "argv", ["snatch", "--selftest"])
    monkeypatch.setattr(selftest, "run", lambda report: 0)
    monkeypatch.setenv("NoDefaultCurrentDirectoryInExePath", "")
    with pytest.raises(SystemExit):
        entry.main()
    assert os.environ["NoDefaultCurrentDirectoryInExePath"] == "1"


def test_windows_stop_falls_back_when_taskkill_is_missing(monkeypatch):
    from snatch import downloader
    monkeypatch.setattr(downloader.subprocess, "run",
                        MagicMock(side_effect=FileNotFoundError))
    monkeypatch.setattr(downloader, "is_windows", lambda: True)
    proc = MagicMock(pid=4321)
    downloader._signal_tree(proc, 15, proc.terminate)
    proc.terminate.assert_called_once()


# -- Two running copies share queue.json (SNAT-0105) -----------------------

def test_second_lock_is_refused_while_the_first_lives(tmp_path):
    from snatch.instance_lock import InstanceLock
    path = str(tmp_path / "snatch.lock")
    first, second = InstanceLock(path), InstanceLock(path)
    assert first.acquire() is True
    assert second.acquire() is False
    second.release()  # never held: must not remove the first's lock
    assert Path(path).exists()
    first.release()
    assert second.acquire() is True
    second.release()


def test_lock_of_a_dead_process_is_taken_over(tmp_path):
    from snatch.instance_lock import InstanceLock
    gone = subprocess.Popen(["true"])
    gone.wait()
    path = tmp_path / "snatch.lock"
    path.write_text(str(gone.pid))
    lock = InstanceLock(str(path))
    assert lock.acquire() is True
    lock.release()


def test_garbage_lock_is_treated_as_stale(tmp_path):
    from snatch.instance_lock import InstanceLock
    path = tmp_path / "snatch.lock"
    path.write_text("not a pid")
    assert InstanceLock(str(path)).acquire() is True


def test_copy_without_the_lock_neither_loads_nor_saves(tmp_path):
    from snatch.downloader import DownloaderMixin
    queue = tmp_path / "queue.json"
    saved = '[{"url": "https://example.com/x", "title": "x"}]'
    queue.write_text(saved)

    class H(DownloaderMixin):
        queue_file = str(queue)
        download_queue = [{"url": "https://example.com/y",
                           "status": "Pending", "title": "y"}]
        queue_locked_out = True
    h = H()
    h._save_queue()
    assert queue.read_text() == saved
    h.download_queue = []
    h._load_queue()
    assert h.download_queue == []


# -- An unverifiable update offers the release page (SNAT-0038) ------------

def test_verification_failure_offers_the_release_page(monkeypatch):
    from snatch import update_dialog
    asked, opened = [], []
    monkeypatch.setattr(update_dialog.messagebox, "askyesno",
                        lambda *a, **k: asked.append(a) or True)
    monkeypatch.setattr(update_dialog, "open_or_report",
                        lambda url, what: opened.append(url))
    dialog = MagicMock(_closed=False)
    update_dialog.UpdateDialog._failed(dialog, update_dialog.VERIFY_FAILED,
                                       offer_page=True)
    assert opened == [update_dialog.SNATCH_RELEASE_PAGE]
    dialog.close.assert_called_once()
