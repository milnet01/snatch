"""Custom tkinter widgets"""

import sys
import tkinter as tk
from tkinter import ttk

from .theme import THEMES, get_theme


def attach_context_menu(widget, editable=True):
    """Give an Entry or Text a right-click Cut / Copy / Paste / Select All menu.

    Ctrl+A (Cmd+A on macOS) is bound to the same Select All. Tk's own class
    binding for it on X11 is the Emacs "go to line start", which is not what
    anyone using a desktop app expects.

    The menu is a child of the widget, so it is destroyed with it — a theme
    switch rebuilds every widget, which rebuilds the menu in the new colours
    and leaves nothing to clean up.

    Right-click is Button-3 everywhere except macOS, where Tk reports it as
    Button-2. Binding Button-2 on X11 would shadow middle-click paste of the
    primary selection, so the sequence is chosen per platform, not both.
    """
    theme = get_theme()
    menu = tk.Menu(widget, tearoff=0,
                   bg=theme.BG_LIGHT, fg=theme.FG,
                   activebackground=theme.BUTTON_BG,
                   activeforeground=theme.BUTTON_FG,
                   borderwidth=1, relief="solid")

    def _emit(virtual_event):
        return lambda: widget.event_generate(virtual_event)

    def _select_all():
        if isinstance(widget, tk.Text):
            widget.tag_add(tk.SEL, "1.0", "end-1c")
        else:
            widget.select_range(0, tk.END)
            widget.icursor(tk.END)

    if editable:
        menu.add_command(label="Cut", command=_emit("<<Cut>>"))
    menu.add_command(label="Copy", command=_emit("<<Copy>>"))
    if editable:
        menu.add_command(label="Paste", command=_emit("<<Paste>>"))
    menu.add_separator()
    menu.add_command(label="Select All", command=_select_all,
                     accelerator="Cmd+A" if sys.platform == "darwin" else "Ctrl+A")

    def _select_all_key(_event):
        _select_all()
        return "break"  # Stop the class binding moving the cursor after us

    modifier = "Command" if sys.platform == "darwin" else "Control"
    # Both cases, so the shortcut still works with Caps Lock on.
    for key in ("a", "A"):
        widget.bind(f"<{modifier}-{key}>", _select_all_key)

    def _popup(event):
        widget.focus_set()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    widget.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>", _popup)
    return menu


def labelled_menu(parent, variable, values, width, label=str, on_change=None):
    """A Combobox over `values` that shows each through `label`.

    It follows `variable`, which another menu may also change.
    """
    combo = ttk.Combobox(parent, values=[label(v) for v in values],
                         state="readonly", width=width, font=("Helvetica", 11))

    def show(*_args):
        combo.set(label(variable.get()))

    def chosen(_event):
        variable.set(values[combo.current()])
        combo.selection_clear()
        if on_change:
            on_change()

    show()
    trace = variable.trace_add("write", show)
    combo.bind("<Destroy>", lambda e: variable.trace_remove("write", trace))
    combo.bind("<<ComboboxSelected>>", chosen)
    return combo


def theme_menu(parent, app, chosen=None, **options):
    """The menu of themes. `chosen` runs after a choice, in place of
    app._change_theme; `options` are a Combobox's own."""
    menu = ttk.Combobox(parent, textvariable=app.theme_var,
                        values=list(THEMES), state="readonly", **options)
    menu.bind("<<ComboboxSelected>>",
              lambda e: (chosen or app._change_theme)())
    return menu


class ScrollableFrame(ttk.Frame):
    """A frame whose `content` scrolls once the window is too short for it.

    `min_height` is a callable giving the least height the content can use.
    Given more, the content fills the space, so its expanding rows grow as
    they would in a plain frame. Given less, the content keeps that height
    and a scrollbar appears. Only height decides, so showing the scrollbar,
    which narrows the canvas, cannot flip the decision back.
    """

    # Widgets that do something of their own with the wheel. A Combobox
    # changes its value, so scrolling the page across one would too.
    WHEEL_OWNERS = (ttk.Treeview, tk.Text, ttk.Combobox)

    def __init__(self, parent, min_height):
        super().__init__(parent)
        self._min_height = min_height
        self._canvas = tk.Canvas(self, background=get_theme().BG,
                                 highlightthickness=0, borderwidth=0)
        self._scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL,
                                        command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self._canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.content = ttk.Frame(self._canvas)
        self._window = self._canvas.create_window(0, 0, anchor=tk.NW,
                                                  window=self.content)
        self._canvas.bind("<Configure>", self._layout)
        self.content.bind("<Configure>", self._layout)
        # bind_all, because a wheel event goes to the widget under the
        # pointer and does not travel up to its parents. A theme switch
        # rebuilds this frame, and the new binding replaces the old one.
        # tkinter registers a bind_all command on the root and never frees
        # it, so destroy() has to (SNAT-0128).
        self._wheel_bindings = [
            (sequence, self.bind_all(sequence, self._on_wheel))
            for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>")]

    def destroy(self):
        """Release the wheel bindings, which tkinter would keep forever."""
        root = self._root()
        for sequence, funcid in self._wheel_bindings:
            try:
                # Leave a newer frame's binding alone.
                if funcid in root.tk.call("bind", "all", sequence):
                    root.unbind_all(sequence)
                root.deletecommand(funcid)
            except tk.TclError:
                pass
        self._wheel_bindings = []
        super().destroy()

    def _layout(self, _event=None):
        available = self._canvas.winfo_height()
        height = max(available, self._min_height())
        width = self._canvas.winfo_width()
        self._canvas.itemconfigure(self._window, width=width, height=height)
        self._canvas.configure(scrollregion=(0, 0, width, height))
        if height > available:
            self._scrollbar.pack(side=tk.RIGHT, fill=tk.Y, before=self._canvas)
        else:
            self._scrollbar.pack_forget()
            self._canvas.yview_moveto(0)

    def _contains(self, widget):
        """True when `widget` is this frame or inside it.

        Compared by whole path parts: a plain prefix test also matched a
        sibling named frame2 when this one is frame (SNAT-0110).
        """
        path, own = str(widget), str(self)
        return path == own or path.startswith(own + ".")

    def _on_wheel(self, event):
        widget = event.widget
        if (not self._scrollbar.winfo_ismapped()
                or not self._contains(widget)
                or isinstance(widget, self.WHEEL_OWNERS)):
            return
        # X11 reports the wheel as buttons 4 and 5; Windows and macOS as a
        # signed delta on <MouseWheel>.
        upward = event.num == 4 or getattr(event, "delta", 0) > 0
        self._canvas.yview_scroll(-1 if upward else 1, "units")


class ToggleSwitch(tk.Canvas):
    """A custom on/off toggle switch widget"""

    WIDTH = 50
    HEIGHT = 26
    PAD = 3

    def __init__(self, parent, variable, on_text, off_text,
                 on_color=None, off_color=None, **kwargs):
        theme = get_theme()
        if on_color is None:
            on_color = theme.SUCCESS
        if off_color is None:
            off_color = theme.BG_LIGHTER
        super().__init__(parent, width=self.WIDTH, height=self.HEIGHT,
                         bg=theme.BG, highlightthickness=0, **kwargs)
        self.variable = variable
        self.on_text = on_text
        self.off_text = off_text
        self.on_color = on_color
        self.off_color = off_color

        self.label = tk.Label(parent, text="", font=("Helvetica", 9, "bold"),
                              bg=theme.BG, fg=theme.FG)

        self.bind("<Button-1>", self._toggle)
        self.label.bind("<Button-1>", self._toggle)

        self._last_drawn_value = None

        # Watch variable changes (store trace ID for cleanup)
        self._trace_id = self.variable.trace_add("write", self._on_var_change)
        self._draw()

    def cleanup(self):
        """Remove variable trace to prevent callback accumulation"""
        if self._trace_id is not None:
            try:
                self.variable.trace_remove("write", self._trace_id)
            except (tk.TclError, ValueError):
                pass
            self._trace_id = None

    def _toggle(self, event=None):
        self.variable.set(0 if self.variable.get() else 1)

    def _on_var_change(self, *args):
        # Skip redraw if visual state hasn't changed
        current = self.variable.get()
        if current == self._last_drawn_value:
            return
        self._draw()

    def _draw(self):
        theme = get_theme()
        self.delete("all")
        is_on = self.variable.get() == 1
        self._last_drawn_value = self.variable.get()
        w, h, pad = self.WIDTH, self.HEIGHT, self.PAD
        r = h // 2

        # Track (pill shape)
        track_color = self.on_color if is_on else self.off_color
        self.create_oval(0, 0, h, h, fill=track_color, outline=track_color)
        self.create_oval(w - h, 0, w, h, fill=track_color, outline=track_color)
        self.create_rectangle(r, 0, w - r, h, fill=track_color, outline=track_color)

        # Knob
        knob_r = r - pad
        if is_on:
            cx = w - r
        else:
            cx = r
        self.create_oval(cx - knob_r, pad, cx + knob_r, h - pad,
                         fill=theme.KNOB, outline=theme.KNOB)

        # Update label text
        self.label.config(text=self.on_text if is_on else self.off_text,
                          fg=self.on_color if is_on else theme.FG_DIM)

    def grid(self, **kwargs):
        """Grid the switch; label must be placed separately"""
        super().grid(**kwargs)

    def pack(self, **kwargs):
        """Pack the switch only; label must be placed separately"""
        super().pack(**kwargs)
