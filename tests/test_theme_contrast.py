"""Words stay readable on every coloured ground, in every theme.

Selected rows in Dracula and Gruvbox were close to invisible: the button's
text colour was used on a ground it was never chosen for.
"""

import tkinter as tk
from tkinter import ttk

import pytest
from conftest import no_display

from snatch import theme as themes

LEAST = 4.5  # to 1, the accessibility guidelines' floor for ordinary words

# Where words change ground: (style, state).
PAIRS = [("Treeview", "selected"), ("TButton", ""), ("TButton", "active"),
         ("Accent.TButton", ""), ("Accent.TButton", "active"),
         ("Go.TButton", ""), ("Go.TButton", "active"),
         ("Quiet.TButton", "active"), ("PickedOn.TButton", ""),
         ("SideNavOn.TButton", "")]


@pytest.mark.parametrize("name", sorted(themes.THEMES))
def test_words_can_be_read_in_every_state(name):
    try:
        root = tk.Tk()
    except tk.TclError:
        no_display()
    root.withdraw()
    try:
        themes.setup_styles(themes.THEMES[name])
        style = ttk.Style()
        for widget, state in PAIRS:
            states = [state] if state else []
            words = style.lookup(widget, "foreground", states)
            ground = style.lookup(widget, "background", states)
            assert themes.contrast(words, ground) >= LEAST, (widget, state)
    finally:
        root.destroy()


@pytest.mark.parametrize("name", sorted(themes.THEMES))
def test_words_can_be_read_on_a_chosen_menu_line(name):
    # Menus and plain lists are not ttk, so they take these two directly.
    theme = themes.THEMES[name]
    assert themes.contrast(theme.BUTTON_FG, theme.BUTTON_BG) >= LEAST


@pytest.mark.parametrize("style_name", ["TButton", "Accent.TButton"])
def test_a_disabled_button_looks_it_under_the_pointer(make_app, style_name):
    make_app()
    words = ttk.Style().lookup(style_name, "foreground", ["active", "disabled"])
    assert words == themes.get_theme().FG_DIM


def test_contrast_runs_from_one_to_twenty_one():
    assert themes.contrast("#ffffff", "#ffffff") == pytest.approx(1)
    assert themes.contrast("#000000", "#ffffff") == pytest.approx(21)


def test_a_readable_colour_is_kept():
    theme = themes.DarkTheme
    assert themes.words_on(theme.BUTTON_BG, theme) == theme.BUTTON_FG
