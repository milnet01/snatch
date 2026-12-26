"""The newer-distro check waits out a busy openSUSE server (SNAT-0173)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/check-appimage-newer-distro.sh"

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux"), reason="the check runs on Linux only")

# Stands in for podman: runs the container's own script here, with the
# container's two fixed paths moved into the test's folder.
PODMAN = r"""#!/usr/bin/env bash
case "$1" in
    create) printf '%s' "${@: -1}" > "$FAKE/script"; echo box ;;
    cp) cp "$2" "$FAKE/snatch.AppImage" ;;
    start) sed -e "s#/tmp/report.txt#$FAKE/report.txt#g" \
               -e "s#/snatch.AppImage#$FAKE/snatch.AppImage#g" \
               "$FAKE/script" | sh ;;
esac
"""
# Fails its first $BAD_INSTALLS installs, as zypper does with no repository.
ZYPPER = r"""#!/bin/sh
echo "$*" >> "$FAKE/zypper.log"
case "$*" in *install*) ;; *) exit 0 ;; esac
[ "$(grep -c install "$FAKE/zypper.log")" -gt "$BAD_INSTALLS" ] || exit 104
"""
SLEEP = r"""#!/bin/sh
echo "$1" >> "$FAKE/sleep.log"
"""
APPIMAGE = r"""#!/bin/sh
echo ran >> "$FAKE/selftest.log"
echo report > "$2"
exit "$APP_EXIT"
"""


def _check(tmp_path, bad_installs, app_exit=0):
    tools = tmp_path / "tools"
    tools.mkdir()
    for name, text in (("podman", PODMAN), ("zypper", ZYPPER),
                       ("sleep", SLEEP), ("built.AppImage", APPIMAGE)):
        tool = tools / name
        tool.write_text(text, encoding="utf-8")
        tool.chmod(0o755)
    env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}",
           "FAKE": str(tmp_path), "BAD_INSTALLS": str(bad_installs),
           "APP_EXIT": str(app_exit)}
    return subprocess.run([str(SCRIPT), str(tools / "built.AppImage")],
                          capture_output=True, text=True, timeout=60, env=env)


def test_a_busy_server_is_tried_again(tmp_path):
    done = _check(tmp_path, bad_installs=2)
    assert done.returncode == 0, done.stdout + done.stderr
    assert (tmp_path / "selftest.log").read_text() == "ran\n"
    calls = (tmp_path / "zypper.log").read_text().splitlines()
    # A fresh index before each new try: the old one names files that are gone.
    assert [("install" in c, "refresh" in c) for c in calls] == [
        (True, False), (False, True), (True, False),
        (False, True), (True, False)]


def test_a_server_that_never_recovers_still_fails(tmp_path):
    done = _check(tmp_path, bad_installs=1000)
    assert done.returncode == 1
    assert "installing the desktop packages" in done.stderr
    assert not (tmp_path / "selftest.log").exists()
    waited = sum(map(int, (tmp_path / "sleep.log").read_text().split()))
    # One outage lasted over five minutes; the CI job is stopped at thirty.
    assert 8 * 60 <= waited <= 15 * 60


# 3 is the check's own number for a failed install, 124 is timeout's, and 127
# is podman's; a program that lacks a library exits 127 too.
@pytest.mark.parametrize("app_exit", [1, 3, 124, 127])
def test_a_failing_appimage_is_blamed_on_the_appimage(tmp_path, app_exit):
    done = _check(tmp_path, bad_installs=0, app_exit=app_exit)
    assert done.returncode == 1
    assert "the AppImage failed its self-test" in done.stderr
