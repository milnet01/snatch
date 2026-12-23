"""Rebuilding the UI and clicking Donate must not grow the Tcl interpreter (SNAT-0128).

tkinter registers a bind_all command on the root and never frees it, so
every theme switch left three wheel commands (and the dead frame they
pointed at) behind. Every Donate click left a whole tk.Menu behind.
Needs a display; skipped where there is none.
"""

import gc
import re
from collections import Counter

import pytest

from snatch.layouts.registry import LAYOUTS


@pytest.fixture(params=sorted(LAYOUTS))
def app(request, make_app):
    return make_app(layout=request.param)


@pytest.fixture
def donate_btn(app):
    """The classic header has a Donate button; elsewhere it is in Settings."""
    return getattr(app, "donate_btn", None) or app.download_btn


def _named_commands(root):
    """Python-made Tcl commands by function name; widget paths are skipped."""
    gc.collect()  # a picture's command goes when Python frees the picture
    names = (c for c in root.tk.call("info", "commands") if not c.startswith("."))
    return Counter(re.sub(r"^\d+|(?<=^pyimage)\d+$", "", c) for c in names)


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


def test_donate_clicks_leave_no_menu_behind(app, donate_btn):
    app._show_donate_menu(donate_btn)
    before = _named_commands(app.root)
    children = len(donate_btn.winfo_children())

    for _ in range(5):
        app._show_donate_menu(donate_btn)
        app.root.update()

    assert len(donate_btn.winfo_children()) == children
    assert _named_commands(app.root) == before


def test_donate_after_a_theme_switch_still_works(app):
    def button():
        return getattr(app, "donate_btn", None) or app.download_btn

    app._show_donate_menu(button())
    _switch_theme(app)

    app._show_donate_menu(button())

    assert len(button().winfo_children()) == 1


def test_theme_switches_with_settings_open_leave_nothing_behind(app):
    app.open_settings()
    _switch_theme(app)
    before = _named_commands(app.root)

    for _ in range(3):
        _switch_theme(app)

    assert _named_commands(app.root) == before
