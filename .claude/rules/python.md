---
paths:
  - "**/*.py"
---

# Rules for Snatch's Python code

STANDARDS.md holds the full wording; the section is named beside each group.

## Security (§ 5)

- Validate every URL with `_is_valid_url()` (http/https only) before a subprocess call.
- Put `--` before URL and path arguments. `xdg-open` rejects it, so `open_path` passes an absolute path instead.
- Never use `shell=True` or `sh -c`.
- Give every user data file (config, cookies, history, queue) 0o600 permissions.
- Fetch over HTTPS only.
- Resolve symlinks with `os.path.realpath()` before opening a file or folder.
- Keep the mpv socket in a private `tempfile.mkdtemp` directory (§ 5.4).

## Memory (§ 6.3)

- Call `ToggleSwitch.cleanup()` before destroying the widget (theme switch, app close).
- Keep each `PhotoImage` in an instance attribute, or tkinter loses it.
- Close subprocess pipes and sockets in `finally`. Cap socket receive buffers at 64KB.
- `del` large JSON once the needed fields are out.
- On theme switch, clear `formats`, `playlist_entries` and `video_thumbnail`.
- On close, release data structures, caches and trace callbacks.

## Performance (§§ 6.1, 6.2)

- Run blocking work in daemon threads and update the GUI through `root.after(0, callback)`.
- Update the UI from a thread at most every 150ms, never per line.
- Cache `shutil.which()` results in class variables, but never a `find_*` result.
- Compute derived data once, during the fetch. Skip a redraw when nothing visible changed.

## Quality (§ 10)

- Take every colour from `theme.*`; never write a hex value.
- Name magic numbers as constants. Move repeated logic into a helper.
- Order imports by PEP 8: stdlib, third-party, local.
- Give every `subprocess.run` a `timeout` and handle `TimeoutExpired`. The exception is a
  long-running `Popen` (the download, the mpv player), whose length is the user's. Cancelling
  bounds it: `terminate()`, `wait(timeout=3)`, then `kill()`, `wait(timeout=2)`.
- Gate mpv on `platform_utils.find_mpv()`. `HAS_MPV` exists and nothing reads it (SNAT-0055).
- Log through `log = get_logger(__name__)` (`snatch/logging_setup.py`).
