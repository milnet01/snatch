"""The cookie arguments handed to yt-dlp (SNAT-0115)."""


import pytest

from snatch.cookies import get_cookie_args


# ── get_cookie_args ──────────────────────────────────────────────────

def test_a_chosen_browser_beats_a_cookie_file(tmp_path):
    file = tmp_path / "cookies.txt"
    file.write_text("x", encoding="utf-8")
    assert get_cookie_args(str(file), "firefox") == [
        "--cookies-from-browser", "firefox"]


@pytest.mark.parametrize("browser", [None, "", "none"])
def test_no_browser_uses_an_existing_cookie_file(browser, tmp_path):
    file = tmp_path / "cookies.txt"
    file.write_text("x", encoding="utf-8")
    assert get_cookie_args(str(file), browser) == ["--cookies", str(file)]


@pytest.mark.parametrize("file", [None, "", "nope.txt"])
def test_no_browser_and_no_file_means_no_arguments(file, tmp_path):
    path = str(tmp_path / file) if file else file
    assert get_cookie_args(path, "none") == []


def test_a_directory_is_not_a_cookie_file(tmp_path):
    assert get_cookie_args(str(tmp_path), "none") == []
