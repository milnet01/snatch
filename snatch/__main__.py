"""Entry point for running as: python -m snatch"""

import os
import sys

from . import HAS_DND
from .logging_setup import configure_logging, get_logger
from .platform_utils import (app_data_dir, is_windows,
                             restore_child_library_path, use_system_ca_bundle)
from .utils import read_json_file, toggle_value

log = get_logger(__name__)


def keeps_log(data_dir):
    """Whether config.json asks for a log.

    Read here as well as in SnatchApp, which is built too late to record a
    failure during start-up.
    """
    saved = read_json_file(os.path.join(data_dir, "config.json"))
    return (isinstance(saved, dict)
            and toggle_value(saved.get("keep_log"), 0) == 1)


def make_root():
    """The main window, with drag and drop where its library loads."""
    import tkinter as tk
    root = None
    if HAS_DND:
        from tkinterdnd2 import TkinterDnD
        try:
            root = TkinterDnD.Tk(className="Snatch")
        except (RuntimeError, tk.TclError):
            log.warning("Drag and drop is off: its library did not load",
                        exc_info=True)
            # The window was made before the library failed.
            if tk._default_root is not None:
                tk._default_root.destroy()
    root = root or tk.Tk(className="Snatch")

    def report(*error):
        log.error("A button or a timer failed", exc_info=error)
        tk.Tk.report_callback_exception(root, *error)

    root.report_callback_exception = report
    return root


def main():
    if is_windows():
        # Programs are not looked up in the current folder, which may hold
        # downloads.
        os.environ["NoDefaultCurrentDirectoryInExePath"] = "1"
    restore_child_library_path()
    use_system_ca_bundle()

    # `--selftest [REPORT]` checks a packaged build without opening a window;
    # the build scripts run it on every artefact they produce (SNAT-0024).
    if sys.argv[1:2] == ["--selftest"]:
        from .selftest import run
        sys.exit(run(sys.argv[2] if len(sys.argv) > 2 else None))

    # Before anything else, so a failure during startup is recorded too.
    data_dir = app_data_dir()
    configure_logging(data_dir, keeps_log(data_dir))
    try:
        root = make_root()
        from .app import SnatchApp
        SnatchApp(root)
    except Exception:
        log.exception("Snatch could not start")
        raise
    root.mainloop()


if __name__ == "__main__":
    main()
