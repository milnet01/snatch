"""Entry point for running as: python -m snatch"""

import os
import sys

from . import HAS_DND
from .logging_setup import configure_logging
from .platform_utils import (app_data_dir, restore_child_library_path,
                             use_system_ca_bundle)
from .utils import read_json_file, toggle_value


def keeps_log(data_dir):
    """Whether config.json asks for a log.

    Read here as well as in SnatchApp, which is built too late to record a
    failure during start-up.
    """
    saved = read_json_file(os.path.join(data_dir, "config.json"))
    return (isinstance(saved, dict)
            and toggle_value(saved.get("keep_log"), 0) == 1)


def main():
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
    if HAS_DND:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk(className="Snatch")
    else:
        import tkinter as tk
        root = tk.Tk(className="Snatch")

    from .app import SnatchApp
    SnatchApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
