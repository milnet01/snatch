# Building the downloadable files

Snatch ships three self-contained downloads — a Windows `.exe`, a Linux
AppImage and a macOS `.dmg`. This describes how they are produced.

## One script per platform, called by both CI and you

```
scripts/fetch-binaries.sh   shared: downloads yt-dlp, ffmpeg, ffprobe and qjs (and mpv on Windows) into bin/
scripts/build-linux.sh      -> dist/Snatch-<arch>.AppImage
scripts/build-windows.sh    -> dist/snatch.exe
scripts/build-macos.sh      -> dist/Snatch.app and dist/Snatch-<arch>.dmg
scripts/selftest-binary.sh  shared: the self-test each build script ends with
scripts/https-curl.sh       shared, sourced: curl that never leaves HTTPS
scripts/changelog-section.sh  shared: one CHANGELOG section's text, for the drift check and the release notes
```

`.github/workflows/ci.yml` calls exactly these scripts. That is the point: a
workflow that re-implements the build in YAML drifts away from the script, and
then a local pass stops meaning anything. **When changing how a platform is
built, change the script, not the workflow step that calls it.**

Each script must run on its own platform — `build-macos.sh` refuses to run
anywhere but macOS, and so on. The Windows build needs `7z` on PATH to unpack
mpv: GitHub's runner has it, and Git for Windows does not bring it.

**Each script ends by starting what it built (SNAT-0024), through `scripts/selftest-binary.sh`.** It runs the
artefact with `--selftest dist/selftest.txt`, which opens no window and
checks that every module imports, Tcl loads, each bundled binary runs, and a
private settings file can be written and read back. A failure stops the build
and prints the report. Run it by hand the same way on any build, or from
source with `python3 snatch.py --selftest`.

**The Linux build then runs that self-test on a current distro (SNAT-0089).**
`scripts/check-appimage-newer-distro.sh` starts the AppImage in an openSUSE
Tumbleweed container with the self-test's HTTPS check switched on. The build
base is the oldest system the AppImage supports, and 1.3.0 broke only on newer
ones. It needs podman or docker. On GitHub a missing one fails the build;
elsewhere the build says the check was skipped. Run it by hand on any
AppImage: `scripts/check-appimage-newer-distro.sh dist/Snatch-x86_64.AppImage`.

## Before you push

```bash
scripts/local-ci.sh          # lint, then execute ci.yml's Linux jobs via act
scripts/local-ci.sh --lint   # lint only; enough for a documentation-only change
scripts/local-ci.sh --no-act # lint, pytest, then build natively; a partial check (no pip-audit, ruff, zizmor), not a push gate
```

`local-ci.sh` does not describe the pipeline — it **runs** `ci.yml` through
[`act`](https://github.com/nektos/act), in a container, so it cannot drift from
what GitHub will do.

**It cannot run the Windows or macOS jobs.** `act` runs Linux containers. No
tool on a Linux machine can execute those two jobs, and the script says so in
its own output rather than implying a pass. They are covered by pushing and
reading the CI result.

**And even the Linux job is not an exact mirror.** `act` runs
`catthehacker/ubuntu`, not GitHub's runner image; the two carry different
packages. On 2026-08-19 an `apt-get install` that took 17 seconds locally hung
for 7 minutes on GitHub, because the runner ships `needrestart` and the
container does not. A green local run says the build is sound. It does not say
the runner environment is.

The script runs a local copy of that image with one change: `/var/run` links
to `../run` rather than `/run`. Both reach the same directory. Since podman
5.8.7, copying through an absolute link fails with "path escapes from parent"
(podman issue #29805), and act copies every action under `/var/run/act`.
Measured 2026-10-15 on podman 6.1.2: every act job failed at its first action
until the link was made relative.

Artifact-upload steps are skipped under act (`if: ${{ !env.ACT }}`) because
there is no artifact service outside GitHub; without the guard they fail every
local run and hide the real build result.

## What gets bundled, and where the versions live

| Component | Pinned in | Current |
|---|---|---|
| yt-dlp (bundled binary) | `scripts/fetch-binaries.sh` | nightly `2026.12.22.232701` (SHA-256 pinned) |
| yt-dlp (Python library) | `requirements.txt` | 2026.7.4 |
| ffmpeg + ffprobe | `scripts/fetch-binaries.sh` | ffmpeg-static `b6.1.1` (SHA-256 pinned) |
| QuickJS | `scripts/fetch-binaries.sh` | `v0.16.1` (SHA-256 pinned) |
| mpv (Windows only) | `scripts/fetch-binaries.sh` | `MPV_WIN_TAG=20261015` + `MPV_WIN_ASSET` (SHA-256 pinned) |
| AppImage type2 runtime | `scripts/build-linux.sh` | `20251108` (SHA-256 pinned) |
| appimagetool | `scripts/build-linux.sh` | `1.9.1` (SHA-256 pinned) |
| PyInstaller | `requirements-build.in` | 6.11.1 (hash-locked) |
| ruff (lint gate only, not bundled) | `requirements-ci.in` | 0.16.4 (hash-locked) |
| pytest (test gate only, not bundled) | `requirements-ci.in` | 9.1.1 (hash-locked) |
| zizmor (workflow audit only, not bundled) | `requirements-ci.in` | 1.29.0 (hash-locked) |

**Every Python package CI installs is hash-locked (SNAT-0066).** CI installs
from `requirements-build.txt` and `requirements-ci.txt` with
`--require-hashes`, so PyPI serving different bytes under the same version
stops the build. Those two files are generated: edit `requirements.txt` or a
`requirements-*.in`, then run `scripts/lock-requirements.sh` (needs `uv`) and
commit the regenerated `.txt` files with the change. `--check` reports a stale
lock without writing. It protects against a substituted file on PyPI, not
against a bad release its maintainer publishes on purpose.

**Every bundled binary is pinned by CONTENT, not just by tag (SNAT-0031).**
`scripts/fetch-binaries.sh` carries the expected SHA-256 of each asset in
`digest_for()` and verifies it before the file is made executable; the mpv
archive is verified before it is unpacked. A tag pin does not pin content — a
GitHub release asset can be replaced in place — so **bumping a version means
updating its digest too**, and an asset with no recorded digest stops the build
rather than being fetched unverified. Refresh one with:

```bash
gh api repos/<owner>/<repo>/releases/tags/<tag> \
  --jq '.assets[] | select(.name=="<asset>") | .digest'
```

**mpv is pinned by three things, not two: tag, asset NAME, and digest.** Its
asset name carries a build hash, so it used to be looked up through
`api.github.com` at fetch time — an endpoint that is rate-limited per IP for
unauthenticated callers. A Windows CI build failed on that with
`curl: (22) ... error: 403` and a `JSONDecodeError` on the empty body. The
lookup was never needed, since a pinned tag has a fixed asset, so the name is
pinned too and the API call is gone. **Bumping `MPV_WIN_TAG` therefore means
updating `MPV_WIN_ASSET` and its digest as well** — a stale name stops the
build rather than fetching something unverified.

The runtime self-update is verified separately, against the `SHA2-256SUMS`
manifest each nightly publishes (`snatch/version.py`).

**The two yt-dlp pins are deliberately different versions, and do NOT move
together.** The bundled binary is the one the app actually runs, and it comes
from the NIGHTLY channel because stable does not play YouTube (SNAT-0014).
The `requirements.txt` entry is not imported as a library at all — the header
of that file explains why it is there — so it tracks stable and lags. Bumping
one because the other moved is the mistake this note exists to prevent.

### Before publishing a release: bump the bundled yt-dlp

Run `scripts/update-ytdlp-pin.sh`, then build. It re-resolves the pin to the
newest nightly and rewrites both `scripts/fetch-binaries.sh` and the table
above, so the two cannot drift into disagreeing about what a build ships. In
`fetch-binaries.sh` it moves the version and the three yt-dlp digests in
`digest_for()`, all read from the same release (SNAT-0067). It refuses a tag
or digest of the wrong shape, and writes both files only once every rewrite
has been checked, so a failure leaves them as they were (SNAT-0101).
`--check` reports without writing and exits non-zero when the pin is behind.

The reason it is a release step rather than an occasional chore: the app
offers the user an update only when the latest nightly is newer than the copy
in use. A release bundling the latest therefore asks the user for nothing on
first launch, while one bundling anything older prompts immediately. Leaving
the bump to whoever remembered is what shipped a build a fortnight behind.

The bundled binary only. The `requirements.txt` entry stays on stable, for
the reason in the note above.

One source (`eugeneware/ffmpeg-static`) provides ffmpeg and ffprobe for all
three platforms, so there is a single pin to move.

### The bundled yt-dlp is a floor, not the last word

Since SNAT-0016 a packaged build can fetch a newer nightly for itself, into
`app_data_dir()/bin/` — `app_data_dir()/bin/updated/` when running from
source — and `find_ytdlp()` prefers that copy. The bundled binary stays as the
fallback, so a failed or half-written download can never leave the app with no
yt-dlp. A distro package bundles none, so its fallback is the system's yt-dlp
(SNAT-0028). The `updated/` split exists because from source `app_data_dir()` is the
repo root, so the plain path is the same `bin/` that `fetch-binaries.sh` fills
with the pinned copy: before 2026-09-01 a self-update overwrote the pin and
there was no floor left, while this sentence said otherwise.

Downloads are verified against the `SHA2-256SUMS` file the same yt-dlp release
publishes, before the file is made executable and before it is run. `snatch/version.py` holds the channel
constants, and they must name the same repo `fetch-binaries.sh` does — a
self-update that pulled stable would be a downgrade.

## Where user data goes

`snatch/platform_utils.py:app_data_dir()` owns this, and it differs per
platform for a reason:

| Platform | Location | Why |
|---|---|---|
| Windows | next to `snatch.exe` | Keeps the app portable — move the .exe and settings follow. |
| macOS | `~/Library/Application Support/Snatch` | Writing inside a `.app` bundle breaks on upgrade and on a read-only mount. |
| Linux | `$XDG_DATA_HOME/snatch` | An AppImage's `sys.executable` is a temp directory that is deleted on exit. |
| Linux distro package | `$XDG_DATA_HOME/snatch` | The install folder is read-only. Shared with the AppImage. |

`user_bin_dir()` adds a `bin/` subdirectory to that location, holding binaries
the app has fetched for itself. Windows is the one case that can fall back
elsewhere: keeping user data next to the .exe is right for a USB stick and
wrong under `C:\Program Files`, where writing needs admin rights, so an
unwritable directory sends *only* `bin/` to `%LOCALAPPDATA%\Snatch\bin`.
Config and history stay put, because moving them would strand the settings of
someone who already has them.

## Releasing

Two steps: CI builds a draft, then you sign and publish it on your own PC
(SNAT-0038). Nobody sees a draft, and no copy of Snatch is offered it.

1. Push a `v*` tag. The `release` job needs all three builds to succeed, so
   a draft can never be made with a platform missing or broken.

   ```bash
   git tag -a v1.2.3 -m "v1.2.3"
   git push --follow-tags origin main
   ```

   GitHub sometimes has no macOS runner free and cancels that job with "The
   job was not acquired by Runner". That is not a build failure: `gh run
   rerun <run-id> --failed` retries it. Seen on both release runs of
   2026-11-03.

2. Once the run is green, sign and publish the draft:

   ```bash
   python3 scripts/sign-release.py v1.2.3
   ```

   It checks every build against `SHA256SUMS` and against the checksums in
   GitHub's build log for the commit your own tag names. It then asks you to
   type the tag. After that it signs a manifest, uploads it as `SNATCH-UPDATE`
   and `SNATCH-UPDATE.sig`, publishes the release and verifies the published
   files. It needs `gh`, signed in.

3. Rebuild the Tumbleweed package on OBS (SNAT-0028). The bump has already
   moved the tag in `packaging/obs/_service`. In a checkout of
   `home:milnet:snatch/snatch`, copy in the files from `packaging/obs/`, then:

   ```bash
   osc service manualrun
   osc rm snatch-<old version>.obscpio snatch-<old version>.tar.gz
   osc vc -m "Update to v1.2.3"
   osc addremove
   osc commit -m "Update to v1.2.3"
   ```

   `osc addremove` adds the new release's source files; without it `osc commit`
   skips them. The service leaves the old release's files in place, so
   `osc rm` drops them. `osc vc` writes the package's own
   changelog, `snatch.changes`, which lives on OBS only.

**The signing key** lives at `~/.config/snatch-release/signing.key`, or
wherever `$SNATCH_SIGNING_KEY` points. It is never in the repository. If it
is missing, restore it from your backup. Do not make a new one: every
installed copy accepts only the key in `snatch/update_key.py`, so a new key
means every user updates once by hand. `scripts/gen-signing-key.py` made the
key once, and refuses to overwrite one.

A release published without signing still works. Installed copies just open
the release page instead of updating themselves.

## Known rough edges

- **The AppImage runtime and `appimagetool` are pinned and checksummed**
  (type2-runtime `20251108`, appimagetool `1.9.1`), with a per-arch SHA-256 in
  `build-linux.sh`. Both used to track `continuous` — this entry previously
  said the runtime was the only unpinned thing, and `appimagetool` was
  unpinned too. To move a pin, change the version, delete the cached file, run
  the build, and replace the digest with the one the mismatch message prints.
  An architecture with no recorded digest exits rather than skipping the check.
- **`appimagetool` will hang forever** if left to download that runtime
  itself — observed blocked in a futex at 0% CPU with no output. `build-linux.sh`
  fetches it up front and passes `--runtime-file` so a network problem fails
  fast and visibly instead.
- **The macOS app is unsigned and un-notarised.** Gatekeeper blocks the first
  double-click; the README documents the Open Anyway step. Signing
  needs a paid Apple Developer account.
