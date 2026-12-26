"""Theme definitions and ttk style configuration"""

import tkinter as tk
from tkinter import ttk


class DarkTheme:
    """Deep blue/purple dark theme with red accent"""
    BG = "#1a1a2e"
    BG_LIGHT = "#16213e"
    BG_LIGHTER = "#1f3460"
    FG = "#eaeaea"
    FG_DIM = "#a0a0a0"
    ACCENT = "#e94560"
    ACCENT_HOVER = "#ff6b6b"
    SUCCESS = "#4ecca3"
    ENTRY_BG = "#0f0f1a"
    BORDER = "#2a2a4a"
    TREEVIEW_BG = "#0f0f1a"
    TREEVIEW_SELECT = "#d23e56"
    BUTTON_BG = "#d23e56"
    BUTTON_FG = "#ffffff"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#ffaa00"
    AUDIO_ONLY = "#66bbff"
    SUBTITLE_ON = "#66bbff"
    SPONSORBLOCK_ON = "#2ecc71"
    KNOB = "#ffffff"
    # Words and hover of Accent.TButton, which sits on SUCCESS, not ACCENT.
    ACCENT_BUTTON_FG = "#000000"
    ACCENT_BUTTON_HOVER = "#6ee6b8"


class NordTheme:
    """Nord-inspired dark theme with cool blue tones"""
    BG = "#2e3440"
    BG_LIGHT = "#3b4252"
    BG_LIGHTER = "#434c5e"
    FG = "#eceff4"
    FG_DIM = "#8892a4"
    ACCENT = "#88c0d0"
    ACCENT_HOVER = "#8fbcbb"
    SUCCESS = "#a3be8c"
    ENTRY_BG = "#272c36"
    BORDER = "#4c566a"
    TREEVIEW_BG = "#272c36"
    TREEVIEW_SELECT = "#4f6c90"
    BUTTON_BG = "#4f6c90"
    BUTTON_FG = "#eceff4"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#ebcb8b"
    AUDIO_ONLY = "#81a1c1"
    SUBTITLE_ON = "#81a1c1"
    SPONSORBLOCK_ON = "#a3be8c"
    KNOB = "#eceff4"
    ACCENT_BUTTON_FG = "#2e3440"
    ACCENT_BUTTON_HOVER = "#b5d1a5"


class MonokaiTheme:
    """Monokai-inspired dark theme with vibrant accents"""
    BG = "#272822"
    BG_LIGHT = "#2d2e27"
    BG_LIGHTER = "#3e3d32"
    FG = "#f8f8f2"
    FG_DIM = "#90908a"
    ACCENT = "#f92672"
    ACCENT_HOVER = "#ff5c8d"
    SUCCESS = "#a6e22e"
    ENTRY_BG = "#1e1f1c"
    BORDER = "#49483e"
    TREEVIEW_BG = "#1e1f1c"
    TREEVIEW_SELECT = "#49483e"
    BUTTON_BG = "#d62162"
    BUTTON_FG = "#f8f8f2"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#e6db74"
    AUDIO_ONLY = "#66d9ef"
    SUBTITLE_ON = "#66d9ef"
    SPONSORBLOCK_ON = "#a6e22e"
    KNOB = "#f8f8f2"
    ACCENT_BUTTON_FG = "#272822"
    ACCENT_BUTTON_HOVER = "#bef05a"


class YouTubeTheme:
    """YouTube dark mode colour scheme"""
    BG = "#0f0f0f"
    BG_LIGHT = "#1a1a1a"
    BG_LIGHTER = "#272727"
    FG = "#f1f1f1"
    FG_DIM = "#aaaaaa"
    ACCENT = "#ff0000"
    ACCENT_HOVER = "#cc0000"
    SUCCESS = "#3ea6ff"
    ENTRY_BG = "#121212"
    BORDER = "#303030"
    TREEVIEW_BG = "#121212"
    TREEVIEW_SELECT = "#3e3e3e"
    BUTTON_BG = "#cc0000"
    BUTTON_FG = "#ffffff"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#f2a832"
    AUDIO_ONLY = "#3ea6ff"
    SUBTITLE_ON = "#3ea6ff"
    SPONSORBLOCK_ON = "#2ba640"
    KNOB = "#ffffff"
    ACCENT_BUTTON_FG = "#ffffff"
    ACCENT_BUTTON_HOVER = "#65b8ff"


class DraculaTheme:
    """Dracula colour palette — dark with pastel accents"""
    BG = "#282a36"
    BG_LIGHT = "#2d303d"
    BG_LIGHTER = "#44475a"
    FG = "#f8f8f2"
    FG_DIM = "#8b8fa8"
    ACCENT = "#bd93f9"
    ACCENT_HOVER = "#d4b4fc"
    SUCCESS = "#50fa7b"
    ENTRY_BG = "#21222c"
    BORDER = "#44475a"
    TREEVIEW_BG = "#21222c"
    TREEVIEW_SELECT = "#44475a"
    BUTTON_BG = "#bd93f9"
    BUTTON_FG = "#282a36"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#f1fa8c"
    AUDIO_ONLY = "#8be9fd"
    SUBTITLE_ON = "#8be9fd"
    SPONSORBLOCK_ON = "#50fa7b"
    KNOB = "#f8f8f2"
    ACCENT_BUTTON_FG = "#282a36"
    ACCENT_BUTTON_HOVER = "#7afc9e"


class GruvboxTheme:
    """Gruvbox dark — warm retro colour scheme"""
    BG = "#282828"
    BG_LIGHT = "#3c3836"
    BG_LIGHTER = "#504945"
    FG = "#ebdbb2"
    FG_DIM = "#928374"
    ACCENT = "#fe8019"
    ACCENT_HOVER = "#fabd2f"
    SUCCESS = "#b8bb26"
    ENTRY_BG = "#1d2021"
    BORDER = "#504945"
    TREEVIEW_BG = "#1d2021"
    TREEVIEW_SELECT = "#504945"
    BUTTON_BG = "#fe8019"
    BUTTON_FG = "#1d2021"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#fabd2f"
    AUDIO_ONLY = "#83a598"
    SUBTITLE_ON = "#83a598"
    SPONSORBLOCK_ON = "#b8bb26"
    KNOB = "#ebdbb2"
    ACCENT_BUTTON_FG = "#1d2021"
    ACCENT_BUTTON_HOVER = "#d1d935"


class SolarizedTheme:
    """Solarized Dark — Ethan Schoonover's precision colour scheme"""
    BG = "#002b36"
    BG_LIGHT = "#073642"
    BG_LIGHTER = "#0a4352"
    FG = "#93a1a1"
    FG_DIM = "#657b83"
    ACCENT = "#268bd2"
    ACCENT_HOVER = "#2aa198"
    SUCCESS = "#859900"
    ENTRY_BG = "#00242e"
    BORDER = "#0a4352"
    TREEVIEW_BG = "#00242e"
    TREEVIEW_SELECT = "#073642"
    BUTTON_BG = "#2073ae"
    BUTTON_FG = "#fdf6e3"
    PLAYER_BG = "#000000"
    VIDEO_ONLY = "#b58900"
    AUDIO_ONLY = "#2aa198"
    SUBTITLE_ON = "#2aa198"
    SPONSORBLOCK_ON = "#859900"
    KNOB = "#eee8d5"
    ACCENT_BUTTON_FG = "#002b36"
    ACCENT_BUTTON_HOVER = "#99a514"


# Registry of all available themes
THEMES = {
    "Dark": DarkTheme,
    "Nord": NordTheme,
    "Monokai": MonokaiTheme,
    "YouTube": YouTubeTheme,
    "Dracula": DraculaTheme,
    "Gruvbox": GruvboxTheme,
    "Solarized": SolarizedTheme,
}

# Active theme (module-level, set at startup and on theme change)
active_theme = DarkTheme


def get_theme():
    """Return the currently active theme class"""
    return active_theme


def set_theme(name):
    """Set the active theme by name and return the theme class"""
    global active_theme
    active_theme = THEMES.get(name, DarkTheme)
    return active_theme


# The least contrast, to 1, at which a theme's own choice of words is kept:
# the accessibility guidelines' floor for words of ordinary size.
LEAST_CONTRAST = 4.5


def contrast(one, other):
    """How far apart two "#rrggbb" colours are to the eye, from 1 to 21, by
    the web accessibility guidelines' formula."""
    def light(colour):
        parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        red, green, blue = (
            p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4
            for p in parts)
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    low, high = sorted((light(one), light(other)))
    return (high + 0.05) / (low + 0.05)


def words_on(ground, theme, wanted=None):
    """The colour for words on `ground`: `wanted`, or the button's own, if
    it can be read there, else another of the theme's, else black or white."""
    for colour in (wanted or theme.BUTTON_FG, theme.FG, theme.BUTTON_FG,
                   theme.BG):
        if contrast(colour, ground) >= LEAST_CONTRAST:
            return colour
    return max("#000000", "#ffffff",
               key=lambda colour: contrast(colour, ground))


def setup_styles(theme=None):
    """Configure ttk styles for the given theme (or active theme)"""
    if theme is None:
        theme = active_theme

    style = ttk.Style()
    style.theme_use("clam")
    # A combobox's open list is a plain Tk listbox, which no ttk style reaches.
    for option, colour in (("background", theme.BG_LIGHT),
                           ("foreground", theme.FG),
                           ("selectBackground", theme.BUTTON_BG),
                           ("selectForeground", theme.BUTTON_FG)):
        style.master.option_add(f"*TCombobox*Listbox.{option}", colour)

    # Frame styles
    style.configure("TFrame", background=theme.BG)
    style.configure("TLabelframe", background=theme.BG, foreground=theme.FG,
                   bordercolor=theme.BORDER, relief="solid")
    style.configure("TLabelframe.Label", background=theme.BG, foreground=theme.ACCENT,
                   font=("Helvetica", 10, "bold"))

    # Label styles
    style.configure("TLabel", background=theme.BG, foreground=theme.FG)
    style.configure("Title.TLabel", background=theme.BG, foreground=theme.ACCENT,
                   font=("Helvetica", 18, "bold"))
    style.configure("Version.TLabel", background=theme.BG, foreground=theme.FG_DIM,
                   font=("Helvetica", 9))
    style.configure("Status.TLabel", background=theme.BG, foreground=theme.SUCCESS,
                   font=("Helvetica", 9))

    # Entry styles
    # clam draws a light and a dark line inside every border, near white by
    # default, so each is set to the colour of what it edges.
    style.configure("TEntry", fieldbackground=theme.ENTRY_BG, foreground=theme.FG,
                   insertcolor=theme.FG, bordercolor=theme.BORDER,
                   lightcolor=theme.BORDER, darkcolor=theme.BORDER)
    style.map("TEntry",
              fieldbackground=[("focus", theme.BG_LIGHTER)],
              bordercolor=[("focus", theme.ACCENT)],
              lightcolor=[("focus", theme.ACCENT)])
    style.configure("TSeparator", background=theme.BORDER)

    # Button styles
    style.configure("TButton", background=theme.BUTTON_BG, foreground=theme.BUTTON_FG,
                   bordercolor=theme.ACCENT, focuscolor=theme.ACCENT,
                   font=("Helvetica", 9, "bold"), padding=(12, 6))
    style.map("TButton",
              background=[("disabled", theme.BG_LIGHTER), ("active", theme.ACCENT_HOVER)],
              foreground=[("disabled", theme.FG_DIM),
                          ("active", words_on(theme.ACCENT_HOVER, theme))])

    # Accent button (for primary actions)
    style.configure("Accent.TButton", background=theme.SUCCESS,
                   foreground=words_on(theme.SUCCESS, theme, theme.ACCENT_BUTTON_FG),
                   font=("Helvetica", 10, "bold"), padding=(15, 8))
    style.map("Accent.TButton",
              background=[("disabled", theme.BG_LIGHTER), ("active", theme.ACCENT_BUTTON_HOVER)],
              foreground=[("disabled", theme.FG_DIM),
                          ("active", words_on(theme.ACCENT_BUTTON_HOVER, theme,
                                              theme.ACCENT_BUTTON_FG))])

    # Small button style
    style.configure("Small.TButton", padding=(8, 4), font=("Helvetica", 8))

    # Treeview styles
    style.configure("Treeview",
                   background=theme.TREEVIEW_BG,
                   foreground=theme.FG,
                   fieldbackground=theme.TREEVIEW_BG,
                   bordercolor=theme.BORDER,
                   font=("Helvetica", 9))
    style.configure("Treeview.Heading",
                   background=theme.BG_LIGHTER,
                   foreground=theme.FG,
                   bordercolor=theme.BORDER,
                   font=("Helvetica", 9, "bold"))
    style.map("Treeview",
              background=[("selected", theme.TREEVIEW_SELECT)],
              foreground=[("selected", words_on(theme.TREEVIEW_SELECT, theme))])
    style.map("Treeview.Heading",
              background=[("active", theme.BG_LIGHT)])

    # Progressbar styles
    style.configure("TProgressbar",
                   background=theme.ACCENT,
                   troughcolor=theme.BG_LIGHT,
                   bordercolor=theme.BORDER,
                   lightcolor=theme.ACCENT,
                   darkcolor=theme.ACCENT)

    # Scrollbar styles
    style.configure("Vertical.TScrollbar",
                   background=theme.BG_LIGHTER,
                   troughcolor=theme.BG_LIGHT,
                   bordercolor=theme.BG,
                   arrowcolor=theme.FG)
    style.map("Vertical.TScrollbar",
              background=[("active", theme.ACCENT)])

    # Notebook (tab) styles
    style.configure("TNotebook", background=theme.BG, bordercolor=theme.BORDER)
    style.configure("TNotebook.Tab", background=theme.BG_LIGHT, foreground=theme.FG_DIM,
                   font=("Helvetica", 10, "bold"), padding=(16, 6))
    style.map("TNotebook.Tab",
              background=[("selected", theme.BG), ("active", theme.BG_LIGHTER)],
              foreground=[("selected", theme.ACCENT), ("active", theme.FG)])

    # Combobox styles
    style.configure("TCombobox",
                   fieldbackground=theme.ENTRY_BG,
                   background=theme.BG_LIGHTER,
                   foreground=theme.FG,
                   arrowcolor=theme.FG,
                   bordercolor=theme.BORDER,
                   lightcolor=theme.BORDER, darkcolor=theme.BORDER)
    style.map("TCombobox",
              bordercolor=[("focus", theme.ACCENT)],
              lightcolor=[("focus", theme.ACCENT)],
              fieldbackground=[("readonly", theme.ENTRY_BG)],
              foreground=[("readonly", theme.FG)])

    # Checkbutton style
    style.configure("Dark.TCheckbutton",
                   background=theme.BG,
                   foreground=theme.FG,
                   font=("Helvetica", 9))
    style.map("Dark.TCheckbutton",
              background=[("active", theme.BG)],
              foreground=[("active", theme.FG)])

    # Radiobutton style
    style.configure("Dark.TRadiobutton",
                   background=theme.BG,
                   foreground=theme.FG,
                   font=("Helvetica", 9))
    style.map("Dark.TRadiobutton",
              background=[("active", theme.BG)],
              foreground=[("active", theme.FG)])

    _setup_plain_styles(style, theme)

    # Scale style
    style.configure("TScale",
                   background=theme.BG,
                   troughcolor=theme.BG_LIGHT)


def _setup_plain_styles(style, theme):
    """The larger, flatter styles of the Settings window and the layouts
    built around plain choices (snatch/layouts/)."""
    body = ("Helvetica", 11)
    style.configure("Page.TLabel", font=body)
    style.configure("Dim.TLabel", foreground=theme.FG_DIM, font=body)
    style.configure("Bad.TLabel", foreground=theme.ACCENT, font=body)
    style.configure("Heading.TLabel", font=("Helvetica", 12, "bold"))
    style.configure("VideoTitle.TLabel", font=("Helvetica", 15, "bold"))

    def button(name, background, foreground, hover, font=body, padding=(14, 7),
               border=None):
        border = border or background
        # clam draws a light and a dark edge; one colour makes them flat.
        style.configure(name, background=background, foreground=foreground,
                        bordercolor=border, lightcolor=background,
                        # The keyboard focus ring borrows VIDEO_ONLY.
                        darkcolor=background, focuscolor=theme.VIDEO_ONLY,
                        font=font, padding=padding)
        style.map(name,
                  background=[("disabled", background), ("active", hover)],
                  lightcolor=[("active", hover)], darkcolor=[("active", hover)],
                  foreground=[("disabled", theme.FG_DIM),
                              ("active", words_on(hover, theme, foreground))])

    button("Quiet.TButton", theme.BG_LIGHT, theme.FG, theme.BG_LIGHTER,
           border=theme.BORDER)
    button("Go.TButton", theme.BUTTON_BG, theme.BUTTON_FG, theme.ACCENT_HOVER,
           font=("Helvetica", 13, "bold"), padding=(28, 9))
    button("Side.Go.TButton", theme.BUTTON_BG, theme.BUTTON_FG,
           theme.ACCENT_HOVER, font=("Helvetica", 11, "bold"), padding=(6, 7))
    button("Link.TButton", theme.BG, theme.FG, theme.BG_LIGHTER,
           font=("Helvetica", 11, "underline"), padding=(4, 3))
    button("Nav.TButton", theme.BG, theme.FG_DIM, theme.BG_LIGHTER)
    button("NavOn.TButton", theme.BG, theme.FG, theme.BG_LIGHTER,
           font=("Helvetica", 11, "bold"))

    chosen = words_on(theme.BG_LIGHTER, theme, theme.FG)
    button("PickedOn.TButton", theme.BG_LIGHTER, chosen, theme.BG_LIGHTER,
           font=("Helvetica", 11, "bold"), border=theme.BORDER)
    button("Footer.Link.TButton", theme.BG_LIGHT, theme.FG, theme.BG_LIGHTER,
           font=("Helvetica", 11, "underline"), padding=(4, 3))
    # A column of page names, darker than the page.
    button("SideNav.TButton", theme.ENTRY_BG, theme.FG_DIM, theme.BG_LIGHT,
           padding=(10, 9))
    button("SideNavOn.TButton", theme.BG_LIGHTER, chosen, theme.BG_LIGHTER,
           font=("Helvetica", 11, "bold"), padding=(10, 9))
    for name in ("SideNav.TButton", "SideNavOn.TButton"):
        style.configure(name, anchor="w", width=0)
    style.configure("Footer.Link.TButton", width=0)
    style.configure("Side.TFrame", background=theme.ENTRY_BG)
    style.configure("Side.TLabel", background=theme.ENTRY_BG,
                    foreground=theme.FG_DIM, font=body)
    style.configure("Side.Title.TLabel", background=theme.ENTRY_BG,
                    foreground=theme.ACCENT, font=("Helvetica", 18, "bold"))

    # These hug their words; a button is otherwise at least eleven wide.
    for name in ("Link.TButton", "Nav.TButton", "NavOn.TButton"):
        style.configure(name, width=0)

    for name in ("Option.TCheckbutton", "Choice.TRadiobutton",
                 "ChoiceOn.TRadiobutton"):
        ground = theme.BG_LIGHT if name.startswith("ChoiceOn") else theme.BG
        style.configure(name, background=ground, foreground=theme.FG,
                        font=body, indicatorsize=16, padding=(0, 4),
                        indicatorbackground=theme.ENTRY_BG,
                        indicatorforeground=theme.BUTTON_FG,
                        focuscolor=theme.VIDEO_ONLY)
        style.map(name, background=[("active", ground)],
                  foreground=[("disabled", theme.FG_DIM)],
                  indicatorbackground=[("selected", theme.BUTTON_BG)])

    _use_tick_boxes(style, theme)

    # The strip along the bottom of the window.
    style.configure("Footer.TFrame", background=theme.BG_LIGHT)
    style.configure("Footer.TLabel", background=theme.BG_LIGHT,
                    foreground=theme.FG, font=body)
    style.configure("Footer.Dim.TLabel", background=theme.BG_LIGHT,
                    foreground=theme.FG_DIM, font=body)
    style.configure("Footer.Horizontal.TProgressbar", background=theme.SUCCESS,
                    lightcolor=theme.SUCCESS, darkcolor=theme.SUCCESS,
                    troughcolor=theme.ENTRY_BG, bordercolor=theme.BORDER)

    style.configure("Footer.Heading.TLabel", background=theme.BG_LIGHT,
                    foreground=theme.FG, font=("Helvetica", 12, "bold"))
    style.configure("Results.Treeview", rowheight=78, font=body,
                    borderwidth=0)
    style.configure("Choice.Treeview", rowheight=34, font=body)
    style.configure("Queue.Treeview", rowheight=46, font=body, borderwidth=0,
                    background=theme.BG_LIGHT, fieldbackground=theme.BG_LIGHT)
    for name in ("Results.Treeview", "Choice.Treeview", "Queue.Treeview"):
        style.configure(name, bordercolor=theme.BORDER,
                        lightcolor=theme.BORDER, darkcolor=theme.BORDER)
    # A notebook whose pages are switched by buttons, so it draws no tabs.
    style.configure("Pages.TNotebook", borderwidth=0, bordercolor=theme.BG,
                    lightcolor=theme.BG, darkcolor=theme.BG, tabmargins=0)
    style.layout("Pages.TNotebook.Tab", [])


TICK_BOX_PX = 18


def _tick_box(root, edge, fill, tick=None):
    """A square picture of a tick box, with a tick if given its colour."""
    size = TICK_BOX_PX
    image = tk.PhotoImage(master=root, width=size + 6, height=size)
    image.put(edge, to=(0, 0, size, size))
    image.put(fill, to=(2, 2, size - 2, size - 2))
    if tick:
        # Down to the low point, then up to the right, three pixels thick.
        for x in range(4, 14):
            y = x + 4 if x <= 7 else 18 - x
            image.put(tick, to=(x, y - 1, x + 1, y + 2))
    return image


def _use_tick_boxes(style, theme):
    """Draw Option.TCheckbutton with a tick: clam marks a chosen box with a
    cross, which can be read as "off"."""
    root = style.master
    element = f"{theme.__name__}.tick"
    if element not in style.element_names():
        off = _tick_box(root, theme.FG_DIM, theme.ENTRY_BG)
        on = _tick_box(root, theme.BUTTON_BG, theme.BUTTON_BG, theme.BUTTON_FG)
        # Tk keeps only a name, so the pictures live as long as the window.
        root.tick_boxes = getattr(root, "tick_boxes", []) + [off, on]
        style.element_create(element, "image", off, ("selected", on))
    style.layout("Option.TCheckbutton", [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            (element, {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})])
