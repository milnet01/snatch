"""Tree rows are read and written by column name, not by position (SNAT-0121)."""
from types import SimpleNamespace

from snatch.downloader import (DownloaderMixin, PLAYLIST_CHECKED,
                               PLAYLIST_UNCHECKED)


class _Tree:
    """Just the ttk.Treeview calls the playlist code makes."""

    def __init__(self, rows):
        self.rows = rows

    def get_children(self):
        return list(self.rows)

    def set(self, item, column, value=None):
        if value is None:
            return self.rows[item][column]
        self.rows[item][column] = value


def _host():
    rows = {"1": {"select": PLAYLIST_CHECKED, "index": "1"},
            "2": {"select": PLAYLIST_UNCHECKED, "index": "2"}}
    return SimpleNamespace(playlist_tree=_Tree(rows), playlist_entries=[{}, {}])


def test_select_all_and_deselect_all_write_the_select_column():
    host = _host()
    DownloaderMixin._playlist_select_all(host)
    assert {r["select"] for r in host.playlist_tree.rows.values()} == {PLAYLIST_CHECKED}
    DownloaderMixin._playlist_deselect_all(host)
    assert {r["select"] for r in host.playlist_tree.rows.values()} == {PLAYLIST_UNCHECKED}


def test_click_on_select_column_flips_only_that_row():
    host = _host()
    host.playlist_tree.identify_region = lambda x, y: "cell"
    host.playlist_tree.identify_column = lambda x: "#1"
    host.playlist_tree.identify_row = lambda y: "2"
    DownloaderMixin._toggle_playlist_select(host, SimpleNamespace(x=0, y=0))
    assert host.playlist_tree.rows["1"]["select"] == PLAYLIST_CHECKED
    assert host.playlist_tree.rows["2"]["select"] == PLAYLIST_CHECKED
    DownloaderMixin._toggle_playlist_select(host, SimpleNamespace(x=0, y=0))
    assert host.playlist_tree.rows["1"]["select"] == PLAYLIST_CHECKED
    assert host.playlist_tree.rows["2"]["select"] == PLAYLIST_UNCHECKED
