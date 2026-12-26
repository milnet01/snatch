"""What stands between a tag, or a push, and the user (SNAT-0155, SNAT-0161)."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from snatch import version

ROOT = Path(__file__).resolve().parent.parent
CI = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
LOCAL_CI = (ROOT / "scripts/local-ci.sh").read_text(encoding="utf-8")


def test_a_tag_that_is_not_the_programs_version_is_refused():
    script = str(ROOT / "scripts/check-version-drift.sh")
    done = subprocess.run([script, "99.0.0"], capture_output=True, text=True,
                          timeout=30)
    assert done.returncode == 1 and "disagree" in done.stderr
    assert re.search(r"if: startsWith\(github\.ref, 'refs/tags/v'\)\n"
                     r"\s+run: scripts/check-version-drift\.sh ", CI)


def test_only_a_pushed_tag_makes_a_draft():
    assert re.search(r"\n  release:\n(?:    #.*\n)*    if: github\.event_name == "
                     r"'push' && startsWith\(github\.ref, 'refs/tags/v'\)\n", CI)


def test_a_published_releases_files_are_not_replaced():
    assert CI.index("isDraft") < CI.index("uses: softprops/action-gh-release")


def test_the_version_check_shows_the_line_it_found(tmp_path):
    for path in ("snatch/__init__.py", "pyinstaller.spec", "CHANGELOG.md",
                 "packaging/obs/_service", "scripts/check-version-drift.sh",
                 "scripts/changelog-section.sh"):
        copy = tmp_path / path
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, copy)
    version_file = tmp_path / "snatch/__init__.py"
    version_file.write_text('__version__ = "99.0.0"\n', encoding="utf-8")
    done = subprocess.run([str(tmp_path / "scripts/check-version-drift.sh")],
                          capture_output=True, text=True, timeout=30)
    assert done.returncode == 1
    assert re.search(r'^\d+:.*"CFBundleVersion": "\d', done.stderr, re.M)


def test_the_window_tests_have_a_display_on_ci():
    assert re.search(r"xvfb-run .*python -m pytest", CI)


def test_the_local_gate_pins_its_image_and_keeps_the_socket():
    assert re.search(r'^RUNNER_BASE=".+@sha256:[0-9a-f]{64}"$', LOCAL_CI, re.M)
    assert "--container-daemon-socket - " in LOCAL_CI


@pytest.mark.parametrize("fetched,bundled,kept", [
    ("2026.01.01", "2026.12.01", False), ("2026.12.01", "2026.12.01", False),
    ("2026.12.02", "2026.12.01", True), (None, "2026.12.01", True)])
def test_an_older_fetched_ytdlp_gives_way_to_the_bundled_one(
        tmp_path, monkeypatch, fetched, bundled, kept):
    ours = tmp_path / "yt-dlp"
    ours.write_text("")
    monkeypatch.setattr(version, "updated_ytdlp_path", lambda: str(ours))
    monkeypatch.setattr(version, "_find_bundled_binary", lambda name: "/b",
                        raising=False)
    host = version.VersionMixin()
    host._probe_version = lambda path: bundled if path == "/b" else fetched
    host._drop_outdated_ytdlp()
    assert os.path.exists(ours) is kept


def _tools(folder, **scripts):
    """Put stand-in programs in `folder`; return a PATH that finds them first."""
    folder.mkdir()
    for name, body in scripts.items():
        tool = folder / name
        tool.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        tool.chmod(0o755)
    return f"{folder}:{os.environ['PATH']}"


def test_every_root_command_of_the_apt_script_can_be_killed(tmp_path):
    log = tmp_path / "sudo.log"
    path = _tools(tmp_path / "tools", sleep="",
                  sudo='echo "$*" >> "$SUDO_LOG"\nexit 1\n')
    done = subprocess.run([str(ROOT / "scripts/apt-install.sh"), "a-package"],
                          capture_output=True, text=True, timeout=30,
                          env={**os.environ, "PATH": path, "SUDO_LOG": str(log)})
    assert done.returncode == 1
    commands = log.read_text().splitlines()
    assert any("dpkg --configure" in c for c in commands)
    assert [c for c in commands if not c.startswith("timeout -k ")] == []
