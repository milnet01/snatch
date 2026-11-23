"""Make the package importable without installing it.

Snatch is never pip-installed: it is run from source or frozen by PyInstaller,
so there is no editable install to lean on and the repo root has to go on
sys.path explicitly.
"""

import logging
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _isolate_from_the_real_machine(request, tmp_path_factory, monkeypatch):
    """Keep every test off the user's runtime dir, data dir and environment.

    Without this a test leaked one snatch-mpv-* folder per run into the real
    XDG_RUNTIME_DIR, created bin/updated inside the checkout, and read an
    exported SNATCH_* variable (SNAT-0113). A test that needs the real
    app_data_dir() logic (test_package_install) marks itself
    ``real_data_dir``; it still gets the other isolation.
    """
    # A separate folder, not tmp_path: tests list tmp_path and assert on it.
    home = tmp_path_factory.mktemp("isolation")
    runtime = home / "xdg-runtime"
    runtime.mkdir(mode=0o700)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    for name in [n for n in os.environ if n.startswith("SNATCH_")]:
        monkeypatch.delenv(name)

    if request.node.get_closest_marker("real_data_dir") is None:
        from snatch import platform_utils

        data = home / "app-data"
        data.mkdir()
        monkeypatch.setattr(platform_utils, "app_data_dir", lambda: str(data))
        monkeypatch.setattr(platform_utils, "_USER_BIN_DIR", None)
        for modname in ("snatch.app", "snatch.__main__"):
            module = sys.modules.get(modname)
            if module is not None and hasattr(module, "app_data_dir"):
                monkeypatch.setattr(module, "app_data_dir", lambda: str(data))

    logger = logging.getLogger("snatch")
    level = logger.level
    yield
    logger.setLevel(level)
