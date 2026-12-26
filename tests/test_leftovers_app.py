"""Small faults the December reviews left over (SNAT-0165, 0171, 0172)."""

import time

from snatch.downloader import queue_row

LINK = "https://example.invalid/v"


def all_widgets(widget):
    yield widget
    for child in widget.winfo_children():
        yield from all_widgets(child)


# -- One progress step with a long queue -----------------------------------

def test_a_font_used_to_measure_is_held_open_by_a_widget(make_app):
    """Tk opens a font no widget uses again for every single measure."""
    app = make_app(layout="side_by_side")
    held = {str(widget.cget("font")) for widget in all_widgets(app.root)
            if "font" in (widget.keys() or ())}
    assert str(app.layout._queue_font) in held
    assert str(app.layout._result_font) in held


def test_a_progress_step_is_quick_with_a_long_queue(make_app):
    app = make_app(layout="side_by_side")
    app.queue_tree.winfo_width = lambda: 270  # a hidden window has no width
    app.download_queue = [
        queue_row(f"{LINK}{i}", f"An ordinary title of a usual length, part {i}")
        for i in range(50)]
    app._refresh_queue_tree()
    began = time.process_time()
    app._set_row_status(app.download_queue[0], "42%")
    assert time.process_time() - began < 0.2
