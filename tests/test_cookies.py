"""Cookie discovery, extraction and the arguments handed to yt-dlp (SNAT-0115).

Every test runs against a made-up HOME and a made-up Firefox profile, so no
real browser data is read. The copies of cookies.sqlite hold login cookies,
so "the temp copy is gone afterwards" is asserted, not assumed.
"""

import os
import sqlite3
import stat

import pytest

from snatch import cookies
from snatch.cookies import (extract_browser_cookies, find_firefox_cookies_db,
                            get_cookie_args)


@pytest.fixture
def home(tmp_path, monkeypatch):
    fake = tmp_path / "home"
    fake.mkdir()
    monkeypatch.setenv("HOME", str(fake))
    return fake


def _profile(home, name="abc.default", base=".mozilla/firefox", db=True):
    folder = home / base / name
    folder.mkdir(parents=True)
    if db:
        (folder / "cookies.sqlite").write_bytes(b"")
    return folder


def _ini(home, text, base=".mozilla/firefox"):
    folder = home / base
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "profiles.ini").write_text(text, encoding="utf-8")


# ── find_firefox_cookies_db ──────────────────────────────────────────

def test_no_firefox_at_all_finds_nothing(home):
    assert find_firefox_cookies_db() is None


def test_the_install_section_names_the_active_profile(home):
    _profile(home, "old.default")
    active = _profile(home, "new.default-release")
    _ini(home, "[Profile0]\nName=old\nPath=old.default\nDefault=1\n\n"
               "[Install4F96D1932A9F858E]\nDefault=new.default-release\n")
    assert find_firefox_cookies_db() == str(active / "cookies.sqlite")


def test_a_default_profile_section_is_used_without_an_install_section(home):
    _profile(home, "other.profile")
    wanted = _profile(home, "wanted.default")
    _ini(home, "[Profile0]\nName=o\nPath=other.profile\n\n"
               "[Profile1]\nName=w\nPath=wanted.default\nDefault=1\n")
    assert find_firefox_cookies_db() == str(wanted / "cookies.sqlite")


def test_an_absolute_profile_path_is_used_as_given(home, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "cookies.sqlite").write_bytes(b"")
    _ini(home, f"[Profile0]\nName=x\nIsRelative=0\nPath={elsewhere}\nDefault=1\n")
    assert find_firefox_cookies_db() == str(elsewhere / "cookies.sqlite")


def test_an_install_default_without_a_database_falls_through(home):
    _profile(home, "gone.default", db=False)
    fallback = _profile(home, "real.default")
    _ini(home, "[Install1]\nDefault=gone.default\n\n"
               "[Profile0]\nName=r\nPath=real.default\nDefault=1\n")
    assert find_firefox_cookies_db() == str(fallback / "cookies.sqlite")


def test_any_profile_with_a_database_is_the_last_resort(home):
    only = _profile(home, "lonely.profile")
    _ini(home, "[General]\nStartWithLastProfile=1\n")
    assert find_firefox_cookies_db() == str(only / "cookies.sqlite")


@pytest.mark.parametrize("base", [
    ".config/mozilla/firefox", "snap/firefox/common/.mozilla/firefox",
    ".var/app/org.mozilla.firefox/config/mozilla/firefox",
    "Library/Application Support/Firefox", "AppData/Roaming/Mozilla/Firefox"])
def test_the_other_places_are_searched_too(home, base):
    found = _profile(home, "x.default", base=base)
    _ini(home, "[Profile0]\nPath=x.default\nDefault=1\n", base=base)
    assert find_firefox_cookies_db() == str(found / "cookies.sqlite")


def test_a_percent_in_a_path_is_not_an_interpolation(home):
    found = _profile(home, "100%.default")
    _ini(home, "[Profile0]\nPath=100%.default\nDefault=1\n")
    assert find_firefox_cookies_db() == str(found / "cookies.sqlite")


def test_a_non_utf8_profiles_ini_means_no_profile_not_a_crash(home):
    folder = home / ".mozilla" / "firefox"
    folder.mkdir(parents=True)
    (folder / "profiles.ini").write_bytes(b"[Profile0]\nPath=\xff\xfe\n")
    assert find_firefox_cookies_db() is None


def test_a_malformed_profiles_ini_means_no_profile_not_a_crash(home):
    _ini(home, "this is not an ini file\n[unterminated\n")
    assert find_firefox_cookies_db() is None


# ── extract_browser_cookies ──────────────────────────────────────────

def _make_db(path, rows):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE moz_cookies (host TEXT, name TEXT, value TEXT, path TEXT,"
        " expiry INTEGER, isSecure INTEGER, isHttpOnly INTEGER)")
    conn.executemany("INSERT INTO moz_cookies VALUES (?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()


ROWS = [
    (".youtube.com", "SID", "s1", "/", 1900000000, 1, 1),
    ("youtube.com", "PREF", "p1", "/", 1900000001, 0, 0),
    (".google.com", "NID", "n1", "/x", 1900000002, 1, 0),
    ("google.com", "G", "g1", "/", 1900000003, 0, 0),
    ("evil.com", "STOLEN", "no", "/", 1900000004, 0, 0),
    ("notyoutube.com", "SNEAK", "no", "/", 1900000005, 0, 0),
]


@pytest.fixture
def firefox(home, tmp_path):
    folder = _profile(home, "p.default", db=False)
    db = folder / "cookies.sqlite"
    _make_db(db, ROWS)
    _ini(home, "[Profile0]\nPath=p.default\nDefault=1\n")
    return db


@pytest.fixture
def scratch_tmp(tmp_path, monkeypatch):
    """tempfile's folder, so leftovers from the copy can be listed."""
    folder = tmp_path / "tmp"
    folder.mkdir()
    monkeypatch.setattr(cookies.tempfile, "tempdir", str(folder))
    return folder


@pytest.mark.parametrize("browser", [None, "", "none", "chrome", "brave"])
def test_only_firefox_is_extracted_here(browser, firefox, tmp_path):
    out = tmp_path / "cookies.txt"
    assert extract_browser_cookies(browser, str(out)) is None
    assert not out.exists()


def test_firefox_without_a_profile_extracts_nothing(home, tmp_path):
    assert extract_browser_cookies("firefox", str(tmp_path / "c.txt")) is None


def test_the_netscape_file_holds_only_google_and_youtube_cookies(
        firefox, tmp_path, scratch_tmp):
    out = tmp_path / "cookies.txt"

    assert extract_browser_cookies("firefox", str(out)) == str(out)

    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Netscape HTTP Cookie File"
    body = {line.split("\t")[5]: line.split("\t")
            for line in lines if line and not line.startswith("#")}
    assert set(body) == {"SID", "PREF", "NID", "G"}
    # host, domain flag, path, secure flag, expiry, name, value
    assert body["SID"] == [".youtube.com", "TRUE", "/", "TRUE",
                           "1900000000", "SID", "s1"]
    assert body["PREF"][:4] == ["youtube.com", "FALSE", "/", "FALSE"]
    assert body["NID"][2] == "/x"


def test_a_newer_firefoxs_milliseconds_become_seconds(
        firefox, tmp_path, scratch_tmp):
    conn = sqlite3.connect(firefox)
    conn.execute("PRAGMA user_version = 16")
    conn.execute("UPDATE moz_cookies SET expiry = expiry * 1000 + 5")
    conn.commit()
    conn.close()
    out = tmp_path / "cookies.txt"
    extract_browser_cookies("firefox", str(out))
    assert "\t1900000000\tSID\t" in out.read_text(encoding="utf-8")


def test_the_cookie_file_is_owner_only_even_over_a_loose_one(
        firefox, tmp_path, scratch_tmp):
    out = tmp_path / "cookies.txt"
    out.write_text("old", encoding="utf-8")
    out.chmod(0o644)

    extract_browser_cookies("firefox", str(out))

    assert stat.S_IMODE(os.stat(out).st_mode) == 0o600


def test_the_temporary_copy_is_removed_after_success(
        firefox, tmp_path, scratch_tmp):
    extract_browser_cookies("firefox", str(tmp_path / "c.txt"))
    assert list(scratch_tmp.iterdir()) == []


def test_the_wal_and_shm_files_are_copied_so_recent_cookies_are_seen(
        firefox, tmp_path, scratch_tmp, monkeypatch):
    for ext in ("-wal", "-shm"):
        (firefox.parent / ("cookies.sqlite" + ext)).write_bytes(b"x")
    copied = []
    real = cookies.shutil.copyfile
    monkeypatch.setattr(cookies.shutil, "copyfile",
                        lambda src, dst: (copied.append(os.path.basename(dst)),
                                          real(src, dst))[1])
    # The fake journal files are not valid, so the read may fail; only the
    # copying is under test here.
    extract_browser_cookies("firefox", str(tmp_path / "c.txt"))
    assert copied == ["cookies.sqlite", "cookies.sqlite-wal", "cookies.sqlite-shm"]
    assert list(scratch_tmp.iterdir()) == []


def test_no_matching_rows_writes_no_file(home, tmp_path, scratch_tmp):
    folder = _profile(home, "p.default", db=False)
    _make_db(folder / "cookies.sqlite", [ROWS[4]])
    _ini(home, "[Profile0]\nPath=p.default\nDefault=1\n")
    out = tmp_path / "cookies.txt"

    assert extract_browser_cookies("firefox", str(out)) is None
    assert not out.exists()
    assert list(scratch_tmp.iterdir()) == []


def test_a_corrupt_database_is_a_failure_not_a_crash(
        home, tmp_path, scratch_tmp):
    folder = _profile(home, "p.default", db=False)
    (folder / "cookies.sqlite").write_bytes(b"this is not sqlite" * 100)
    _ini(home, "[Profile0]\nPath=p.default\nDefault=1\n")
    out = tmp_path / "cookies.txt"

    assert extract_browser_cookies("firefox", str(out)) is None
    assert not out.exists()
    assert list(scratch_tmp.iterdir()) == []


def test_a_database_without_the_cookie_table_is_a_failure(
        home, tmp_path, scratch_tmp):
    folder = _profile(home, "p.default", db=False)
    sqlite3.connect(folder / "cookies.sqlite").close()
    _ini(home, "[Profile0]\nPath=p.default\nDefault=1\n")

    assert extract_browser_cookies("firefox", str(tmp_path / "c.txt")) is None
    assert list(scratch_tmp.iterdir()) == []


def test_an_unwritable_output_is_a_failure_and_leaves_no_copy(
        firefox, tmp_path, scratch_tmp):
    out = tmp_path / "missing-folder" / "cookies.txt"

    assert extract_browser_cookies("firefox", str(out)) is None
    assert list(scratch_tmp.iterdir()) == []


def test_a_failed_temp_folder_is_a_failure(firefox, tmp_path, monkeypatch):
    def refuse(**_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(cookies.tempfile, "mkdtemp", refuse)
    assert extract_browser_cookies("firefox", str(tmp_path / "c.txt")) is None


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
