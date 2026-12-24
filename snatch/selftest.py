"""Packaged-build self-test: `snatch --selftest [REPORT_FILE]` (SNAT-0024).

CI built three artefacts and started none of them, so a bundle that built
cleanly and then died on launch -- a missing hidden import, a binary left out
of the bundle, a platform call the frozen Python lacks -- was green in CI and
broken for the user. SNAT-0073 was that last kind: every private write raised
AttributeError on the Windows build, and nothing ran the build to see it.

This checks what packaging can break, without opening a window, so it runs on
a CI machine with no display. The exit status is the verdict (0 pass, 1 fail).
The Windows build has no console, so its stdout goes nowhere: pass a report
file to read the per-check results there.
"""

import base64
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

from . import HAS_DND, platform_utils
from .utils import write_private_json

# Every module in the package. tests/test_selftest.py fails when a module on
# disk is missing from this list, so a new one cannot be left unchecked.
MODULES = (
    "snatch.app",
    "snatch.cookies",
    "snatch.downloader",
    "snatch.instance_lock",
    "snatch.layouts.base",
    "snatch.layouts.classic",
    "snatch.layouts.one_list",
    "snatch.layouts.one_step",
    "snatch.layouts.plain",
    "snatch.layouts.registry",
    "snatch.layouts.side_by_side",
    "snatch.logging_setup",
    "snatch.platform_utils",
    "snatch.player",
    "snatch.quality",
    "snatch.self_update",
    "snatch.selftest",
    "snatch.settings_window",
    "snatch.tabs.download",
    "snatch.tabs.history",
    "snatch.tabs.media_info",
    "snatch.tabs.search",
    "snatch.theme",
    "snatch.update_dialog",
    "snatch.update_installer",
    "snatch.update_key",
    "snatch.utils",
    "snatch.version",
    "snatch.widgets",
)

# Fixed bytes signed by the release key, printed by scripts/gen-signing-key.py
# (SNAT-0038). Not a manifest, and never parsed as one. They live in the
# package because a packaged build does not contain tests/.
SELFTEST_MANIFEST = b"snatch selftest\n"
SELFTEST_SIGNATURE = (
    "ZjoUjHnURIvyA8hsg0MxCUt9DI2Atr4HQoita2YtIGlerii2DJVlieORmtRRSptRX6gq0uHF7aQZ+9cXaFYOBQ==")

# The HTTPS check runs only when this names a URL, so the self-test still
# needs no network on a build machine. scripts/check-appimage-newer-distro.sh
# sets it (SNAT-0089).
HTTPS_URL_ENV = "SNATCH_SELFTEST_HTTPS_URL"
HTTPS_TIMEOUT_SEC = 20

# The binaries fetch-binaries.sh bundles on every platform. mpv is added on
# Windows, the one platform that bundles it.
BUNDLED = ("yt-dlp", "ffmpeg", "ffprobe", "qjs")
PROBE_TIMEOUT_SEC = 30


class Skip(Exception):
    """A check that does not apply to this run -- reported, never a failure."""


def _check_imports():
    for name in MODULES:
        importlib.import_module(name)
    return f"{len(MODULES)} modules"


def _check_tcl():
    # A Tcl interpreter needs no display, and proves the bundled Tcl/Tk
    # libraries were found -- the part of tkinter a frozen build most often
    # loses.
    import tkinter
    return "Tcl " + tkinter.Tcl().eval("info patchlevel")


def _load_dnd_library():
    """Load tkinterdnd2's native half, as opening the window would."""
    import ctypes
    import platform
    from pathlib import Path
    import tkinterdnd2
    system = {"win32": "win", "darwin": "osx"}.get(sys.platform, "linux")
    arch = ("arm64" if platform.machine().lower() in ("arm64", "aarch64")
            else "x64")
    folder = Path(tkinterdnd2.__file__).parent / "tkdnd" / f"{system}-{arch}"
    suffix = {"win": ".dll", "osx": ".dylib"}.get(system, ".so")
    libraries = sorted(folder.glob(f"*tkdnd*{suffix}"))
    if not libraries:
        raise RuntimeError(f"no drag-and-drop library in {folder}")
    ctypes.CDLL(str(libraries[0]))


def _check_optional_libs():
    found = []
    from .downloader import HAS_PIL
    if HAS_PIL:
        from PIL import Image, ImageTk  # noqa: F401 -- the import is the check
        found.append("Pillow")
    if HAS_DND:
        found.append("tkinterdnd2")
        _load_dnd_library()
    if platform_utils.is_frozen() and len(found) < 2:
        raise RuntimeError("the bundle has only: " + (", ".join(found) or "neither"))
    if not found:
        raise Skip("neither Pillow nor tkinterdnd2 is installed")
    return ", ".join(found)


def _probe(path):
    """Run a binary's version query; return its first output line."""
    why = ""
    for flag in ("--version", "-version"):
        try:
            done = subprocess.run([path, flag], capture_output=True, text=True,
                                  timeout=PROBE_TIMEOUT_SEC,
                                  **platform_utils.no_window_kwargs())
        except subprocess.TimeoutExpired:
            why = f"no answer in {PROBE_TIMEOUT_SEC} s"
            continue
        why = f"exit {done.returncode}: {(done.stderr or '').strip()[-200:]}"
        if done.returncode == 0:
            out = (done.stdout or done.stderr).strip().splitlines()
            return out[0] if out else "ran"
    raise RuntimeError(f"{path} did not run ({why})")


def _check_binary(name):
    def check():
        # The bundled copy itself, never find_mpv(): that falls back to
        # PATH, so a build with no mpv in it passed on a machine that had one.
        path = (platform_utils._find_bundled_mpv() if name == "mpv"
                else platform_utils._find_bundled_binary(name))
        bundled = path is not None
        if not bundled:
            if platform_utils.is_frozen():
                raise RuntimeError(f"{name} is not in the bundle")
            raise Skip("not bundled in a source run")
        return _probe(path)
    return check


def _check_icon():
    if not os.path.isfile(platform_utils.resource_path("icon.png")):
        raise RuntimeError("icon.png is not in the bundle")
    return "icon.png"


def _check_private_write():
    # The write that config.json, history.json, queue.json and cookies.txt take.
    directory = tempfile.mkdtemp(prefix="snatch-selftest-")
    try:
        target = os.path.join(directory, "config.json")
        write_private_json(target, {"selftest": True})
        write_private_json(target, {"selftest": "overwrite"})
        with open(target, encoding="utf-8") as handle:
            if json.load(handle) != {"selftest": "overwrite"}:
                raise RuntimeError("read back something other than was written")
        return "write, overwrite and read back"
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def _check_package_data():
    # A distro package's install folder is read-only, so its data must go
    # elsewhere and be writable there (SNAT-0028).
    if not platform_utils.is_package_install():
        raise Skip("not a package install")
    data = os.path.realpath(platform_utils.app_data_dir())
    install = os.path.realpath(platform_utils.resource_path())
    if data == install or data.startswith(install + os.sep):
        raise RuntimeError(f"{data} is inside the install folder {install}")
    if not platform_utils._is_writable_dir(data):
        raise RuntimeError(f"cannot create a file in {data}")
    return data


def _check_update_signature():
    # A build whose cryptography lost its native module would refuse every
    # update as unverifiable, and nothing else would notice (SNAT-0038 INV-12).
    from .update_key import public_key
    public_key().verify(base64.b64decode(SELFTEST_SIGNATURE, validate=True),
                        SELFTEST_MANIFEST)
    return "Ed25519 signature verified with the release key"


def _open_https(url, timeout):
    # Imported here, not at the top: version imports tkinter, and a build
    # whose tkinter is broken must still get as far as reporting it.
    from .version import _open_https as open_https
    return open_https(url, timeout)


def _check_https():
    # The update check's own opener, so it meets the certificates the app
    # does. A frozen build looks for them where the build machine keeps them,
    # and on another layout HTTPS fails closed (SNAT-0088).
    url = os.environ.get(HTTPS_URL_ENV)
    if not url:
        raise Skip(f"{HTTPS_URL_ENV} is not set")
    with _open_https(url, HTTPS_TIMEOUT_SEC) as resp:
        return f"{url} answered {resp.status}"


def _checks():
    checks = [("import every module", _check_imports),
              ("Tcl runtime", _check_tcl),
              ("optional libraries", _check_optional_libs)]
    names = BUNDLED + (("mpv",) if platform_utils.is_windows() else ())
    checks += [(f"bundled {n}", _check_binary(n)) for n in names]
    checks.append(("window icon", _check_icon))
    checks.append(("private settings write", _check_private_write))
    checks.append(("package data folder", _check_package_data))
    checks.append(("update signature", _check_update_signature))
    checks.append(("HTTPS fetch", _check_https))
    return checks


def run(report_path=None):
    """Run every check; write the report; return the exit status."""
    lines, failed = [], 0
    for label, check in _checks():
        try:
            lines.append(f"PASS  {label}: {check()}")
        except Skip as why:
            lines.append(f"SKIP  {label}: {why}")
        except Exception as exc:  # the report must name every failure
            failed += 1
            lines.append(f"FAIL  {label}: {type(exc).__name__}: {exc}")
    lines.append(f"{'FAILED' if failed else 'OK'}: {failed} check(s) failed")
    report = "\n".join(lines) + "\n"
    if report_path:
        with open(report_path, "w", encoding="utf-8") as handle:
            handle.write(report)
    if sys.stdout is not None:  # None in the console-less Windows build
        sys.stdout.write(report)
    return 1 if failed else 0
