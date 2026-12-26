"""Platform-aware helpers — paths, binary resolution, file-open.

When running from source (dev mode), behaves identically to the pre-existing
Linux logic so nothing regresses. When frozen by PyInstaller (Windows .exe),
resolves bundled binaries from sys._MEIPASS and writes user data next to the
.exe itself rather than into the temp-extraction directory.
"""

import os
import shutil
import subprocess
import sys
import uuid


def is_windows():
    return sys.platform == "win32"


def is_macos():
    return sys.platform == "darwin"


# Per-tool install advice, one entry per platform. Kept here rather than at
# each call site because the same tool is recommended from more than one
# place and the copies drifted: _no_player_message() branched three ways
# while media_info.py and downloader.py still told every non-Windows user to
# run apt -- wrong on macOS, and wrong on the openSUSE, Fedora and Arch
# machines this project is actually developed on (SNAT-0053).
#
# Each value is the install step alone. The framing around it ("ffprobe not
# found", "No in-app player") belongs to the caller, which is what makes one
# table serve messages that read quite differently.
_INSTALL_HINTS = {
    "ffmpeg": {
        "windows": ("Install ffmpeg from https://www.gyan.dev/ffmpeg/builds/\n"
                    "and add it to your PATH."),
        "macos": "brew install ffmpeg",
        "linux": "sudo zypper install ffmpeg   (or apt/dnf/pacman)",
    },
    "mpv": {
        # The caller adds "Then restart the app." to every platform's step.
        "windows": "Install mpv from https://mpv.io/installation/",
        "macos": "brew install mpv",
        "linux": "sudo zypper install mpv   (or apt/dnf/pacman)",
    },
    # Deno first: yt-dlp prefers it, and its installer needs no package
    # manager. Windows gets Node.js because the Deno line is a shell script.
    "jsruntime": {
        "windows": ("Install Node.js from https://nodejs.org/\n"
                    "(the LTS installer is fine)."),
        "macos": ("Install Deno (recommended):\n"
                  "curl -fsSL https://deno.land/install.sh | sh\n\n"
                  "Or install Node.js:\n"
                  "brew install node"),
        "linux": ("Install Deno (recommended):\n"
                  "curl -fsSL https://deno.land/install.sh | sh\n\n"
                  "Or install Node.js:\n"
                  "sudo zypper install nodejs   (or apt/dnf/pacman)"),
    },
}


def install_hint(tool):
    """Return install advice for `tool` on the platform we are running on.

    Raises KeyError for an unknown tool rather than returning a vague
    fallback -- a message telling the user to install nothing in particular
    is worse than a crash in a test.
    """
    hints = _INSTALL_HINTS[tool]
    if is_windows():
        return hints["windows"]
    if is_macos():
        return hints["macos"]
    return hints["linux"]


# Where systems keep their trusted certificates, as one file. All are
# root-owned on the systems that use them.
SYSTEM_CA_BUNDLES = (
    "/etc/ssl/certs/ca-certificates.crt",  # Debian, Ubuntu, Arch
    "/etc/pki/tls/certs/ca-bundle.crt",    # Fedora, RHEL
    "/etc/ssl/ca-bundle.pem",              # openSUSE
    "/etc/ssl/cert.pem",                   # macOS, Alpine
)


def use_system_ca_bundle():
    """Point a frozen build's HTTPS at the certificates this system trusts.

    The bundled OpenSSL looks where the build machine keeps them, so on any
    other layout every HTTPS check fails closed: no thumbnail, no version
    check (SNAT-0088). Windows reads its own store. A user's own
    SSL_CERT_FILE or SSL_CERT_DIR is left alone.
    """
    if not is_frozen() or is_windows():
        return
    if os.environ.get("SSL_CERT_FILE") or os.environ.get("SSL_CERT_DIR"):
        return
    for bundle in SYSTEM_CA_BUNDLES:
        if os.path.isfile(bundle):
            os.environ["SSL_CERT_FILE"] = bundle
            return


def restore_child_library_path():
    """Stop the programs this app starts inheriting the bundle's libraries.

    PyInstaller's bootloader points LD_LIBRARY_PATH at the bundle, for its own
    use. A child inherits that, and the bundled yt-dlp runs under the system's
    python3, which then loads the bundle's older libcrypto and dies on any
    newer distro (SNAT-0087). This process's own libraries are unaffected:
    the loader read the variable when it started. The saved _ORIG value is
    what the user had, and is absent when they had none.
    """
    if not is_frozen() or is_windows():
        return
    original = os.environ.get("LD_LIBRARY_PATH_ORIG")
    if original is None:
        os.environ.pop("LD_LIBRARY_PATH", None)
    else:
        os.environ["LD_LIBRARY_PATH"] = original


def is_frozen():
    """True when running inside a PyInstaller bundle."""
    return getattr(sys, "frozen", False)


# Written by the distro package's build, beside these modules, and by nothing
# else; .gitignore keeps it out of the repository (SNAT-0028). A guess from an
# unwritable folder would take a read-only checkout for a package.
_PACKAGE_MARKER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "INSTALLED_BY_PACKAGE")
_PACKAGE_INSTALL = None


def is_package_install():
    """True when a distro package installed this copy (SNAT-0028).

    A frozen build never carries the marker, so this and is_frozen() are
    never both true.
    """
    global _PACKAGE_INSTALL
    if _PACKAGE_INSTALL is None:
        _PACKAGE_INSTALL = os.path.isfile(_PACKAGE_MARKER)
    return _PACKAGE_INSTALL


def app_data_dir():
    """Directory for user data (config.json, history.json, queue.json,
    cookies.txt, downloads).

    Frozen Windows .exe: the directory containing the .exe, so the app stays
    portable — copy the .exe and its data travels with it.

    Frozen macOS .app: ~/Library/Application Support/Snatch. Writing next to
    sys.executable would put user data *inside* the .app bundle, which breaks
    on upgrade and on a read-only /Applications mount.

    Frozen Linux AppImage: $XDG_DATA_HOME/snatch (default ~/.local/share/snatch).
    sys.executable points inside the AppImage's read-only mount, which is
    gone on exit, so it can never hold user data.

    Distro package: the AppImage's folder, so the two share settings. The
    install folder is read-only (SNAT-0028).

    Dev mode: the project root (same as the previous script_dir behaviour).
    """
    if is_frozen():
        if is_windows():
            return os.path.dirname(os.path.abspath(sys.executable))
        if is_macos():
            base = os.path.expanduser("~/Library/Application Support")
            return _ensure_dir(os.path.join(base, "Snatch"))
        return _xdg_data_dir()
    if is_package_install():
        return _xdg_data_dir()
    return project_root()


def _xdg_data_dir():
    # The XDG spec says a relative value is invalid and must be ignored.
    base = os.environ.get("XDG_DATA_HOME", "")
    if not os.path.isabs(base):
        base = os.path.expanduser("~/.local/share")
    return _ensure_dir(os.path.join(base, "snatch"))


def _ensure_dir(path):
    """Create a user-data directory 0700 if absent, and return it."""
    try:
        os.makedirs(path, mode=0o700, exist_ok=True)
    except OSError:
        pass
    return path


_USER_BIN_DIR = None


def create_private_file(directory, prefix):
    """Make a new owner-only file in `directory`. Returns (fd, path).

    One attempt, and OSError if it fails. tempfile.mkstemp tries again when a
    Windows folder that looks writable refuses the file, on Python 3.12 almost
    without end, and Snatch then hung before its window opened. O_EXCL means
    an existing file or a planted link is never opened.
    """
    path = os.path.join(directory, prefix + uuid.uuid4().hex)
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    return os.open(path, flags, 0o600), path


def _is_writable_dir(path):
    """True when a file can actually be created in `path`.

    os.access(W_OK) is not enough: it answers from the permission bits, and
    on Windows a directory can report writable and still refuse the write.
    Probing costs one create+unlink, which is why user_bin_dir() caches.
    The name is new each time, so the probe never follows a link planted at a
    fixed name or collides with a second copy.
    """
    try:
        fd, probe = create_private_file(path, ".snatch-write-probe-")
        os.close(fd)
        os.unlink(probe)
        return True
    except OSError:
        return False


def user_bin_dir():
    """Writable directory for binaries the app has fetched for itself.

    Sits inside app_data_dir(), so it survives an upgrade. The bundled copy
    lives inside the packaged app, which is read-only and replaced on
    upgrade -- that is precisely why a packaged build could not update its
    own yt-dlp before (SNAT-0016).

    Windows falls back to %LOCALAPPDATA%\\Snatch\\bin when the directory
    holding the .exe cannot be written to. app_data_dir() deliberately puts
    user data next to the .exe so the app stays portable, which is right on a
    USB stick and wrong under C:\\Program Files, where writing needs admin
    rights. ONLY this directory falls back: config.json and history.json stay
    where app_data_dir() puts them, because moving them would strand the
    settings of someone who already has them.

    Running from SOURCE it is app_data_dir()/bin/updated, not
    app_data_dir()/bin: from source app_data_dir() is the repo root, and
    <repo>/bin is where scripts/fetch-binaries.sh puts the PINNED copy, which
    an update must never overwrite (the dialog promises the bundled copy is
    kept). Frozen builds need no such split: their bundled copy lives inside
    the packaged app. A distro package takes the frozen layout, so it and the
    AppImage share one fetched yt-dlp (SNAT-0028).

    Cached -- find_ytdlp() runs on every subprocess call and the Windows
    writability probe is a real filesystem write.
    """
    global _USER_BIN_DIR
    if _USER_BIN_DIR is None:
        shared = is_frozen() or is_package_install()
        parts = ["bin"] if shared else ["bin", "updated"]
        candidate = _ensure_dir(os.path.join(app_data_dir(), *parts))
        if is_windows() and not _is_writable_dir(candidate):
            base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
            candidate = _ensure_dir(os.path.join(base, "Snatch", "bin"))
        _USER_BIN_DIR = candidate
    return _USER_BIN_DIR


def project_root():
    """The folder holding the snatch/ package: the checkout, or the install."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def exe_name(name):
    """`name` as a file name on this platform: with .exe on Windows."""
    return name + (".exe" if is_windows() else "")


def resource_path(*parts):
    """Locate a bundled read-only resource (icon, binary, data file).

    Frozen: sys._MEIPASS is the bundle's resource dir -- the temp extraction
    dir of the one-file Windows .exe, a directory inside the Linux and macOS
    bundles.
    Dev: project root.
    """
    if is_frozen():
        base = sys._MEIPASS  # noqa: SLF001 — PyInstaller's documented API
    else:
        base = project_root()
    return os.path.join(base, *parts)


def _find_bundled_binary(name, subdir=None):
    """Return the path to a bundled binary if present, else None.

    Frozen: <_MEIPASS>/bin/<name>(.exe), the copy inside the packaged app.

    From source: the repo's own bin/ directory, which scripts/fetch-binaries.sh
    fills with the SAME pinned binaries a release ships. Without this a source
    run silently used whatever was on PATH, which is how a developer ended up
    on a yt-dlp that cannot play YouTube while the packaged build was fine --
    the pinned version is the fix, and a source run was not getting it. Absent
    until a build or fetch has run, in which case the PATH fallback applies as
    before.

    Distro package: None. It ships no bin/, and a stray one in the install
    folder must never become the floor; the system's copies are (SNAT-0028).

    `subdir` names a bundle kept as a directory, bin/<subdir>/<name>: mpv
    needs its DLLs beside the executable (SNAT-0108).
    """
    if is_package_install():
        return None
    parts = ("bin",) + ((subdir,) if subdir else ()) + (exe_name(name),)
    if is_frozen():
        candidate = resource_path(*parts)
        return candidate if os.path.isfile(candidate) else None
    repo_bin = os.path.join(project_root(), *parts)
    return repo_bin if os.path.isfile(repo_bin) else None


def _find_updated_binary(name):
    """Return a self-updated copy of `name` from user_bin_dir(), else None.

    Only yt-dlp is ever written here (SNAT-0016). It is the one bundled tool
    that goes stale on somebody else's schedule -- YouTube changes and yt-dlp
    has to chase it, faster than we cut releases. ffmpeg, mpv and QuickJS are
    stable and large, so they stay bundled and ship with a release.

    A file that is not executable is ignored rather than returned, so a
    half-written or wrongly-permissioned download falls through to the
    bundled copy instead of breaking the app.
    """
    candidate = os.path.join(user_bin_dir(), exe_name(name))
    if not os.path.isfile(candidate):
        return None
    if not is_windows() and not os.access(candidate, os.X_OK):
        return None
    return candidate


def find_ytdlp():
    """Resolve yt-dlp: self-updated copy, then bundled, then PATH.

    The bundled copy stays as the floor, so a failed or half-written download
    can never leave the app with no yt-dlp at all. A distro package bundles
    none, so its floor is the system's copy on PATH.
    """
    updated = _find_updated_binary("yt-dlp")
    if updated:
        return updated
    bundled = _find_bundled_binary("yt-dlp")
    if bundled:
        return bundled
    on_path = shutil.which("yt-dlp")
    if on_path:
        return on_path
    return "yt-dlp"  # last-resort literal — subprocess will surface FileNotFoundError


def updated_ytdlp_path():
    """Path of the self-updated yt-dlp if one is in use, else None.

    Lets the UI offer a way back to the bundled copy without reaching into
    this module's private lookup (SNAT-0016).
    """
    return _find_updated_binary("yt-dlp")


def find_ffmpeg():
    """Resolve ffmpeg. Returns None if not found (caller should omit --ffmpeg-location)."""
    bundled = _find_bundled_binary("ffmpeg")
    if bundled:
        return bundled
    return shutil.which("ffmpeg")


def find_ffprobe():
    """Resolve ffprobe. Bundled copy wins; otherwise falls back to PATH; otherwise 'ffprobe'."""
    bundled = _find_bundled_binary("ffprobe")
    if bundled:
        return bundled
    on_path = shutil.which("ffprobe")
    if on_path:
        return on_path
    return "ffprobe"


def _find_bundled_mpv():
    """The bundled mpv executable, or None; never a copy found on PATH."""
    return _find_bundled_binary("mpv", subdir="mpv")


def find_mpv():
    """Resolve mpv for the in-app player: bundled copy first, then PATH.

    mpv is bundled as a DIRECTORY (bin/mpv/) rather than a lone binary,
    because the Windows build needs its DLLs beside the executable. Returns
    the path to the executable, or None when there is no mpv at all — in
    which case the player falls back to opening the video in a browser.
    """
    bundled = _find_bundled_mpv()
    if bundled:
        return bundled
    return shutil.which("mpv")


def find_jsruntime():
    """Resolve a bundled JavaScript runtime, or None.

    yt-dlp needs one to solve YouTube's nsig challenges; without it,
    extraction is deprecated and some formats go missing. The packaged builds
    bundle QuickJS, so a user who downloaded a release never has to install
    Node.js or Deno. Returns (name, path) for --js-runtimes NAME:PATH, or None
    when running from source with nothing bundled.
    """
    bundled = _find_bundled_binary("qjs")
    if bundled:
        return ("quickjs", bundled)
    return None


def no_window_kwargs():
    """Popen/run arguments that keep Windows from flashing a console window.

    The packaged Windows build has no console of its own, so each console
    program it starts (yt-dlp, ffprobe, mpv) would otherwise open one.
    Empty elsewhere. getattr keeps the import safe on Linux, where the
    constant does not exist.
    """
    if not is_windows():
        return {}
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def is_web_link(text):
    """True for an http or https address, and nothing else."""
    return text.startswith(("http://", "https://"))


def _opener_argv(target):
    """The command that opens `target` on macOS or Linux, or None for ""."""
    if is_macos():
        return ["open", "--", target]
    # xdg-utils 1.1.3 (Ubuntu 22.04 and 24.04, Debian 12) rejects `--` with
    # "unexpected option '--'", so xdg-open gets none. A path is made safe
    # from being read as an option by passing its absolute form, which
    # starts with "/"; a URL starts with its scheme.
    if not is_web_link(target):
        target = os.path.realpath(target)
    return ["xdg-open", target]


def open_path(target):
    """Open a file, folder, or URL in the OS default handler.

    Safe against argument injection: os.startfile on Windows (no shell),
    `open --` on macOS, and on Linux xdg-open with an absolute path, because
    xdg-open does not accept `--` (see _opener_argv).
    """
    if not target:
        return
    if is_windows():
        # os.startfile is the Windows-native way; honours file associations.
        os.startfile(target)  # noqa: S606 — intentional, Windows-only API
        return
    subprocess.Popen(_opener_argv(target))
