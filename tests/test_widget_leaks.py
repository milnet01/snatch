"""Rebuilding the UI and clicking Donate must not grow the Tcl interpreter (SNAT-0128).

tkinter registers a bind_all command on the root and never frees it, so
every theme switch left three wheel commands (and the dead frame they
pointed at) behind. Every Donate click left a whole tk.Menu behind.
Needs a display; skipped where there is none.
"""

import re
import tkinter as tk
from collections import Counter

import pytest

from snatch import platform_utils


@pytest.fixture
def app(tmp_path, monkeypatch):
    from tkinter import messagebox

    import snatch.app as app_module

    for name in dir(messagebox):
        if name.startswith(("ask", "show")):
            monkeypatch.setattr(messagebox, name, lambda *a, **k: False)
    monkeypatch.setattr(app_module, "app_data_dir", lambda: str(tmp_path))
    monkeypatch.setattr(platform_utils, "app_data_dir", lambda: str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    instance = app_module.SnatchApp(root)
    root.update()
    yield instance
    instance._cleanup_toggles()
    root.destroy()


def _named_commands(root):
    """Python-made Tcl commands by function name; widget paths are skipped."""
    names = (c for c in root.tk.call("info", "commands") if not c.startswith("."))
    return Counter(re.sub(r"^\d+", "", c) for c in names)


def _switch_theme(app):
    app.theme_var.set("Nord" if app.theme_var.get() == "Dark" else "Dark")
    app._change_theme()
    app.root.update()


def test_theme_switches_leave_no_commands_behind(app):
    _switch_theme(app)
    before = _named_commands(app.root)

    for _ in range(5):
        _switch_theme(app)

    assert _named_commands(app.root) == before


def test_donate_clicks_leave_no_menu_behind(app):
    app._show_donate_menu()
    before = _named_commands(app.root)
    children = len(app.donate_btn.winfo_children())

    for _ in range(5):
        app._show_donate_menu()
        app.root.update()

    assert len(app.donate_btn.winfo_children()) == children
    assert _named_commands(app.root) == before


def test_donate_after_a_theme_switch_still_works(app):
    app._show_donate_menu()
    _switch_theme(app)

    app._show_donate_menu()

    assert len(app.donate_btn.winfo_children()) == 1
