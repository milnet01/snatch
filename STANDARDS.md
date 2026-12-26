# Snatch — Standards Document

## 1. Project Overview

A modular tkinter GUI frontend for [yt-dlp](https://github.com/yt-dlp/yt-dlp), providing video downloading, YouTube search with embedded playback, media file inspection, and download history management.

**Entry point:** `snatch.py` (thin launcher) or `python -m snatch`

---

## 2. Architecture

### 2.1 Package Structure

```
snatch.py                  # Thin launcher (imports __main__.main)
snatch/
├── __init__.py                # Package init, HAS_DND; HAS_MPV is legacy, unread
├── __main__.py                # CLI entry point, creates root Tk window
├── app.py                     # SnatchApp class — composes all mixins
├── theme.py                   # Theme definitions + style setup
├── widgets.py                 # Custom widgets (ToggleSwitch, ScrollableFrame)
├── utils.py                   # Shared utilities (formatting, dialogs, treeview)
├── cookies.py                 # Which cookies yt-dlp is given; copies of a cookies file
├── player.py                  # PlayerMixin — embedded mpv via IPC
├── version.py                 # VersionMixin — yt-dlp version check + update; _open_https
├── self_update.py             # Snatch's own update: offer, notes, signed-manifest check, download
├── update_installer.py        # Which builds can update; the file swap and relaunch
├── update_dialog.py           # UpdateDialog — notes, Update now / Skip / Later
├── update_key.py              # The release signing key's public half
├── downloader.py              # DownloaderMixin — downloads, queue, format logic
├── quality.py                 # The three plain choices: which formats each one means
├── settings_window.py         # SettingsWindow — options chosen once
├── platform_utils.py          # Platform-aware paths, bundled-binary lookup, open_path
├── layouts/                   # What the window looks like (§2.4)
│   ├── __init__.py             # Docstring only: importing here makes a cycle
│   ├── base.py                 # Layout — the hooks, and builders layouts share
│   ├── plain.py                # PlainLayout — parts the three below share
│   ├── one_step.py             # OneStepLayout — the default
│   ├── side_by_side.py         # SideBySideLayout — downloads always in view
│   ├── one_list.py             # OneListLayout — one box, every video in one list
│   ├── classic.py              # ClassicLayout — everything on one page
│   └── registry.py             # LAYOUTS by config name, DEFAULT_LAYOUT
└── tabs/                      # What each page does
    ├── __init__.py             # Empty module marker
    ├── download.py             # DownloadTabMixin — link box, paste, drag and drop
    ├── search.py               # SearchTabMixin — YouTube search
    ├── media_info.py           # MediaInfoTabMixin — ffprobe
    └── history.py              # HistoryTabMixin — history list and file
```

### 2.2 Mixin Composition

The main class `SnatchApp` (in `app.py`) composes functionality via mixin inheritance:

```python
class SnatchApp(DownloadTabMixin, SearchTabMixin, MediaInfoTabMixin,
               HistoryTabMixin, PlayerMixin, VersionMixin, DownloaderMixin):
```

**MRO:** `SnatchApp → DownloadTabMixin → SearchTabMixin → MediaInfoTabMixin → HistoryTabMixin → PlayerMixin → VersionMixin → DownloaderMixin → object`

**Rules for mixins:**
- Mixins must not define `__init__` — all initialization happens in `SnatchApp.__init__`
- Mixins may access `self.*` attributes set by `SnatchApp.__init__` or other mixins
- Each mixin should document its expected attributes/methods in a class docstring
- Mixins hold behaviour and never build a page; a layout does (§2.4)

### 2.3 Tab Architecture

| Tab | Mixin | Purpose |
|-----|-------|---------|
| Download | `DownloadTabMixin` | URL input, format selection, queue, progress |
| Search | `SearchTabMixin` | YouTube search, results, embedded player |
| Media Info | `MediaInfoTabMixin` | Local file analysis via ffprobe |
| History | `HistoryTabMixin` | Download history browsing |

### 2.4 Layouts

`self.layout` builds the window, and stores on the app each widget and
variable the logic uses (`app.format_tree`, `app.progress_bar`).
`create_widgets()` calls its `build()`; a theme switch calls `close()`, then
builds again.

- **Every layout makes every widget the logic uses**, unshown where it has no
  place for one. `tests/test_layouts.py` checks this for each entry in `LAYOUTS`.
- **Where layouts differ in what should happen, the logic calls a hook** on
  `self.layout`. The hooks are listed in `Layout` (`layouts/base.py`); each
  defaults to what suits Classic, often nothing. The logic never asks which layout is running.
- **A new layout** is a `Layout` subclass and a line in `LAYOUTS` and
  `LAYOUT_NAMES`, which Settings offers. An unknown
  name in `config.json` becomes `DEFAULT_LAYOUT`.

---

## 3. UI & Theme System

### 3.1 Theme Architecture

Themes are defined as classes with color constants in `theme.py`. **Obtain the
active theme by calling `theme.get_theme()` at the point of use — never capture
it at import.** A theme bound at import keeps its colours after `set_theme()`
and the widget stops following the theme switch.

**Theme class contract — required color attributes.** Nothing enforces this
list: §13 runs no conformance check over `THEMES`, so a theme missing an
attribute passes every verification here and surfaces as an `AttributeError`
the first time that widget is drawn in that state.

| Attribute | Purpose | Example |
|-----------|---------|---------|
| `BG` | Main background | `#1a1a2e` |
| `BG_LIGHT` | Secondary background (headings, tabs) | `#16213e` |
| `BG_LIGHTER` | Tertiary background (buttons, hover) | `#1f3460` |
| `FG` | Primary foreground text | `#eaeaea` |
| `FG_DIM` | Secondary/dimmed text | `#a0a0a0` |
| `ACCENT` | Primary accent color | `#e94560` |
| `ACCENT_HOVER` | Accent hover state | `#ff6b6b` |
| `SUCCESS` | Success/positive color | `#4ecca3` |
| `ENTRY_BG` | Entry field background | `#0f0f1a` |
| `BORDER` | Border color | `#2a2a4a` |
| `TREEVIEW_BG` | Treeview background | `#0f0f1a` |
| `TREEVIEW_SELECT` | Treeview selection highlight | `#d23e56` |
| `BUTTON_BG` | Button background, and a chosen line in a menu or plain list | `#d23e56` |
| `BUTTON_FG` | Button foreground, on `BUTTON_BG`; on any other ground ask `words_on()` | `#ffffff` |
| `PLAYER_BG` | Video player background | `#000000` |
| `VIDEO_ONLY` | Video-only format indicator | `#ffaa00` |
| `AUDIO_ONLY` | Audio-only format indicator | `#66bbff` |
| `SUBTITLE_ON` | Subtitle toggle active color | `#66bbff` |
| `SPONSORBLOCK_ON` | SponsorBlock toggle active color | `#2ecc71` |
| `KNOB` | Toggle switch knob color | `#ffffff` |
| `ACCENT_BUTTON_FG` | Accent button text color | `#000000` |
| `ACCENT_BUTTON_HOVER` | Accent button hover | `#6ee6b8` |

### 3.2 Widget Guidelines

**Prefer ttk widgets** — they inherit theme styles automatically:
```python
# Good: uses theme via ttk.Style
frame = ttk.LabelFrame(parent, text="Section", padding="12")
entry = ttk.Entry(parent, textvariable=var)
button = ttk.Button(parent, text="Click", style="Accent.TButton")
```

**Use tk widgets only when ttk lacks the feature** (Canvas, embedded player, rich labels):
```python
# When tk widgets are necessary, always reference theme colors
theme = get_theme()        # at point of use — never bound at import
label = tk.Label(parent, bg=theme.BG, fg=theme.FG, font=("Helvetica", 10))
canvas = tk.Canvas(parent, bg=theme.BG, highlightthickness=0)
```

**Never hardcode hex colors in widget constructors.** Always reference theme attributes.

**Words on a coloured button or a selected row reach a contrast of 4.5 to 1**
(`LEAST_CONTRAST` in `theme.py`; `tests/test_theme_contrast.py` checks every theme).

### 3.3 Style Names

| Style | Widget | Purpose |
|-------|--------|---------|
| `TButton` | Button | Default button (accent bg) |
| `Accent.TButton` | Button | Primary action (green bg) |
| `Small.TButton` | Button | Compact button |
| `Title.TLabel` | Label | Main title (18pt bold accent) |
| `Version.TLabel` | Label | Version/status text (9pt dim) |
| `Status.TLabel` | Label | Status bar text (9pt success) |
| `Option.TCheckbutton` | Checkbutton | Checkbox with a tick |
| `Dark.TRadiobutton` | Radiobutton | Themed radio button |

The one-step layout and Settings use a plainer set, defined in
`_setup_plain_styles` (`theme.py`): `Go.TButton` for the one main action on a
page, `Quiet.TButton` for the others, `Link.TButton` for a text link, and
`Page`, `Dim` and `Heading` labels.

### 3.4 Layout Patterns

- **Full-width rows:** `frame.pack(fill=tk.X)`
- **Two-column rows:** Use `columnconfigure(uniform="half")` to prevent dynamic resizing
- **Expanding content:** `frame.pack(fill=tk.BOTH, expand=True)`
- **Padding:** LabelFrames use `padding="12"` or `padding="8"` for compact sections
- **Spacing:** `pady=(0, 8)` between rows, `padx=(0, 5)` between buttons

---

## 4. Threading Model

### 4.1 Rules

1. **All blocking operations run in daemon threads** — format fetching, downloads, searches, ffprobe, version checks
2. **Never modify GUI from a thread** — always use `self.root.after(0, callback)` for thread-safe updates
3. **Thread creation pattern:**
   ```python
   thread = threading.Thread(target=self._method_thread, args=(arg,))
   thread.daemon = True
   thread.start()
   ```
4. **Progress updates** from threads use `root.after(0, lambda p=value: self.var.set(p))` to avoid closure issues
5. **Bind every value the lambda reads** with a default argument, not just progress values. `root.after` runs the lambda later, on the main thread, and a bare `lambda:` reads the variable at that point rather than at scheduling time. The `except ... as e` case is the sharp one: Python unbinds `e` when the `except` block ends, so `lambda: f"{e}"` raises `NameError` and the user sees no error dialog at all. Write `lambda e=e: ...`.

### 4.2 Thread-Safe Update Pattern

```python
def _background_operation(self):
    """Start a background task"""
    self.status_var.set("Working...")  # OK: called from main thread
    thread = threading.Thread(target=self._bg_thread)
    thread.daemon = True
    thread.start()

def _bg_thread(self):
    """Background thread — NO direct GUI access"""
    try:
        result = expensive_operation()
        # Schedule GUI update on main thread
        self.root.after(0, lambda result=result: self._bg_complete(result))
    except Exception as e:
        # e=e is required, not stylistic: e is unbound when this block ends.
        self.root.after(0, lambda e=e: self._bg_error(str(e)))

def _bg_complete(self, result):
    """Callback on main thread — safe to update GUI"""
    self.status_var.set("Done!")
    self.some_widget.config(text=result)
```

---

## 5. Security

### 5.1 URL Validation

All URLs are validated before passing to subprocess commands:
```python
@staticmethod
def _is_valid_url(url):
    if not url:
        return False
    if re.match(r'^ytsearch\w*:', url):  # yt-dlp search prefix
        return True
    return is_web_link(url)              # http:// or https://, platform_utils.py
```

### 5.2 Subprocess Safety

- **Always use `--` separator** before URL/path arguments to prevent flag injection:
  ```python
  cmd.extend(["--", url])
  platform_utils.open_path(path)   # never a bare xdg-open — see below
  ```
  The one exception is `xdg-open`: xdg-utils 1.1.3 (Ubuntu 22.04 and 24.04,
  Debian 12) rejects `--`, so `open_path` passes it an absolute realpath
  instead, which cannot start with `-`. macOS `open` keeps `--`.
- **Never use `shell=True`** in subprocess calls
- **Never use `sh -c`** — pass arguments as list items, not shell strings
- **Use list-form commands**, not string concatenation
- **No privilege escalation** — the app never invokes `pkexec` or `sudo`.
  yt-dlp updates are written into `platform_utils.user_bin_dir()`, inside the
  user's own data directory. Snatch's own update replaces only its own
  AppImage or `snatch.exe`, and only when a file can be created in that
  folder (`update_installer.detect_installer`)
- **Install only what the release key signed** — a Snatch update is installed
  only after `SNATCH-UPDATE` verifies against `update_key.RELEASE_PUBLIC_KEY_B64`
  and the download hashes to its line. See
  `docs/specs/SNAT-0038-signed-auto-update.md`
- **HTTPS-only** for network fetches. Route app-side downloads through
  `version._open_https`, which checks the requested URL, **every redirect
  hop**, and `resp.geturl()` afterwards — urllib follows redirects and
  permits an https -> http downgrade, so a prefix check alone asserts what
  was asked for rather than what arrived, and a final-URL check alone passes
  https -> http -> https. (`--proto '=https'` is curl's equivalent
  guard in the build scripts; it is not available to the app.)
- **Never leak sensitive paths** (cookie file locations) in status bar output

### 5.3 File Permissions

Sensitive files are written through `utils.atomic_private_write`, or
`utils.write_private_json` for JSON:

```python
from .utils import write_private_json
write_private_json(filepath, data)          # config.json, history.json

from .utils import atomic_private_write
with atomic_private_write(path) as f:       # any text file
    f.write(...)
```

**Do not use `os.open(path, O_WRONLY | O_CREAT | O_TRUNC, 0o600)`,** which is
what this section used to show. It does not deliver the guarantee above. The
mode argument applies ONLY when the file is created, so an existing file keeps
whatever bits it already had — measured 2026-08-31: a 0644 file rewritten
through that call stays 0644, on all three of the files listed below. And
`O_TRUNC` empties the target before the new content is written, so a failure
part-way leaves a truncated file where a complete one was. The helper writes to
a temp file in the same directory with an explicit mode and `os.replace`s it
into place, so both properties hold whatever the target was. It fsyncs the
temp file before the replace, so a crash cannot leave an empty file under the
real name. It also sets `encoding="utf-8"` rather than letting the locale decide.

**A new sensitive file written whole needs the helper AND a registry entry.** Writing it
through the helper covers the file from then on; it does nothing for a copy that
already exists with looser bits. Add its name to `utils.PRIVATE_DATA_FILES`,
which `utils.tighten_user_data_permissions()` walks at startup — called from
`SnatchApp.__init__` — to repair files predating the private write path or
carried in from an older install. **That walk is a no-op on Windows** (see
§14), so the legacy-copy problem is closed on macOS and Linux only.

`scripts/verify_permissions.py` builds its fixture from `PRIVATE_DATA_FILES`
and CI runs it, so there is nothing to add there. It tests only the names in
the registry: a file left out of it is not caught.

**Files with restricted permissions:**
- `config.json` — user preferences
- `cookies.txt` — browser cookies
- `history.json` — download history
- Copies of a cookies file (`copy_cookies`) — made inside a `tempfile.mkdtemp`
  directory (§5.5), removed with it after use
- `snatch.log` — diagnostic log, off unless Settings (`keep_log` in `config.json`)
  or `SNATCH_LOG` turns it on. It is appended and rotated, so it cannot go through the whole-file helper:
  `logging_setup._PrivateRotatingFileHandler` creates each file `0o600` and
  re-applies `0o600` on every open, a rollover's new file included. A new appended or streamed private file follows
  that pattern

### 5.4 Player Socket

**The mpv IPC socket lives inside a private directory made by
`tempfile.mkdtemp`, never at a fixed path.** mpv's IPC accepts every input
command, `loadfile` and `run` included. Whoever can connect to the socket
controls the player. `mkdtemp` creates the directory mode 0700 with an
unpredictable name. No other local user can reach the socket or claim its
path first.

```python
# snatch/player.py, _play_in_mpv
self._mpv_socket_dir = tempfile.mkdtemp(prefix="snatch-mpv-", dir=runtime_dir)
self.mpv_socket_path = os.path.join(self._mpv_socket_dir, "ipc")
```

`runtime_dir` is `XDG_RUNTIME_DIR` when it is a directory the user owns, and
`tempfile.gettempdir()` otherwise. That choice only decides where the private
directory is made. The protection comes from `mkdtemp`, so it holds in a
shared `/tmp` too.

**Teardown removes the whole directory:**
`shutil.rmtree(self._mpv_socket_dir, ignore_errors=True)`, in the function
`_forget_player_files` returns.
Do not `os.unlink` the socket path instead. An unguarded unlink of a path
someone else created raises out of the player code.

**Do not bring back the pattern this replaced** (SNAT-0052): a predictable
`snatch-mpv-<pid>` placed straight in `XDG_RUNTIME_DIR`. It fell back to a
world-writable `/tmp` without any check, and its ownership test ignored the
directory's mode.

On Windows, mpv treats the path as a named-pipe name and creates no file.
Snatch has no named-pipe client, so `_ipc_supported()` returns False there,
and `_play_in_mpv` then passes no `--input-ipc-server` and makes no directory.
Play/pause, volume and seek are disabled with a visible reason. Stop and
fullscreen do not use IPC and stay live.

### 5.5 Path Validation

- **Resolve symlinks** with `os.path.realpath()` before opening files/folders
- **Validate dropped URLs** at drop time, not just at processing time
- **Reject null bytes** in file paths
- **Put a security-sensitive runtime path in a `tempfile.mkdtemp` directory** (§5.4). An ownership check on an existing directory is not the protection

---

## 6. Performance & Memory Management

### 6.1 Caching

- **Cache `shutil.which()` lookups** in class-level variables — as `_cached_runtimes` does for JS runtimes. Not a `find_*` helper's result: `find_ytdlp` checks the self-updated copy first, so it must re-resolve after an in-app update or revert
- **Cache history data** in memory (`_history_cache`) — only read from disk on first access, update cache on writes
- **Pre-compute derived data** during fetch (e.g. `video_only`, `audio_only`, `height` flags on formats) to avoid redundant parsing in hot paths

### 6.2 UI Update Throttling

- **Throttle rapid UI updates** (e.g. download progress) to max ~150ms intervals using `time.monotonic()` — never update per-line from subprocess output
- **Use adaptive polling** — poll less frequently when idle (e.g. 1000ms when paused vs 500ms when playing)
- **Guard widget redraws** — skip redraws if the visual state hasn't changed (e.g. ToggleSwitch `_last_drawn_value`)

### 6.3 Memory Leak Prevention

**Mandatory practices:**

1. **ToggleSwitch trace cleanup:** Always call `cleanup()` before destroying ToggleSwitch widgets (theme switch, app close) to remove `trace_add` callbacks. Accumulated traces hold references to destroyed widgets. Create each one with `_make_toggle`, which records it for `_cleanup_toggles`.
2. **PhotoImage references:** Store all `tk.PhotoImage` objects as instance attributes (`self._icon`, `self.video_thumbnail`). Local-only references get garbage collected while tkinter still uses them.
3. **Subprocess pipes:** Always close `stdout`/`stderr` pipes in a `finally` block after reading. On cancel, `terminate()`, `wait(timeout)`, then `kill()` and `wait(timeout)` to reap it. The download runs in its own session on POSIX and `stop_processes` signals the process group, so yt-dlp's ffmpeg children stop with it. Windows has no process groups, so `_taskkill_tree` ends the whole tree there. `yt-dlp.exe` unpacks itself into the temporary folder and leaves that behind when it is stopped, so `utils.unpack_folder` gives each run a folder of its own and deletes it. The player starts a `yt-dlp` too: its folder lasts as long as `mpv` does.
4. **Socket cleanup:** Close sockets in `finally` blocks. Cap recv buffers (`while len(data) < 65536`).
5. **Free large intermediates:** `del data` after extracting fields from large JSON responses. Close PIL Images after converting to PhotoImage.
6. **Clear stale data on rebuild:** When theme switching destroys/recreates widgets, clear `formats`, `playlist_entries`, `video_thumbnail`, and `search_results`.
7. **Release on close:** `_on_close()` must release all large data structures, clean up trace callbacks, and clear caches.

**Patterns to avoid:**
- Trace callbacks without stored IDs — always store the return value of `trace_add()` for later `trace_remove()`
- Unbounded buffers in network recv loops — always cap with a maximum size
- An image decoded from remote bytes with only the bytes capped — a small file can claim huge dimensions, so check width × height from the header before decoding (`DownloaderMixin.MAX_THUMBNAIL_PIXELS`)
- Holding references to subprocess `Popen` objects after the process exits — a download's lives on its `DownloadJob`, which leaves `active_jobs` when it ends

### 6.4 Constants

Define magic numbers as named constants at module or class level:

```python
PROGRESS_THROTTLE_SEC = 0.15
POLL_PLAYING_MS = 500
POLL_PAUSED_MS = 1000
SOCKET_RECV_CAP = 65536
SOCKET_CHUNK_SIZE = 4096
THUMBNAIL_SIZE = (240, 135)
MAX_HISTORY_ENTRIES = 200
UPDATE_MAX_BYTES = 512 * 1024 * 1024   # self_update: cap on a Snatch build download
MANIFEST_MAX_BYTES = 64 * 1024         # self_update: cap on SNATCH-UPDATE
```

---

## 7. Configuration

### 7.1 Config File

**Location:** `platform_utils.app_data_dir()/config.json` — see §14
**Permissions:** `0o600`

**Persisted settings:**

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `save_path` | string | `~/Downloads` | Download output directory |
| `media_file` | string | `""` | Last analyzed media file path |
| `window_geometry` | string | `"1200x900"` | Whatever `root.geometry()` returns — `WxH+X+Y`, so position too. The default seeds size only |
| `preferred_resolution` | string | `""` | Last-used format resolution |
| `preferred_ext` | string | `""` | Last-used format extension |
| `browser` | string | `"none"` | Browser yt-dlp reads cookies from |
| `cookies_file` | string | `cookies.txt`, if there | Cookies file in use; `""` once the user turns it off |
| `merge_audio` | int | `1` | Auto-merge audio with video-only |
| `subtitles` | int | `0` | Download subtitles |
| `sponsorblock` | int | `0` | Enable SponsorBlock segment removal |
| `speed_limit` | string | `"Unlimited"` | Download speed limit |
| `fragments` | string | `"1"` | Parts of one video fetched at once; ignored while `speed_limit` is set |
| `dismissed_app_version` | string | `""` | The newer Snatch the user said No or Skip this version to; a later one shows again |
| `queue_at_once` | string | `"1"` | Queue items run together; see `docs/specs/SNAT-0069-parallel-queue.md` |
| `keep_log` | int | `0` | Start the diagnostic log at every launch |
| `ytdlp_offer_shown` | bool | `false` | Whether a distro package has asked its one question about fetching yt-dlp |
| `theme` | string | `"Dark"` | Active theme name |
| `layout` | string | `"one_step"` | Window layout, a name in `layouts/registry.py` |
| `quality` | string | `"best"` | Last plain choice: `best`, `anywhere`, `sound`, or a height such as `720p` (`quality.is_choice`) |
| `last_tab` | int | `0` | Position of the notebook tab to reopen on launch (the file can only hold a number; the code selects tabs by frame) |

### 7.2 History File

**Location:** `platform_utils.app_data_dir()/history.json` — see §14
**Permissions:** `0o600`
**Max entries:** 200 (oldest trimmed on overflow)

Each entry:
```json
{
  "date": "2026-03-10 14:30",
  "title": "Video Title",
  "url": "https://...",
  "format": "1080p mp4",
  "path": "/home/user/Downloads/Video Title [id].mp4"
}
```

`path` is the finished file, read from the file yt-dlp writes with
`--print-to-file` and `FINISHED_FILE_TEMPLATE`, picture size first. Entries from older versions, and a
download whose path was not reported, hold the save folder instead; History's
Open File opens either, and Open Folder opens the file's folder.

**A download never changes a file saved before.** yt-dlp deletes the file it
makes an MP3 from, and cuts sponsors out of a file already there. So both kinds
of download first ask yt-dlp for the names (`_keep_saved_files`) and leave out what
is saved. Sound beside a video of that name becomes `Title (sound).mp3`, and a
video beside subtitles that would be cut becomes `Title (no sponsors).mp4`.
Without the names, nothing is downloaded.

**Unfinished files** are kept in `.snatch/` in the save folder, one folder per
link and format (`parts_folder`), so one quality is never continued as another.
`clear_parts` deletes a folder when its download finishes, and the others
`PARTS_KEPT_DAYS` after their last change.

### 7.3 Save/Load Lifecycle

- **Load:** `_load_config()` called in `__init__`, before widget creation
- **Save:** `_save_config()` is called from the theme and layout
  change handlers, `_toggle_log()`, `_shutdown_state()`, `_dismiss_app_update()`,
  `_show_update_available()` and closing Settings. **Nothing saves after a download
  completes**, so a value that must survive a kill rather than a clean quit
  needs its own save call
- **Graceful fallback:** Returns `{}` on missing/corrupt config

---

## 8. Dependencies

### 8.1 Required

| Dependency | Purpose |
|------------|---------|
| Python 3.10+ | Runtime |
| tkinter | GUI framework (usually bundled with Python) |
| yt-dlp | Video downloading engine |
| cryptography | Verifies the signature on a Snatch update (SNAT-0038) |

### 8.2 Recommended

| Dependency | Purpose | Detection |
|------------|---------|-----------|
| Deno, Node.js, QuickJS or Bun | YouTube JS challenge solving | bundled copy **and** every one on PATH — all enabled, yt-dlp chooses |
| ffmpeg/ffprobe | Media merging + analysis | Subprocess call |
| mpv | Embedded video player | `platform_utils.find_mpv()` — prefers the bundled copy. **Not `HAS_MPV`**, which nothing reads |
| Pillow (PIL) | Thumbnail display | `find_spec("PIL")` → `HAS_PIL`; imported on the first thumbnail, not at startup |

### 8.3 Optional Enhancements

| Dependency | Purpose | Detection |
|------------|---------|-----------|
| tkinterdnd2 | Drag & drop URL support | `import tkinterdnd2` → `HAS_DND` |
| zenity | Native file dialogs | `choose_path()` uses it where it is installed, else tkinter's own |

### 8.4 Feature Detection Pattern

```python
# In __init__.py — an optional import, resolved once at import time
try:
    from tkinterdnd2 import TkinterDnD
    HAS_DND = True
except ImportError:
    HAS_DND = False
```

**A binary on PATH is not detected this way.** `HAS_MPV` is still defined in
`__init__.py` and nothing reads it: `shutil.which` at import time misses the
copy bundled into a packaged build. Use `platform_utils.find_mpv()` — and the
`find_*` helpers generally — which check the bundled copy first.

---

## 9. Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+D` | Download selected format |
| `Ctrl+Return` | Fetch formats for URL |
| `Ctrl+Q` | Add URL to queue |
| `Ctrl+O` | Open download folder |
| `Ctrl+L` | Focus URL entry (Download tab) |
| `Ctrl+F` | Focus search entry (Search tab) |
| `Ctrl+1/2/3/4` | Switch to tab 1/2/3/4 |
| `Escape` | Cancel current download |

---

## 10. Coding Standards

### 10.1 General

- **Python 3.10+** compatibility, matching the floor `README.md` promises.
  Nothing enforces it: CI builds on 3.12 only, so any lower version is
  unverified rather than known good
- **PEP 8** style with 100-char line limit (soft)
- **Docstrings** on all public methods and classes (one-line or multi-line)
- **Type hints** not required but welcomed on utility functions
- **No mutable state shared across modules.** Instance state lives on `self`.
  A process-wide cache is a class variable inside a mixin (§6.1), or — in the
  class-free helper modules — a module-private value set through the module's
  own accessor: `theme.active_theme` via `set_theme()`, and
  `platform_utils._USER_BIN_DIR` via `user_bin_dir()`. Never a module value a
  caller mutates directly

### 10.2 Naming Conventions

| Type | Convention | Example |
|------|-----------|---------|
| Classes | PascalCase | `SnatchApp`, `ToggleSwitch` |
| Mixins | PascalCase + "Mixin" suffix | `PlayerMixin`, `DownloaderMixin` |
| Public methods | snake_case | `fetch_formats()`, `cancel_download()` |
| Private methods | `_` prefix | `_download_thread()`, `_apply_filters()` |
| Thread targets | `_*_thread` suffix | `_search_thread()`, `_fetch_formats_thread()` |
| tk variables | `*_var` suffix | `url_var`, `status_var`, `progress_var` |
| Widgets stored on self | descriptive name | `self.format_tree`, `self.download_btn` |
| Constants | UPPER_SNAKE | `DarkTheme.BG`, `ToggleSwitch.WIDTH` |

### 10.3 Error Handling

- **User-facing errors:** `messagebox.showerror()` / `messagebox.showwarning()`
- **Thread errors:** Catch in thread, report via `root.after(0, callback)`
- **Config/file I/O:** `try/except` with graceful fallback, never crash
- **Subprocess:** every `subprocess.run` takes a `timeout`; handle `TimeoutExpired`. A long-running `Popen` — the download, the mpv player — has no fixed timeout, because its duration is the user's. Cancellation bounds it (§6.3 item 3)
- **External tools:** find a binary through the `platform_utils.find_*` helpers (§8.4). `HAS_*` flags are for optional Python imports only

### 10.4 Imports

Order: stdlib → third-party → local (separated by blank lines)

```python
import os
import json
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from ..theme import get_theme
from ..utils import format_duration, clear_treeview
```

---

## 11. Custom Widgets

### 11.1 ToggleSwitch

A Canvas-based toggle switch in `widgets.py`.

**Constructor:**
```python
ToggleSwitch(parent, variable,
             on_text, off_text,           # both required
             on_color=theme.SUCCESS, off_color=theme.BG_LIGHTER)
```

**Key properties:**
- `WIDTH=50`, `HEIGHT=26`, `PAD=3`
- `variable` — `tk.IntVar` (0=off, 1=on)
- `label` — separate `tk.Label` widget (must be packed separately)
- Knob color follows `theme.KNOB`

**Usage:**
```python
toggle = ToggleSwitch(frame, variable=self.my_var,
                      on_text="Enabled", off_text="Disabled")
toggle.pack(side=tk.RIGHT)
toggle.label.pack(side=tk.RIGHT, padx=(6, 0))
```

---

## 12. Subprocess Patterns

### 12.1 yt-dlp Command Building

```python
cmd = self._get_base_cmd()          # ["yt-dlp", "--ignore-config", ...]
cmd.extend(self._get_cookie_args(cookie_state, url))  # ["--cookies-from-browser", b], ["--cookies", path], or []
cmd.extend(["-f", format_spec, ...])
cmd.extend(["--", url])             # URL always after "--" separator
```

### 12.2 Base Command

```python
def _get_base_cmd(self):
    cmd = [find_ytdlp(), "--ignore-config", "--encoding", "utf-8",
           "--remote-components", "ejs:github"]
    ffmpeg = find_ffmpeg()
    if ffmpeg:
        cmd.extend(["--ffmpeg-location", ffmpeg])
    # ONE FLAG PER RUNTIME. --js-runtimes takes a single RUNTIME[:PATH] and is
    # repeatable; a comma-joined list is read as ONE runtime with a nonsense
    # path, which leaves yt-dlp with no JS runtime at all and silently drops
    # every format behind YouTube's n challenge.
    self._ensure_runtime_cache()
    for runtime in self._cached_runtimes:
        cmd.extend(["--js-runtimes", runtime])
    return cmd
```

The comma-joined form `",".join(runtimes)` is what this section used to show,
and SNAT-0043 measured it as broken: `quickjs:<path>,node` yielded 4 formats
and 0 with video, against 37 and 25 for the repeated-flag form. The runtimes
this project probes are `deno`, `node`, `quickjs` and `bun`, and the bundled
`qjs` is passed as `quickjs:<path>` — `scripts/fetch-binaries.sh` and
`pyinstaller.spec` both ship it on the strength of that mechanism working.

The player needs the runtimes too, because mpv runs yt-dlp itself. mpv keeps one
value per yt-dlp option, so `_write_ytdlp_conf` puts them in a temporary file
passed as `--config-locations`, removed when the player stops.

### 12.3 Cookie Strategy

Priority order, as `cookies.get_cookie_args` implements it:
1. A selected browser wins — `--cookies-from-browser <browser>`, for **every**
   browser including Firefox.
2. Only when no browser is selected (`"none"`) is the chosen cookies file
   used, via `--cookies <path>`.
3. Otherwise no cookie arguments at all.

A source that failed is then left out: for that one link, or for everything
when it could not be read at all (`_skip_cookies`). A new cookies file, or
another browser, is a new source.

Only a download gets `cookies.txt` itself. yt-dlp rewrites the file as it
exits, so a lookup (`run_lookup`) and a preview get a private copy, or one
ending during a download would put older cookies back. A file that may only be
read is copied for a download too (`download_cookies`): yt-dlp would call the
finished download failed because it cannot save that file.
---

## 13. Testing & Verification

### 13.1 Compilation Check

```bash
python -m py_compile snatch/app.py
python -m py_compile snatch/theme.py
# ... etc for each module
```

### 13.2 Import Verification

```python
from snatch.app import SnatchApp
print([c.__name__ for c in SnatchApp.__mro__])
# ['SnatchApp', 'DownloadTabMixin', 'SearchTabMixin', ...]
```

### 13.3 Runtime Verification

```bash
python snatch.py   # Launch the GUI
```

---

## 14. File I/O Conventions

| File | Location | Permissions | Format |
|------|----------|-------------|--------|
| `config.json` | See below | `0o600` | JSON (2-space indent) |
| `history.json` | See below | `0o600` | JSON array (2-space indent) |
| `cookies.txt` | See below | `0o600` | Netscape cookie format |
| `queue.json` | See below | `0o600` | JSON array of `url`, `title` and, when one was made, `choice` (a plain one) or `picked` (a row of the full list); restored as Pending, never auto-started |
| `snatch.log` | See below | `0o600` | Rotating text log (§5.3) |

**Location is decided by `platform_utils.app_data_dir()`, not by this table.**
Running from source it is the project root. In a packaged build it is not:

| Build | Directory | Why |
|-------|-----------|-----|
| Windows `.exe` | Alongside the executable | Keeps the app portable. |
| macOS `.app` | `~/Library/Application Support/Snatch` | Writing inside the bundle breaks on upgrade and on a read-only mount. |
| Linux AppImage | `$XDG_DATA_HOME/snatch` | `sys.executable` is inside the AppImage's read-only mount, which is gone on exit. |
| Linux distro package | `$XDG_DATA_HOME/snatch` | The install folder is read-only. `snatch/INSTALLED_BY_PACKAGE` marks the install (SNAT-0028). |

**Never treat the containing directory as private.** `_ensure_dir` passes
`mode=0o700` to `os.makedirs`, which applies only when the directory is
created — a directory that already exists keeps its mode, which is the normal
case after first launch. The Windows and source branches do not call it at all.
So the per-file `0o600` is the only permission guarantee on every branch, and
on Windows not even that: POSIX mode bits are not the access-control mechanism
there, and a file that must be private on Windows needs ACL work this document
does not cover.
