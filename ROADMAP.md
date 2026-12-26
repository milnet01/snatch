<!-- ants-roadmap-format: 1 -->
<!-- Generated from the Ants Terminal roadmap store. Edit it with roadmap_log; hand edits are discarded by the next write. -->
<!-- ants-roadmap-id-high-water: SNAT=196 -->
# Snatch — Roadmap

A tkinter frontend for yt-dlp. This roadmap tracks packaging, distribution
and application work. IDs are allocated from `.roadmap-counter`.

## Packaging and distribution

- ✅ [SNAT-0001] **Windows one-file build via GitHub Actions.**
  PyInstaller `--onefile` on a `windows-latest` runner, bundling
  `yt-dlp.exe` and `ffmpeg.exe` downloaded at build time. Spec in
  `pyinstaller.spec`; built by `scripts/build-windows.sh`, called from
  `.github/workflows/ci.yml`. The plan is
  `docs/plans/SNAT-0001-windows-onefile-build.md`.
  Verified 2026-08-19 on real hardware (Windows 10 22H2, no Python
  installed): the .exe reaches the Tk main loop without crashing.
  **Layman:** Windows users get one file they can double-click, with no
  Python install needed.
  Kind: package.
  Source: in-session-2026-05-27.
  Lanes: packaging, ci.

- ✅ [SNAT-0002] **Rename the project from YT-DLP GUI to Snatch.**
  Package `ytdlp_gui/` to `snatch/`, entry point, main class, window
  title, Tk class name, built artefact, desktop entry and the GitHub
  repository. New application icon cropped to its alpha bounding box.
  **Layman:** The app is now called Snatch everywhere, including its name on
  GitHub.
  Kind: chore.
  Source: user-request-2026-08-19.
  Lanes: packaging, docs.

- ✅ [SNAT-0003] **Ship a self-contained Linux AppImage.**
  One file a user downloads, marks executable and runs, with no Python
  or tkinter install required. Built in CI so it is reproducible, on a
  base old enough that the glibc it links against is widely available.
  Must bundle `yt-dlp` and `ffmpeg` the way the Windows build does.
  **Layman:** Linux users get one file they can download and run.
  Kind: package.
  Source: user-request-2026-08-19.
  Lanes: packaging, ci.
  Resolved (2026-08-19): built by scripts/build-linux.sh and verified twice — natively on this machine and inside the CI container under act, then green on GitHub run 32276726723. The AppImage launches, reaches the Tk main loop and creates its XDG data directory 0700; all three bundled binaries execute. Two defects found and fixed on the way: PyInstaller could not resolve libXcursor.so.1 (so tkinterdnd2's drag-and-drop would have failed on a user machine), and appimagetool hangs indefinitely fetching its own runtime, so the script now passes --runtime-file.

- ✅ [SNAT-0004] **Ship a self-contained macOS application.**
  A `.dmg` containing `Snatch.app`, built by PyInstaller on a macOS
  runner. Unsigned and un-notarised, so Gatekeeper will block a
  double-click until the user right-clicks and chooses Open; the README
  must say so plainly rather than leaving them at a dead end.
  **Layman:** Mac users get a normal Mac app, with one extra step the first
  time they open it because it is not signed by Apple.
  Kind: package.
  Source: user-request-2026-08-19.
  Lanes: packaging, ci.
  Resolved (2026-08-19): built by scripts/build-macos.sh, green on its first ever execution (GitHub run 32276726723). Produces Snatch.app, ad-hoc signed so an arm64 bundle will launch, packaged into Snatch-<arch>.dmg. NOT verified beyond the build: nobody has run the app on a Mac. It is unsigned and un-notarised, so Gatekeeper blocks the first double-click; README documents the right-click to Open workaround.
  Decision (2026-08-19, user): code signing is DEFERRED, not pending. An Apple Developer account is ~$99/yr and is not worth it until these projects earn an income. So the unsigned bundle plus the README's right-click to Open instructions is the intended shipping state, not a gap to close. Do not re-raise signing as a defect; revisit only if the project starts making money.

- ✅ [SNAT-0005] **Publish the first release, v1.0.0.**
  Tag `v1.0.0` and attach the Windows .exe, the Linux AppImage and the
  macOS .dmg to a single GitHub Release. Blocked on SNAT-0003 and
  SNAT-0004 producing artefacts CI has actually built.
  **Layman:** The first proper download page, with a file for each system.
  Kind: release.
  Source: user-request-2026-08-19.
  Lanes: release, ci.
  Resolved (2026-08-19): published at https://github.com/milnet01/snatch/releases/tag/v1.0.0 — not a draft, not a prerelease, with all three artefacts attached: snatch.exe (93 MB), Snatch-x86_64.AppImage (92 MB), Snatch-arm64.dmg (86 MB). Release notes came from the CHANGELOG [1.0.0] section rather than generated from the commit log. The release job needs all three builds to succeed, so a partial set cannot be published; this was its first ever execution and it passed unchanged.

- ✅ [SNAT-0008] **Upgrade act past CVE-2026-34041 and CVE-2026-34042.**
  scripts/local-ci.sh drives `act`, and act 0.2.84 on this machine prints
  its own warning: vulnerable to CVE-2026-34041 and CVE-2026-34042,
  fixed in 0.2.86. Latest at time of writing is 0.2.89. The gate works,
  but it is running a tool that is telling us to upgrade it.
  Resolved (2026-09-02): upgraded to act 0.2.89, and the gate now refuses
  to run below the fixed version.

  The distro is the reason this needed more than an upgrade. openSUSE
  ships act 0.2.84 and reports it up-to-date, so `zypper up` does not fix
  it and never will on this release. The upstream binary is installed to
  ~/.local/bin/act, which precedes /usr/bin on PATH; the rpm copy is
  untouched, so zypper stays consistent and reverting is deleting one
  file. The download was checked against the published checksums.txt
  before installing -- installing an unverified binary while SNAT-0031 is
  open about exactly that would be poor form.

  A hand-fix on one machine is not a fix. scripts/local-ci.sh now reads
  act's version and exits non-zero below 0.2.86, rather than warning: the
  gate runs untrusted workflow code in a container on this machine, and a
  warning printed partway up a passing run is one nobody reads. The
  comment above the check carries the upgrade recipe, because the obvious
  remedy does not work here.

  Verified by running the comparison, including the cases that would
  refute it: 0.2.84 and 0.2.85 blocked, 0.2.86, 0.2.89, 0.2.100, 0.3.0 and
  1.0.0 allowed. 0.2.100 is the one that matters -- a lexical compare
  rejects it, sort -V does not. An unreadable version warns that the check
  did not run instead of passing silently.

  Full local-ci.sh passes under 0.2.89, including the AppImage build, so
  the upgrade does not break the pipeline it gates.
  **Layman:** The tool that runs our checks locally has a known security hole and should be updated.
  Kind: security.
  Source: in-session-2026-08-19.
  Lanes: ci, security.

- ✅ [SNAT-0009] **Pin the appimagetool runtime rather than tracking continuous.**
  scripts/build-linux.sh downloads the AppImage type2 runtime from the
  `continuous` tag, which moves. Everything else in the build is pinned
  (yt-dlp 2026.03.17, ffmpeg-static b6.1.1, pyinstaller 6.11.1). A moving
  runtime can break a build with no change on our side.
  Resolved (2026-09-02): already done, and this status was stale rather
  than the work being open.

  scripts/build-linux.sh pins APPIMAGETOOL_VERSION and
  TYPE2_RUNTIME_VERSION to explicit versions and verifies each download
  against a recorded SHA-256, per architecture. The bullet's body still
  described the runtime as coming from the moving `continuous` tag, which
  has not been true for some time.

  Worth noting for anyone reading the pin later: the runtime tag is an
  OLDER dated release than the `continuous` build it replaced. That is
  deliberate -- it is the only immutable tag available -- and it is not a
  version to bump. Moving it means moving the pin and its digest together.

  Found while surveying open items, not by a ledger sweep; other bullets
  in this roadmap may carry the same kind of staleness.
  **Layman:** One piece of the Linux build always grabs the newest version, which could break without warning.
  Kind: chore.
  Source: in-session-2026-08-19.
  Lanes: packaging, ci.

- ✅ [SNAT-0019] **build-linux still hangs on apt-get intermittently.**
  The "Install Tk runtime and X libraries" step in build-linux
  intermittently hangs. Observed 2026-08-19 on run 32299765938 (commit
  ceb4cd4): 25 minutes with no progress, cancelled manually.

  What is already ruled out, so it is not retried: ceb4cd4 INCLUDES the
  workflow-level DEBIAN_FRONTEND=noninteractive + NEEDRESTART_MODE=a fix
  from 881420e. That fix is real but partial -- it took static-checks from
  780s+ (hanging) to 135s -- and it did not stop this. So needrestart was
  not the whole cause, and the earlier claim that the class was fixed was
  premature.

  It is INTERMITTENT, not deterministic: run for f991184 passed build-linux
  normally in between two hanging runs. That points at runner-side apt
  contention (an unattended-upgrades lock, or a slow mirror) rather than
  anything in this repo.

  Not urgent because timeout-minutes: 30 bounds it -- the job fails in 30
  minutes instead of GitHub's 6-hour default -- but it wastes a full CI
  cycle each time and makes a red run ambiguous.

  Worth trying, cheapest first:
    - -o DPkg::Lock::Timeout=120 so apt waits for the lock instead of
      blocking forever on it.
    - Retry the step (2 attempts) rather than failing the run.
    - Check which of these packages the ubuntu-22.04 runner image ALREADY
      ships; if only libxcursor1 and friends are genuinely missing, the
      step shrinks and so does the exposure.
    - Last resort: drop apt entirely and vendor what PyInstaller needs.

  Cannot be reproduced locally: act's container has no needrestart and no
  unattended-upgrades, which is the same blind spot documented in
  scripts/local-ci.sh and docs/building.md.
  Resolved (2026-08-20): a1cf34c. Cause was never pinned down, so all
  three plausible ones are bounded rather than guessed between:
  DPkg::Lock::Timeout=120 makes apt wait for a held lock instead of
  blocking on it, Acquire::Retries=3 + Acquire::http::Timeout=30 make a
  stalled mirror fail and retry, and timeout(1) at 300s per attempt kills
  one that hangs anyway so the outer 2-attempt retry can happen.

  Both apt call sites now go through scripts/apt-install.sh rather than
  repeating the options inline -- fixing build-linux and missing
  static-checks is exactly what happened with needrestart, and ci.yml's
  env block says so in its own comment, so the shared script makes that
  recurrence structural rather than a thing to remember.

  Verified on the runner, not just locally: run 32348969527 (a1cf34c) and
  run 32349272675 (v1.0.1 tag) both took all four jobs green, build-linux
  included. The hang is intermittent so this is not proof it can never
  recur, but the 30-minute unbounded case is now bounded at ~10.

  Side effect worth knowing: static-checks installs shellcheck with
  --no-install-recommends now, which it did not before. That follows from
  sharing the helper and only narrows what gets installed.
  **Layman:** One of our automated build steps sometimes freezes and has to be killed. It is not consistent, so it has not been pinned down yet.
  Kind: fix.
  Source: in-session-2026-08-19.
  Lanes: ci.

- ✅ [SNAT-0024] **CI builds three artifacts and never starts one.**
  build-linux, build-windows and build-macos each produce a file and
  upload it. Nothing anywhere launches the thing that was produced. A
  bundle that builds cleanly and then dies on startup -- a missing shared
  library, a bad PyInstaller hidden import, a broken entry point -- is
  green in CI and broken for the user.

  This class of failure is not hypothetical here. SNAT-0010 and SNAT-0013
  were both "the build was fine, the thing it produced could not do its
  job", and the libXcursor finding during the SNAT-0018 work was caught
  only because someone ran the job under act and read the log.

  A smoke test does not need to drive the GUI. Starting the app, letting
  it initialise, and exiting cleanly would catch the whole class. Options,
  cheapest first:
  - A --version or --selftest flag that constructs nothing GUI-shaped,
  prints, and exits 0. Cheap, and useful to a user diagnosing a
  problem too.
  - xvfb-run on Linux to start the real GUI headless and close it. The
  Windows and macOS runners have a desktop session and need no
  equivalent.

  Pairs with SNAT-0020, which covers the logic underneath; this one
  covers the packaging, which is where this project's failures have
  actually been.
  Resolved (2026-09-25): `snatch --selftest [REPORT]` (snatch/selftest.py)
  imports every module, starts a Tcl interpreter, checks Pillow and
  tkinterdnd2, runs each bundled binary (plus mpv on Windows), and does a
  private write/overwrite/read-back -- the check that would have caught
  SNAT-0073. No window, exit status is the verdict. All three build
  scripts run it on their artefact and fail the build on a non-zero exit.
  tests/test_selftest.py pins the module list to the files on disk and
  covers pass, a broken write and a frozen build missing a binary.
  Verified inside the real AppImage under act (all PASS). Windows and
  macOS verify on the next push.
  **Layman:** Our automated builds check that the app can be packaged, not that the packaged app actually opens.
  Kind: test.
  Source: in-session-2026-08-20.
  Lanes: ci, packaging.

- 📋 [SNAT-0025] **Nobody has ever run the macOS build.**
  SNAT-0004 shipped a macOS .app and .dmg and SNAT-0005 published it;
  v1.0.1 attaches Snatch-arm64.dmg today. No human has ever launched it.
  SNAT-0007 did exactly this job for Windows and found real problems, and
  the Mac has had no equivalent.

  What makes it more than routine caution rather than less:
  - The build is arm64 only. An Intel Mac has nothing to run.
  - It is deliberately unsigned (SNAT-0004), so first launch needs the
  Gatekeeper workaround the README describes -- and that workaround
  has never been performed by anyone either.
  - yt-dlp's macOS asset is a different file (yt-dlp_macos) from the
  other two platforms, and SNAT-0016's self-update names it in
  snatch/version.py with no test and no run behind it.
  - mpv is NOT bundled for macOS, so in-app playback falls back to a
  browser there.

  This is an investigate item, not a fix: the deliverable is knowing
  whether it works. It needs Mac hardware, which this project does not
  have -- so the honest options are to find someone with a Mac, add a
  smoke test on CI's macos runner (SNAT-0024, which would at least prove
  it starts), or say plainly in the README that the Mac build is
  untested. The last is free and should probably happen regardless.
  2026-11-05: the free part is done. README's Download section now says
  the Mac build is the least tested, needs an Apple chip, passes its
  start-up self-test on CI's macos runner (scripts/build-macos.sh,
  SNAT-0024) and has never been used on a real Mac. The self-test opens
  no window, so the GUI, Gatekeeper workaround, yt-dlp_macos update and
  browser playback fallback remain unproven.
  2026-11-16: the user knows no one with an Apple-chip Mac. Left open
  with the README warning; a broken Mac build costs only a filed issue.
  Also to check on a Mac (2026-12-26): Cmd+Q asks about a running
  download and saves the settings (built and tested only with a stand-in);
  whether mpv can play inside the window at all, since its manual does not
  list --wid for macOS; and only then whether Snatch finds Homebrew's mpv.
  **Layman:** We ship a Mac version that no one has ever opened. It might not work at all.
  Kind: investigate.
  Source: in-session-2026-08-20.
  Lanes: packaging, macos.

- ✅ [SNAT-0026] **Every launch unpacks ~100 MB to a temp directory before anything appears.**
  Measured 2026-08-20 on this machine (NVMe, warm page cache), on the
  v1.0.1 AppImage, three runs: 0.97s, 0.97s, 0.96s from exec to the point
  Python gives up on the display. That is unpack plus import, BEFORE any
  window is drawn, and before Tk initialises. A cold cache or a spinning
  disk is worse.

  Where it goes. The AppImage's own squashfs extraction is 0.06s -- fast
  and not the problem. Inside it sits a single 101 MB PyInstaller
  ONE-FILE binary, and one-file means the embedded archive is
  decompressed to /tmp/_MEIxxxx on every start, used, and deleted.
  Roughly a second of that ~0.97s is paying for a 100 MB decompress that
  produces exactly the same bytes it produced last time.

  The key point: an AppImage is ALREADY a single-file distribution. It
  mounts a squashfs and runs from it. Wrapping a PyInstaller one-file
  archive inside one is double-packing -- paying the extraction cost
  twice over for a property the outer format already provides. Building
  --onedir inside the AppImage would let it mount and execute in place,
  removing essentially all of that second.

  Same argument for macOS: a .app is a directory bundle by nature, so
  one-file buys nothing there either.

  Windows is the exception and should KEEP one-file. A single portable
  snatch.exe is the point on that platform, and app_data_dir() is built
  around it. Note this is also the cause of the stale-_MEI confusion in
  the 2026-08-19 Windows testing, so if one-file stays there, the
  mitigation is documentation rather than a build change.

  Pairs with SNAT-0027: less to unpack is the other half of this, and the
  two multiply.
  Shipped (2026-10-30): pyinstaller.spec builds one file on Windows
  only; Linux and macOS get a directory build, and build-linux.sh puts
  it at AppDir/usr/lib/snatch. Measured on this machine, both AppImages
  built by the same host toolchain, six alternating no-display launches
  each at load average about 9: one-file median 1.159 s (1.115-1.389),
  directory median 0.165 s (0.146-0.174). Both exit at the same Tk
  "no display" error, so both timings cover the same work. Refute by
  re-running that loop. AppImage 98 MB to 92 MB. macOS was not
  measured; its CI self-test is the evidence it still runs.
  **Layman:** Snatch takes about a second to start because it unpacks itself from scratch every single time you open it.
  Kind: perf.
  Source: in-session-2026-08-20.
  Lanes: packaging, performance.

- 🚫 [SNAT-0027] **ffmpeg and ffprobe are 153 MB of near-duplicate binary.**
  Measured in bin/ on 2026-08-20: ffmpeg 77 MB, ffprobe 76 MB, yt-dlp
  3.0 MB, qjs 2.5 MB. So 153 MB of a ~158 MB payload is those two, and
  they come from the same static build (eugeneware/ffmpeg-static b6.1.1)
  with different entry points -- the great majority of those bytes are
  the same codec and container code linked twice.

  What it costs, in order of who feels it:
  - Every launch, via SNAT-0026: the one-file archive decompressed on
  start is mostly these two files.
  - Every download: 92 MB AppImage, 138 MB snatch.exe, 88 MB dmg.
  - Every CI run, on three runners.

  Worth trying, cheapest first:
  - Check whether ffprobe is needed at all. yt-dlp is given
  --ffmpeg-location and can use ffmpeg for muxing; the Media Info tab
  is the one place that genuinely calls ffprobe (tabs/media_info.py).
  If that tab can read what it needs from ffmpeg, one 76 MB file goes.
  - Look for a smaller static build. b6.1.1 is a full-feature build
  with every codec; a downloader front-end needs a fraction of them.
  BtBN and John Van Sickle publish leaner variants.
  - Last resort, and only if the above fail: accept the size and let
  SNAT-0026 recover the launch time instead.

  Do NOT solve this by dropping to a system ffmpeg. Bundling is
  deliberate -- it is why a downloaded release works with nothing
  installed -- and SNAT-0028's distro packages are the place where
  depending on the system copy is the right answer.
  Progress (2026-10-30): the cheapest option is closed. ffprobe cannot
  go. Snatch passes --sponsorblock-remove (downloader.py), which runs
  yt-dlp's ModifyChaptersPP; that calls _get_real_video_duration, and
  get_metadata_object raises "ffprobe not found" without it (yt-dlp
  postprocessor/ffmpeg.py, read on 2026.10.21). Embedding thumbnails
  needs it the same way.
  What is left is a leaner static build from another publisher, which
  moves where three platforms' binaries come from and their pinned
  digests (ADR-0001). That choice is the user's; waiting on it.
  Separately, SNAT-0026 already cut the launch cost these files caused.
  Dropped (2026-10-30): the user chose to accept the size rather than
  move three platforms' binaries to another publisher. ffprobe stays,
  for the reason above. SNAT-0026 removed the launch cost on Linux and
  macOS; the Windows one-file build still pays it.
  **Layman:** Two of the bundled tools are almost the same program shipped twice, and together they are most of the download.
  Kind: perf.
  Source: in-session-2026-08-20.
  Lanes: packaging, performance.

- 🚧 [SNAT-0028] **Publish Snatch on the openSUSE Build Service for as many distros as it will build for.**
  Asked by the user 2026-08-20. The account already has home:milnet on
  build.opensuse.org with two subprojects (ants-terminal, finbreak), so
  the pattern and the credentials exist -- this is home:milnet:snatch
  alongside them.

  Why it is worth doing beyond reach: OBS builds one source package for
  many targets at once. openSUSE Tumbleweed and Leap, Fedora, RHEL
  derivatives, Debian, Ubuntu and Arch are all reachable from one spec,
  and the user's own machine is Tumbleweed, so the first target is also
  the one that can be tested immediately.

  The real prize is size and updates. A native package does NOT bundle
  ffmpeg, mpv or Python -- it declares them as dependencies, so the
  package is the ~180 KB of Snatch's own code instead of 92 MB, it
  unpacks nothing at startup (SNAT-0026 stops applying entirely), and it
  updates through the user's package manager like everything else.

  The tension to decide before starting, because it shapes the spec:
  SNAT-0014 pins yt-dlp to the NIGHTLY channel because stable does not
  play YouTube, and no distro ships a nightly yt-dlp -- most are months
  behind. So a package depending on the distro's yt-dlp is a package
  that cannot play YouTube on the day it lands. SNAT-0016 is the way
  out: the packaged app fetches its own yt-dlp into app_data_dir()/bin
  and prefers it. That has to be verified working from a distro package,
  where the app itself is read-only and installed system-wide, before
  this is worth publishing.

  Other things not to get wrong:
  - Needs python3-tkinter as a hard dependency. It is a separate
  package on most distros and the app cannot start without it.
  - mpv and ffmpeg become Recommends or Requires rather than bundled
  content; the in-app player already degrades gracefully without mpv
  (SNAT-0012).
  - The desktop file and icon become real installed files rather than
  AppImage internals.
  - Needs a source tarball per release, which the GitHub release does
  not currently produce in a form OBS can consume directly.
  - OBS can watch a git repo and rebuild on a tag; worth wiring so
  this does not become a manual step per release.

  Does NOT replace the AppImage. That stays for distros OBS does not
  cover and for users who want no installation at all.
  2026-11-05, not started: it publishes under the user's OBS account
  and needs the yt-dlp decision below first.
  Decided by the user 2026-11-16: go ahead, Tumbleweed first, and the
  package relies on Snatch fetching its own current yt-dlp, not the
  distro's.
  Checked 2026-11-16 by running a read-only copy: it does not work.
  A distro install is not frozen, so app_data_dir() returns the
  install directory. Config, history, queue and log writes fail with
  PermissionError, user_bin_dir() cannot be created, so the yt-dlp
  fetch fails, and find_ytdlp() falls back to the PATH copy.
  Needs a spec (spec-format.md § 1): three subsystems (paths, the
  yt-dlp update UI, packaging) and a design choice (how a package
  install is detected).
  Decided by the user 2026-11-16: on first launch, ask once to
  download the current yt-dlp; the package requires the distro's
  yt-dlp as the fallback, and Revert returns to it.
  Decided by the user 2026-11-16: a marker file written by the
  package build detects a package install; a package install does
  not check for a newer Snatch; "ask once" means once ever; the
  package Requires quickjs as yt-dlp's JavaScript runtime.
  Spec accepted 2026-11-16: docs/specs/SNAT-0028-obs-package.md
  (Tumbleweed only; no review-contract, see the commit).
  Built 2026-11-16 (Tumbleweed step): code §4.1-4.5, packaging/obs/,
  tests/test_package_install.py. A local rpmbuild passed its %check
  self-test. Waiting on: the first OBS submit (the user's go-ahead), the
  §7.1 manual recipe on the installed package, then a README install
  section once home:milnet:snatch exists.
  Released in 1.5.0 (2026-11-16); the 1.4.1 tag predated packaging/obs/,
  so OBS could not build until a release carried it. Created
  home:milnet:snatch (openSUSE_Tumbleweed, x86_64) and uploaded revision 1.
  The build succeeded and its %check printed "OK: 0 check(s) failed".
  rpmlint findings filed as SNAT-0090. docs/building.md step 3 gained
  `osc addremove`, without which `osc commit` skips the new tarball.
  Waiting-on: OBS to publish the repository (stuck at "building" for 40
  minutes on 2026-11-16, an OBS queue); then the 7.1 manual recipe and a
  README install section.
  Published 2026-11-16 17:59. §7.1 progress the same evening:
  - Step 1 PASSED: `zypper ar -f <.repo URL>`, `zypper ref
    home_milnet_snatch`, `zypper in snatch` installed snatch-1.5.0-1.1
    and pulled in quickjs; yt-dlp, ffmpeg, python313-tk were already
    installed and are in its Requires. Run with --non-interactive and
    --gpg-auto-import-keys; a person gets zypper's r/t/a key prompt.
  - `snatch --selftest` with a fresh XDG_DATA_HOME: 0 failed. rpm -V
    snatch clean afterwards (nothing written under /usr/share/snatch).
  - On-screen run, fresh XDG_DATA_HOME, 18:02: the files show the offer
    was answered Yes (ytdlp_offer_shown true, bin/yt-dlp is nightly
    2026.11.15.232800). No history.json, so no download; bin/yt-dlp still
    present, so Revert not clicked. The user did not report what they
    saw. Steps 2, 3 (answer No, reopen, no dialog), the download, 5 and 7
    are NOT yet verified.
  Run the GUI steps from a terminal with a fresh XDG_DATA_HOME, not the
  menu: ~/.local/share/snatch already holds the AppImage's config.json
  (dated 2026-08-19), so a menu launch is neither fresh nor isolated.
  README gained a Tumbleweed install section with the commands above.
  Waiting-on: user, for the GUI steps; then send the commands to
  ants-projects-hub-website (their msg 2140 asks for them, unacked).
  §7.1 run on 2026-12-22 against the installed snatch-1.5.0-1.1, on a
  hidden display (Xvfb, openbox) with a fresh XDG_DATA_HOME and
  PATH=/usr/bin:/bin from the reopen on:
  - Step 3 PASSED: answered No; on reopening, no dialog, and the button
    read "Update to 2026.12.18.232715".
  - Step 4 PASSED: Yes installed that nightly; a YouTube video downloaded
    as an MP4 with video and audio.
  - Step 5 PASSED: Revert returned the version line to 2026.12.06.
  - Step 6 PASSED: only files in the data folder; rpm -V snatch clean.
  - Step 7 PASSED: no "Snatch X available" button.
  - Step 2 PARTLY: the window icon shows. The menu launch and taskbar icon
    need a real desktop and are NOT verified.
  **Layman:** Put Snatch in the normal software installers for Linux, so people can install and update it the way they install everything else.
  Kind: package.
  Source: user-request-2026-08-20.
  Lanes: packaging, distribution.

- ✅ [SNAT-0035] **Harden the CI workflow: unpinned actions, repo-wide write, persisted credentials.**
  zizmor --persona=auditor on .github/workflows/ci.yml, 2026-08-20.
  Three distinct issues, worst first.

  1. unpinned-uses, 13 occurrences. Every `uses:` names a mutable tag
  (actions/checkout@v4, actions/setup-python@v5,
  actions/upload-artifact@v4, softprops/action-gh-release and so on).
  A tag is a pointer its owner can move. Whoever controls one of those
  repos can change what our workflow executes without a commit here,
  and that code runs in a job holding a token that can write to this
  repository and publish releases. Fix: pin each to a full commit SHA
  with the version as a trailing comment. `pinact run` does this
  mechanically. Note this is the same class SNAT-0009 already tracks
  for the appimagetool runtime, and the same class as SNAT-0031 for
  binaries -- three instances of one habit.

  2. excessive-permissions at line 17. `permissions: contents: write` is
  set at WORKFLOW scope, so all five jobs get it -- including
  static-checks and the three builds, which only read. Only `release`
  needs to write. Fix: `contents: read` at the top and a job-level
  `permissions: contents: write` on release alone. This shrinks what a
  compromised action from issue 1 can reach, which is why the two are
  one item.

  3. artipacked, 5 occurrences. actions/checkout persists the credential
  in .git/config by default, and these jobs upload build artifacts.
  Fix: `persist-credentials: false` on every checkout; no step here
  needs the token afterwards.

  None is exploited or exploitable today, and no evidence suggests
  otherwise -- this is a public repo whose workflow currently has more
  authority than any job in it uses. Worth doing because the release job
  can publish artifacts under the project's name, which is the thing an
  attacker would actually want.

  Worth adding zizmor to static-checks afterwards so this cannot silently
  regress; the tool is already installed on the dev machine.
  Progress (2026-08-31): issues 2 and 3 are done; issue 1 is not.

  Issue 2 (excessive-permissions) closed: ci.yml now sets
  `permissions: contents: read` at workflow scope, with a job-level
  `contents: write` on `release` alone.

  Issue 3 (artipacked) closed: all five actions/checkout steps now pass
  `persist-credentials: false`.

  Issue 1 (unpinned-uses) partially closed: 1 of 14. Only
  softprops/action-gh-release was pinned — the third-party action, in the
  one job that holds contents: write. It is pinned to
  3bb12739c298aeb8a4eeaf626c5b8d85266b0e65, the commit `v2` pointed at on
  2026-08-31 (v2.6.2). That is a pin, not a bump: `v2` remains the version
  in use, and v3.0.3 is current, which is a separate question for
  check-dependencies.

  Still open: the 13 first-party actions/* pins (checkout, setup-python,
  upload-artifact, download-artifact). Left for a deliberate pass because
  pinning them commits the project to a SHA-update routine, and the bullet
  already proposes `pinact run` plus adding zizmor to static-checks — both
  of which should land together rather than piecemeal.

  zizmor now reports 17 findings, down from 24.
  Resolved (2026-09-03) as the two issues that shipped, plus the pin that
  did. Closed for the same reason as SNAT-0039: the v1.0.2 notes describe
  this work, and a cited id that is not ✅ blocks the cut.

  Shipped. Issue 2, excessive-permissions: ci.yml sets
  `permissions: contents: read` at workflow scope with a job-level
  `contents: write` on release alone. Issue 3, artipacked: every
  actions/checkout passes `persist-credentials: false`. And the
  third-party action was pinned -- softprops/action-gh-release to the
  commit `v2` pointed at, in the one job that holds write.

  Not shipped, and now SNAT-0070: the first-party actions/* steps are
  still on major-version tags, and zizmor is still not wired into any
  gate. Those two belong together -- pinning without the guard commits
  the project to a routine nothing enforces -- which is why they carry
  over as one item rather than two.

  ADR-0001 records the remaining gap as a known exception and now cites
  SNAT-0070 through that item's own reference back here.
  **Layman:** Our automated build has more power over the project than it needs, and trusts outside code that could change under us.
  Kind: security.
  Source: in-session-2026-08-20.
  Lanes: security, ci, supply-chain.

- ✅ [SNAT-0036] **Releases publish no checksums, so a download cannot be verified.**
  v1.0.1 attaches exactly three assets -- Snatch-arm64.dmg,
  Snatch-x86_64.AppImage, snatch.exe -- and nothing else. No
  SHA256SUMS file, no signature, no attestation.

  So a user who downloads a 138 MB snatch.exe has no way to tell it is
  ours, and neither do we if a report comes in. That matters more than
  usual for this project on two counts: the macOS build is deliberately
  unsigned (SNAT-0004), so Gatekeeper is explicitly bypassed by a
  README-documented workaround, and the Windows .exe is unsigned too --
  checksums are the only integrity signal on offer for either.

  Cheapest useful version: have the release job emit a SHA256SUMS file
  over the three artifacts and attach it, then document the one-line
  verify command per platform in the README next to the download links.
  That costs a few lines in ci.yml and is worth doing regardless of what
  follows.

  Better, and not much harder now that it is a public repo: GitHub's
  build attestations (actions/attest-build-provenance) sign artifacts
  with the workflow identity and need no key management. Worth choosing
  between the two rather than doing both.

  Deliberately NOT proposing paid code signing -- SNAT-0004 settled that
  for macOS on cost grounds and that decision stands. Checksums and
  attestation are the free part of what signing would have given, and
  they are not a substitute for it.

  This is SNAT-0031's question turned around: that one is about verifying
  what we consume, this is about letting others verify what we ship.
  Correction (2026-09-01): this bullet's evidence line is now false and
  its subject is not.

  The body says "no checksum file anywhere in the repo -- grepping for
  sha256/shasum/checksum/gpg across scripts/ and the workflow returns
  [nothing]". Re-derived today rather than re-read: that grep now returns
  16 matches. build-linux.sh records and verifies SHA-256 digests for the
  AppImage runtime and appimagetool (SNAT-0031), and snatch/version.py
  verifies the self-update against the SHA2-256SUMS file the yt-dlp
  release publishes.

  None of that changes what this bullet asks for. Those are checksums this
  project CONSUMES; SNAT-0036 is about checksums this project PUBLISHES,
  so that someone downloading a Snatch release can verify it. The release
  job still emits no SHA256SUMS, no signature and no attestation. The
  bullet stands; only its "nothing anywhere" framing has expired.

  Worth noting for whoever picks it up: the yt-dlp nightly releases carry
  both SHA2-256SUMS and SHA2-256SUMS.sig, which is a working example of
  the shape this bullet proposes, published by a project of comparable
  size.
  Resolved (2026-09-25): the release job writes SHA256SUMS over the three
  artefacts (bare filenames, hashed from each file's directory, refusing
  on a count other than 3) and attaches it. Checksums chosen over build
  attestation, per the user's pick. The step was run on dummy artefacts
  and `sha256sum -c` verified them from a downloads folder; Get-FileHash
  on the Windows machine matched sha256sum case-insensitively. README has
  per-platform verify steps. First real output arrives with the next
  tagged release.
  **Layman:** Someone downloading Snatch has no way to check the file they got is the one we published.
  Kind: security.
  Source: in-session-2026-08-20.
  Lanes: security, release, supply-chain.

- ✅ [SNAT-0064] **Windows builds failed intermittently on a GitHub API rate limit.**
  Recorded because the cause is invisible from the code and the failure
  hid behind green runs.

  scripts/fetch-binaries.sh resolved the mpv asset name through
  api.github.com at fetch time, because that name carries a build hash.
  That endpoint is rate-limited per IP for unauthenticated callers. On
  2026-09-02 at 06:32 UTC a Windows CI run failed with

    curl: (22) The requested URL returned error: 403
    json.decoder.JSONDecodeError: Expecting value: line 1 column 1

  -- the throttled response, handed to a JSON parser as an empty body.
  Windows-only, since that block runs nowhere else, and intermittent, so
  every later run passed and it read as a blip rather than a defect.

  The lookup was never needed: a pinned tag has a fixed asset. Once
  SNAT-0031 gave that asset a recorded digest, the name could be pinned
  beside the tag, removing a network call, a JSON parse and the whole
  failure class. A stale name now stops the build rather than fetching
  something unverified.

  Verified on the only platform that can verify it: pushed and the real
  build-windows job went green, with the archive downloaded directly and
  its digest checked before 7z unpacked it. A local gate could not test
  this -- act runs Linux containers and the mpv block only executes on
  Windows.

  TRAP for anyone bumping the pin: MPV_WIN_TAG, MPV_WIN_ASSET and the
  digest in digest_for() now move together. docs/building.md says so in
  the pin table.
  **Layman:** Windows builds sometimes failed for no reason anyone could see; they no longer make the call that was failing.
  Kind: fix.
  Source: ci-failure-2026-09-02.
  Lanes: ci, packaging.

- ✅ [SNAT-0065] **The mpv cache is reused on a tag stamp, so a cached copy skips the digest check.**
  Found by two of three lanes during the ADR-0001 gate.

  Every asset in scripts/fetch-binaries.sh reuses a cached file through
  `cached_ok "$dest" "$want"`, a SHA-256 comparison. Its comment states
  the reason outright: the cache is keyed on CONTENT "so a tampered or
  truncated cached file is re-fetched rather than trusted because a stamp
  file happens to agree".

  mpv is the exception. Its reuse test is
  `stamp_matches "$BIN_DIR/mpv/mpv.exe" "mpv:${MPV_WIN_TAG}"`, which
  compares a stamp file against the tag string. A cached bin/mpv/mpv.exe
  whose stamp matches is used with no digest compared at all -- exactly
  the case the cached_ok comment says a stamp must not be trusted for.

  Scope of the exposure is small and worth stating plainly: a FRESH fetch
  is still verified, and the stamp lives in bin/.stamps on the build
  machine, so reaching it means already having write access to the build
  tree. This is a consistency and defence-in-depth gap rather than a live
  hole.

  Fix: give mpv a content-keyed reuse test like every other asset. The
  digest is already recorded in digest_for() under the asset filename, so
  the check has everything it needs; the stamp exists because the asset
  name carries a build hash, which is a naming problem rather than a
  reason to skip the compare.

  Recorded as a known exception in
  docs/decisions/ADR-0001-supply-chain-pinning.md until this closes, so
  nobody copies the stamp pattern for a new binary.
  Resolved (2026-09-25): the mpv archive now goes through fetch() and is
  kept in bin/, so reuse is cached_ok on its digest; bin/mpv/ is cleared
  and re-unpacked from it every run. The URL stamps lost their last
  reader and were removed. Verified by running the Windows branch on
  Linux with a uname shim: a tampered mpv.exe was restored, a planted
  DLL removed, a stale-pin archive deleted, and a tampered archive
  re-fetched. Not yet run on the Windows CI runner.
  **Layman:** A copy of the video player already on the build machine is trusted because its label matches, without re-checking the file itself.
  Kind: security.
  Source: review-contract-adr-0001-2026-09-03.

- ✅ [SNAT-0066] **Python tooling from PyPI is pinned by version, never by hash.**
  Recorded as a known exception in ADR-0001 and, until now, tracked by
  nothing -- which the ADR's own argument against partial coverage says is
  the thing that makes a gap worse than a weak control.

  CI installs ruff, pytest and pyinstaller at exact versions and
  requirements.txt by version, with no --require-hashes. Each of the three
  build jobs additionally runs `pip install --upgrade pip`, which is pinned
  by nothing at all. A version pin resolves to whatever PyPI serves under
  that version today; a hash pin does not.

  This is weaker than what every bundled BINARY gets, where the digest is
  recorded in digest_for() and a mismatch is a hard stop.

  Fix, in rough order of value: pin the pip self-upgrade or drop it; then a
  hash-pinned requirements file (pip-compile --generate-hashes, or uv) plus
  --require-hashes on the install, and a routine for regenerating it when a
  version moves.

  Worth stating the limit honestly: this protects against a compromised or
  substituted artifact on PyPI, not against a malicious release the
  maintainer publishes deliberately.
  Resolved (2026-09-25): requirements-build.txt (requirements.txt +
  PyInstaller) and requirements-ci.txt (ruff, pytest, zizmor) are
  universal hash locks from uv, regenerated by
  scripts/lock-requirements.sh (--check reports a stale lock). Every CI
  install uses --require-hashes; the unpinned pip self-upgrade is gone.
  Both locks installed into a fresh 3.12 venv with --require-hashes
  --only-binary :all:. Full local CI (static-checks + build-linux under
  act) passed. Windows/macOS jobs verify on push.
  **Layman:** The build downloads Python helper programs by version number only, so it cannot tell if what arrives is what was published.
  Kind: security.
  Source: review-contract-adr-0001-2026-09-03.

- ✅ [SNAT-0067] **A version-only yt-dlp bump builds green locally and ships the old binary.**
  Found by one lane during the ADR-0001 gate and confirmed by reading
  fetch-binaries.sh.

  scripts/update-ytdlp-pin.sh -- the endorsed release step -- rewrites
  YTDLP_VERSION and the version in docs/building.md, and does not touch
  digest_for(). fetch() keys its cache on the ASSET FILENAME, and the
  destination is version-independent ("$BIN_DIR/yt-dlp${exe_suffix}").

  So on a machine with a populated bin/, after a version-only bump the old
  binary still matches the still-unchanged digest, cached_ok returns true,
  nothing is downloaded, and the build succeeds having bundled the previous
  nightly. The version recorded in the script and the binary actually
  shipped disagree, silently.

  CI is not affected: a clean checkout has nothing cached, downloads the
  new version, and hard-stops on the digest compare. So the failure is
  local-only, which is worse than it sounds -- a developer testing the
  bump locally sees green.

  Cheapest fix: have update-ytdlp-pin.sh say what it did NOT do, printing
  that the three yt-dlp digests must be refreshed and the build re-run.
  Stronger: have it refresh them, since the gh api query that returns them
  is already in docs/building.md. Either closes it; the second removes the
  two-step from a step the script already owns.

  Documented in ADR-0001 under Consequences until this closes.
  Resolved (2026-09-25): update-ytdlp-pin.sh now reads the tag and the
  three yt-dlp digests from one releases/latest response and rewrites
  both. Verified on a scratch copy with a warm bin/: the bumped pin
  re-fetched yt-dlp, the digest matched, and it ran as 2026.09.16.232951.
  **Layman:** Updating the bundled downloader without also updating its checksum leaves the old copy in place, and the build does not complain.
  Kind: fix.
  Source: review-contract-adr-0001-2026-09-03.

- ✅ [SNAT-0070] **The first-party actions/* steps are pinned to movable tags, and nothing guards against regression.**
  Split out of SNAT-0035, whose other two issues shipped: workflow-scope
  `contents: write` narrowed to read with a job-level grant on release
  alone, and `persist-credentials: false` on every checkout. Those are
  described in the v1.0.2 release notes, along with the softprops pin, so
  this carries the remainder and lets the closed part be recorded closed.

  What is left is issue 1. Every `uses:` naming a first-party action --
  checkout, setup-python, upload-artifact, download-artifact -- is on a
  major-version tag. A tag is a pointer its owner can move, and that code
  runs in a job that can write to this repository and publish releases.
  zizmor reports each as `unpinned-uses` when run by hand.

  Two halves, and the reason this was deferred is that they belong
  together. Pin each to a full commit SHA with the version as a trailing
  comment -- `pinact run` does it mechanically -- AND add zizmor to the
  static-checks job, so the pins cannot silently regress once made.
  Pinning without the guard commits the project to a SHA-update routine
  with nothing enforcing it.

  The third-party action was pinned first and deliberately:
  softprops/action-gh-release runs in the one job holding
  `contents: write`. ADR-0001 records the ordering and this gap as a known
  exception, so closing this closes that entry too.

  zizmor currently runs in no job and no local gate -- it is named only in
  comments -- which is exactly why the guard half matters.
  Resolved (2026-09-25): pinact pinned every actions/* step to a SHA
  with the version as a comment; each SHA was checked against the
  upstream tag with git ls-remote. static-checks now runs zizmor 1.29.0
  --offline against .github/zizmor.yml, which requires hash-pin for
  every action. The three cache-poisoning reports are suppressed inline:
  the pip cache is already off on tag builds (SNAT-0047). zizmor exits 0
  locally. ADR-0001's known exception for this is removed.
  **Layman:** Our automated build trusts outside code identified by a label its owner can repoint at anything.
  Kind: security.
  Source: split-from-SNAT-0035-2026-09-03.

- ✅ [SNAT-0078] **local-ci.sh blamed build-linux for a static-checks failure it never reached.**
  Seen 2026-09-25 during the 1.1.1 cut. A full scripts/local-ci.sh run
  printed "FAILED: act: build-linux job", but its log held no build-linux
  lines at all; the failure was static-checks' Tests step, after a
  4-minute stall with the machine short on RAM. Re-run alone, the same
  step passed in 16 s, and both jobs then passed.

  Two things to establish: why the label named the wrong job (the step
  helper, or act's --quiet swallowing the first job's output), and
  whether a failed first act job should stop the second. Root cause not
  yet verified -- nothing here was reproduced.
  Resolved (2026-10-15): the wrong label was the gate's second act
  call. `--job build-linux` also runs static-checks, because
  build-linux needs it, so a static-checks failure in that repeat was
  reported under the build-linux label. The gate now makes one act
  call. A planted F821 failed it at static-checks' ruff step, with
  every line prefixed [ci/static-checks] and build-linux never
  started. The 4-minute stall under low RAM was not reproduced.
  **Layman:** The local test script once reported the wrong step as the one that failed.
  Kind: investigate.
  Source: in-session-2026-09-25.

- ✅ [SNAT-0079] **The full local gate takes about 15 minutes, mostly a cold build-linux container.**
  Measured 2026-10-07: scripts/local-ci.sh in full took 877 s on the
  push of 5102a64; --lint takes 2 s. act starts build-linux cold every
  run (apt installs, pip installs, PyInstaller), and the machine is short
  of RAM while it does.

  local-gate.md § 9's "warm containers" row is the lever: a pre-built
  image carrying CI's apt and pip lists, keyed on the whole recipe, or
  act's container reuse. Its six conditions (pinned runner, both package
  lists, recipe-keyed tag, runner user and cores, same tree, exit-0 check)
  must all hold, or a local green stops meaning anything. Measure before
  and after; one lever per change.
  Progress (2026-10-08): the user chose this as the next job after
  1.2.0. A second full gate run, on the 1.2.0 bumped tree, took 274 s
  against 877 s the night before, on the same machine. So the 877 s may be
  partly a cold cache or memory pressure (compare SNAT-0078), not only the
  container build. Measure several runs, warm and cold, before choosing a
  lever.
  Progress (2026-10-15): the gate had been failing since podman
  6.1.2 (SNAT-0081, fixed first). Baseline after that fix: 384 s with
  no runner image, 274 s and 286 s warm. Per-step times showed
  static-checks running twice, because `--job build-linux` pulls in the
  job it needs. Lever 1, one act call: 212 s and 211 s warm, at a
  higher machine load (mean 25-30 against 11-16). Remaining big steps,
  warm: AppImage build 40-70 s, apt installs 24-52 s, tests 16-24 s,
  container set-up and tear-down about 20 s per job. The warm-containers
  row is the next lever to weigh against those.
  Closed (2026-10-30): one full run took 189 s at load average 5-9,
  against 877 s when filed. The one-act-call lever and SNAT-0026 (no
  one-file archive to compress) account for it. Slowest steps that run:
  apt 36 s, AppImage 21 s, tests 19 s, pip-audit 14 s. The warm-containers
  row is not taken: it could save only part of the apt step, and its six
  conditions are six ways for a local green to stop meaning anything.
  Refute by timing scripts/local-ci.sh; one run, not several.
  **Layman:** Every push that changes code waits a quarter of an hour for checks; most of that is setting up the same build box from scratch each time.
  Kind: perf.
  Source: claude-config-request-2026-09-28 local-gate.md § 9.

- ✅ [SNAT-0080] **Record trailer footage for the website's YouTube trailer.**
  Asked by ants-projects-hub-website (inbox msg 567, 2026-10-10; no
  rush). Brief: ~/.local/share/claude-handoff/ants-projects-hub-website-
  trailers-2026-10-10.md (shared; read it, never delete it). Record 3-6
  clips of released features with `demoreel record -s 1920x1080 --cursor`,
  write notes.md (hook lines, tagline, captions, feature lines,
  platforms, sound or not), put both in
  /mnt/Games/Trailers/incoming/snatch/, then message that session.
  Demo data only: shoot from a copy, never the repo root, which holds
  real history. Style reference: /mnt/Games/Trailers/slipcase-sample.mp4.
  Delivered 2026-11-05: six clips (search, in-app play, fetch formats,
  download, history, themes) and notes.md in
  /mnt/Games/Trailers/incoming/snatch/, recorded from a demo copy with
  made-up history. ants-projects-hub-website messaged (msg 1229),
  including that Spring's licence is unverified and macOS is untested.
  **Layman:** The project website is making a short video trailer for each app and needs a few clips of Snatch in use.
  Kind: marketing.
  Source: ants-projects-hub-website-request-2026-10-10.

- ✅ [SNAT-0081] **The full local gate failed every run after podman 6.1.2 refused act's action copies.**
  Seen 2026-10-15: three full scripts/local-ci.sh runs each failed in
  under a minute at "Set up Python 3.12" with "path escapes from parent".
  podman went to 6.1.2 on 2026-10-08 18:54, after that day's 274 s pass.
  Cause, from a relay logging act's API calls: act PUTs a tar of each
  action to path=/ with noOverwriteDirNonDir=true, and podman since 5.8.7
  refuses to cross the absolute link /var/run -> /run (podman issue
  #29805; fix proposed in buildah PR #7129, unreleased).

  Fix: local-ci.sh builds localhost/snatch-act-runner:22.04-<base id>,
  the same runner image with /var/run -> ../run, and runs both act jobs
  on it. Verified 2026-10-15: one run from no image (384 s, image built
  in 6 s) and two warm runs (274 s, 286 s), all green. Remove the
  derived image once the installed podman carries the fix.
  2026-10-30: the workaround is still needed. On podman 6.1.2 (server 6.1.2,
  service started 2026-10-30), act on the stock catthehacker/ubuntu:act-22.04
  still fails at "Set up Python 3.12" with "statat var/run/act: path escapes
  from parent". A plain `podman cp` across the link works; act's copy through
  the Docker-compatible API does not.
  **Layman:** The pre-push check broke after a system update; it now uses a tiny local tweak of the build box so it works again.
  Kind: fix.
  Source: in-session-2026-10-15.

- ✅ [SNAT-0082] **Windows builds failed: the pinned mpv build was deleted upstream.**
  CI run 38700515710 (commit 99d1cac, 2026-10-15): build-windows
  failed in fetch-binaries.sh with curl 404 on
  mpv-x86_64-20260814-git-7b8915bc1d.7z. shinchiro/mpv-winbuild-cmake
  keeps only its newest 30 daily releases, so any exact pin there dies
  about a month after it is set.

  Bumped to 20261015 (mpv-x86_64-20261015-git-492bae0768.7z). Digest
  f9becefe... matches GitHub's recorded asset digest. Verified on the
  Windows test box: mpv v0.41.0-1175 runs, and with the pinned yt-dlp
  and the app's ytdl_hook path it played three YouTube videos to an
  8 s stop, position advancing 0 to 7 s, exit 0. The durable fix is
  SNAT-0083.
  **Layman:** The Windows download stopped building because the video player it bundles was removed from where we fetch it; it now uses a current copy.
  Kind: fix.
  Source: ci-failure-2026-10-15 run 38700515710.

- ✅ [SNAT-0083] **Mirror the pinned mpv archive in Snatch's own GitHub releases, so upstream cannot delete it.**
  Chosen by the user 2026-10-15 after SNAT-0082: bump now, then mirror.
  Upload the exact archive (same SHA-256) as an asset on a Snatch-owned
  release, and point fetch-binaries.sh's mpv URL at it, keeping the
  digest check. Publishing is outward-facing; the user approved the
  approach, so confirm the release name and visibility before the first
  upload. The user asked whether Snatch could build its own player; the
  answer recorded 2026-10-15: player.py is already Snatch's own UI, and
  replacing mpv's decode, audio and sync engine would add far more to
  maintain than it removes.
  Resolved (2026-10-15): the user chose a hidden pre-release.
  deps-mpv-20261015 holds the unmodified archive (GitHub digest
  f9becefe..., equal to upstream's), marked pre-release and not latest,
  so v1.2.0 stays Latest; its tag is not v*, so no workflow runs.
  fetch-binaries.sh now downloads from it (MPV_MIRROR_REPO) with the
  same digest check, and its comment holds the bump steps. A download
  from the new URL hashed f9becefe... on 2026-10-15.
  **Layman:** Keep our own copy of the video player we bundle, so a Windows build never breaks because someone else deleted a file.
  Kind: package.
  Source: user-request-2026-10-15.

- ✅ [SNAT-0089] **Run the built AppImage on a newer distro before a release.**
  CI builds and tests on Ubuntu 22.04, the oldest base the AppImage
  supports. That missed SNAT-0087 (bundled OpenSSL libraries leaking
  into yt-dlp) and SNAT-0088 (certificates kept in a different place):
  both broke only on newer distros. Add a step to the build process
  that runs the built AppImage in a container of a current distro
  (for example openSUSE Tumbleweed or the latest Fedora) and has it
  fetch one URL with yt-dlp over HTTPS. Change scripts/build-*.sh, not
  the workflow step, so local-ci.sh runs it too.
  Shipped (2026-11-03): scripts/check-appimage-newer-distro.sh, called by
  build-linux.sh, runs the AppImage's --selftest in an opensuse/tumbleweed
  container with a new opt-in HTTPS check (SNATCH_SELFTEST_HTTPS_URL,
  through version._open_https). Not a yt-dlp fetch as first written:
  yt-dlp runs on the system python3, so it never met SNAT-0088; the app's
  own opener did. Red: the published 1.3.0 AppImage fails it on
  "bundled yt-dlp" (SNAT-0087); 1.4.0 passes. A missing podman/docker
  fails on GitHub and is reported as skipped elsewhere.
  **Layman:** Try the Linux download on a recent Linux system before each release, so a break like 1.3.0's is caught first.
  Kind: test.
  Source: session-2026-11-03.

- ✅ [SNAT-0090] **Clear the real rpmlint findings in the Tumbleweed package.**
  The first OBS build of 1.5.0 (home:milnet:snatch, openSUSE_Tumbleweed)
  succeeded and its %check self-test passed, but rpmlint reported:
  - no-changelogname-tag: no snatch.changes file (osc vc makes one).
    The build also warned it could not set SOURCE_DATE_EPOCH for the
    same reason.
  - macro-in-comment: %install and %check in snatch.spec header
    comments; escape as %%.
  - invalid-desktopfile: rpmlint gave no detail, and the same file
    passes desktop-file-validate locally. Find out why before changing
    it.
  Judged intended or false, leave them: zero-length INSTALLED_BY_PACKAGE
  (the marker is the design, spec 4.1), non-executable snatch.py (the
  launcher runs it), files-duplicate icon.png, and
  branding-requires-unversioned hicolor-icon-theme.
  Part of SNAT-0028.
  Changed 2026-12-23, proven only by the next OBS build: %% in the
  header comments; "osc vc" in the release steps, which makes
  snatch.changes; desktop-file-utils in BuildRequires. The
  invalid-desktopfile error came from the build environment: rpmlint
  runs desktop-file-validate and reports the file when that fails to
  run. ants-terminal has the package and no such error; finbreak and
  snatch lack it and both have the error.
  Proven by the 1.6.0 OBS build of 2026-12-23: no-changelogname-tag,
  macro-in-comment and invalid-desktopfile are gone. Only the four findings
  judged intended or false above remain.
  **Layman:** Tidy small warnings the openSUSE build service raised about the Snatch package; none stops it installing or working.
  Kind: package.
  Source: obs-build-log-2026-11-16.
  Lanes: packaging.

- 📋 [SNAT-0132] **Move to a fixed Pillow and remove the CVE-2026-137940 exception.**
  Pillow 13.0.0 can be crashed through ImageMath (GHSA-rr9w-vmjp-9cg9).
  Snatch never calls ImageMath, and on 2026-12-22 no fixed release
  existed, so the user approved one --ignore-vuln in ci.yml's pip-audit
  step. Upstream's fix (Pillow PR 10641) is merged; 13.1.0 is due
  2027-01-02. When it is out: move the Pillow pin in requirements.txt,
  re-run scripts/lock-requirements.sh, and delete the exception.
  **Layman:** A picture library Snatch ships has a flaw Snatch cannot trigger; switch to the repaired version when it comes out.
  Kind: security.
  Source: release-gate-2026-12-22.
  Lanes: packaging, security.

- ✅ [SNAT-0173] **The newer-distro check fails when an openSUSE server is mid-update.**
  scripts/check-appimage-newer-distro.sh stops when zypper cannot refresh Tumbleweed's repository. Seen three times on 2026-12-26; a rerun passed each time in the end. Retry the refresh a few times with a pause, and still fail if it never works.
  Shipped 2026-12-26: a failed install is tried six times, two minutes
  apart, with a fresh package index each time, then still fails. Proved
  with a stand-in for podman and with the real zypper, its repository
  broken and then put back.
  **Layman:** GitHub's build sometimes fails because a download server elsewhere is busy updating. It should wait and try again by itself.
  Kind: fix.
  Source: release-1.7.0-2026-12-26.
  Priority: 3 — It turned the 1.7.0 build red three times.
  Lanes: packaging.

## Application

- ✅ [SNAT-0006] **Write user data files with 0600 permissions.**
  `CLAUDE.md` and `STANDARDS.md` section 5 require 0600 on `config.json`,
  `history.json` and `cookies.txt`. Observed 2026-08-19: the files on
  disk are 0644 and 0664, so the rule is not being applied at write
  time. They are gitignored, so nothing has leaked, but cookies.txt in
  particular carries session tokens.
  **Layman:** The files holding your settings and browser cookies should be
  readable only by you, and right now they are readable by anyone with
  an account on the machine.
  Kind: security.
  Source: in-session-2026-08-19.
  Lanes: security, config.
  Progress (2026-08-20): diagnosed, still open, and the obvious fix is
  already in the code and does nothing.

  All three write sites DO request 0600 today, and have since 40b5c9e:
  app.py:147 and tabs/history.py:72 both use
  os.open(path, O_WRONLY|O_CREAT|O_TRUNC, 0o600), and cookies.py does the
  same at :93 plus explicit chmods at :72 and :77.

  The files on disk are still wrong. Measured today in the project root:
  config.json 664, cookies.txt 664, history.json 644.

  Why: the mode argument to os.open applies ONLY when the call creates
  the file. These files already existed, so O_TRUNC reuses the existing
  inode and its existing permissions, and the 0o600 is silently ignored.
  Every one of these users' files was created before the mode argument
  was added, and no amount of re-saving will ever narrow them.

  So this item cannot be closed by auditing the write sites -- they
  already pass. It needs an explicit os.chmod(path, 0o600) after opening
  an EXISTING file, or a one-time tightening pass over app_data_dir() at
  startup. The second is better: it also catches a file a user copied in
  from an old install, which is exactly how the current ones got here.

  Worth calling out because this is the shape of bug that gets marked
  fixed while staying broken -- the code review passes, the code looks
  right, and the permissions never change. A test asserting the mode of
  an existing file after a save would have caught it (SNAT-0020).

  cookies.txt is the one that matters: it carries session tokens.
  Progress (2026-09-01): the WRITE side is done. The on-disk tightening
  pass this bullet asks for is NOT, and it is the half that matters.

  utils.atomic_private_write now writes to a temp file with an explicit
  mode and os.replace's it into place, so a save installs a fresh 0600
  inode whatever the target's mode was. All three call sites use it:
  app.py (config.json), tabs/history.py (history.json), cookies.py
  (cookies.txt). Verified: a 0664 file rewritten through it comes out
  0600, where the old os.open form left it 0664.

  That closes "no amount of re-saving will ever narrow them". It does not
  close this bullet. A file that is never saved again keeps its old mode,
  and this bullet already named the better fix for exactly that reason --
  "a one-time tightening pass over app_data_dir() at startup", which also
  catches a file copied in from an old install.

  Measured on this machine immediately after the fix landed:
  config.json 600, history.json 600, cookies.txt 664. The first two had
  tightened only because the session's testing happened to re-save them.
  cookies.txt -- the one this bullet calls out as carrying session
  tokens -- had not been rewritten and was still group-readable. It was
  chmod'ed to 600 by hand on 2026-09-01, which fixes this machine and
  nothing else.

  So what remains is the startup pass over app_data_dir(), narrowing
  config.json, history.json and cookies.txt if present. Small, and it is
  the difference between the rule holding for a user who happens to
  trigger a save and holding for everyone.

  Process note worth keeping. Three lanes of the 2026-08-31 review-code
  sweep found the O_CREAT mechanism independently and reported it as new.
  It was not new: this bullet diagnosed it in full on 2026-08-20,
  mechanism and remedy included. The lane briefs carried CLAUDE.md and
  STANDARDS.md but not the ROADMAP, so the sweep paid three times for an
  analysis the project already owned -- and, worse, the resulting fix was
  scoped to what the lanes saw (the write sites) rather than to what this
  bullet already knew was insufficient. Brief the roadmap, or at least
  query it per lane, before the next sweep.
  Resolved (2026-09-02): the on-disk tightening pass this bullet asked
  for is in, so both halves are now done.

  utils.tighten_user_data_permissions(directory) chmods config.json,
  history.json and cookies.txt to 0o600 where they are not already, and
  SnatchApp.__init__ calls it right after app_data_dir(). That covers the
  file a user never saves again and the file copied in from an older
  install, which is how the loose ones arrived.

  Three deliberate limits, each with a reason rather than an oversight.
  Windows is skipped: POSIX mode bits are not the access mechanism there
  and S_IMODE never reads back 0o600, so an unconditional pass would chmod
  every startup and never converge. A symlink is skipped rather than
  followed, because chmod follows a link and would re-mode a file outside
  the data directory. Nothing raises: a permission pass that stops the app
  launching is worse than the mode it was fixing.

  Verified by running, not reading. scripts/verify_permissions.py builds
  the loose state in a scratch directory -- the project's own files are
  already 0600, so asserting against them would pass without the code
  under test -- and checks the fix, idempotency, a missing file, the
  symlink case and that atomic_private_write still installs 0600 over a
  loose target. Proved red first: stubbing the pass to return [] fails it
  on the first assert. And the real app, launched under Xvfb with
  app_data_dir pointed at a directory of 0664 files, built all four tabs
  and left all three at 0600.

  The test is wired into scripts/local-ci.sh beside the platform_utils
  smoke test, so it is part of the pre-push gate rather than a script
  nobody runs. This is the second entry in what SNAT-0020 calls an absent
  test suite; it does not close that item.
  Follow-up (2026-09-02): the test now runs in CI as well, which the
  note above claimed less than it should have.

  It was wired into scripts/local-ci.sh only, so it ran on one machine at
  push time and never on GitHub. CI's static-checks job runs compileall
  and shellcheck; verify_platform_utils.py reaches CI solely through the
  three build scripts, and this test is not part of a build. A regression
  test only one machine runs is the same shape as the bug this item was
  about -- code that looks right and never takes effect.

  Added as a static-checks step in .github/workflows/ci.yml, verified
  through act rather than by reading the YAML: the step ran inside the
  real job and passed.
  Windows verification (2026-09-02): the skip is now confirmed by running
  it, which the original note could not claim.

  The Windows branch of tighten_user_data_permissions was argued from
  S_IMODE behaviour and never executed on Windows -- CI proved the build
  compiled and packaged, not that the app starts or that the pass is
  harmless there.

  Tested on the real machine (ssh wintest, Windows 10) using the
  snatch.exe artifact from the CI run for 993058b, which contains this
  change. All three user-data files were pre-created next to the .exe so
  the pass would walk existing files rather than find nothing. The app
  launched, ran 45 seconds with empty stderr, and all three files came
  back byte-for-byte unchanged in length and content. So the import of
  is_windows into utils resolves in the frozen build, the pass takes its
  early return, and it modifies nothing.

  A first run also created bin/ alongside the executable, which
  independently confirms the Windows row of STANDARDS 14: app_data_dir()
  is the directory holding the .exe.

  What this does NOT cover: an SSH session has no interactive desktop, so
  this is not evidence the GUI draws correctly -- only that startup
  completes and the permission pass is inert. SNAT-0007 owns the render
  check.

- ✅ [SNAT-0007] **Verify the GUI renders on Windows from a real desktop session.**
  The 2026-08-19 test reached the Tk main loop over SSH, but SSH runs in
  a non-interactive window station (`MainWindowHandle=0`), so nothing
  confirmed a window is drawn, that the icon and theme load, or that the
  graceful-close config write fires. Needs a run from the machine's own
  desktop.
  **Layman:** We know the Windows build starts; we have not yet seen its
  window with our own eyes.
  Kind: test.
  Source: in-session-2026-08-19.
  Lanes: packaging, test.
  Resolved (2026-08-19): confirmed by the user on the real machine. The GUI renders, the theme and icon load, search returns results, and video plays inside the app's own player frame. This was open because every earlier Windows test ran over SSH, which has no interactive desktop -- MainWindowHandle was 0 and mpv drew into a window nobody could see, so the embedding path (mpv into a Tk frame via --wid) was the one thing a headless test could never exercise.

- ✅ [SNAT-0010] **Bundle a JavaScript runtime so YouTube works out of the box.**
  Reported by the user with a screenshot of Snatch's own "JavaScript
  Runtime Required" dialog on Windows. yt-dlp needs a JS runtime to solve
  YouTube's nsig challenges; without one, extraction is deprecated and
  formats go missing. The app bundled yt-dlp and ffmpeg but no runtime, so
  every release told the user to go install Node.js -- which contradicts
  the whole point of a self-contained download.

  Resolved (2026-08-19): bundle QuickJS (quickjs-ng v0.16.1, ~2 MB against
  Deno's ~40 MB) on all three platforms, and pass it to yt-dlp explicitly
  as --js-runtimes quickjs:<path>, since only deno is enabled by default.
  Verified: with the bundled binary yt-dlp exits 0 and the runtime warning
  disappears; without it the warning fires. Detection previously used
  shutil.which() only, so it could never have seen a bundled copy --
  _ensure_runtime_cache now lists the bundled runtime first so a release
  behaves the same on every machine. The dialog now fires only when there
  is no runtime at all, and says a downloaded release already includes one.
  **Layman:** YouTube downloads needed a separate program installed. Now it comes inside Snatch, so there is nothing extra to install.
  Kind: fix.
  Source: user-report-2026-08-19.
  Lanes: packaging, downloader.

- ✅ [SNAT-0011] **Make YouTube search return in seconds instead of most of a minute.**
  Reported as "when I try and search nothing happens", with the UI stuck
  on a "Searching......" label. The search was not failing: it ran
  yt-dlp -J, which FULLY EXTRACTS every result. Measured 2026-08-19 on a
  20-result search: ~40 s and 11.5 MB of JSON, with the UI showing no
  output until the very end.

  Resolved (2026-08-19): pass --flat-playlist, which lists results without
  extracting each video -- 3.3 s and 23 KB for the same search, and it
  emits none of the per-video JS-runtime warnings. Cost: flat entries
  carry no height/resolution, so that column in the results table is now
  blank. Everything else the table and the Play/Download buttons read
  (title, channel, duration, view_count, url) is present and verified.
  **Layman:** Searching looked like it did nothing. It was working, just very slowly -- now results come back almost immediately.
  Kind: perf.
  Source: user-report-2026-08-19.
  Lanes: search.

- ✅ [SNAT-0012] **Stop the Play button pretending to play when there is no player.**
  Reported as "tried to play multiple videos but they wouldn't play except
  for one" on Windows. Root cause: the embedded player shells out to mpv,
  which is neither bundled nor installed there -- confirmed on the test
  machine, where mpv, yt-dlp, ffmpeg, node and deno are all absent from
  PATH. With HAS_MPV false the code silently calls open_path(), so the
  video opens in a browser and nothing ever plays inside Snatch.

  Two earlier hypotheses were wrong and are recorded so nobody retries
  them: it is NOT the missing JS runtime (all five sampled GTA6 videos
  resolve 5/5 without one), and it is NOT a bad URL (full extraction
  leaves entry["url"] empty and the code correctly falls back to
  webpage_url).

  Resolved (2026-08-19): the button reads "Open in Browser" when no
  player is available, and the message explaining how to get in-app
  playback is now written for the platform it is shown on -- it said
  "sudo apt install mpv" on every platform, including Windows and macOS,
  the two least likely to have mpv already.
  **Layman:** On Windows the Play button quietly opened a web browser instead of playing in the app. Now it says so.
  Kind: fix.
  Source: user-report-2026-08-19.
  Lanes: player, ux.

- ✅ [SNAT-0013] **Bundle mpv so the in-app player works with nothing installed.**
  Chosen by the user 2026-08-19, deferred out of v1.0.0 as too large to
  block a release on. Scope and known costs, measured that day:

    Windows -- shinchiro build, 26 MB .7z, ships mpv.exe PLUS a set of
      DLLs, so this is a directory to bundle rather than one binary.
    Linux   -- pkgforge static AppImage, 42 MB. Bundling an AppImage
      inside our AppImage works but needs APPIMAGE_EXTRACT_AND_RUN.
    macOS   -- no plain binary exists; a .dmg containing a .app with
      frameworks. Hardest of the three and may not be worth it.

  Adds ~40 MB to every download (95 -> ~135 MB). Neither the Windows nor
  the macOS path can be tested locally, so expect several CI round trips.

  Also required, and easy to miss: bundled mpv must be told where the
  bundled yt-dlp is (--script-opts=ytdl_hook-ytdl_path=...) because mpv
  uses its OWN yt-dlp via ytdl_hook and never sees the app's command
  line -- which is also why bundling QuickJS alone did not fix playback.

  Rejected alternative: writing our own player. That means codecs, A/V
  sync and hardware acceleration; months of work for something worse than
  mpv, which is why the app shells out to mpv in the first place.
  Windows half SHIPPED and user-confirmed (2026-08-19): the build bundles mpv v0.41.0 (32 MB, mpv.exe plus its DLLs) and points it at the bundled yt-dlp via ytdl_hook-ytdl_path. Verified on real hardware with no mpv, yt-dlp, ffmpeg or Python installed; the user then confirmed video plays in the app window.

  STILL OPEN for macOS: no plain mpv binary exists there, only a .dmg carrying a .app with frameworks. Linux needs nothing -- system mpv is used and works.

  Recorded so it is not misread later: bundling mpv was NOT what fixed playback. SNAT-0014 was -- a five-month-stale yt-dlp. This item makes an in-app player EXIST on Windows, where none was installed.
  **Layman:** Make the video player work inside the app on every system without the user installing anything.
  Kind: package.
  Source: user-request-2026-08-19.
  Lanes: packaging, player.

- ✅ [SNAT-0014] **Fix YouTube playback by pinning yt-dlp to a version that still works.**
  Reported as "most videos wouldn't play except for one" on BOTH Windows
  and Linux. The Linux half is what cracked it: mpv IS installed there,
  so a missing player could not be the cause.

  Measured on the five sampled GTA6 videos, using the app's own mpv
  invocation:
    yt-dlp 2026.03.17 (what we shipped)  1/5 play  <- matches the report
    yt-dlp 2026.07.04 (latest STABLE)    1/5 play  <- stable does NOT fix it
    yt-dlp 2026.08.18 (nightly)          5/5 play

  The failure mode was 403 Forbidden on the DASH stream URLs, which is the
  same error that killed the ffpyplayer prototype earlier the same day --
  one root cause, not two.

  Resolved (2026-08-19): scripts/fetch-binaries.sh now pulls yt-dlp from
  the nightly channel, pinned to the exact tag 2026.08.18.122307. Pinning
  to nightly is deliberate: YouTube breaks yt-dlp faster than the stable
  channel ships, so a stable pin here means a player that does not play.
  Bump the tag when playback or downloads start failing.

  Two corrections recorded so they are not repeated. Bundling mpv
  (SNAT-0013) would NOT have fixed this -- it was in progress when the
  Linux report arrived, and would have shipped 32 MB to Windows with
  playback still broken. And the JS runtime is not the fix either: the
  nightly plays 5/5 with no runtime supplied.
  **Layman:** Most videos would not play. The downloader tool inside Snatch was five months old and YouTube had changed; updating it fixed all of them.
  Kind: fix.
  Source: user-report-2026-08-19.
  Lanes: downloader, player, packaging.

- ✅ [SNAT-0015] **Add a Donate button pointing at the FUNDING.yml sources.**
  The three sources already live in .github/FUNDING.yml and are the ones
  to use:
    github  : milnet01            -> https://github.com/sponsors/milnet01
    patreon : AntsProjectsHub     -> https://patreon.com/AntsProjectsHub
    custom  : https://paybru.co.za/tip/ants-projects-hub

  Design notes for whoever picks this up.

  FUNDING.yml is NOT shipped inside a packaged build -- it is a repo file
  GitHub reads, and pyinstaller.spec bundles only icons and bin/. So the
  app cannot read it at runtime as things stand. Two options: add it to
  the spec's datas and parse it, or embed the URLs in code. If they are
  embedded, say in a comment that FUNDING.yml is the source of truth, or
  the two drift the first time a funding source changes.

  Use platform_utils.open_path() rather than a hand-rolled opener; it is
  already the cross-platform, injection-safe route and is what the History
  and Download tabs use. STANDARDS.md section 5 requires https-only for
  network URLs, which all three sources already are -- assert it rather
  than assume it, since the custom entry is free text in a YAML file.

  Placement is open. The header row next to the theme picker and version
  label is the obvious spot; a menu entry is the less intrusive one.
  Shipped (2026-10-30), for the next release: a header button with a
  menu. Links are embedded because FUNDING.yml is not bundled;
  tests/test_donate_links.py holds them to it. Not clicked through to a
  live page.
  **Layman:** A button in the app so people who like Snatch can support it, opening the same donation pages the GitHub page offers.
  Kind: feature.
  Source: user-request-2026-08-19.
  Lanes: ui, packaging.

- ✅ [SNAT-0016] **Let a packaged build fetch a newer yt-dlp into its own data directory.**
  Asked by the user 2026-08-19: can the Windows build download the latest
  yt-dlp? Today, no -- on any platform. A packaged build's yt-dlp sits in
  the PyInstaller extraction directory, which is read-only and deleted on
  exit, so it cannot replace itself. SNAT-0016's sibling fix made the app
  say so instead of failing confusingly.

  Why this matters rather than being a nicety: YouTube breaks yt-dlp
  faster than we cut releases. That is not hypothetical -- it is exactly
  what SNAT-0014 was. Without this, every such break needs a new Snatch
  release on three platforms, and users are stuck until then.

  Shape of the fix. app_data_dir() is already writable and already
  platform-correct (next to the .exe on Windows, ~/Library/Application
  Support on macOS, XDG data dir under an AppImage). Download the release
  asset for the platform into <app_data_dir>/bin/, and have find_ytdlp()
  prefer that copy over the bundled one when it exists. The bundled copy
  stays as the floor, so a failed or half-written download can never leave
  the app with no yt-dlp.

  Things not to get wrong:
    - Verify the download RUNS (--version) before preferring it; a
      truncated file must not replace a working bundled binary.
    - Download to a temp name and rename, so a crash mid-write leaves the
      previous state intact.
    - 0700 on the directory, executable bit on the binary.
    - HTTPS only, per STANDARDS.md section 5.
    - Offer a way back to the bundled copy when a fetched one misbehaves.
    - Which channel? SNAT-0014 pins NIGHTLY because stable does not play
      YouTube. A self-update that pulls stable would be a downgrade.
  Resolved (2026-08-20): 5a733ad. Built to the shape this bullet
  describes. user_bin_dir() adds a writable bin/ inside app_data_dir();
  find_ytdlp() prefers a copy there and falls back to the bundled binary,
  which stays as the floor.

  Every item on this bullet's "things not to get wrong" list is covered:
  --version probe before promoting, temp name + os.replace in the SAME
  directory so the rename is atomic, 0700 on the file and the directory,
  HTTPS-only, revert-to-bundled offered whenever a fetched copy is in use,
  and the nightly channel -- not stable.

  Scope was narrowed to yt-dlp alone by user decision 2026-08-20. It is
  the only bundled tool that goes stale on someone else's schedule; mpv
  alone is 26 MB to re-download for a problem that does not occur. The
  trigger is check-on-startup-and-ask, also user-chosen: automatic was
  rejected as downloads nobody asked for, manual-only as no hint when
  YouTube breaks.

  One thing this bullet did not anticipate, found while building.
  app_data_dir() is described here as "already writable" and on Windows it
  is not always: it returns the directory holding the .exe, which needs
  admin rights under C:\Program Files. Only bin/ falls back, to
  %LOCALAPPDATA%\Snatch\bin -- config.json and history.json stay where
  they are, because moving them would strand an existing user's settings.

  Two live bugs fixed on the way, both worse than the missing feature.
  The version check AND the download both used yt-dlp/yt-dlp's latest
  release -- the STABLE channel that SNAT-0014 established does not play
  YouTube -- so pressing Update would have moved a working setup onto a
  broken one. And the install shelled out to curl plus a pkexec write into
  /usr/local/bin, asking for a password to change a file outside the app;
  staying inside Snatch's own directory removed the privileged step rather
  than guarding it.

  Verified end to end on Linux from source: the check resolved nightly
  2026.08.19.233000 against the bundled 2026.08.18.122307, downloaded it,
  probed it, landed it 0700 with no temp file left behind, find_ytdlp()
  then preferred it, a junk file was refused by the probe, and deleting it
  fell back to the bundled copy. local-ci.sh full run green; CI run
  32350687160 green on all four jobs.

  NOT verified: the Windows %LOCALAPPDATA% fallback and the macOS asset
  name (yt-dlp_macos) are exercised by no test here -- act cannot run
  those jobs. Both are one real run away from being confirmed, and the
  Windows box at 192.168.0.102 can settle the first.
  **Layman:** Let the app update its downloader by itself, so when YouTube changes you do not have to wait for a new version of Snatch.
  Kind: feature.
  Source: user-request-2026-08-19.
  Lanes: downloader, packaging.

- ✅ [SNAT-0018] **Embed the player on Wayland instead of opening a separate window.**
  Reported by the user: Windows plays inside the app, Linux opens a
  separate window. Not a regression -- a platform difference nobody had
  isolated.

  Cause: the session is Wayland (XDG_SESSION_TYPE=wayland). tkinter runs
  under XWayland, so player_frame.winfo_id() is an X11 window id, but mpv
  sees WAYLAND_DISPLAY and picks its Wayland backend, which cannot embed
  into an X11 window -- so it opens its own. Windows has no such split.

  Resolved (2026-08-19): WAYLAND_DISPLAY is dropped from mpv's child
  environment only, so mpv falls back to X11 through XWayland where --wid
  works. Guarded on DISPLAY being present, so a pure-Wayland box with no
  XWayland is left alone rather than handed a broken environment; X11
  sessions are unaffected.

  Measured, since "it looks embedded" is not evidence: with the parent
  environment mpv created 0 X11 windows (it went to Wayland). With the fix
  it created 1, geometry 620x380 -- exactly the Tk frame's size, which is
  the signature of a reparented window.

  Also added, because there was none: fullscreen via a button, a
  double-click on the video area, and Escape to leave. Known limitation --
  an embedded surface cannot go fullscreen independently of the window
  that owns it, so this makes the WINDOW fullscreen and the video grows
  with it; the rest of the UI stays on screen. True video-only fullscreen
  would mean detaching the player into its own window, which is a
  different design.
  **Layman:** On Linux the video opened in its own window instead of inside the app. It now plays inside, and there is a fullscreen button.
  Kind: fix.
  Source: user-report-2026-08-19.
  Lanes: player, ui.

- ✅ [SNAT-0020] **The app has no automated tests at all.**
  3,865 lines of Python across four platforms' worth of behaviour, and
  the only Python check in CI is `python -m compileall`, which proves the
  files parse and nothing more.

  This is not theoretical. On 2026-08-20, while building SNAT-0016, two
  live bugs were found in snatch/version.py that had shipped through both
  v1.0.0 and v1.0.1: the update path downloaded from yt-dlp's STABLE
  channel, which SNAT-0014 had already established does not play YouTube,
  so pressing Update would have moved a working install onto a broken one;
  and it shelled out to pkexec to write into /usr/local/bin, asking for a
  password to modify a file outside the app. Neither was caught by
  anything. They were found by a person reading the file for an unrelated
  reason.

  What is worth testing first, in value order -- this does NOT need to be
  a suite covering everything:
  - The pure logic that already has no GUI in it: _version_compare,
  _is_valid_url, _safe_resolve_path, format filtering and sorting.
  These are the cheapest tests in the codebase and cover the parts
  where a silent wrong answer is most likely.
  - Binary resolution: find_ytdlp / user_bin_dir / _find_updated_binary,
  including the Windows LOCALAPPDATA fallback. The ad-hoc scripts
  written during SNAT-0016 already do exactly this and were thrown
  away afterwards; they should have been committed.
  - The self-update promotion rule, which is the one place a bad file
  can replace a working binary.

  Deliberately out of scope for a first pass: driving the tkinter GUI.
  That is a large, flaky category of test and the value is in the logic
  underneath it.

  Needs a `test` job in ci.yml, or the suite exists and nothing runs it.
  Correction (2026-08-20, same day): this bullet's "no automated tests at
  all" overstates it, and the overstatement is worth fixing rather than
  leaving as rhetoric.

  scripts/verify_platform_utils.py exists and runs in ALL THREE build
  scripts (build-linux.sh:20, build-windows.sh:20, build-macos.sh:22)
  plus local-ci.sh:68. It carries two real asserts -- app_data_dir()
  exists, and find_ytdlp() did not fall through to the bare literal --
  so a failure does fail the build. That is a genuine gate, and it runs
  on Windows and macOS where nothing else does.

  What the bullet gets right is unchanged: two asserts over one module is
  not a test suite for 3,865 lines, and neither assert would have caught
  either version.py bug. The accurate claim is "one two-assert smoke
  check on one module, run at build time", not "nothing".

  This also revises the starting point. The item is no longer "introduce
  testing", it is "there is a place tests already run from -- grow it and
  give it a real runner". That is a cheaper first step than the bullet
  implies, and verify_platform_utils.py is where the binary-resolution
  tests it asks for should probably live.

  Found by measuring for SNAT-0026 and noticing the file in scripts/. The
  original bullet was written from a `wc -l snatch/*.py` that also missed
  snatch/tabs/ entirely -- the same glob, the same blind spot, and the
  reason its line count read 2,712 rather than 3,865.
  Correction (2026-09-01): this bullet's own correction was itself wrong.
  The 2026-08-20 note says scripts/verify_platform_utils.py "carries two
  real asserts ... so a failure does fail the build. That is a genuine
  gate, and it runs on Windows and macOS where nothing else does." It did
  not gate anything on any platform.

  One assert sat behind `if pu.is_frozen():`, and sys.frozen is set only
  inside a PyInstaller bundle. All four call sites -- build-linux.sh:20,
  build-windows.sh:20, build-macos.sh:22, local-ci.sh:68 -- run it as a
  plain script, every one of them BEFORE PyInstaller, which is also the
  reverse of the file's own docstring. The other assert,
  `os.path.isdir(pu.app_data_dir())`, resolves in dev mode to the repo
  root the script was just loaded from, so it could not fail. Confirmed
  by running the pre-fix file with bin/yt-dlp hidden: exit 0.

  Fixed today. The asserts run unconditionally and cover find_ytdlp,
  find_ffmpeg, resource_path, user_bin_dir and app_data_dir, plus a
  separate _find_bundled_binary check for yt-dlp and ffmpeg. That second
  check exists because the obvious one was weaker than it looked: hiding
  bin/yt-dlp left `find_ytdlp() != "yt-dlp"` green, because it fell
  through to /usr/local/bin/yt-dlp on PATH. On a bare CI runner it would
  have worked by accident. Proved red three ways and green when restored.

  What the bullet asks for is unchanged and still open: this is a
  build-time smoke check on one module, not a test suite for 3,865 lines,
  and it would still not have caught either version.py bug. Two things
  from the 2026-08-31 review sweep sharpen the starting point. CI's only
  Python check is `python -m compileall`, which proves each file parses
  and never imports the package -- which is exactly how SNAT-0041 shipped
  a guaranteed NameError at startup that survived two sessions. A single
  line, `python -c "import snatch, snatch.app, snatch.tabs.search"`,
  would have caught it. See SNAT-0044.
  Resolved (2026-09-02): a first suite exists and CI runs it. 35 tests over
  the three areas this bullet named, in its own value order.

  Pure logic: _version_compare (numeric not lexicographic, missing
  components, leading zeros), _is_valid_url (the rejections matter more
  than the acceptances -- ftp, file, javascript, data, a bare hostname,
  and a scheme that merely contains "http"), _safe_resolve_path.

  Binary resolution: user_bin_dir from source lands in bin/updated rather
  than the bin/ that holds the pinned copy, the Windows LOCALAPPDATA
  fallback fires on unwritability and NOT merely on being Windows, and
  find_ytdlp prefers an updated copy over the bundled one.

  The promotion rule: _probe_version rejects a non-executable file, an
  HTML error page saved under a binary's name, a non-zero exit, and an
  empty version string; _expected_digest parses the published manifest and
  raises on an absent or malformed entry.

  Two findings matter more than the tests.

  The suite found a real defect on its first run, which is what this
  bullet predicted. _safe_resolve_path checked for a null byte AFTER
  os.path.realpath, and realpath raises ValueError on one -- so the guard
  was unreachable and the function raised where both callers test
  `if resolved` and expect None. Fixed by checking the input.

  And mutation testing found a defect in one of these tests. Seven
  mutations were run against the targets; one survived. Removing
  _probe_version's returncode check left the suite green, because that
  test's script exited non-zero while printing nothing, so the
  empty-stdout branch rejected it and the returncode check was never
  exercised. It passed for the wrong reason. Fixed, and the mutation is
  now caught. Without that pass this would have been reported as 35
  passing tests with one asserting nothing.

  Deliberately NOT covered, and this bullet's own scope says so: driving
  the tkinter GUI. Also uncovered, and worth naming rather than implying
  otherwise -- the config loader's corrupt shapes (SNAT-0051) and the
  parser assumptions (SNAT-0050), both open items whose fixes are pending,
  so tests now would encode behaviour that is about to change.

  CI installs python3-tk for the step, because version.py, downloader.py
  and tabs/history.py import tkinter at module level and
  actions/setup-python does not bundle _tkinter. pytest pinned 9.1.1 --
  the version these were run against.

  The two scripts/verify_*.py checks stay: they run at build time on all
  three platforms, which this job does not.
  **Layman:** Nothing automatically checks that Snatch still works after a change, so a mistake can reach users unnoticed.
  Kind: test.
  Source: in-session-2026-08-20.
  Lanes: testing, ci.

- ✅ [SNAT-0021] **Nothing tells the user a newer Snatch exists.**
  SNAT-0016 gave the app a way to keep yt-dlp current. Snatch itself
  still has no way to say "there is a 1.1.0" -- a user who downloaded
  v1.0.0 has no signal that anything newer was ever published, short of
  visiting the releases page on a hunch.

  This is the cheap half of the problem SNAT-0016 solved, and most of the
  parts already exist: version.py already queries a GitHub releases API,
  parses a tag and compares versions, and the app already knows its own
  version because SNAT-0018 put it in the window title.

  Scope this as NOTIFY, not self-replace. Downloading and swapping the
  running executable is a materially harder and riskier job on all three
  platforms -- and on macOS an unsigned replacement is worse than no
  replacement (SNAT-0004). Checking github.com/milnet01/snatch's latest
  release and showing a dismissible "v1.1.0 is available" with a link is
  the whole feature.

  Things not to get wrong:
  - Do not nag. Once per launch at most, and remember a dismissal.
  - Fail silently when offline. A version check must never block
  startup or produce an error dialog for a user with no network.
  - Compare against the app's own version, not yt-dlp's. Those are two
  unrelated version lines and version.py already holds the other one.
  Superseded (2026-08-20) by SNAT-0038. Do not build this one.

  This bullet deliberately scoped the feature to NOTIFY ONLY, on the
  grounds that downloading and swapping a running executable is a
  materially harder job on three platforms. The user asked the same day
  for the full thing -- offer, cumulative changelog, install, relaunch --
  and named /mnt/Games/Scripts/Linux/finbreak as a working reference.
  That decision stands and SNAT-0038 carries it.

  The caution was not wrong, it was just answerable: finbreak has shipped
  exactly this since v0.1.0 and its hard-won parts are readable rather
  than theoretical -- the AppImage FUSE-mount swap, the Windows locked
  .exe helper, the inert-when-unsupported branch, HTTPS on redirects, and
  an anti-rollback gap still open over there.

  The one part of this bullet's reasoning SNAT-0038 keeps: macOS stays
  out. Unsigned (SNAT-0004), never run by anyone (SNAT-0025), and no
  reference implementation to copy.

  The other part it keeps is the small stuff this bullet got right and
  which is easy to lose in a bigger feature: do not nag, fail silently
  when offline, and compare against the APP's version rather than
  yt-dlp's -- version.py holds the other version line and the two are
  unrelated.
  Shipped (2026-10-30), for the next release: notify only. The note
  above says this was superseded by SNAT-0038 and not to build it; on
  2026-10-30 the user chose it anyway alongside SNAT-0038, knowing the
  notice comes first. A button beside the theme menu opens the release
  page. No hides that version; a later one shows again. Silent offline.
  **Layman:** Snatch can now update its downloader, but it cannot tell you when Snatch itself has a new version.
  Kind: feature.
  Source: in-session-2026-08-20.
  Lanes: application.

- ✅ [SNAT-0022] **Nothing in the app tells you where its diagnostic log is.**
  Narrowed 2026-09-02. Two of this item's three parts shipped as
  SNAT-0045: a size-capped rotating snatch.log in app_data_dir() at
  0o600, and a walk of the broad handlers that were discarding the
  reason a failure happened.

  What remains is the third: a route to that file from the GUI, so a bug
  report can carry it. Today nothing in the app names the path, so a user
  has to be told where app_data_dir() resolves to before they can find
  it.

  Any affordance has to handle the file not existing. Logging is off
  unless SNATCH_LOG is set, and even when set the file stays empty until
  something fails -- so "open the log" must not present an empty or
  absent file as a fault.
  Resolved (2026-09-25): a "Log" button in the header calls
  logging_setup.describe_log, which words logging-off and
  on-but-empty as ordinary states and offers the folder only when
  logging is on. tests/test_log_location.py covers all three states (red
  before, green after). Checked in the real window via demoreel with
  logging off. README's log paragraph names the button.
  **Layman:** Snatch keeps a troubleshooting log, but there is no button to open it, so you have to be told where the file lives.
  Kind: fix.
  Source: in-session-2026-08-20.
  Lanes: application.

- ✅ [SNAT-0023] **The download queue is lost when the app closes.**
  self.download_queue is a plain list built at startup (app.py:70) and
  reset on close (app.py:327). It is never written anywhere. Every other
  preference the app holds is persisted -- _save_config writes twelve
  keys including window geometry and the last tab you were on -- so the
  queue is the one piece of user intent that is thrown away.

  The case that hurts: queueing a long playlist, closing the laptop, and
  finding an empty queue. The work of re-adding it is exactly the work
  the queue existed to save.

  Already in place: entries carry a status field ("Done", "Failed") and
  _refresh_queue_tree rebuilds the view from the list, so restoring is
  repopulating that list rather than new UI.

  Things not to get wrong:
  - The queue holds URLs the user pasted. Persist it 0600 like config
  and history, not world-readable.
  - Restore items as pending, never mid-download -- a partially written
  file from a killed process must not be treated as resumable without
  checking.
  - Offer to clear it. A stale queue from three weeks ago that starts
  downloading on launch is worse than losing it.
  Shipped (2026-10-30), for the next release: queue.json, 0o600, in
  PRIVATE_DATA_FILES. Rows not Done come back Pending, checked by the
  URL gate and capped; nothing auto-starts. A theme switch now refills
  the list too, which it did not before.
  **Layman:** If you queue up a batch of videos and close Snatch, the queue is gone when you reopen it.
  Kind: enhancement.
  Source: in-session-2026-08-20.
  Lanes: downloader.

- ✅ [SNAT-0029] **Pillow is imported at startup for a feature most launches never use.**
  Measured 2026-08-20 with `python3 -X importtime -c "import snatch.app"`:
  134 ms total, of which PIL.Image accounts for 77 ms -- 57% of the app's
  entire import cost. PIL._imaging alone, the C extension, is 56 ms.

  It is imported at the top of snatch/downloader.py:20 and used in exactly
  one place, downloader.py:237, to decode a thumbnail after formats have
  been fetched for a URL. So every launch pays for it, and a launch that
  goes to the Search, Media Info or History tab -- or that opens and
  closes without pasting a URL -- never touches it.

  Moving the import inside the thumbnail branch cuts app import time
  roughly in half. HAS_PIL is the only complication: it is used as a
  module-level flag at the call site, so the pattern needs to become a
  cached check rather than an import-time constant. That is a small,
  contained change and the flag has one reader.

  Worth doing even though SNAT-0026 dwarfs it (~970 ms of unpack against
  77 ms here). They are independent: SNAT-0026 is a packaging change,
  this is a source change, and a distro package (SNAT-0028) has no unpack
  cost at all -- so on the platform where startup is otherwise instant,
  this becomes the largest remaining item.

  Also worth a look while in there: urllib.request costs 15 ms at import
  in snatch/version.py and is only ever used inside worker threads.

  NOT worth chasing, measured and ruled out the same day: 4x shutil.which
  for JS runtime detection is 0.2 ms and already cached at class level;
  inserting 200 history rows into the Treeview is 1.6 ms; Tk() itself is
  51 ms and is not ours to optimise. The format filter already reads
  pre-computed video_only / audio_only booleans rather than re-parsing,
  the download loop already throttles UI updates to 150 ms, history is
  cached in memory, and search already uses --flat-playlist (SNAT-0011).
  The hot paths are in good shape -- the cost is in packaging.
  Shipped (2026-10-30): HAS_PIL is now find_spec("PIL") is not None,
  which checks Pillow is installed without importing it. Image is
  imported in the thumbnail branch, ImageTk in _set_thumbnail; the
  self-test still imports both, so a frozen build that lost Pillow
  still fails. `python3 -X importtime -c "import snatch.app"`, six
  alternating runs of HEAD and the change, warm cache: about 81 ms
  median before, 62 ms after, and PIL.Image no longer in the list.
  **Layman:** Snatch loads its image library every time it opens, even though it is only needed to show a video's thumbnail.
  Kind: perf.
  Source: in-session-2026-08-20.
  Lanes: application, performance.

- ✅ [SNAT-0030] **Shipped Pillow has 12 known advisories, and it decodes images from the internet.**
  pip-audit against requirements.txt on 2026-08-20 reports 12 advisories
  against Pillow 12.2.0, every one of them fixed in 12.3.0:
  PYSEC-2026-2253/2254/2255/2256, 3451/3452/3453/3454, 3493/3494/3495/3496.

  This is the one finding on the roadmap with a live attack path rather
  than a hardening argument. downloader.py:237-244 takes the thumbnail
  URL out of yt-dlp's JSON for whatever URL the user pasted, fetches it,
  and hands the bytes to PIL.Image.open. So the input to a decoder with
  12 open advisories is an image chosen by whoever controls the site
  being downloaded from. For a tool whose entire purpose is pasting links
  from arbitrary sites, that is not a remote scenario.

  Pillow is bundled into all three released artifacts, so v1.0.0 and
  v1.0.1 both carry it.

  The fix is one line -- Pillow==12.3.0 in requirements.txt -- plus a
  rebuild. Verify with pip-audit afterwards rather than assuming.

  Not assessed here: which of the 12 are reachable through the specific
  call path above, or their individual severities. That triage is worth
  less than the upgrade, because the upgrade closes all 12 regardless
  and costs a version bump.

  The systemic half is SNAT-0037: nothing was watching, and these have
  been public for some time.
  Resolved (2026-08-20): requirements.txt now pins Pillow==12.3.0.
  Verified rather than assumed -- `pip-audit -r requirements.txt`
  reported the 12 advisories before the bump and "No known
  vulnerabilities found" after it. A full scripts/local-ci.sh run is
  green, so the Linux AppImage builds against 12.3.0; the Windows and
  macOS wheels are unexercised locally and are covered by the push.
  The systemic half -- nothing was watching for this -- is still
  SNAT-0037.
  **Layman:** The image library Snatch ships has 12 published security problems, and it is what opens picture previews downloaded from the web.
  Kind: security.
  Source: in-session-2026-08-20.
  Lanes: security, dependencies.

- ✅ [SNAT-0031] **Five bundled binaries are downloaded and executed with no integrity check.**
  scripts/fetch-binaries.sh's fetch() curls a URL, moves the result into
  bin/, and chmod +x it. There is no hash comparison, no signature check,
  and no checksum file anywhere in the repo -- grepping for
  sha256/shasum/checksum/gpg across scripts/ and the workflow returns
  nothing but an unrelated comment in build-macos.sh.

  Five third-party executables arrive this way and are bundled into a
  release users run: yt-dlp (yt-dlp/yt-dlp-nightly-builds), ffmpeg and
  ffprobe (eugeneware/ffmpeg-static), qjs (quickjs-ng/quickjs) and mpv
  (Windows). Around 158 MB of code executing with the user's privileges.

  What HTTPS does and does not buy: it proves the bytes came from
  github.com unmodified in transit. It says nothing about whether the
  release asset behind a pinned tag is still the artifact that was
  reviewed. A GitHub release asset can be replaced in place, and an
  account compromise on any of those four upstreams reaches every Snatch
  user through our own signed-by-nobody release. Pinning the TAG, which
  this project does carefully, does not pin the CONTENT.

  SNAT-0016 extended the same gap to runtime, and this session introduced
  that half: the self-update downloads a yt-dlp release asset onto the
  user's machine, chmods it 0700 and executes it. It verifies the file
  RUNS (--version) before promoting it, which catches corruption and a
  truncated download -- it does not catch a substituted binary, because a
  malicious one would answer --version perfectly well.

  Shape of the fix:
  - Record the expected SHA-256 of each asset next to its version pin in
  fetch-binaries.sh, and verify after download, before chmod +x.
  - Same for the runtime path in version.py. A nightly's hash is not
  known ahead of time, so that one needs either GitHub's attestation
  API or a hash fetched from a second source -- decide which, and if
  neither is workable, say so in the code rather than leaving it
  silently unverified.
  - Bumping a pin then means updating a hash, which is the point: it
  makes an upstream content change visible instead of automatic.

  Pairs with SNAT-0036, which is the same question asked about what WE
  publish rather than what we consume.
  Progress (2026-09-01): the build TOOLING half is done; the five bundled
  binaries this bullet enumerates are untouched and still unverified.

  The 2026-08-31 review sweep found two unverified downloads this bullet
  does not cover, because they are not bundled binaries: the AppImage
  type2 runtime, which becomes the first bytes of the artifact every user
  executes, and appimagetool, which runs on the build host. Both came from
  a rolling `continuous` tag with no pin and no hash, and the runtime's
  cache test was `[ ! -s "$runtime" ]` -- non-emptiness -- so once a file
  landed it was trusted forever. appimagetool was worse: `command -v`
  silently preferred any system copy of unknown version.

  Both are now pinned to immutable tags (type2-runtime 20251108,
  appimagetool 1.9.1) with a per-arch SHA-256 recorded in build-linux.sh,
  verified before use, and an unrecorded architecture exits rather than
  skipping the check. Verified: a corrupted cached runtime is rejected
  where the old test accepted it, a digest mismatch exits 1 leaving no
  .part, and a full build with the pinned tools produces a working 98 MB
  AppImage.

  Still open, and unchanged: yt-dlp, ffmpeg, ffprobe, qjs and mpv are
  fetched by scripts/fetch-binaries.sh with no hash check at all. What
  landed there today is a version-keyed cache (a pin bump used to be
  silently ignored) and --proto '=https' on every curl, not integrity.
  The fetch_verified/cached_ok pair in build-linux.sh is the shape to
  reuse.
  Resolved (2026-09-02): both halves are done, and the runtime half was
  already done before today.

  Build half, landed now. digest_for() in fetch-binaries.sh records the
  expected SHA-256 of all 19 assets across every platform the script
  supports, and fetch() verifies before chmod +x, so an unverified file
  never becomes executable. The mpv archive is verified before 7z unpacks
  it -- unpacking an unverified archive is already executing
  attacker-chosen paths, and that asset's name carries a build hash
  resolved from the API at fetch time, so the digest is the only thing
  pinning it. The cache is keyed on content now rather than on a stamp
  file agreeing about a URL, and an unrecorded asset stops the build
  rather than being fetched unverified, which is the shape build-linux.sh
  already used.

  Runtime half: already shipped 2026-09-01, after this bullet was written.
  version.py fetches each nightly's SHA2-256SUMS manifest, streams the
  download while hashing, and refuses a mismatch. The bullet asked that if
  neither approach were workable the code should say so; what it does
  instead is state the real ceiling in _expected_digest's docstring --
  this defends against alteration in transit and substitution, not against
  a compromised release. Nothing further is owed there.

  Digests came from the GitHub API's own `digest` field rather than from
  downloading ~400 MB. That field was checked before being trusted:
  qjs-linux-x86_64 downloaded and hashed by hand matched exactly. It is
  also independently corroborated -- the four binaries already sitting in
  bin/, fetched weeks ago through the unverified path, match the recorded
  values.

  Proved in four directions, not assumed: a normal fetch verifies; a byte
  appended to bin/qjs is detected and re-fetched where the old
  stamp-keyed cache would have printed "cached"; a faked expected digest
  exits 1 leaving no binary and no .part; an unrecorded asset stops with a
  message naming digest_for().

  Bumping a pin now means updating its digest. That is the point -- it
  makes an upstream content change visible instead of automatic.
  docs/building.md carries the refresh command.

  Leaves SNAT-0036 untouched, which is the same question asked about what
  we publish rather than what we consume.
  **Layman:** Snatch downloads its helper programs from the internet and runs them without checking they are the files we expect.
  Kind: security.
  Source: in-session-2026-08-20.
  Lanes: security, packaging, supply-chain.

- ✅ [SNAT-0037] **Nothing watches for vulnerabilities in what Snatch ships.**
  Two gaps in one item, because they are the same gap from opposite
  directions: nothing tells us about a vulnerability, and nobody can tell
  us either.

  No monitoring. There is no .github/dependabot.yml, and CI runs no
  dependency audit. That is how SNAT-0030 happened -- twelve public
  Pillow advisories, all fixed upstream in 12.3.0, shipped in two
  releases, and found only because a person ran pip-audit by hand today.
  Nothing would have surfaced the thirteenth either.

  No reporting path. There is no SECURITY.md at the repo root or in
  .github/. The repo is public and distributes unsigned executables for
  three platforms, so a researcher who finds something has the choice of
  a public issue -- which discloses it to everyone at once -- or saying
  nothing.

  Shape of the fix, all cheap:
  - dependabot.yml covering pip and github-actions. The second also
  keeps SNAT-0035's SHA pins current, which is the standard objection
  to pinning and its standard answer.
  - pip-audit as a step in static-checks so a new advisory fails a build
  rather than waiting for someone to think of it.
  - SECURITY.md naming what is in scope, which versions are supported,
  and how to make contact. GitHub private vulnerability reporting is a
  repo setting and needs no email address published.

  Worth being honest about scope: this is a small project and a
  vulnerability report may never arrive. The monitoring half is what
  earns its keep -- it has already missed something real once.
  Progress (2026-09-03): the REPORTING half is closed; the monitoring half
  is not, and it is the half this bullet says earns its keep.

  GitHub private vulnerability reporting was disabled -- checked, not
  assumed -- and is now enabled, so a researcher has a private route that
  needs no published email address. SECURITY.md exists at the repo root and
  covers what this bullet asked of it: what is in scope, which versions are
  supported, and how to make contact. It went through rule 14's gate
  (docs/security-md-review-log.md).

  Still open, unchanged: no .github/dependabot.yml, and CI runs no
  dependency audit. Nothing watches for a new advisory against Pillow,
  tkinterdnd2 or the pinned CI tooling. That is what missed SNAT-0030's
  twelve Pillow advisories, and SECURITY.md now names this item as the gap
  in its own defended-adversary tier -- so the document points at an
  absence rather than implying cover.

  Related and filed since: SNAT-0066 covers the PyPI installs being pinned
  by version and not by hash, which is the same surface from the other
  direction.
  Shipped (2026-10-30): the monitoring half. static-checks runs
  pip-audit over requirements-build.txt and requirements-ci.txt, so a
  published advisory fails the build. Dependabot alerts are enabled on
  the repository (they were off), covering weeks with no push.
  .github/dependabot.yml keeps the SHA-pinned actions current; Python
  packages are left out of it because a Dependabot edit would bypass
  scripts/lock-requirements.sh.

  Its first run proved the point: Pillow 12.3.0, shipped in 1.2.0, had
  new published advisories, all fixed in 13.0.0. Pillow moved to
  13.0.0, and setuptools (build only) moved with the relock. The audit
  runs on Linux, so macholib and pefile are not covered.
  **Layman:** We have no early warning when a part we ship turns out to be unsafe.
  Kind: security.
  Source: in-session-2026-08-20.
  Lanes: security, process.

- ✅ [SNAT-0038] **Full in-app auto-update: offer, show notes since your version, install, relaunch.**
  Asked by the user 2026-08-20, superseding SNAT-0021's notify-only
  scope. Check GitHub for a newer release, show the accumulated changelog
  for EVERY version between the installed one and the latest, and on
  accept download it, close, install, and reopen.

  The user named /mnt/Games/Scripts/Linux/finbreak as the reference, and
  it is a good one: field-proven since v0.1.0, ~1,150 lines across six
  modules with 1,799 lines of feature test. Read it before designing
  anything. Its shape, and why each part is the way it is:

  - Platform seam (services/update_installer.py). detect_installer()
  returns AppImageInstaller on Linux, WindowsInstaller on a frozen
  .exe, else None so the feature goes INERT rather than half-working
  off an unsupported package. Snatch needs the same None branch for a
  source run and for a future distro package (SNAT-0028), where the
  package manager owns updates and an in-app updater must not fire.
  - Linux installs by swapping $APPIMAGE in place, spawning a detached
  fresh copy, and exiting -- a plain in-place re-exec cannot replace a
  busy FUSE mount.
  - Windows cannot replace a running .exe at all; the OS locks it. It
  spawns a detached PowerShell helper that waits for the image to be
  free, moves the verified new .exe over the old, and relaunches.
  - Accumulated notes is FIBR-0152, and it is exactly what the user
  asked for. /releases/latest returns ONE body, so a user three
  versions behind saw only the newest. It fetches /releases?per_page=30
  and concatenates the bodies between installed and offered. Notes
  failing to load does not cancel the offer -- the offer stands with
  poorer notes.
  - The dialog is non-blocking, offers Later / Skip this version /
  Update now, and STAYS OPEN during the download showing progress.

  Signing is not optional here, and this is the part to decide first.
  finbreak verifies every download against an Ed25519 public key
  committed to the repo, with the private half generated off-tree and
  never committed; before keygen ran, the constant held 32 zero bytes so
  verification FAILED CLOSED and a test asserted it. Snatch has no
  signing at all today (SNAT-0036) and its releases carry no checksums
  (SNAT-0031). An auto-updater without that is a channel that downloads
  code from the network and executes it as the user -- strictly worse
  than having no updater. SNAT-0036 is therefore a hard prerequisite,
  not a nice-to-have alongside.

  Two more finbreak lessons worth taking for free, both filed there
  AFTER shipping:
  - FIBR-0167: enforce HTTPS on REDIRECTS, not just the initial URL,
  or the transport can be silently downgraded mid-request.
  - FIBR-0169 is still OPEN there: anti-rollback. A correctly signed
  OLD version is a valid signature, so a downgrade attack to a
  version with a known hole passes verification. Bind the offered
  version into what is signed. Knowing this in advance is worth more
  than the rest of the list.

  Scope Linux and Windows first, matching finbreak. macOS is deliberately
  excluded for now: the build is unsigned (SNAT-0004), has never been run
  by anyone (SNAT-0025), finbreak has no .app implementation to copy, and
  silently replacing an unsigned bundle on a platform nobody has tested
  is the worst possible place to debut this. detect_installer() returning
  None there is the correct interim behaviour.

  Depends on SNAT-0036 (signing/checksums). Supersedes SNAT-0021.
  Spec gated 2026-11-03: review-contract ran two loops on
  docs/specs/SNAT-0038-signed-auto-update.md (18 verified findings, all
  fixed; commits 54bdf30, 1a23132). Cap reached calmly; Status accepted.
  Loop log: docs/reviews/SNAT-0038-signed-auto-update-loop-log.md.
  Built 2026-11-03 to the spec: snatch/self_update.py, update_installer.py,
  update_dialog.py, update_key.py; CI now publishes a draft that
  scripts/sign-release.py signs and publishes. Not shipped until the
  spec's section 7 live recipe passes on Linux and on the Windows test
  box, which needs the release carrying this and a patch release after.
  Bundled cryptography's cost, measured 2026-11-03 as the change in
  CI's zipped artifact sizes (run 41614979673 -> 41634609511): Windows
  +3.7 MB, macOS +4.0 MB, Linux +4.3 MB. The Windows build's selftest
  passed "update signature" in that run (INV-12).
  Shipped (2026-11-03): in 1.4.0, with CI green on Linux, Windows and
  macOS (a4425f1, cb91895, ed7db7b). The user chose to flip it before the
  spec's section 7 live recipe, because that recipe needs this release to
  exist. The recipe runs next, against a 1.4.1 patch; a failure there
  gets its own fix item.
  Live recipe (spec section 7), 2026-11-03. Linux PASSED: the
  published v1.4.0 AppImage offered 1.4.1, Update now relaunched
  it as v1.4.1 within 5 s, the file's SHA-256 matched v1.4.1's
  SHA256SUMS, and the queue came back as Pending. Windows NOT YET
  RUN: C:\snatch-update-test on wintest holds the published 1.4.0
  snatch.exe (hash checked) and a queue.json. Step 4 needs a person
  at the signed-in desktop, since SSH cannot click there. If it
  fails, file a fix for a later patch; do not reopen this item.
  Windows half of the live recipe (spec section 7 step 4) is staged
  and waiting. C:\snatch-update-test on wintest holds the published
  1.4.0 snatch.exe (SHA-256 563496ac..., matches v1.4.0 SHA256SUMS)
  and a queue.json with one entry, "Live-test queue entry". Checked
  2026-11-05.
  Waiting-on: user (at the Windows desktop: open snatch.exe from
  Explorer, click "Snatch 1.4.1 available" then Update now, confirm the
  title says v1.4.1 and the queue entry survived, then close, reopen,
  close. Recommendation: do it next time you are at that PC; the ssh
  checks that follow take a minute. 2026-11-05)
  **Layman:** Snatch offers a new version, shows everything that changed since the one you have, and if you accept it updates and reopens itself.
  Kind: feature.
  Source: user-request-2026-08-20.
  Lanes: application, packaging, security.

- ✅ [SNAT-0039] **Queued downloads ignore your format choice and run strictly one at a time.**
  Two problems in one eight-line method, downloader.py:743.

  The correctness one first, because it is the one users would notice
  and it is not an optimisation at all: _process_next_queue_item sets
  `format_spec = "best"` as a literal before calling _start_download.
  So every queued item ignores preferred_resolution and preferred_ext --
  the two settings the app persists in config.json specifically to
  remember what you want, and which the non-queue path honours through
  _auto_select_preferred. Queue a 1080p-preferring session and you get
  whatever yt-dlp calls best, silently.

  The throughput one: the queue is strictly serial. _download_complete
  advances queue_index and starts the next, one at a time. For a queue of
  ten videos on a connection that is not saturated by one download --
  which is most connections, since YouTube throttles per stream -- two or
  three at once would finish the batch materially faster. This is the
  real throughput lever for this app, and much more promising than
  fragment concurrency (SNAT-0040, measured and inconclusive).

  Things not to get wrong:
  - Concurrency needs a cap and it should be small. Unbounded parallel
  downloads is a good way to get rate-limited by the site.
  - self.download_process is a single handle and _reset_ui / cancel /
  the 150ms progress throttle all assume one active download. That
  assumption is the actual work; the parallelism is the easy part.
  - Fix the format bug FIRST and separately. It is a two-line change
  with a clear right answer, and it should not wait behind a
  refactor.

  Related: SNAT-0023 persists the queue across restarts.
  Progress (2026-08-20): the CORRECTNESS half is fixed and shipped; this
  bullet stays open for the throughput half only.

  _process_next_queue_item no longer hardcodes format_spec = "best". A
  stored format_id is meaningless to a different video, so the saved
  preference is re-expressed as a selector yt-dlp resolves per item:
  bestvideo[height<=H][ext=E]+bestaudio, degrading through looser
  candidates to plain "best" so an unusual preference never leaves a queue
  item with nothing to download. merge is set alongside it, since the
  leading candidates pair a video-only stream with audio. An ext that is
  not alphanumeric is dropped rather than pasted into the selector, and no
  stored preference keeps the old ("best", False) behaviour exactly.

  Still open: the queue is strictly serial. As this bullet's body already
  says, the work there is that self.download_process is a single handle
  which _reset_ui, cancel and the 150ms progress throttle all assume --
  the parallelism itself is the easy part.
  Resolved (2026-09-03) as the half that shipped. Closed rather than
  left open, because the v1.0.2 release notes describe this work and the
  project's release rule refuses to cut while a cited id is not ✅ -- an
  item half-done and marked open makes the notes claim something the
  roadmap denies.

  What shipped, on 2026-08-20: _process_next_queue_item no longer
  hardcodes format_spec = "best". The saved preference is re-expressed as
  a selector yt-dlp resolves per item, degrading through looser candidates
  so an unusual preference never leaves a queue item with nothing to
  download, with merge set alongside it and a non-alphanumeric ext dropped
  rather than pasted in.

  What did not, and is now SNAT-0069: the queue is still strictly serial.
  The body above already scoped this bullet to that remainder; the split
  makes the record match.
  **Layman:** Anything you add to the queue is downloaded at whatever quality yt-dlp picks, not the one you chose — and they run one after another rather than together.
  Kind: fix.
  Source: in-session-2026-08-20.
  Lanes: downloader, performance.

- ✅ [SNAT-0040] **Expose yt-dlp fragment concurrency as a setting -- measured, and the default is not obvious.**
  _get_base_cmd passes no -N / --concurrent-fragments, so yt-dlp uses
  its default of 1 and fetches DASH fragments one after another.

  Measured 2026-08-20 rather than assumed, and the measurement is why
  this bullet is not "just turn it on". Three pairs, Big Buck Bunny at
  720p (68 MB) through the repo's pinned yt-dlp:

    -N 1 : 5.27s, 4.83s, 4.25s   (mean ~4.78)
    -N 8 : 3.82s, 3.76s, 4.53s   (mean ~4.04)

  So roughly 1.2x on average, and the third pair REVERSED -- N=8 was
  slower than N=1. On this connection the result is inside the noise, and
  the widely repeated "3-5x faster" is not what this machine shows.

  That does not make it worthless. Fragment concurrency helps most where
  per-connection throughput is the limit -- a high-latency link, or a
  site throttling a single stream -- and this machine on a fast
  connection is close to the worst case for demonstrating it. It means
  the honest move is a setting with a conservative default, not a silent
  change to how everyone's downloads run.

  Suggested: a small dropdown next to the existing speed-limit control,
  default 1 (current behaviour, no change for anyone), and a note in the
  README about when raising it helps. If someone on a slow connection
  measures a real gain, revisit the default then -- with their numbers.

  Do NOT combine with --limit-rate without checking: the two interact,
  and the app already exposes a rate limit.

  For batch throughput see SNAT-0039 --
  running queued downloads in parallel is the bigger and better-evidenced
  win.
  Shipped (2026-10-30): a "Parallel parts" menu (1, 2, 4, 8) beside
  Speed Limit, default 1, saved as `fragments` in config.json. The
  interaction this bullet warned about is real: yt-dlp's slow_down()
  counts bytes per fragment downloader, so --limit-rate applies per
  connection and N parts could reach N times the limit. A set limit
  therefore wins and no -N is passed. _rate_args holds that rule;
  tests/test_rate_args.py pins it. Not measured on a slow connection:
  the default stays 1 until someone has numbers.
  **Layman:** There is a yt-dlp option that can fetch a video in several pieces at once. On a fast connection it made little difference here, so it should be a setting rather than something we force on.
  Kind: perf.
  Source: in-session-2026-08-20.
  Lanes: downloader, performance.

- ✅ [SNAT-0041] **Right-click Cut/Copy/Paste is available on every text field.**
  Requested by the user 2026-08-20: pasting a URL required either the
  Paste button next to the URL bar or Ctrl+V, and right-click did nothing
  anywhere in the app.

  widgets.attach_context_menu(widget, editable=True) builds a tk.Menu as a
  CHILD of the widget it serves. That is the whole cleanup story: a theme
  switch destroys main_frame and calls create_widgets again, so the menu
  dies with its widget and is rebuilt in the new theme's colours. No trace
  callbacks, nothing to release on close.

  Right-click is Button-3 except on macOS, where Tk reports it as
  Button-2. The binding is chosen per platform rather than bound to both,
  because Button-2 on X11 is middle-click paste of the primary selection
  and covering it would take a working paste away from Linux users.

  Attached to: the URL, cookies-file and save-path entries (download tab),
  the search and channel entries (search tab), and the media-file entry
  (media info tab). The media-info report is state=DISABLED, so it gets
  Copy and Select All with editable=False.

  Unexercised: the macOS Button-2 binding, since nobody has ever run the
  macOS build (SNAT-0025).
  Correction (2026-08-31): this shipped ✅ on 2026-08-20 and the app has
  not launched since. attach_context_menu was imported in
  snatch/tabs/download.py and called, without an import, in
  snatch/tabs/search.py and snatch/tabs/media_info.py. All four tabs are
  built eagerly at app.py:206-221, so create_widgets raised NameError at
  search.py:34 and the window never appeared. Found by check-code (ruff
  F821, pyright reportUndefinedVariable, both independently), then
  reproduced by constructing SnatchApp under Xvfb.

  Fixed today by adding the missing import to both modules. Verified by
  running: all four tabs build and Button-3 bindings are live on the
  search entry, the channel entry and the media-info report. The bullet's
  own list of six attached fields is accurate now; it was not when it was
  written.

  Status left ✅ rather than flipped back, because the claim is true as of
  this fix. What the episode actually evidences is SNAT-0020: nothing in
  CI imports the package, so a guaranteed startup crash shipped and
  survived two sessions.
  **Layman:** You can now right-click any box in Snatch to paste a link, copy text or select everything.
  Kind: feature.
  Source: user-request-2026-08-20.
  Lanes: ui.

- ✅ [SNAT-0042] **A cookied fetch that returns audio only killed the whole format list.**
  Reported twice on 2026-08-20 for the same video (oi2QgPH61JM): on Linux
  Fetch Formats raised "ERROR: [youtube] oi2QgPH61JM: Requested format is
  not available", and on Windows the format list held audio streams only.

  One cause, reproduced at the command line. With
  --cookies-from-browser firefox YouTube answers that video with 4
  formats, every one of them audio. With no cookies it answers with 53, of
  which 37 carry video.

  Two defects follow.

  -J is not a pure metadata dump -- yt-dlp still runs its default format
  selection, and an audio-only answer cannot satisfy it. So the whole dump
  aborts and the user sees NO formats, not even the audio ones that do
  exist. _probe_formats passes --ignore-no-formats-error, which turns the
  Linux error dialog into a list.

  And cookies that yield no video are worth nothing for that fetch. A
  single video whose cookied probe carries no video format is probed once
  more with no cookie arguments; whichever answer has video is the one
  kept, and the status line says the cookies were skipped. A playlist
  payload is excluded. A retry that times out or returns junk leaves the
  cookied answer standing, so the fallback can never make things worse.

  Not addressed here: WHY cookies cause YouTube to withhold video
  formats. The retry routes around it rather than fixing it, and if that
  behaviour ever spreads to the un-cookied path there is nothing left to
  fall back to.
  **Layman:** When Snatch's saved cookies made YouTube hand back sound-only versions of a video, Snatch either showed an error or listed no picture qualities at all; it now retries without the cookies.
  Kind: fix.
  Source: user-report-2026-08-20.
  Lanes: downloader.

- ✅ [SNAT-0043] **Every build has been running with NO JavaScript runtime: --js-runtimes is not comma-separated.**
  Root cause of the SNAT-0042 reports, found by reading yt-dlp's own
  --help after the user asked whether a permanent fix existed.

  `--js-runtimes` takes ONE `RUNTIME[:PATH]` and is repeatable -- "This
  option can be used multiple times to enable multiple runtimes". It is
  not a comma-separated list. _get_base_cmd joined the list with commas,
  so yt-dlp parsed `quickjs:/path/to/qjs,node` as the single runtime
  quickjs at the nonexistent path "/path/to/qjs,node", found it
  unavailable, and reported `JS runtimes: none`.

  Measured on this machine with the app's own binary and command builder,
  same video, cookies on:
    --js-runtimes "quickjs:<path>,node"   ->  4 formats,  0 video
    --js-runtimes quickjs:<path>          -> 37 formats, 25 video
    --js-runtimes node                    -> 37 formats, 25 video
    one flag each (the fix)               -> 37 formats, 25 video,
                                             "JS runtimes: node-24.18.1,
                                             quickjs-ng-0.16.1"

  The blast radius is every build on a machine that ALSO has a JS runtime on PATH -- not every build, and the distinction was missed when this was first written. The comma path is taken whenever find_jsruntime() finds a bundled runtime, which is what a packaged build always has -- but joining a ONE-element list is a no-op, so the flag only breaks once a second runtime is enumerated beside the bundled one. Where the bundled quickjs is the only runtime present, the old code emitted exactly the flag the fix emits, and those builds were never broken. Measured on Windows 2026-08-20; see the verification note below. The Windows "audio streams only" report is therefore NOT explained by this defect unless that machine had deno, node, quickjs or bun on PATH. quickjs alone was verified to solve the challenge, so the
  bundled runtime was always capable -- it was simply never enabled.

  Two secondary corrections came with it. The docstring claimed the
  bundled runtime "is listed first so it wins"; order carries no meaning,
  since yt-dlp picks by its own priority (deno > node > quickjs > bun)
  among whatever is enabled and available. And _has_any_runtime was
  therefore answering about a list that yt-dlp never accepted.

  SNAT-0042's retry-without-cookies stays as a net rather than being
  reverted: it costs one extra probe only when a cookied fetch really does
  come back without video, and it is the only thing standing if YouTube
  withholds formats for some reason other than this one.

  Windows verified 2026-08-20 -- see the note below. macOS is still unverified for want of Mac hardware (SNAT-0025); it takes the same single-bundled-runtime branch Windows does, which is the branch the join never altered.
  Windows verification (2026-08-20). Artifact: snatch-windows from CI
  run 32378831477, commit 85b7bd9; `git diff 85b7bd9 HEAD -- snatch/
  scripts/` is empty, so the .exe is HEAD's code. Box: wintest
  192.168.0.102, Windows 10 19045, no deno/node/quickjs/bun on PATH.
  Bundled binaries lifted out of the running _MEIPASS: bin/qjs.exe
  2148722 bytes, bin/yt-dlp.exe 17798916. `qjs -e` self-test passes.

  Ran the bundled yt-dlp with the app's own flags (--ignore-config
  --remote-components ejs:github --ffmpeg-location <bundled>) against
  https://www.youtube.com/watch?v=oi2QgPH61JM, anonymous, no cookies:

    --js-runtimes quickjs:C:\...\bin\qjs.exe (the fix)
          -> "JS runtimes: quickjs-ng-0.16.1"   53 formats, 37 video
    --js-runtimes "quickjs:C:\...\qjs.exe,node" (the old comma form)
          -> "JS runtimes: none" + the deprecation warning
                                                53 formats, 37 video
    no --js-runtimes at all (control)
          -> "JS runtimes: none" + the same warning
                                                53 formats, 37 video

  Two things this settles and one it does not. It settles the risk the
  Windows branch was flagged for: a RUNTIME:PATH value whose path carries
  a drive colon parses correctly -- yt-dlp splits on the first colon, so
  `quickjs:C:\...` enables the runtime rather than reporting none. And it
  reproduces the comma defect on Windows, so the mechanism is not
  Linux-specific.

  What it does NOT show is a format difference. All three forms returned
  the same 53/37 for this video anonymously, so this box could not
  reproduce the audio-only symptom in either direction and the format
  half of the fix is unproven on Windows. The likely reason is
  --remote-components ejs:github, which lets yt-dlp fetch a solver
  instead of needing a local runtime; the original 4-format measurement
  was taken with cookies on, and no YouTube cookies were available here.

  Consequence for the record: on a Windows box with no other runtime the
  old and new code emit the byte-identical command, so this fix is a
  no-op there. The audio-only report from Windows is therefore still
  unexplained unless that machine had a second runtime on PATH -- worth
  asking the reporter.
  Follow-up (2026-08-20): the reporting machine has NO second runtime, so
  this item cannot be the cause of the Windows report.

  Asked whether wintest had node/deno/bun installed, since that is the
  only configuration in which the comma defect fires. It does not, on
  three independent checks: the registry PATH (HKLM Session Manager
  Environment + HKCU Environment) holds only OpenSSH, system32, Wbem,
  PowerShell v1.0 and dotnet, with the user half a single WindowsApps
  entry; none of node.exe / deno.exe / bun.exe / qjs.exe / quickjs.exe
  exists in any common install location (Program Files\nodejs, APPDATA\
  npm, nvm, .deno\bin, .bun\bin, chocolatey, scoop shims, WinGet Links);
  and no uninstall-registry entry matches node|deno|bun|quickjs. The SSH
  session's PATH equals the registry PATH, so the earlier `where` check
  was not a false negative from a thinner environment.

  wintest IS the reporting machine. Its install sits at
  C:\Users\aants\OneDrive\Desktop\Snatch\ -- snatch.exe dated 2026-08-19
  22:40, and history.json holding two downloads consistent with the symptom: 15:55 format "48x27 mhtml" -- a storyboard track, which nobody picks deliberately -- and 15:58 "audio only mp4", both for https://www.youtube.com/watch?v=OGaukFyC0Qw. Read that as strong circumstantial evidence, not as a record of the reported fetch: history.json logs completed DOWNLOADS only, never fetches, so a fetch that showed audio-only and was abandoned leaves no trace at all. For the same reason it does not contradict SNAT-0042's "same video (oi2QgPH61JM)" framing -- a fetch of that video on this box would be invisible here.

  That build and the fixed build are the same tool for this purpose.
  Extracted both _MEIPASS bin/ directories: identical yt-dlp
  (2026.08.18.122307 either side) and identical qjs.exe (SHA256 prefix
  55A1B69CD4FDB6B0 either side). With one runtime in the list the old
  join was a no-op, so the two builds also emit the same command. The
  only behavioural difference between them is SNAT-0042.

  The symptom does not reproduce. Same machine, same binaries, the app's
  own flags, against the reported URL:
    --js-runtimes quickjs:<bundled>  -> 182 formats, 38 video, 101 audio,
                                        4 storyboard
    no --js-runtimes at all          -> 181 formats, 37 video
  and the debug line reads "JS Challenge Providers: bun (unavailable),
  deno (unavailable), node (unavailable), quickjs".

  What this does NOT establish is what the user's session actually sent.
  No config.json exists beside their exe, and browser_var defaults to
  "none" -- but _save_config runs only on a clean window close or a theme
  change, and history.json was written twice while config.json never was,
  so that app was never closed cleanly. Its absence is therefore evidence
  of a kill, not evidence that no browser was selected. A cookie source
  picked in the dropdown that session would have left no trace. So
  SNAT-0042's account -- cookies causing YouTube to withhold video
  formats -- remains fully available for the Windows half and is the
  leading explanation; it is simply not yet demonstrated ON Windows, and
  it is a different video from the one that demonstrated it on Linux.

  Next step if it is worth closing: probe the reported URL on that box
  with --cookies-from-browser against whichever browser is installed, and
  compare the video-format count to the 38 above. Not run here because it
  reads the user's live browser cookie store.
  Method note (2026-08-20), reusable for any Windows-build verification.
  scripts/local-ci.sh cannot run the Windows job and CI only BUILDS the
  .exe, so nothing yet proved runtime behaviour on Windows. This is how
  it was done, in case it is wanted again.

  1. Get the artefact CI already built rather than building one:
     `gh run download <run-id> -n snatch-windows -D <dir>`. Prove it is
     the code under test with `git diff <run-sha> HEAD -- snatch/
     scripts/` -- empty means the .exe is HEAD.
  2. `scp` it to wintest (192.168.0.102, cmd.exe default shell). 145 MB
     moves in about 3 seconds over the LAN. Send PowerShell as a .ps1
     and run it with `powershell -NoProfile -ExecutionPolicy Bypass
     -File`; quoting a PS one-liner through cmd.exe is not worth it.
  3. To reach the bundled yt-dlp / qjs / ffmpeg WITHOUT driving the GUI:
     Start-Process the .exe, sleep ~12 s, copy `%TEMP%\_MEI*\bin\*` out,
     then Stop-Process. PyInstaller deletes the _MEI directory on exit,
     so the copy has to happen while it runs. The GUI does start over
     SSH -- tkinter builds its window in the non-interactive station
     without complaint -- which is what makes this work at all.
  4. Then drive the bundled yt-dlp directly with the app's own flags.
     `-v` prints `[debug] JS runtimes:` and `[debug] [youtube] [jsc] JS
     Challenge Providers:`, which is the fastest read on whether a
     runtime is live.

  Two traps. `rmdir /s /q` on the test directory FAILS silently while the
  app still holds snatch.exe -- kill the process, wait, then delete, and
  check afterwards rather than trusting the echo. And a frozen Windows
  build puts app_data_dir() next to the .exe, so config.json,
  history.json and cookies.txt sit in the same folder the user keeps the
  executable in; that is where to look for evidence of a real run.

  One finding worth carrying: `--remote-components ejs:github`, which
  _get_base_cmd always passes, lets yt-dlp fetch a challenge solver
  instead of needing a local runtime. The control run with NO
  --js-runtimes at all still returned 181 formats / 37 video. So "no JS
  runtime" does not reliably mean "no video formats", and a diagnosis
  that reasons from the runtime alone can reach the wrong answer. Treat
  that as an observation from one video on one day, not a rule.
  Cookie probe run 2026-09-02, with the user's approval. It closes the
  question this bullet left open, and disproves the answer it expected.

  wintest, fresh deploy of the HEAD artifact (CI run 33511414856, commit
  3fe5fc7; `git diff 3fe5fc7 HEAD -- snatch/ scripts/` empty), bundled
  binaries lifted from _MEIPASS per the method note, against the reported
  URL with the app's own flags:

    no cookies                        -> 188 formats, 37 video, 105 audio
    --cookies-from-browser chrome     -> ERROR "Failed to decrypt with
                                         DPAPI", non-zero, no JSON
    --cookies-from-browser edge       -> same

  So cookies do not yield an audio-only list on Windows; they yield
  nothing at all. SNAT-0042's account is therefore NOT the explanation for
  the Windows report, and this thread's remaining hypothesis is spent.
  SNAT-0042's fallback still stays -- it was demonstrated on Linux -- but
  it cannot reach the Windows failure, which is SNAT-0059.

  The probe's real yield is elsewhere. Reading yt-dlp's source rather than
  its output showed that a failed n challenge is a WARNING, exit 0, with
  the video formats simply absent -- and that the probe both suppresses
  warnings and reads stderr only on failure. That mechanism produces
  exactly the reported symptom and is intermittent, which is why nothing
  here ever reproduced it. Filed as SNAT-0058, with SNAT-0060 and
  SNAT-0061 for the two further defects the same reading exposed.

  Consequence for this bullet: it stays shipped and correct as a fix, and
  its Windows verification stands. What is now settled is that it never
  explained the report, and neither did SNAT-0042.
  **Layman:** Snatch was telling yt-dlp about its bundled helper program in a way yt-dlp could not read, so the helper was never used and YouTube quietly withheld all the picture qualities.
  Kind: fix.
  Source: in-session-2026-08-20.
  Lanes: downloader, packaging.

- ✅ [SNAT-0044] **No Python tooling config, so the project's own declared standards are enforced by nothing.**
  There is no pyproject.toml, ruff.toml, setup.cfg or mypy config anywhere
  in the tree. Three consequences, found by running the tools during the
  2026-08-31 whole-tree check-code pass.

  1. STANDARDS.md 10.1 declares "PEP 8 style with 100-char line limit
  (soft)". Nothing reads that. A bare `ruff check` uses its own default of
  88 and reports 79 violations; at the project's declared 100 it reports
  21. So the number a contributor sees depends entirely on how they
  invoked the tool, and the declared limit is a sentence in a document
  rather than a rule.

  2. `mypy` cannot analyse this project at all. It stops with
  `Duplicate module named "snatch" (also at "snatch.py")` and the note
  "errors prevented further checking" — the entry-point script and the
  package collide in module resolution. Zero mypy findings today is zero
  confidence, not a clean result. A `[tool.mypy]` section with an explicit
  `files` or `mypy_path` settles it.

  3. CI runs `python -m compileall` and nothing else on Python. That is
  what let SNAT-0041 ship a guaranteed NameError at startup: compileall
  proves each file parses and never imports the package, so a missing
  import is invisible to it. The cheapest possible guard is one line —
  `python -c "import snatch, snatch.app, snatch.tabs.search"` — and it
  would have caught that crash. See SNAT-0020 for the wider testing gap.

  Not urgent, but note that item 3 is a real defect class this project has
  already shipped once.
  Resolved (2026-09-02). Two of the three claims had gone stale and the
  third was wrong, so what shipped is not quite what this bullet asked
  for.

  Item 1 holds, with different numbers. pyproject.toml sets
  line-length = 100, so a bare `ruff check` now applies STANDARDS 10.1
  instead of its own 88. Re-measured today: 73 long lines at the default,
  17 at the declared limit -- the bullet said 79 and 21.

  Item 2 is no longer true. mypy 1.20.1 does not hit "Duplicate module
  named snatch"; `mypy .` analyses all 18 files. No files/mypy_path
  setting was needed. What was real is that tkinterdnd2 ships no py.typed
  and no stubs, which was every error mypy reported. With that silenced
  the run is "Success: no issues found in 18 source files", so a genuine
  type error now arrives in a report that is not already noisy.

  Item 3 was wrong, and this is the useful part. The bullet prescribes
  `python -c "import snatch, snatch.app, snatch.tabs.search"` and says it
  would have caught SNAT-0041. It would not: that fix ADDED an import for
  a name called inside a method, so the module imports cleanly and the
  NameError fires when the widget is built. Reproduced by deleting the
  import again -- compileall passed, the import check passed, and
  `ruff --select F821` reported the undefined name.

  So CI runs ruff F821,F811,F822,F823,E9, which is green today. Not the
  whole F family: F401 fires on the tkinterdnd2 re-exports and F841 on the
  Tk app object, both already adjudicated. The import check is kept for
  the class it does cover -- a missing module, a bad `from X import Y` --
  and lives in build-linux, because static-checks installs neither
  python3-tk nor the requirements and snatch.app imports tkinter at module
  level. The first gate run failed on exactly that.

  Deliberately NOT done: no project-wide ruff ignore list. 25 of the 57
  default findings are BLE001 and S110, which is SNAT-0045's whole
  subject, and silencing them here would close that item by configuration
  rather than by giving the app a logging path. The 10-file, 87-line
  import-order reformat ruff offers is also left for its own change.

  ruff pinned 0.16.4 and recorded in docs/building.md's pin table.
  **Layman:** Snatch writes down its own coding rules, but no tool is set up to check them, so nothing notices when they are broken.
  Kind: chore.
  Source: check-code-tree-2026-08-31.
  Lanes: ci, tooling.

- ✅ [SNAT-0045] **Nothing anywhere in the app records why something failed.**
  ruff S110 flags six `try/except: pass` blocks: app.py:161 (window icon),
  downloader.py:698 (closing the stdout pipe in a finally),
  downloader.py:777 and player.py:239,246 (process teardown and socket
  unlink on cancel/close), and tabs/download.py:392 (optional drag-and-drop
  registration).

  Each one is defensible in isolation — they are best-effort cleanup and
  optional-feature paths where there is genuinely no recovery action, and
  two of them are doing what CLAUDE.md mandates ("close subprocess pipes
  in finally blocks"). They were dismissed individually during the
  2026-08-31 check-code triage rather than suppressed.

  What they share is the real gap: the app imports no logging module
  anywhere, so "swallow it" is the only option available at those six
  sites. The rule's own suggestion — "consider logging the exception" —
  cannot be followed because there is nothing to log to.

  A module-level logger writing to app_data_dir(), off by default and
  enabled by an env var or a flag, would turn six silent swallows into six
  recorded ones without changing any behaviour a user sees. It would also
  give the yt-dlp subprocess failures somewhere to go.
  Resolved (2026-09-02): added snatch/logging_setup.py -- a package
  logger, off unless SNATCH_LOG is set, writing a size-capped snatch.log
  in app_data_dir() at 0o600. Wired from __main__.main() before the Tk
  root is built, so a startup failure is recorded too.

  All six try/except/pass sites now log instead of swallowing, as does the
  config-save OSError beside them, and every remaining broad handler that
  was discarding diagnostic detail: the yt-dlp download and format
  failures the bullet named, cookie extraction (whose print() reached
  nobody in a windowed build), thumbnail decode, mpv teardown and IPC, the
  system-player handoff, ffprobe, search, and all four version/self-update
  handlers.

  Measured: ruff on snatch/ went from 56 findings to 32 -- exactly the 18
  BLE001 and 6 S110 removed, none introduced. Both rules stop firing once
  a handler logs the exception, so they close by being fixed rather than
  by the pyproject.toml suppression that comment refused. 12 new tests in
  tests/test_logging_setup.py cover off-by-default, the level parsing, the
  0o600 mode, idempotence and an unwritable directory; suite is 47 green.

  Enable mechanism is the env var alone, confirmed with the user -- no
  config key and no settings-UI toggle. Documented in README (how to get
  a log to attach to an issue) and CLAUDE.md Quick Reference. STANDARDS.md
  was deliberately NOT given a new rule: ruff already fires on any fresh
  bare swallow, which is a mechanical guard rather than prose.
  **Layman:** When something goes wrong quietly, Snatch has no record of it, so a problem that does not show a message leaves no trace at all.
  Kind: enhancement.
  Source: check-code-tree-2026-08-31.
  Lanes: diagnostics.

- ✅ [SNAT-0046] **Every theme class carries a NAME attribute that nothing reads.**
  vulture flags `NAME` as unused on all seven theme classes
  (theme.py:8, 35, 62, 89, 116, 143, 170). Verified during the 2026-08-31
  check-code triage: nothing in the tree reads `.NAME`, and STANDARDS.md
  3.1's table of required theme attributes does not list it.

  The name a theme is actually known by is the key in the THEMES dict at
  theme.py:196. app.py:185 builds the combobox from `list(THEMES.keys())`
  and app.py:233 passes that string back to `set_theme`, which looks it up
  in the same dict. So each theme's name is stored twice and only one copy
  is ever consulted.

  Left unfixed rather than deleted because there are two valid
  resolutions and choosing between them is a design call, not an edit.
  Either drop the seven attributes, or make the registry and the combobox
  read `.NAME` so a theme owns its own display name and the dict key
  becomes an internal id. The second is the better shape if a theme should
  ever display differently from its key; the first is correct if it should
  not.
  Resolved (2026-09-03). The seven NAME attributes are deleted. The
  bullet left this open because it is a design call rather than an edit;
  the user chose deletion over making the registry read them. The THEMES
  dict key stays the single place a theme's name lives, which is where the
  combobox and set_theme already read it from.

  The other option -- a theme owning a display name distinct from its
  internal id -- is the right shape only if the two would ever differ, and
  today every key equals its NAME exactly. Reopen this if a theme ever
  wants a label the code should not use as a key.

  STANDARDS.md 3.1's table of required theme attributes never listed NAME,
  so no documentation change was owed. Confirmed: STANDARDS.md has no
  occurrence of the string at all.

  Verified by running. vulture reported NAME on all seven classes before
  and reports none now. Every theme was then applied in the real app under
  Xvfb through _change_theme, which destroys and rebuilds every widget:
  all seven load and set their own background (Dark #1a1a2e through
  Solarized #002b36), and an unknown name still falls back to DarkTheme.
  Suite 103 green.
  **Layman:** Each colour scheme stores its own name twice, and the app only ever uses one of the two copies.
  Kind: refactor.
  Source: check-code-tree-2026-08-31.
  Lanes: ui.

- ✅ [SNAT-0047] **The three build jobs share a pip cache with pull-request runs.**
  zizmor reports cache-poisoning, three occurrences, against the `on:`
  block. All three build jobs pass `cache: "pip"` to actions/setup-python
  (ci.yml:62, 112, 147), and the workflow triggers on pull_request as well
  as on push and on v* tags.

  The shape zizmor is describing: a pull-request run populates the pip
  cache, and a later tag-triggered run — the one that produces the
  artifacts attached to a GitHub Release — restores from it. The release
  build would then be assembled partly from wheels a PR put there.

  Not in SNAT-0035's scope: that bullet enumerates exactly three issues
  from the 2026-08-20 zizmor run (unpinned-uses, excessive-permissions,
  artipacked) and this is a fourth, surfaced by the 2026-08-31 pass.

  No evidence it has been exploited, and the exposure is smaller than it
  reads: this repo has no PR history from outside contributors. The
  cheapest fix is to skip the cache on tag builds —
  `cache: ${{ startsWith(github.ref, 'refs/tags/v') && '' || 'pip' }}` or
  an explicit condition — which costs the release build one dependency
  download and nothing else. Worth doing alongside SNAT-0035 rather than
  separately, since both edit the same five job definitions.
  Resolved (2026-09-02). All three build jobs now pass
  `cache: ${{ !startsWith(github.ref, 'refs/tags/v') && 'pip' || '' }}`,
  so a tag build -- the run whose artifacts are attached to the Release --
  does no caching and cannot restore wheels a pull-request run put there.

  Not done alongside SNAT-0035 as this bullet suggested. That one is a
  deliberate deferral (the 13 actions/* mutable tags), and this is a
  three-line edit that does not depend on it.

  The first attempt was WRONG and shipped nothing: written as
  `startsWith(...) && '' || 'pip'`, which always evaluates to 'pip'.
  GitHub's `A && B || C` is a ternary only while B is truthy, and '' is
  not. zizmor's unsound-ternary audit caught it. The comment in ci.yml now
  carries that reasoning, because the broken form is the one that reads
  naturally.

  Verified by executing the real workflow under act with both refs, not by
  reading the action's docs. refs/heads/main: the log carries "Cache
  restored from key" and two "Cache Size" lines. refs/tags/v9.9.9: no
  cache restore or save at all.

  zizmor still reports cache-poisoning three times. Its audit fires on a
  `cache:` key present alongside a publishing trigger and does not
  evaluate the expression, so the count does not move however the value is
  computed. Logged in .ants_review_falsepos.jsonl as mitigated-but-not-
  visible-to-the-tool, with the act evidence and a note to re-check if the
  expression is edited.

  yamllint and actionlint clean.
  **Layman:** Builds reuse downloaded packages from a shared store that outside contributions can also write to.
  Kind: security.
  Source: check-code-tree-2026-08-31.
  Lanes: ci, supply-chain.

- ✅ [SNAT-0048] **Blocking work still runs on the GUI thread, and a Tk variable is still read from a worker.**
  STANDARDS.md 4.1 rule 1 ("All blocking operations run in daemon
  threads") and rule 2 ("Never modify GUI from a thread") are both
  unconditional, and three lanes of the 2026-08-31 sweep found breaches
  independently. Two of the four are fixed; these two are not.

  1. player.py:171-205 `_mpv_command` opens a socket, sendall's and
  recv's with settimeout(0.5), and every caller runs it on the MAIN GUI
  thread: `_update_player_state` (:290), `_on_volume_change` (:261),
  `_on_seek_release` (:270), `_toggle_play_pause` (:224).
  `_on_volume_change` is a Scale `command` callback, so it fires once per
  drag increment, each a full connect/round-trip/close. Against a wedged
  mpv the UI freezes 0.5 s per event, and the poller does two round-trips
  every 500 ms. Fix: hold one persistent socket, or move `_mpv_command`
  onto a worker and marshal results back with root.after(0, ...) as 4.2
  prescribes.

  2. downloader.py:223 calls `_extract_browser_cookies()` inside
  `_fetch_formats_thread`, and that method does
  `self.cookies_file_var.set(result)` at downloader.py:109 -- a Tk
  variable WRITE from a daemon thread. Fix: return the path and set the
  var inside root.after(0, ...).

  Also filed here because it is the same class: search.py:318 reads
  `self.search_duration_var.get()` inside `_search_thread`. Depending on
  the _tkinter build that takes the Tcl lock or raises RuntimeError. Fix:
  read it in `_perform_search` on the main thread and pass it as a third
  args= element, as `search_target` and `count` already are.

  Not done in the 2026-09-01 fix pass, which was scoped to CRITICAL and
  HIGH. These are the MEDIUM tail of the same contract.
  Resolved (2026-09-02).

  Correcting this bullet before recording the fix. It said
  _fetch_formats_thread calls _extract_browser_cookies, whose
  cookies_file_var.set() is then a write from a worker. It does not:
  _extract_browser_cookies has one caller, a button handler in
  download.py, and that runs on the main thread. What the workers really
  shared was _get_cookie_args, which read cookies_file_var and
  browser_var itself and is called from all three of them -- so the read
  went wherever the call did.

  An AST sweep over every function handed to threading.Thread found four
  direct breaches. One was the search_duration_var read this bullet named.
  The other three it did not: subtitle_var, sponsorblock_var and
  speed_limit_var, all read inside _download_thread.

  Fixes. _cookie_state() and _download_options() snapshot on the main
  thread and are passed in; _get_cookie_args takes the snapshot as a
  required argument, so a new worker cannot fall back to reading the
  variables by omitting it.

  _mpv_command_async runs one round-trip on a worker and calls back
  through root.after(0, ...). _mpv_set_property, the seek handler and the
  poller all use it. The poller was split: _update_player_state starts the
  worker, _apply_player_state updates the bar and schedules the next poll,
  so only one is ever in flight and a reply already in transit cannot
  restart the loop after _stop_player.

  Volume is debounced rather than threaded per event. It is a Scale
  `command` callback firing once per drag increment, so the send is
  deferred 120 ms and any pending one replaced -- fewer round-trips and
  fewer threads than making each one async.

  Verified by running. Against live mpv: the caller now returns in 0.3 ms
  where it used to wait for the round-trip, a real read came back through
  the after(0) path (volume = 100.0), and an async write landed (volume =
  42.0). The real app launches clean under Xvfb.

  The regression test is structural rather than a list of today's four
  sites: it walks every threading.Thread target in the package and fails
  on any Tk access not marshalled through root.after. On the pre-fix tree
  it independently reports all four. Its blind spot -- a helper the worker
  calls, which is where _get_cookie_args hid -- is stated in the test.

  9 new tests in tests/test_thread_discipline.py, 7 failing pre-fix; suite
  97 green; ruff unchanged at 36 lines.
  **Layman:** Some buttons talk to the video player in a way that can freeze the window, and one search setting is read from the wrong place, which can crash on some systems.
  Kind: fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: threading.

- ✅ [SNAT-0049] **Search can start twice, and then claims to be searching forever.**
  search.py:223-226 `_start_search_anim` does not cancel an in-flight
  animation, and `_perform_search` has no re-entrancy guard -- the Search
  button (:47) and <Return> (:34, :43) all call it unconditionally.

  Two clicks start two `after` chains. `_tick_search_anim` (:233) stores
  its id into the same attribute, so `_stop_search_anim` can cancel only
  one of them. The survivor rewrites `search_status_var` every 400 ms
  forever, overwriting the "N results" line at :359, so the UI reads
  "Searching....." indefinitely after the search has finished.

  The same missing guard starts a second 120-second yt-dlp subprocess per
  click, and opens a window in which `self.search_results` (set from the
  thread at :331) and the tree contents (set at :355) come from DIFFERENT
  searches -- so a click downloads a different video from the one
  highlighted. That last consequence is the reason this is not merely
  cosmetic.

  Fix: call `self._stop_search_anim()` as the first line of
  `_start_search_anim`, and gate `_perform_search` on an `is_searching`
  flag that the display and error callbacks clear. The equivalent guard
  for downloads landed on 2026-09-01; this one did not.

  Related open question the lane could not settle: search.py:331 sets
  search_results from the thread while app.py:251 clears it on a theme
  switch, so a theme change during an in-flight search may leave the tree
  populated with search_results empty, and every row then reports "Select
  a search result first".
  Resolved (2026-09-02). _start_search_anim now cancels any chain already
  running before starting one, so the status label can no longer be left
  cycling by an uncancellable loop. _perform_search is gated on
  self.is_searching -- the same flag shape start_download uses -- set
  before the worker starts and cleared by both _display_search_results and
  _search_error, which are the only two ways the worker ends.

  The stale-pairing consequence is closed at its source rather than by the
  guard alone: _search_thread no longer assigns self.search_results. That
  now happens inside _display_search_results, on the main thread and in the
  same call as the tree rows, so _change_theme cannot clear the list
  between the two. This settles the open question the lane left about a
  theme switch during an in-flight search.

  Verified by running: tests/test_search_reentrancy.py, six tests, all six
  FAIL against the pre-fix source and pass after. Full suite 53 green.
  Ruff over snatch/ and tests/ is unchanged at 36 lines before and after,
  so the change introduced no new finding.
  **Layman:** Clicking Search twice leaves the box saying "Searching..." for good, runs two searches at once, and can download a different video from the one you picked.
  Kind: fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: ui, search.

- ✅ [SNAT-0050] **Parsers assume shapes that yt-dlp and ffprobe do not guarantee.**
  search.py:311-332 makes two shape assumptions about
  `yt-dlp -J --flat-playlist` that the tool does not guarantee.
  `data.get("entries", [])` returns None rather than [] when a playlist
  has no listable children, because yt-dlp emits JSON null there, and
  `for entry in entries` then raises TypeError. Individual elements are
  also null for deleted, private or region-blocked videos, so
  `entry.get(...)` raises AttributeError. Inside the thread that lands in
  the catch-all at :336 and shows a bare exception string; in
  `_display_search_results` (:344, main thread, no try) it is an
  unhandled Tk traceback with the tree half-populated. Fix:
  `entries = data.get("entries") or []` then filter on isinstance dict.

  media_info.py:112 runs ffprobe with `capture_output=True` and no output
  cap. A file with thousands of streams or chapters sends unbounded stdout
  into memory and then into a tk.Text.

  Open question the lane could not settle without running it: for a
  channel path (`https://www.youtube.com/@x/videos`) does
  `-J --flat-playlist` return videos directly, or a nested tab-playlist
  whose entries are themselves playlists? search.py:311 assumes flat. If
  it is nested, the results table shows tab names rather than videos.

  Also: downloader.py:288 reads a thumbnail response with no byte cap.
  The URL comes from remote JSON (:272) and the 10 s timeout at :287
  bounds latency, not size. STANDARDS.md 6.3 requires capping network
  buffers.
  Resolved (2026-09-02). Every parse site now reads
  `[e for e in (data.get(KEY) or []) if isinstance(e, dict)]`, so a null
  list and a null element both collapse to "skip it".

  Scope was widened past the one site this bullet named. downloader.py has
  the same expression twice -- the playlist `entries` and the `formats`
  list -- and _show_playlist runs on the main thread with no try, exactly
  the shape that made the search one worse than a caught error. Fixing one
  copy and leaving the others is how this class survives a fix pass.

  The open question is settled by running it, not by reasoning. Both
  channel forms this app builds -- /@handle/videos and
  /@handle/search?query= -- return flat `_type: url` video entries, never a
  nested tab playlist, so the one-level walk is right for every target it
  is given. Recorded as a comment beside the assumption.

  Two unbounded reads capped. The thumbnail read takes
  MAX_THUMBNAIL_BYTES + 1 and rejects the overflow, so an oversized
  response is detected rather than silently truncated into a corrupt image.

  Stated plainly rather than overclaimed: the ffprobe cap is on what
  reaches the tk.Text (MAX_MEDIA_INFO_CHARS), not on the subprocess. Its
  output is still read whole into memory, bounded by the 30 s timeout. A
  true byte cap needs Popen with a manual read, and reading one pipe while
  the other fills can deadlock, so it was not worth the machinery for
  output whose realistic worst case is a few MB.

  Verified by running: the old expressions raise TypeError on a null list
  and AttributeError on a null element, demonstrated directly. The changed
  parse was then driven against live yt-dlp for both a ytsearch target and
  a channel URL -- 3 rows each, results and tree in step. 10 new tests in
  tests/test_parser_shapes.py, 5 of which fail on the pre-fix tree; suite
  89 green; ruff unchanged at 36 lines.
  **Layman:** Some kinds of playlist or video make Snatch fail with a raw error instead of a clear message.
  Kind: fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: parsing.

- ✅ [SNAT-0051] **The config loader crashes the app on four corrupt shapes it does not catch.**
  STANDARDS.md 7.3 promises "Graceful fallback: Returns {} on
  missing/corrupt config". app.py:123-129 catches only FileNotFoundError
  and json.JSONDecodeError, so four shapes escape and crash startup:
  valid JSON that is not an object (AttributeError on `saved_config.get`
  at app.py:47), UnicodeDecodeError, and PermissionError /
  IsADirectoryError.

  A fifth is type confusion rather than a parse failure: `last_tab`
  (app.py:108-109) goes straight into `0 <= last_tab < ...`, so
  `"last_tab": "2"` raises TypeError, and `window_geometry` (app.py:101)
  goes straight to `self.root.geometry(...)`, so a malformed value raises
  TclError.

  The identical defect in history.json was fixed on 2026-09-01 -- widen
  to `except (OSError, ValueError)` and validate the shape before use.
  This is the same fix in the other file; it was left because it is
  MEDIUM where the history one was HIGH (history.json is written far more
  often, so it is the one likely to be found truncated). The atomic write
  half IS already done here: app.py:148 now goes through
  utils.write_private_json.

  Related, same file: app.py:101's saved geometry is `WxH+X+Y`, not
  `WxH` as STANDARDS.md 7.1 describes, so a geometry saved on a monitor
  that is no longer attached reopens the window off-screen. And
  theme.py:215-219 falls back to DarkTheme for an unknown theme name
  while theme_var keeps the bogus string, which _save_config then writes
  back -- so a typo'd theme name is persisted forever while the app
  silently runs Dark.
  Resolved (2026-09-02). _load_config now widens to `except (OSError,
  ValueError)` and checks the parsed value is a dict before returning it,
  which is the shape _load_history took on 2026-09-01. It logs what it
  rejected rather than discarding it silently. last_tab is guarded with
  isinstance before the range comparison. The theme name is validated
  against THEMES at load, so an unknown one is corrected once instead of
  being persisted forever while the app ran Dark.

  The saved geometry goes through a new _sanitize_geometry: anything Tk
  would reject falls back to the default, and a `+X+Y` origin past the
  current screen is dropped while the size is kept -- a window saved on a
  monitor that is no longer attached now reopens where it can be reached.
  An edge-anchored `-X-Y` origin is left alone; that edge always exists.

  Correcting this bullet: it said STANDARDS.md 7.1 describes the value as
  `WxH`. 7.1 currently reads "Whatever root.geometry() returns -- WxH+X+Y,
  so position too", so that claim was already stale when read. No
  standards edit was needed.

  Verified by running. Against the pre-fix source, a list config raised
  AttributeError, `"last_tab": "2"` raised TypeError and a garbage
  geometry raised _tkinter.TclError -- each out of __init__, so no window
  appeared. All three, plus a bare number, a truncated file, a bogus theme
  name and an off-screen geometry, now launch the real app under Xvfb and
  stay up. 26 new tests in tests/test_config_resilience.py; suite 79 green;
  ruff unchanged at 36 lines before and after.
  **Layman:** A damaged settings file can stop Snatch opening, and the only fix is deleting a file you cannot see is the cause.
  Kind: fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: config.

- ✅ [SNAT-0052] **The mpv socket lands in a shared /tmp with a predictable name.**
  CLAUDE.md's mandatory rules say "Validate directory ownership for
  security-sensitive paths (mpv socket)" without qualification.
  player.py:100-102 validates only the XDG_RUNTIME_DIR branch: the
  fallback it jumps to is never checked at all, and the socket is then
  placed at `snatch-mpv-{os.getpid()}` -- fully predictable.

  On a Linux box with no XDG_RUNTIME_DIR (non-systemd, an su session, a
  container) that is /tmp: shared, world-writable, sticky. mpv's IPC
  accepts every input command including loadfile and run, so whoever can
  connect owns the process's command surface. Whether they can depends on
  the inherited umask, which this code does not control. Secondary: the
  check tests st_uid but not mode, so a self-owned 0777 runtime dir
  passes.

  Fix: `tempfile.mkdtemp(prefix="snatch-")`, which is 0700 by
  construction, put the socket inside it, and shutil.rmtree it in
  _stop_player. That also removes the predictable name. The same edit
  fixes player.py:103-104, where an unguarded os.unlink -- the sibling
  copy at :243-247 IS guarded -- raises an uncaught PermissionError out
  of _play_in_mpv if the path is squatted in a sticky /tmp, producing a
  traceback and no player.

  Raw severity from the lane was HIGH; calibrated to MEDIUM for the
  2026-09-01 pass because it requires a hostile local user on a shared
  machine, which is outside this app's derived threat model. Kept
  visible: it is a mandatory rule stated unconditionally and the fix is
  small. Note the project has no SECURITY.md and no written threat model,
  so that calibration was derived rather than read -- see SNAT-0054.

  Same file, lower: player.py:129 puts the cookie file path in mpv's
  argv, readable from /proc/<pid>/cmdline by any local user, against
  STANDARDS.md 5.2. A comma anywhere in that path also silently breaks
  mpv's option parsing.
  Resolved (2026-09-02). The socket now lives inside its own
  tempfile.mkdtemp directory: 0700 by construction and unpredictably
  named, so neither the ownership question nor the mode question the old
  check got wrong can arise. _stop_player shutil.rmtree's it with
  ignore_errors, which also removes the unguarded os.unlink that raised
  PermissionError out of _play_in_mpv on a squatted path.

  The comma hazard is fixed by --ytdl-raw-options-append, which takes one
  key=value pair where the plain option is a comma-separated list -- a
  comma in the cookie path silently corrupted the parse and dropped the
  cookies with no error.

  NOT fixed, and deliberately: the cookie path still appears in mpv's
  argv and so in /proc/<pid>/cmdline. Moving it into an --include config
  file would take it out of argv, but the path is not the secret -- the
  cookies are, and the file is 0600. Any local user can already guess
  that path from app_data_dir(), so the indirection buys nothing for the
  machinery it adds. Recorded here rather than left as a silent decision.

  Verified by running, with real mpv on this machine. With XDG_RUNTIME_DIR
  set: /run/user/1000/snatch-mpv-o8racxn9, mode 0o700, socket created, mpv
  started and embedded, whole directory gone after _stop_player. With it
  unset -- the non-systemd / su / container case the old ownership check
  never reached -- the directory lands in /tmp and is still 0o700, where
  the old path was /tmp/snatch-mpv-<pid> with the socket's mode left to
  the umask.

  6 new tests in tests/test_mpv_socket.py, all 6 failing pre-fix; suite
  103 green; ruff unchanged at 36 lines.
  **Layman:** On a computer shared with other people, another user could in principle send commands to Snatch's video player.
  Kind: security.
  Source: review-code-sweep-2026-08-31.
  Lanes: security.

- ✅ [SNAT-0053] **Install advice, exception handling and constants have drifted apart across modules.**
  Three related classes from the 2026-08-31 sweep, none individually
  worth its own item.

  DIVERGED INSTALL ADVICE. media_info.py:122-127 branches two ways --
  Windows, else "sudo apt install ffmpeg". player.py:14-36
  `_no_player_message()` branches THREE ways and its docstring records
  why: "The advice here used to be 'sudo apt install mpv' on every
  platform, which is wrong on Windows and macOS." That fix was never
  applied to the ffmpeg copy, so a macOS user with no ffmpeg is told to
  run apt, and so is every openSUSE, Fedora and Arch user -- on a project
  whose own primary machine is openSUSE. Fix: hoist a shared
  `_install_hint(tool)` into platform_utils and have both call it.

  BROAD EXCEPT. version.py:70, :88, :110, :265 are four bare
  `except Exception:`, two of which discard the exception object
  entirely: :70 reports "yt-dlp not found" for a TimeoutExpired, a
  PermissionError or a corrupt binary alike, and :88 collapses every
  failure of the GitHub check into "Check failed".
  ~/.claude/standards/languages/python.md is explicit -- "Catch what you
  can name". This is the class of blindness that let both SNAT-0020 bugs
  ship through two releases. Same shape at player.py:204 and
  cookies.py:109.

  MAGIC NUMBERS. search.py:297 (timeout=120), :323-327 (240, 1200),
  media_info.py:112 (timeout=30), version.py:63 and :78 (timeout=10),
  utils.py:53 (timeout=300). CLAUDE.md and STANDARDS.md 6.4 both require
  named constants for timeouts and thresholds, and several of these
  modules already define some.

  Also: cookies.py:109-111 reports the whole Firefox extraction failure
  with `print()`, which in a packaged windowed build goes nowhere -- and
  the printed text carries the sqlite path, against STANDARDS.md 5.2. See
  SNAT-0045 for the underlying absence of any logging path.
  Resolved (2026-09-03), all three classes.

  DIVERGED INSTALL ADVICE. platform_utils.install_hint(tool) is one table,
  three platforms, three tools. Each value is the install step alone; the
  framing stays at the call site, which is what lets one table serve
  messages that read quite differently. Scope was wider than the bullet:
  it named the ffmpeg copy, and downloader.py had the same apt-only defect
  twice for the JS runtime. All four sites now share the table.

  BROAD EXCEPT. Seven handlers narrowed to what they can name. The two the
  bullet called out by consequence are the interesting ones. The yt-dlp
  probe now separates FileNotFoundError, TimeoutExpired and OSError, so a
  binary that is present but will not run -- wrong architecture, no exec
  bit, truncated download -- no longer reports "yt-dlp not found" and send
  the user hunting for a file that is right there. The GitHub check
  separates HTTPError, URLError/TimeoutError and ValueError, and calls a
  403 or 429 "Rate limited" rather than "Check failed": that is not a
  fault and it clears on its own. This project's own log carried that 403
  on 2026-09-02.

  One handler stays broad ON PURPOSE and now says so in a comment: the
  self-update at version.py. It wraps download, checksum, chmod, probe and
  replace, and every failure means the same thing -- do not install this
  file, keep the one we have, say why. Narrowing it would let an unnamed
  failure escape into a daemon thread with nothing reporting it and the
  temp file never cleaned up. It already reports the exception rather than
  discarding it, which is what made the other two misleading.

  MAGIC NUMBERS. Every bare timeout in snatch/ is now a named constant
  with a comment saying what it bounds -- twelve, where the bullet listed
  six. Naming half of them would have left exactly the inconsistency this
  item is about. Each value is unchanged, asserted against the old literal
  one by one.

  The cookies.py print() the bullet mentions was already replaced by a log
  call under SNAT-0045.

  Verified by running. install_hint returns the right advice on all three
  platforms with no apt on macOS or Windows and no Debian-only advice on
  Linux. The real version check ran against live GitHub: yt-dlp
  v2026.08.30.232658 read, API queried, "Up to date" -- so narrowing did
  not break the success path. The 403 branch is covered by unit test
  rather than live, because forcing a real rate limit means hammering the
  API. 32 new tests across two files, and 7 of the 11 error-path tests
  fail pre-fix; suite 135 green; ruff unchanged at 36 lines; app launches
  clean under Xvfb with an empty log.
  **Layman:** Snatch tells Mac and Linux users the wrong command to install a missing tool, and hides the reason when something fails.
  Kind: fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: consistency.

- ✅ [SNAT-0054] **There is no written threat model, so every security judgement is derived rather than read.**
  The project has no SECURITY.md, no threat-model section in README.md or
  STANDARDS.md, and no .semgrep.yml threat block. STANDARDS.md section 5
  states security RULES -- validate URLs, use --, no shell=True, 0o600,
  realpath, HTTPS-only -- but never says who the adversary is.

  This surfaced during the 2026-08-31 review sweep, where the severity
  calibration had to be performed against a model derived from what the
  app is rather than one the project had written down. That was stated in
  the report as a weaker basis than it should be. Two findings were
  calibrated DOWN on it -- the /tmp mpv socket (SNAT-0052) and the
  unvalidated binary-execution directory in platform_utils.py:162 -- and
  two calibrated UP, the self-update integrity gap and the AppImage
  runtime, both since fixed. If the derived model is wrong, those four
  moved the wrong way.

  The model that was derived, and which is the thing to confirm or
  replace: a single-user desktop GUI run by its owner on their own
  machine; no service, no multi-tenancy, no untrusted local users
  assumed. The adversaries that reach it in practice are the remote
  endpoints it fetches from (the yt-dlp nightly releases, the GitHub API,
  thumbnail CDNs, the AppImage runtime), and the content it was asked to
  fetch and parse. A hostile local user on a shared machine is real but
  secondary.

  Writing that down is maybe twenty lines, and it converts every future
  security judgement in this project from a guess into a lookup. It also
  gives review-code's threat-model calibration step something to read,
  which is the specific thing it went without.
  Resolved (2026-09-03). SECURITY.md exists at the repo root and carries
  the threat model, confirmed by the user rather than derived: a
  single-user desktop app run by its owner, where the real adversaries are
  the endpoints it fetches from and the content it is asked to handle, and
  a hostile local user is real but secondary. That is the model this
  bullet described, so the review's calibration of the four findings it
  names stands.

  The reporting half of SNAT-0037 is closed with it. GitHub private
  vulnerability reporting was OFF; it is now enabled and SECURITY.md points
  at it. The monitoring half -- dependabot, pip-audit -- stays open there.

  Through rule 14's gate, genre standard, three cold loops to the cap.
  Thirteen verified findings, all fixed; log in
  docs/security-md-review-log.md. Every one of the last loop's findings
  landed on text the run itself wrote, which the skill calls a violent cap:
  the document ships and gets no further gate as it stands.

  What that cost bought is worth recording. Loop 1 wrote that "Snatch
  itself does not parse the page or the media file", which is false --
  Pillow decodes remote thumbnail bytes in-process, and SNAT-0030 called
  that the one finding on the roadmap with a live attack path. Loop 2
  caught that and introduced two more: a Pillow disposition contradicting
  its own out-of-scope bullet, and a claim that nothing listens on the mpv
  IPC endpoint on Windows when --input-ipc-server is passed there
  unconditionally.

  The root cause was structural rather than careless: the boundary between
  a bundled dependency's defects and this project's had accumulated three
  copies across two loops, and any two could drift. It is now stated in
  one place, with the other sections pointing at it and saying they do not
  restate it.

  Filed rather than fixed: SNAT-0068, STANDARDS.md 5.4 still showing the
  mpv socket code SNAT-0052 replaced. A lane reasoned from it and reported
  this document as overstating a defence. Correcting 5.4 re-arms rule 14's
  gate on STANDARDS.md, so that edit and its gate belong together.
  **Layman:** Nobody has written down who Snatch is defending against, so each person deciding whether something is a security problem has to guess.
  Kind: doc.
  Source: review-code-sweep-2026-08-31.
  Lanes: security, docs.

- ✅ [SNAT-0055] **Eight places where STANDARDS.md or CLAUDE.md describe code that no longer works that way.**
  Each was verified against current source by a lane of the 2026-08-31
  sweep. Three sibling defects of the same class WERE fixed on
  2026-09-01 -- STANDARDS 4.1/4.2 (the lambda binding), 5.3 (the file
  permission pattern) and 12.2 (the --js-runtimes form) -- because each
  was actively teaching a shipped bug. These eight are stale rather than
  harmful, so they were deferred together rather than fixed piecemeal.

  In every case below the DOCUMENT is the wrong side, not the code.

  1. STANDARDS 5.1 quotes _is_valid_url without the empty-URL guard the
  real one carries at downloader.py:76-77.

  2. STANDARDS 8.2, 8.4 and 2.1, and CLAUDE.md's Quick Reference, all
  present HAS_MPV as the live mpv detection surface. It has ZERO readers
  tree-wide; find_mpv() (platform_utils.py:216) is the real gate and
  prefers the bundled copy, which player.py:82-85 explains. Found by two
  lanes independently. Either delete HAS_MPV or have something adopt it,
  then fix all four documents.

  3. Same paragraph: HAS_PIL is documented as living in
  snatch/__init__.py and actually lives at downloader.py:21.

  4. STANDARDS 12.3 states the cookie priority as cached file, then
  browser SQLite, then --cookies-from-browser. cookies.py:117-125 does
  the opposite -- a selected browser always wins -- and its comment says
  the inversion is deliberate. NOTE: the code half of this is a real bug
  and is filed separately as SNAT-0053's remediation-loop item; only the
  ordering is the document's fault.

  5. STANDARDS 7.1's persisted-settings table omits last_tab, which
  app.py:145 does persist, and calls window_geometry "Window size (WxH)"
  when root.geometry() returns WxH+X+Y.

  6. CLAUDE.md states "All subprocess calls need timeout" with no
  exception. downloader.py:637 and :701 are a download and its wait, and
  cannot carry a fixed one. The rule needs an explicit long-running
  carve-out or it is unfollowable as written.

  7. pyinstaller.spec:4 says it is invoked by .github/workflows/build.yml
  after that workflow downloads the binaries. No build.yml exists
  (ci.yml is the only workflow) and it is the build SCRIPTS, not the
  workflow, that call fetch-binaries.sh.

  8. scripts/local-ci.sh:59 labels its actionlint step "workflow syntax +
  action pinning". actionlint does not check pinning -- it passed clean
  on 14 mutable tags. zizmor is what catches those and the gate does not
  run it. SNAT-0035 already proposes adding zizmor to static-checks; the
  label should stop claiming coverage until it does.

  STANDARDS.md is a contract document, so a change of direction here runs
  CLAUDE.md rule 14's gate. Most of these are corrections of false claims
  and sit in its exemption; item 6 is a genuine rule change and item 2
  turns on a code decision first.
  Progress (2026-09-02): three of the eight are fixed, as collateral of
  SNAT-0056's review gate rather than by working this list.

  Item 1 (5.1 quoted without the empty-URL guard) is fixed. A lane made
  the case this list did not: re.match raises TypeError on None rather
  than rejecting it, so a validator re-derived from the snippet fails open
  into an exception instead of returning False.

  Item 4 (12.3's cookie priority) is fixed, and it was the largest single
  finding of that gate. Two lanes found it; the section now states the
  code's real order, verified by calling get_cookie_args -- a Firefox
  selection with a cached file present returns the browser flag.

  Item 5 is HALF fixed. The last_tab row is in 7.1's table. The
  window_geometry label still says "Window size (WxH)" where geometry()
  returns WxH+X+Y, and no lane raised it.

  Five remain: 2, 3, 5's label half, 6, 7 and 8.

  Worth recording about item 2: HAS_MPV having zero readers went unfound
  by all nine lanes across three loops, though every loop read 8.2. A
  cold read is good at contradiction and bad at absence -- nothing in the
  document points at the missing thing, so there is no passage to
  disbelieve. Items 7 and 8 are the same shape and should be expected to
  survive a review gate too; they need this list, not another lane.
  Resolved (2026-09-02): all eight are addressed. Three fell out of
  SNAT-0056's review gate; the other five were worked from this list
  afterwards, and that split is the useful part of the record.

  Items 1, 4 and 5's table half were found by cold lanes. Items 2, 3, 5's
  label half, 6, 7 and 8 were not, by any of the nine lanes across three
  loops -- and they are all the same shape. Each is an ABSENCE or a
  mis-attribution: a constant nothing reads, a symbol living in a
  different module, a label that understates, a rule with no carve-out, a
  citation to a file that was never created. A cold reader is good at two
  passages contradicting each other and poor at a claim with nothing
  behind it, because there is no second passage to disbelieve. A written
  list is the right instrument for that class, and running a review gate
  is not a substitute for one.

  What changed:

  2. STANDARDS 2.1, 8.2 and 8.4 and CLAUDE.md now say find_mpv() is the
  gate and that HAS_MPV is a legacy constant nothing reads. The code half
  -- delete it or adopt it -- is deliberately NOT done here; the documents
  are true either way, and they were teaching the wrong gate meanwhile.
  Verified: find_mpv() checks the bundled copy first, which is exactly
  what a shutil.which at import time misses.

  3. CLAUDE.md now names where each flag lives rather than implying both
  sit in __init__.py.

  5. The last_tab row landed during the gate. The label half is fixed
  here: root.geometry() returns WxH+X+Y, measured under Xvfb, so "Window
  size (WxH)" understated what is stored.

  6. The timeout rule now carries its carve-out. Every subprocess.run
  does have a timeout -- a first grep here said otherwise and was wrong,
  having missed one split across two lines. The real exception is the
  download: Popen plus an unbounded wait(), bounded by terminate/kill
  rather than by a duration.

  7. pyinstaller.spec cited .github/workflows/build.yml, which has never
  existed. It is invoked by the three build scripts, which fetch binaries
  first; ci.yml calls those scripts. SNAT-0001's own body cited a
  build-windows.yml that does not exist either, and was corrected with it.

  8. local-ci.sh's actionlint step no longer claims to check action
  pinning. It never did, and the gate does not run zizmor; the label now
  points at SNAT-0035 instead of implying coverage.
  **Layman:** The project's own rulebook is wrong in eight places, so anyone following it writes the wrong thing.
  Kind: doc-fix.
  Source: review-code-sweep-2026-08-31.
  Lanes: docs.

- ✅ [SNAT-0056] **STANDARDS.md 5.3 changed direction without the review gate rule 14 asks for.**
  On 2026-09-01, STANDARDS.md 5.3 was rewritten to prescribe
  utils.atomic_private_write / write_private_json in place of
  os.open(path, O_WRONLY|O_CREAT|O_TRUNC, 0o600). The old form does not
  deliver the guarantee the section states, so the correction is right
  (SNAT-0006 has the measurement).

  What did not happen is the gate. CLAUDE.md rule 14 covers a document
  that is built UNDER -- a standard qualifies -- and its trigger is
  "would someone conforming to this document now do something different?
  Name the line." Here the answer is yes and the line is nameable: a
  conformer writing a sensitive file now calls a helper rather than
  os.open. That is the gated branch, not the exemption.

  Two other STANDARDS edits in the same pass ARE exempt and are not in
  scope here: 4.2 and 12.2 both removed a contradiction in favour of a
  passage that already said the right thing and did not change, which is
  rule 14's Q2 being answered rather than a change of direction.

  The determination was recorded in the commit body of the pass, which is
  where rule 14 says to put it -- and a commit body is not where a future
  session looks, which is why it is also here.

  To close: run `review-contract STANDARDS.md --genre standard`, or
  decide on the record that the edit does not warrant it and say why.
  Either is a legitimate outcome; the current state -- gated branch,
  no gate, no visible record outside a commit message -- is not.
  Resolved (2026-09-02): the gate ran. Three cold loops, three lanes each,
  genre pinned standard. 27 verified findings, 27 fixed; cap reached at
  loop 3, which for a standard is the exit rather than a question.

  The Q3 this bullet predicted was real and was found on loop 1. 5.3
  stated the whole obligation for a sensitive file as "write it through
  atomic_private_write", when the guarantee for a file that already exists
  comes from PRIVATE_DATA_FILES driving a startup repair pass the section
  never mentioned. A conformer adding a fourth sensitive file was fully
  compliant as written and silently outside that pass. That is exactly the
  "cannot tell they have breached" shape, and it existed because the
  2026-09-01 rewrite changed direction without this review.

  What the bullet did not predict is how little of the run was about 5.3.
  Roughly 3 of the 27 findings landed inside the span that armed the gate;
  the rest were pre-existing defects elsewhere in a 577-line document that
  had never been reviewed. Rule 14 fires on a change of direction, and
  every lane reads the whole document, so this was a gate and an audit at
  once -- and the audit was where the value was.

  The largest single defect was not in 5.3 at all. 12.3 stated the cookie
  priority in exactly the reverse of the code: a selected browser wins for
  every browser, Firefox included, before the cached cookies.txt is
  considered. No lane in loops 1 or 2 read that section -- all six said so
  -- so a third loop bought coverage rather than repair. At 630 lines this
  document is large enough that two cold reads did not reach parts of it.

  A recurring theme worth carrying forward: the document repeatedly
  generalises to Windows what only holds on POSIX. Three separate findings
  were that shape, including a snippet that calls os.getuid on the build
  14 documents.

  Closes three of SNAT-0055's eight recorded items (1, 4, 5); five remain,
  and item 2 went unfound by all nine lanes.

  Loop log: docs/standards-review-log.md. The code-side defect the run
  surfaced but did not fix is SNAT-0063.
  **Layman:** A rule in the project's own standards was rewritten, and the independent check that is supposed to run on such a change did not.
  Kind: doc.
  Source: in-session-2026-09-01.
  Lanes: docs, process.

- ✅ [SNAT-0057] **The project has no specs directory, no decision records and no declared test root.**
  Found while running Phase 0 of write-code on 2026-09-01.
  invariant_check returned scanned_nothing:true with the hint
  "docs/specs does not exist", and there is no docs/decisions/ either.
  task_priors returned specs_count 0 and adrs_count 0 for the same
  reason -- so both verbs report an absence of contracts that is a fact
  about the layout rather than about the project.

  The consequence is not hypothetical. Several decisions taken during the
  2026-08-31 review pass now live ONLY in commit bodies: why the mpv
  named-pipe path was scoped out rather than implemented, why appimagetool
  was pinned to 1.9.1 rather than tracking continuous, why the Revert
  button lost its is_frozen() guard, and why the type2-runtime pin moved
  to an older dated tag than the continuous build it replaced. A commit
  body is searchable but nobody reads git log to find a contract.

  spec-format.md section 1 is explicit that most work needs no spec, and
  that is very likely true here -- this is not an argument for writing
  specs. It is an argument for having somewhere to put an ADR when a
  decision is genuinely load-bearing, which four of the above are.

  Cheapest useful version: create docs/decisions/ and write ADR-0001 for
  the supply-chain pinning policy, which is the decision most likely to be
  reopened by a future session that sees an old pin and "helpfully" bumps
  it.

  Separately, .ants/project.json was created on 2026-08-31 declaring
  source_roots, docs_dir, roadmap and changelog. test_roots and specs_dir
  were deliberately left undeclared: docs/specs does not exist, and the
  only test is a build-time smoke script under scripts/, which is not a
  test root. Every declared path must resolve or the write is rejected, so
  those two cannot be declared until they exist. Revisit alongside
  SNAT-0020.
  Resolved (2026-09-03) at the cheapest useful version this bullet named:
  docs/decisions/ exists and holds ADR-0001, the supply-chain pinning
  policy -- the decision the bullet called most likely to be reopened by a
  session that sees an old pin and helpfully bumps it.

  It went through CLAUDE.md rule 14's gate, genre adr, three cold loops to
  the cap. Fifteen verified findings, all fixed; log in
  docs/adr-0001-review-log.md. The gate was worth more than the document:
  it found a live code defect (SNAT-0067, a version-only yt-dlp bump builds
  green locally and ships the old binary) and two recorded gaps nothing was
  tracking (SNAT-0065, SNAT-0066).

  Correcting this bullet: test_roots was already declared in
  .ants/project.json by the time this was picked up, so only specs_dir
  remains undeclared -- correctly, since there is no docs/specs/ and the
  verb requires a path that resolves. Nothing to do there, and creating an
  empty directory to satisfy a verb would be the wrong reason.

  Still only in commit bodies, and deliberately not written up here: why
  the mpv named-pipe path was scoped out, and why the Revert button lost
  its is_frozen() guard. Neither is a supply-chain decision, so neither
  belonged in ADR-0001, and this bullet asked for somewhere to put an ADR
  rather than for every decision to get one. File a follow-up if either is
  reopened.

  Collateral fixed in the same run: scripts/fetch-binaries.sh's digest_for
  comment still said the mpv asset name is "resolved from the API at fetch
  time", which SNAT-0064 removed. All three lanes of loop 1 raised it.
  shellcheck clean.
  **Layman:** There is nowhere in this project to write down a design decision, so they only exist in commit messages and chat.
  Kind: doc.
  Source: in-session-2026-09-01.
  Lanes: docs, process.

- ✅ [SNAT-0058] **A failed JS challenge drops video formats with no sign to the user: the probe suppresses the warning and only reads stderr on failure.**
  Read out of yt-dlp's own source, 2026.08.19. When the n challenge
  cannot be solved the youtube extractor calls report_warning with "n
  challenge solving failed: Some formats may be missing" -- a WARNING.
  yt-dlp still exits 0 and still emits a payload; the video formats are
  simply absent from it.

  _probe_formats defeats that signal twice over. It passes --no-warnings,
  which suppresses the message, and _fetch_formats_thread inspects stderr
  only inside the `returncode != 0` branch, which a warning never enters.
  So a partial answer is byte-indistinguishable from a complete one and
  the user is shown whatever survived -- audio and storyboards.

  This is the first mechanism found that actually produces the reported
  Windows symptom, and it fits the evidence SNAT-0043 gathered: that
  user's history holds an "audio only mp4" and a "48x27 mhtml" storyboard
  for the reported URL, which is what a stripped format list offers. It
  also explains why the symptom does not reproduce -- the challenge
  succeeds today, so the full list comes back. It is intermittent by
  nature.

  The durable fix does not string-match yt-dlp's wording, which is what
  rots across updates. _has_video_format already exists: a non-playlist
  payload carrying no video format at all IS the signal, whatever yt-dlp
  calls it that release. Warn on that condition.
  Resolved (2026-09-02). _probe_formats no longer passes --no-warnings,
  so yt-dlp's account of a stripped answer survives, and
  _fetch_formats_thread now checks the observable after both cookie
  retries: a non-playlist payload carrying no video format at all adds a
  note to the status line.

  The trigger is the observable, never the wording. _no_video_note uses
  yt-dlp's text only to SHARPEN the sentence -- "the site's JavaScript
  challenge failed" when stderr says a solve failed, and an honest
  generic line otherwise, since a source may genuinely offer audio only.
  A reworded yt-dlp release costs the detail and not the warning.

  Collateral handled in the same change: with warnings no longer
  suppressed, the fatal branch's test for "n challenge solving failed"
  would have blamed a missing runtime for any unrelated failure that
  happened to carry the warning. A challenge failure exits 0, so it can
  never be why a run failed; that branch now tests only for a missing
  runtime.

  Verified with stubbed probe results: a challenge warning is explained,
  a quiet audio-only answer still warns without blaming, and a healthy
  fetch stays silent. A live yt-dlp run confirmed stdout still parses as
  JSON with warnings on stderr.
  **Layman:** When YouTube's puzzle-solving step fails, only the sound tracks come back and Snatch says nothing is wrong — so the user sees an audio-only list and no explanation.
  Kind: fix.
  Source: in-session-2026-09-02.
  Lanes: downloader.

- ✅ [SNAT-0059] **The retry-without-cookies fallback cannot fire on a cookied probe that exits non-zero.**
  SNAT-0042's fallback sits AFTER the `returncode != 0` guard in
  _fetch_formats_thread, so it only runs when the cookied probe succeeded
  and came back without video. A cookied probe that fails outright skips
  it and dead-ends in the generic error dialog.

  That is not hypothetical: it is the failure Windows actually produces
  (see the App-Bound Encryption bullet). Measured on wintest 2026-09-02
  with the bundled yt-dlp -- --cookies-from-browser chrome and edge both
  abort with "Failed to decrypt with DPAPI", non-zero, empty stdout, no
  JSON. The same fetch with no cookies returns the full list.

  Fix: when cookie arguments were used and the probe exits non-zero,
  retry once without them before reporting anything. Keyed on the exit
  code and on whether cookies were passed -- no message matching, so it
  survives yt-dlp rewording its errors.
  Resolved (2026-09-02). _fetch_formats_thread retries once without
  cookies when the cookied probe exits non-zero, before any error is
  reported. Keyed on the exit code and on whether cookies were sent -- no
  message matching, so no rewording of yt-dlp's errors can stop it.

  One further gap closed to make the fix actually deliver: _download_thread
  built its cookie arguments fresh, so a fetch could recover and the
  download that followed would rebuild the same failing arguments and die
  -- worse than not offering the source, because the format list looks
  healthy first. _get_cookie_args now drops a cookie source this session
  has proved unreadable. It is keyed on the arguments themselves rather
  than a flag, so choosing a different browser is tried afresh with no
  reset step.

  Verified with stubbed probe results: the hard failure recovers, is
  reported, raises no dialog, and the proven-bad source is absent from
  the next command while a different browser is retried.
  **Layman:** Snatch knows to try again without your browser cookies when they cause trouble — but only if the first try half-worked. If it fails outright, the safety net never opens.
  Kind: fix.
  Source: in-session-2026-09-02.
  Lanes: downloader.

- ✅ [SNAT-0060] **The age-restriction branch matches a string yt-dlp no longer emits, so it is unreachable.**
  _fetch_formats_thread tests stderr for "Sign in to confirm your age".
  That phrase does not occur anywhere in yt-dlp 2026.08.19 -- grepped the
  installed package including the whole youtube extractor. The extractor
  now relays whatever the site said via `Youtube said: {message}`, so the
  text is server-supplied and not a constant yt-dlp owns.

  Everything behind that test -- the cookie refresh, both tailored
  dialogs -- is therefore dead code, and an age-gated video falls to the
  generic error instead.

  This is the clearest instance of the general problem: Snatch classifies
  yt-dlp failures by matching human-readable prose, and that prose is not
  an interface. Whatever replaces this branch should key on something
  observable rather than on wording.
  Resolved (2026-09-02). The dead branch is gone. Nothing replaced it as
  a string test, because yt-dlp relays whatever the site said and there is
  no stable phrase to match.

  The generic error path now carries the useful half, gated on what the
  app itself knows: the fetch failed and no cookie source was configured.
  That covers age gates, sign-in walls and bot checks alike and cannot
  rot on a rewording. Where cookies WERE tried it stays quiet rather than
  suggesting what already failed.

  _extract_browser_cookies keeps its other caller, the Refresh Cookies
  button, so nothing was orphaned.

  Verified with stubbed probe results: a failure with no cookie source
  carries the suggestion, and a failure after cookies were tried does
  not.
  **Layman:** Snatch watches for a specific YouTube error message to offer cookie help. yt-dlp stopped using that wording, so that help can never appear.
  Kind: fix.
  Source: in-session-2026-09-02.
  Lanes: downloader.

- ✅ [SNAT-0061] **On Windows the browser dropdown offers Chromium browsers whose cookies yt-dlp cannot decrypt.**
  Chrome's App-Bound Encryption puts Chromium cookie stores out of
  yt-dlp's reach on Windows (yt-dlp issue 10927). Measured on wintest
  2026-09-02 against the reported URL: chrome and edge both fail with
  "Failed to decrypt with DPAPI" and return nothing at all.

  yt-dlp's cookies.py groups brave, chrome, chromium, edge, opera,
  vivaldi and whale as Chromium-based; firefox and safari take other
  paths, and firefox is unaffected on Windows. So the dropdown currently
  offers Windows users several choices that cannot succeed.

  Deliberately NOT fixed by hard-coding a per-platform blocklist: this is
  yt-dlp's limitation to lift, and a blocklist would outlive it silently.
  The durable half is the graceful fallback in the sibling bullet. A hint
  naming the browser when that fallback fires is the useful addition.
  Resolved (2026-09-02). No blocklist, as the bullet asked -- the dropdown
  still offers every browser, because this is yt-dlp's limitation to lift
  and a blocklist here would outlive the fix silently.

  What landed is the wording. CHROMIUM_BROWSERS carries yt-dlp's own
  grouping, and _cookie_failure_note names the browser and says Firefox is
  unaffected when the failure happens on Windows with a Chromium browser
  selected. It decides nothing: the recovery it reports was keyed on the
  exit code, so an unrecognised browser still recovers and still gets a
  note, just a generic one.

  Verified both wordings by forcing the platform check.
  **Layman:** On Windows, picking Chrome or Edge for cookies simply cannot work — Chrome locks them in a way yt-dlp can't open — yet Snatch still offers both.
  Kind: fix.
  Source: in-session-2026-09-02.
  Lanes: downloader, ui.

- ✅ [SNAT-0062] **A published build must bundle the newest yt-dlp, so the app asks the user for nothing on first launch.**
  User request. The update machinery was already correct: the app offers an
  update only when the latest nightly is NEWER than the copy in use. What
  was wrong was its input -- YTDLP_VERSION was pinned by hand with a comment
  saying to bump it when playback started failing, so a release cut today
  shipped whatever tag was last remembered. Measured at the time of this
  change: the pin was 2026.08.18.122307 against a latest of
  2026.08.30.232658, twelve days behind. A user downloading that build was
  prompted to update immediately, which is precisely the ask this item
  removes.

  scripts/update-ytdlp-pin.sh re-resolves the pin to the newest nightly and
  rewrites both scripts/fetch-binaries.sh and the versions table in
  docs/building.md, so the two cannot drift into disagreeing about what a
  build ships. --check reports without writing and exits non-zero when the
  pin is behind, so the condition is testable before publishing.

  The pin is kept rather than floated. It records exactly what a given build
  shipped, which is what makes a build reproducible and what allows a bad
  nightly to be identified afterwards; what changed is that publishing
  re-resolves it instead of trusting recall. The stale comment above the pin
  was rewritten in the same change, since it prescribed the old policy.

  Scope: the bundled binary only. requirements.txt tracks stable yt-dlp
  deliberately and is not imported as a library -- docs/building.md already
  carries that note, and moving one pin because the other moved is the
  mistake it exists to prevent.

  Verified: bumped 2026.08.18.122307 -> 2026.08.30.232658, re-run reports
  nothing to do, the fetched binary reports the new version, and a probe
  with the app's own flags returns the same 188 formats / 37 video with no
  warnings.
  **Layman:** Every release now ships the newest downloader, so the app does not immediately ask you to download an update the moment you install it.
  Kind: chore.
  Source: user-request-2026-09-02.
  Lanes: packaging.

- ✅ [SNAT-0063] **The permission test's fixture cannot grow with the list it tests.**
  scripts/verify_permissions.py builds its fixture with
  zip(PRIVATE_DATA_FILES, (0o664, 0o644, 0o664)) -- a hardcoded
  three-element tuple of modes paired against a registry meant to grow.
  zip stops at the shorter side, so adding a fourth private file creates
  three fixture files while the assertion below still compares against the
  full PRIVATE_DATA_FILES.

  CI runs this script, so the pipeline goes red -- but on an assertion
  about a file the fixture never created, which reads as "the permission
  pass is broken" when the pass is fine and the test is short. That is the
  expensive kind of failure: it points at the wrong subsystem.

  Found by the third lane of the STANDARDS.md review gate, in a script
  written the same morning. It surfaced as a documentation question --
  5.3 said a new sensitive file must be registered in two places, and this
  fixture is a third -- so the doc was corrected to name all three. This
  bullet is the code half, deliberately not fixed inside a documentation
  review.

  The fix is to derive the mode rather than index it: give every fixture
  file the same loose mode, or map name to mode and assert the map covers
  PRIVATE_DATA_FILES. That removes the silent truncation and the third
  registration point with it, which would let 5.3 go back to naming two.
  Resolved (2026-09-02). The fixture is derived from PRIVATE_DATA_FILES
  instead of zipped against a fixed tuple of modes: every file gets one
  LOOSE_MODE constant. The bullet offered that or a name-to-mode map, and
  this is the one that also removes the third registration point.

  The measured modes were 0664, 0644 and 0664. One loose mode exercises
  the same path, because what is under test is that anything other than
  0o600 is tightened, not which loose mode it started from. Recorded in
  the comment so the fidelity that was dropped is visible.

  The stale "expected all three tightened" message went with it.

  Verified by running, with a fourth entry added to PRIVATE_DATA_FILES and
  then reverted. Old script: AssertionError "expected all three tightened,
  got ['config.json', 'history.json', 'cookies.txt']" -- red, naming the
  permission pass, which was fine. Fixed script: OK.

  Still owed, deliberately not done here: STANDARDS.md 5.3's closing
  paragraph describes this fixture as pairing PRIVATE_DATA_FILES with a
  fixed tuple of loose modes, and says a new name must be added here too.
  Both are now false. Editing 5.3 re-arms CLAUDE.md rule 14's cold-read
  gate, so it is batched with the other STANDARDS edits this run produces
  and gated once rather than three times.
  **Layman:** A safety check quietly stops covering a new private file, and the build then fails in a way that points at the wrong thing.
  Kind: test.
  Source: review-contract-standards-2026-09-02.
  Lanes: testing, security.

- ✅ [SNAT-0068] **STANDARDS 5.4 still shows the mpv socket code SNAT-0052 replaced.**
  Collateral from SNAT-0052, found by a cold lane during the SECURITY.md
  gate two items later.

  SNAT-0052 moved the mpv IPC socket into a tempfile.mkdtemp directory --
  0700 by construction, unpredictably named -- and removed the old
  arrangement, which put a predictable snatch-mpv-<pid> directly in
  XDG_RUNTIME_DIR with an ownership check whose fallback branch was never
  checked at all.

  STANDARDS.md 5.4 still documents that old arrangement, code block and
  all, including the `if is_windows() or not os.path.isdir(runtime_dir)
  or os.stat(runtime_dir).st_uid != os.getuid():` line. It does not
  mention the private directory.

  Why this matters more than a stale snippet: a conformer reading 5.4
  today writes the pattern SNAT-0052 removed for being insecure, and
  believes they are following the standard. A reviewing lane did exactly
  that -- it reasoned from 5.4 and reported SECURITY.md as overstating a
  defence, when the defence is real and it is 5.4 that is out of date.

  Fix: rewrite 5.4 to describe the mkdtemp directory, the reason (a
  tag-predictable socket in a shared /tmp is reachable, and mpv's IPC
  accepts every input command), and the shutil.rmtree teardown.

  Note this re-arms CLAUDE.md rule 14's cold-read gate on STANDARDS.md --
  a conformer would write different code afterwards -- so the edit and its
  gate belong together rather than being slipped in.
  Resolved (2026-09-25): 5.4 rewritten for the mkdtemp directory,
  the rmtree teardown and the Windows named-pipe case. review-contract
  ran three cold loops (log rows 4-6 in docs/standards-review-log.md):
  nine verified, nine fixed, calm cap. The run also surfaced SNAT-0073,
  SNAT-0074 and SNAT-0075.
  **Layman:** The written rule for where the video player's control channel goes describes the old, less safe arrangement that has already been changed.
  Kind: doc-fix.
  Source: review-contract-security-md-2026-09-03.

- ✅ [SNAT-0069] **The download queue runs strictly one item at a time.**
  Split out of SNAT-0039, whose correctness half -- queued items ignoring
  your saved format preference -- shipped on 2026-08-20. That half is
  described in the v1.0.2 release notes; this is the remainder, and it is
  carried here so the closed half can be recorded as closed.

  _download_complete advances queue_index and starts the next item, one at
  a time. For a queue of ten on a connection one download does not
  saturate -- most connections, since YouTube throttles per stream -- two
  or three at once would finish the batch materially faster. This is the
  real throughput lever for this app, and more promising than fragment
  concurrency (SNAT-0040, measured and inconclusive).

  The work is not the parallelism. self.download_process is a single
  handle, and _reset_ui, cancel_download and the 150 ms progress throttle
  all assume exactly one active download; SNAT-0048 has since moved the
  option snapshot off the worker, which helps but does not change that
  assumption. Unpicking it is the item.

  Cap the concurrency and keep the cap small. Unbounded parallel downloads
  is a good way to be rate-limited by the site.

  Related: SNAT-0023 persists the queue across restarts.
  Shipped (2026-10-30), to docs/specs/SNAT-0069-parallel-queue.md. An
  "At once" menu, 1 to 3, default 1. Each download is now a DownloadJob,
  so the single process handle and url_var hand-off are gone. Above 1,
  filenames gain the video id, since yt-dlp's lock does not stop two
  same-titled videos writing one file; a speed limit or cookies file
  forces one at a time. Real runs on Linux, on a private display: at 2,
  three files finished with at most two running; at 1, one at a time with
  plain names; Cancel ended two live yt-dlp processes in 0.02 s, none
  left. Those two were still at Starting, not mid-transfer.
  Not measured: any speed gain, which is why the default is 1. Not run:
  a real queue on Windows or macOS (CI's self-test only proves the build
  starts).
  **Layman:** Queued videos download one after another, so a long queue takes longer than it needs to.
  Kind: perf.
  Source: split-from-SNAT-0039-2026-09-03.

- ✅ [SNAT-0071] **Search results show no upload date, and the Resolution column is always blank.**
  One root cause, so one item. Asked for by the user on 2026-09-03, who
  noticed the blank Resolution column and wanted to know how old each
  result is.

  MEASURED 2026-09-03, not inferred. The search uses
  `-J --flat-playlist`, and on that path yt-dlp returns the KEYS and sets
  them to null:

    timestamp / upload_date / release_timestamp -> None
    height / resolution / width                 -> None

  True for a ytsearch keyword query AND for a channel listing
  (/@handle/videos), so this is not a quirk of one target. The existing
  comment in search.py already records the resolution half as a known
  cost of the fast path; the date half is the same cost and was not
  written down.

  A FULL extraction does carry both -- upload_date '20260901',
  timestamp, height 2160, resolution '3840x2160' -- at a measured 4.1 s
  and 652 KB for ONE video. That is the price, per row. The flat path was
  chosen deliberately: search.py's comment records 3.3 s / 23 KB with it
  against ~40 s / 11.5 MB without, on a 20-result search, and calls out
  that the slow path made the UI look hung.

  So this is a design choice, not a bug, and the item is to make the
  choice rather than to "fix the blank column".

  Options, cheapest first:

  1. ENRICH LAZILY, ON SELECTION. Fetch full metadata for the one row
     the user clicks and fill its cells then. One 4 s call, off the GUI
     thread, only for rows someone actually looks at. Cheap and it never
     makes a search slower. The columns stay blank until clicked, which
     has to look deliberate rather than broken.

  2. ENRICH THE VISIBLE PAGE IN THE BACKGROUND. After results appear,
     walk the rows on a worker and fill each in as it arrives. The list
     is usable immediately and completes over a few seconds. More moving
     parts: it needs a cap on concurrency, it must stop when a new search
     starts, and it writes to the tree from a worker -- so it must go
     through root.after per STANDARDS 4.1, and the SNAT-0049 guard is
     what it has to cooperate with.

  3. DROP THE RESOLUTION COLUMN. It has never shown a value. A column
     that is always empty is worse than no column, and the width it takes
     is width the Title column wants. Worth considering even alongside
     option 1 or 2, since a per-row resolution before download is of
     limited use -- the format list on the Download tab is where the real
     answer lives.

  Do not reach for a fourth option of dropping --flat-playlist wholesale.
  The measurement above is exactly why it is there.

  Note the date is more valuable than the resolution: it changes which
  result a person clicks, and SNAT-0072 (recency filtering) is the same
  need from the other direction.
  Resolved (2026-09-25): per the user's choice, option 1 plus option 3.
  Clicking a video row fetches its upload date off the GUI thread
  (DATE_FETCH_TIMEOUT_SEC 60) into a new Uploaded column; playlists are
  skipped, and a generation counter drops an answer that arrives after a
  newer search. The never-filled Resolution column is removed. Tests
  cover formatting and the stale-answer guard; checked in the real window
  (Spring filled 2019-04-04).
  **Layman:** The results list does not say how old a video is, and the Resolution column is empty for every row.
  Kind: feature.
  Source: user-request-2026-09-03.

- ✅ [SNAT-0072] **Search cannot be limited to recent videos.**
  Asked for by the user on 2026-09-03: "we should be able to search and
  say only videos within the last 2 weeks for example".

  The cheap answer is server-side and needs no date data at all, which
  makes this independent of the missing-date half of the columns item.

  MEASURED 2026-09-03: yt-dlp accepts a YouTube results URL carrying
  YouTube's own search-filter parameter --
  `https://www.youtube.com/results?search_query=<q>&sp=<code>` -- and
  returns entries from it through the same `-J --flat-playlist` path the
  search already uses. So a recency filter can be a different URL rather
  than a post-fetch filter, costing nothing extra and returning a full
  page of matching results instead of a page filtered down to a handful.

  What still needs establishing before building: the `sp=` codes
  themselves. They are opaque base64 protobuf, YouTube publishes no
  spec, and the buckets are YouTube's (last hour / today / this week /
  this month / this year) rather than arbitrary -- so "last 2 weeks"
  specifically may not be expressible. Verify each code returns what it
  claims before wiring a control to it; the URL form working is proven,
  the individual codes are not.

  If the codes prove unusable, the fallback is client-side filtering on
  upload_date, which requires the enrichment the columns item describes
  and is therefore much more expensive. Prefer the URL route.

  Shape of the UI, matching what is already there: the filter row has
  Category, Duration, Sort and Results. An "Uploaded" combobox beside
  Duration, defaulting to Any, is the consistent place. Note it composes
  awkwardly with the existing channel-search branch, which builds
  /@handle/search?query= rather than a results URL -- decide whether the
  filter applies there too or is disabled when a channel is named.

  Related: SNAT-0071 covers showing the date once it is known.
  Progress (2026-09-25): the sp= codes are verified. Each was run as a
  results URL through `-J --flat-playlist`, and the top results were
  then fully extracted to read their upload date:
    last hour  EgIIAQ%3D%3D  -> 3 of 3 uploaded 34-40 minutes earlier
    today      EgIIAg%3D%3D  -> 3 of 3 dated today
    this week  EgIIAw%3D%3D  -> 4 of 4 within the last 6 days
    this month EgIIBA%3D%3D  -> 4 of 4 within the last 16 days
    this year  EgIIBQ%3D%3D  -> 3 of 3 within the year
  So the URL route works for YouTube's five buckets. "Last 2 weeks" is not
  one of them.
  Resolved (2026-09-25): an Uploaded combobox (Any / Last hour / Today /
  This week / This month / This year) builds a results URL with sp=
  encoded from YouTube's bucket number and the sort. A channel search
  refuses a set filter with a message, since /@handle/search takes no
  sp=. Tests pin the verified codes; checked in the real window: "This
  week" + "blender" returned recent videos, top one dated 2026-09-19.
  **Layman:** There is no way to ask for only videos published in, say, the last two weeks.
  Kind: feature.
  Source: user-request-2026-09-03.

- ✅ [SNAT-0073] **On Windows, settings, history and cookies are never saved: the private-write helper calls os.fchmod.**
  Found by a cold lane on the STANDARDS.md gate, loop 5, and confirmed
  on the Windows test machine.

  utils.atomic_private_write calls os.fchmod(fd, 0o600) unguarded.
  os.fchmod gained Windows support only in Python 3.13, and every CI
  build job pins 3.12. Run on Windows under the official 3.12.10
  embeddable build: hasattr(os, 'fchmod') is False and the call raises
  AttributeError.

  Every private write goes through that helper: config.json
  (_save_config), history.json (_save_history) and cookies.txt
  (Firefox extraction). The first two catch OSError only, so the
  AttributeError escapes -- settings and history never save on Windows,
  and _save_config runs from _on_close. Shipped in v1.1.0 (29bddd6).

  Fix: call os.fchmod only where it exists. mkstemp already creates the
  file owner-only on POSIX, and Windows mode bits are not the access
  mechanism (STANDARDS 14). Regression test: the helper writes with
  os.fchmod removed.
  Resolved (2026-09-25): os.fchmod is called only where it exists.
  tests/test_private_write.py removes os.fchmod and writes through the
  helper -- red before the fix with the same AttributeError Windows
  raised, green after; a POSIX case keeps the 0o600 check. Full suite
  green. Verified on the Windows test machine under Python 3.12.10:
  write and overwrite both succeed, no temp file left behind.
  **Layman:** On Windows the app cannot save its settings or download history, because it uses a file-permission call Windows' Python does not have.
  Kind: fix.
  Source: review-contract-standards-md-2026-09-25.

- ✅ [SNAT-0074] **The thumbnail fetch and the update check follow an HTTPS-to-HTTP redirect.**
  Raised by a cold lane on the STANDARDS.md gate (loop 5, open
  question) and confirmed by reading the code.

  STANDARDS 5.2 requires app-side fetches to go through
  version._open_https, which checks the requested URL and
  resp.geturl(): urllib follows redirects and permits an https -> http
  downgrade, so a prefix check alone asserts what was asked for rather
  than what arrived.

  Two call sites bypass it: the thumbnail fetch in
  downloader.py (a startswith("https://") check, then a bare urlopen)
  and the GitHub release check in version.py. Fix: route both through
  _open_https; both already handle the ValueError it raises. Regression
  test: nothing in snatch/ but _open_https calls urlopen.
  Resolved (2026-09-25): the thumbnail fetch and the release check now
  call version._open_https; both already handled its ValueError.
  tests/test_https_only.py asserts no function in snatch/ but
  _open_https calls urlopen (red before, naming both sites) and that a
  response landing on http:// is refused and closed. The version-check
  test's fake response gained the geturl() a real one has.
  **Layman:** Two of the app's downloads would quietly accept being redirected off a secure connection.
  Kind: security.
  Source: review-contract-standards-md-2026-09-25.

- ✅ [SNAT-0075] **The in-app player uses cookies.txt even when a browser is selected.**
  Found by a cold lane on the STANDARDS.md gate, loop 6.

  STANDARDS 12.3 gives one cookie order, which cookies.get_cookie_args
  implements: a selected browser wins, and cookies.txt is used only
  when the browser is "none". _play_in_mpv ignored it and passed
  cookies_file_var to mpv whenever that named a file. A "refresh
  cookies" sets cookies_file_var while a browser is selected, so
  playback then used that snapshot while every download used the
  browser's live cookies.

  Fix: build the player's option from get_cookie_args, mapped to mpv's
  --ytdl-raw-options-append=<key>=<value> form.
  Resolved (2026-09-25): _play_in_mpv builds its cookie option from
  get_cookie_args, mapped to --ytdl-raw-options-append=<key>=<value>.
  New test in tests/test_mpv_socket.py: red before (cookies.txt passed
  with Firefox selected), green after; the comma-path test still holds.
  Confirmed against the real mpv with a stub yt-dlp that records its
  argv: it received --cookies-from-browser firefox.
  **Layman:** Playing a video could use an old saved copy of your login cookies instead of the browser you picked.
  Kind: fix.
  Source: review-contract-standards-md-2026-09-25.

- ✅ [SNAT-0076] **Audio-only formats show "None" in the FPS column.**
  Seen in the 2026-09-25 screenshot of the Download tab
  (docs/screenshots/snatch-download.png): every audio-only row's FPS cell
  reads "None", the Python repr of a missing value, rather than being
  blank. Size shows "Unknown" for some video rows the same way. Render a
  missing value as empty (or a dash) consistently.
  Resolved (2026-09-25): fmt.get("fps") or "" -- yt-dlp sends fps:null for
  audio, which a .get() default does not catch. Checked in the real
  window on Big Buck Bunny's format list: audio rows' FPS cells blank.
  Size's "Unknown" is a deliberate word from format_filesize and was left.
  No dedicated test: the parse lives inside the fetch thread.
  **Layman:** The format list prints the word None where an audio stream simply has no frame rate.
  Kind: ux.
  Source: in-session-2026-09-25.

- ✅ [SNAT-0077] **Playlist rows in search results show "?" for channel, duration and views.**
  Seen in the 2026-09-25 screenshot of a channel search
  (docs/screenshots/snatch-search.png): rows that are playlists
  ("Blender Open Movies", "Live Streams") carry "?" in Channel, Duration
  and Views. The flat search returns no such fields for a playlist.
  Either label the row as a playlist or leave the cells blank; "?" reads
  as a fault. Related to SNAT-0071, which concerns the same flat-search
  fields for videos.
  Resolved (2026-09-25): a YoutubeTab row shows "Playlist" in Duration
  and blanks elsewhere. Checked in the real window.
  **Layman:** When a search returns a playlist, three of its columns just show question marks.
  Kind: ux.
  Source: in-session-2026-09-25.

- ✅ [SNAT-0084] **Show a copyright and not-affiliated disclaimer in the app and README.**
  The text is `DISCLAIMER` in `snatch/app.py`, shown along the bottom
  of the main window, and the README's Disclaimer section. It matches
  the wording the project website and trailers use, so change all of
  them together.
  On release: message the ants-projects-hub-website mailbox with the
  version that ships this. The wording was used unchanged.
  **Layman:** Snatch now reminds you to download only what you have the right to, and says it is not tied to YouTube, Google or yt-dlp.
  Kind: feature.
  Source: user-request-2026-10-16 (relayed by ants-projects-hub-website).

- ✅ [SNAT-0085] **The Download button is cut off when the window is at or near its minimum size.**
  Seen 2026-10-30 in headless screenshots. At the minimum window size
  (1000x750) the Download tab shows nothing below Available Formats: no
  queue, progress bar, speed menus, Download or Cancel buttons. At
  1000x950 the Download button is still clipped. The version before the
  disclaimer (6bc9d03~1) already clipped everything below Quick Select at
  1000x750, so the disclaimer worsened this and did not cause it.
  Shipped (2026-10-30): rows 4 to 6 are packed from the bottom and
  listed before the format list, so the list shrinks when the window is
  short; the playlist list is packed before the format list, or it would
  have been squeezed out instead. Screenshots on a private display: at
  1200x900, the default, every control shows, with and without a
  playlist. At 1000x750 all the buttons show but the lists collapse;
  SNAT-0086 holds that remainder and the choice it needs.
  Not driven: the layout was checked by eye, no test covers it.
  **Layman:** On a small screen or a short window, the bottom of the Download tab, including the Download button, can be hidden.
  Kind: fix.
  Source: in-session-2026-10-30.

- ✅ [SNAT-0086] **At the minimum window height the format and playlist lists have no room.**
  Measured 2026-10-30 on a private display: the Download tab's window
  needs 1009 px tall for everything at full size, and about 707 px of that
  is rows that cannot shrink. The window minimum is 750 px, which leaves
  the list about 43 px, so it collapses. Quick Select and the Download
  button stay visible since SNAT-0085.

  Needs a choice, and it is the user's:
  - raise the minimum height to about 850 px; simple, but the window
    then does not fit a 768 px laptop screen;
  - make the tab scroll on a short window; fits every screen, more code,
    and the mouse wheel must be tested on three platforms;
  - compact the fixed rows (preview, queue); keeps one screen, changes
    how the tab looks.
  Only the Download tab was measured.
  Shipped (2026-10-30): the user chose scrolling. ScrollableFrame
  (widgets.py) holds the Download tab. Lists shrink to about 170 px of
  frame first; below that a scrollbar appears, measured from the rows so
  fonts on any platform count. Driven on a private display on Linux: at
  1000x750 a scrollbar shows and the bottom row is reachable; at 1200x900
  and 1200x1200 none shows; the wheel scrolls the page, not over a list;
  all of it holds with a playlist and after a theme switch.
  Not checked: the wheel on Windows and macOS (delta code unexercised),
  and Tab-key focus does not scroll a hidden control into view. No
  automated test; CI's suite drives no GUI.
  **Layman:** In the smallest window Snatch allows, you cannot see the list of formats or playlist videos until you make the window taller.
  Kind: fix.
  Source: split-from-SNAT-0085-2026-10-30.

- ✅ [SNAT-0087] **The Linux AppImage cannot run yt-dlp on a distro with a newer OpenSSL.**
  Seen 2026-10-30 on openSUSE Tumbleweed (Python 3.13) running the
  published v1.3.0 and v1.2.0 AppImages: --selftest fails with "bundled
  yt-dlp did not run". PyInstaller's bootloader points LD_LIBRARY_PATH at
  the bundle, children inherit it, and the bundled yt-dlp is a zipapp run
  by the system python3, which then loads the bundle's libcrypto:
  "version OPENSSL_3.3.0 not found". With that variable unset the same
  binary prints its version. CI cannot see this: it builds and tests on
  Ubuntu 22.04, whose libraries match the bundle's.
  Shipped (2026-10-30): restore_child_library_path() at the top of
  main(). A CI-built AppImage run on Tumbleweed: --selftest passes, and
  a real fetch through the packaged app found 47 formats.
  **Layman:** On newer Linux systems the downloaded Snatch could not fetch or download anything, because its own libraries got in the way of the tool that does the work.
  Kind: fix.
  Source: in-session-2026-10-30.

- ✅ [SNAT-0088] **The AppImage cannot verify HTTPS on a distro that keeps certificates elsewhere.**
  Seen 2026-10-30 on openSUSE Tumbleweed running a CI-built AppImage,
  with SNATCH_LOG on: CERTIFICATE_VERIFY_FAILED on the thumbnail fetch and
  the version check. The bundled OpenSSL looks where Ubuntu keeps them
  (/usr/lib/ssl), absent here; this system's are at /etc/ssl/ca-bundle.pem.
  It fails closed, so nothing insecure happened. yt-dlp is unaffected: it
  runs under the system's python3.
  Shipped (2026-10-30): use_system_ca_bundle() at the top of main(). A
  CI-built AppImage run on Tumbleweed: no CERTIFICATE_VERIFY_FAILED in
  the log, and the update check found the latest nightly. macOS's path
  not exercised.
  **Layman:** On some Linux systems Snatch showed no thumbnails and "No connection" on the update button, because it looked for security certificates in the wrong folder.
  Kind: fix.
  Source: in-session-2026-10-30.

- ✅ [SNAT-0133] **New look, step 1: a Settings window and the "One step at a time" layout.**
  The user decided on 2026-12-23 to build all three mocked-up layouts and
  let people choose between them in Settings. Mockups, on this PC only:
  .hearth/mockups/main-window/a-one-step-at-a-time.html and
  .hearth/mockups/settings-and-search/ (1-settings, 2-search-one-step).
  Separate the page building from the download, search and history logic
  first, so the three layouts share one set of behaviour and tests.
  Rebuild the window on a layout change the way _change_theme does.
  Save the choice in config.json; an unknown value falls back to this one.
  Offer the Layout choice in Settings only once a second layout exists.
  Built in 0d1653a and aa8d106. "One step at a time" is now the default window. The old window is not removed: Settings offers it as Classic (SNAT-0134).

  User, 2026-12-23: delete the old window later (SNAT-0140).

  User, 2026-12-23: release it now, as 1.6.0.
  **Layman:** A simpler main window that asks one plain question, with rarely used options moved into Settings.
  Kind: implement.
  Source: user-2026-12-23.
  Lanes: ui.

- ✅ [SNAT-0134] **New look, step 2: the "Side by side" layout.**
  Follows step 1. Adds the Layout choice to Settings.
  Mockups: .hearth/mockups/main-window/b-side-by-side.html and
  .hearth/mockups/settings-and-search/3-search-side-by-side.html.
  **Layman:** A second layout that keeps the download list always in view, chosen in Settings.
  Kind: implement.
  Source: user-2026-12-23.
  Lanes: ui.

- ✅ [SNAT-0135] **New look, step 3: the "One box, one list" layout.**
  Follows step 2. One field takes a link or a YouTube search; the queue
  and the history show as one list whose rows fill as they download.
  Mockups: .hearth/mockups/main-window/c-one-list.html and
  .hearth/mockups/settings-and-search/4-search-one-list.html.
  **Layman:** A third layout with one box for links and searches, and one list for everything.
  Kind: implement.
  Source: user-2026-12-23.
  Lanes: ui.

- ✅ [SNAT-0136] **"Best Video+Audio" downloads a small file on YouTube, not the best one.**
  Released, 1.5.1 included. The button passes yt-dlp's "best", which only
  considers files that already hold both picture and sound. Measured
  2026-12-23 on Big Buck Bunny (aqz-KE-bpKQ): "best" picks format 18 at
  640x360, where "bestvideo*+bestaudio/best" picks 401+258 at 3840x2160.
  Same selector: Download on the Search page, and the queue when no format
  was ever chosen (_preferred_format_spec).
  Fixed in 8c9b6db.
  **Layman:** The "Best" button, Download on the Search tab and a new queue all fetched a small 360p copy on YouTube; they should fetch the best the site has.
  Kind: fix.
  Source: in-session-2026-12-23.
  Lanes: downloads.

- ✅ [SNAT-0137] **Formats whose codecs a site does not name are thrown away.**
  yt-dlp says "none" for a stream that is not there and leaves the codec
  out when it does not know it. _parse_format_rows read both as "none" and
  dropped the row as a storyboard. Seen 2026-12-23 on
  archive.org/details/BigBuckBunny_124: three formats, none shown. A direct
  .mp4 link was filed as "video only". In 1.5.1 too.
  **Layman:** On some sites, such as the Internet Archive, Snatch said it found no formats although the video was there.
  Kind: fix.
  Source: in-session-2026-12-23.
  Lanes: downloads.

- ✅ [SNAT-0138] **A failed download says only "Download failed".**
  yt-dlp's last ERROR line holds the reason and reaches the log only. Show it
  in the message box, in the queue summary and on the row in the "One box, one
  list" layout. Never show an error about cookies: it can name the path of the
  browser's cookie store.
  **Layman:** When a download stops, Snatch now says why, for example that the video is no longer available or the disk is full.
  Kind: fix.
  Source: in-session-2026-12-23.
  Lanes: downloads.

- ✅ [SNAT-0139] **The preview player shows nothing when a browser is selected for sign-in.**
  With browser cookies YouTube makes yt-dlp solve a JavaScript challenge. The
  download command named the runtimes (--js-runtimes) and the player did not,
  so mpv exited and the panel went back to "No video loaded". The player now
  passes them in an options file, shows "Loading…" while it waits, and says so
  when a video cannot be played.
  **Layman:** Pressing Play on a search result now plays it when Snatch uses your browser sign-in.
  Kind: fix.
  Source: user-2026-12-23.
  Lanes: player.

- 💭 [SNAT-0140] **Delete the Classic window.**
  User, 2026-12-23: later. It stays in Settings, under Layout, in 1.6.0.
  **Layman:** Remove the old window once nobody misses it, so there is one less window to keep working.
  Kind: refactor.
  Source: user-2026-12-23.
  Lanes: ui.

- ✅ [SNAT-0141] **Show a picture for each playlist in the search results.**
  YouTube's search rows name no picture for a playlist. Its own page does, at
  about 3 s each, so those are fetched after the videos' pictures.
  **Layman:** Playlists in the search results now show a picture, like the videos do.
  Kind: enhancement.
  Source: user-2026-12-23.
  Lanes: search.

- ✅ [SNAT-0142] **A slow-starting video went black or crashed the player.**
  Seen by the user on 2026-12-23 at 10:07 on "Be the Batman Trailer", with
  Firefox cookies. Not reproduced in 23 plays of it and its neighbours: with
  and without a display, beside a date lookup, and through the whole window on
  a busy PC. The player threw the reason away. It now shows it and logs it
  (SNATCH_LOG=1), so the next failure names itself.
  Cause, found 2026-12-23 in the player's log: with Vulkan, mpv 0.42
  rebuilds its drawing surface in a loop until the first picture arrives,
  and each rebuild keeps files open. Started from the menu, Snatch may open
  1024 files (524288 from a terminal, which hid it from the first 23
  plays), so a slow start ran out: black, or a crash shown as "No video
  loaded". A higher limit does not help: the picture stayed black there
  too. Linux now draws with OpenGL. A crash is reported as a failure, and
  the log names each step. Proof: video d9wCk00u4EU on the real graphics
  card under the 1024 limit, black before (1024 files), playing after (64).
  **Layman:** Search results could stay black, or stop with "No video loaded", when Snatch was started from the menu.
  Kind: investigate.
  Source: user-2026-12-23.
  Lanes: player.

- ✅ [SNAT-0143] **Turn the log on from Settings.**
  The log needs SNATCH_LOG=1 before Snatch starts, which nobody starting it
  from the menu can do. Settings already says where the log is. Asked for by
  the user after SNAT-0142: "Maybe we should add logging to show what is
  happening at every step."
  **Layman:** A switch in Settings that records what Snatch does, so a problem can be looked at afterwards.
  Kind: enhancement.
  Source: user-2026-12-23.
  Lanes: settings, logging.

- ✅ [SNAT-0144] **Fix three small wording and layout faults seen in 1.6.0.**
  Seen while taking pictures of the released 1.6.0:
  - A finished queue row reads "Finished <date>, best": history stores the
    choice's internal word, not "Best quality".
  - One box, one list: Start now on one row ends with "All queued downloads
    finished!" while other rows still wait.
  - Side by side: the yt-dlp version in the left column wraps its last digit
    onto a second line.
  **Layman:** Three small things look wrong: a word, a message and a version number that breaks over two lines.
  Kind: ux.
  Source: screenshots-of-1.6.0-2026-12-23.
  Lanes: layouts, queue.

## Ideas from similar apps (2026-12-26)

From comparing Snatch with Parabolic, Open Video Downloader, Tartube, Media Downloader, MeTube, VidBee, Seal, YTDLnis, Downie and 4K Video Downloader Plus. Items with Source claude-suggestion are not from another app. Left out on purpose, to keep Snatch simple: file name patterns, proxies, option presets, and a server or accounts.

- 📋 [SNAT-0174] **A text size setting.**
  Every font size is a fixed number, mostly in snatch/theme.py. Offer
  Normal, Large and Largest in Settings and scale from one place. Row
  heights and the smallest window size must follow. Done when every
  layout is readable, with nothing cut off, at the largest size.
  **Layman:** Choose larger words and buttons for the whole window.
  Kind: accessibility.
  Source: claude-suggestion-2026-12-26.
  Priority: 2 — Small text shuts people out, and no setting helps today.
  Lanes: ui.

- 📋 [SNAT-0175] **Choose the subtitle language.**
  The download command always passes --sub-lang en. Offer the languages
  the video has, with the site's own ones before machine-made ones, and
  remember the choice. Seal remembers it; VidBee was asked for it
  (https://github.com/nexmoe/VidBee/issues/43).
  yt-dlp users report that machine-translated subtitles often fail
  (https://github.com/yt-dlp/yt-dlp/issues/18244),
  so mark those. A failure must still not cost the video (SNAT-0131).
  **Layman:** Pick which language the subtitles are in; today Snatch only asks for English.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 2 — Subtitles are of no use to anyone who needs another language.
  Lanes: download, ui.

- 📋 [SNAT-0176] **Tell the user when downloads finish in the background.**
  Today the end of a download is a message box, which waits for a click.
  When the window is not in front, show a desktop notification instead;
  one per queue, not one per video. Open Video Downloader does this
  (https://github.com/jely2002/youtube-dl-gui/releases).
  Needs a way for each of Linux, Windows and Mac, and an off switch.
  **Layman:** A small desktop message says your download is done, even when Snatch is behind other windows.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 2 — People start a long download and go do something else.
  Lanes: ui.

- 📋 [SNAT-0177] **Try again, start and remove single videos in every layout.**
  One box, one list has Start now, Try again and Remove on each row.
  One step at a time and Side by side only have Download queue and Clear
  queue. Offer the same three there, and moving a video up or down.
  Not for Classic, which is to go (SNAT-0140).
  **Layman:** Retry or remove one waiting video without touching the rest, whichever layout you use.
  Kind: ux.
  Source: claude-suggestion-2026-12-26.
  Priority: 2 — The default layout can only run or clear the whole queue.
  Lanes: ui, download.

- 📋 [SNAT-0178] **Download only part of a video.**
  yt-dlp has --download-sections, which needs ffmpeg. Its cuts are rough
  unless the video is re-encoded, which is slow, so say which one is
  offered. Asked for at
  https://github.com/jely2002/youtube-dl-gui/issues/161 and since shipped there.
  Test it with the bundled yt-dlp first: it is reported broken in
  https://github.com/NickvisionApps/Parabolic/issues/1906.
  The file needs its own name, as a second quality has (SNAT-0159).
  **Layman:** Give a start and end time, or pick a chapter, and save just that piece.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Offered by several similar apps, and asked for by users.
  Lanes: download, ui.

- 📋 [SNAT-0179] **Put the picture, title and chapters inside the saved file.**
  yt-dlp options: --embed-metadata, --embed-thumbnail, --embed-chapters.
  VidBee, YTDLnis and Seal do this. Pictures work in mp3, m4a, mp4, mkv
  and opus, not webm, and some types need the mutagen library: check the
  bundled yt-dlp has it. A failure here must not cost the user the file.
  **Layman:** Music players show the cover and artist, and video players show the chapters.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Common in similar apps; most useful for Sound only.
  Lanes: download, packaging.

- 📋 [SNAT-0180] **Choose the kind and quality of Sound only.**
  Snatch always makes an MP3 and passes no quality, so yt-dlp uses its
  middle setting (5 on a scale of 0 best to 10). Offer MP3, best MP3 and
  Original, in Settings, so the Download page stays at three choices.
  Check the "(sound)" file name rule for each kind (SNAT-0169).
  **Layman:** Pick MP3 in high quality, or keep the site's original sound without converting it.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Converting to MP3 always loses some quality.
  Lanes: download, ui.

- 📋 [SNAT-0181] **Keep a playlist together and in order.**
  File names hold only the title. Offer a tick box when a playlist is on
  screen: own folder, numbered names. Asked for at
  https://github.com/Unrud/video-downloader/issues/107 and
  https://github.com/nexmoe/VidBee/issues/37.
  Numbers shift when a playlist grows at the top; Parabolic lets the user
  reverse the order (https://github.com/NickvisionApps/Parabolic/issues/1497).
  **Layman:** A saved playlist goes in its own folder, with numbers so the videos play in the right order.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Without numbers, a course or a series sorts by title.
  Lanes: download, ui.

- 📋 [SNAT-0182] **Say when a video was downloaded before.**
  Snatch only notices a file with the same name in the same folder.
  yt-dlp has --download-archive, a list of saved videos; YTDLnis and
  Tartube use such a list. Offer it as a note with "download anyway",
  never a refusal: the user may have deleted the file. History keeps
  only the last 200, so it cannot be the list.
  **Layman:** Snatch tells you that you already have a video, and a playlist can skip those.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Saves time and disk space on playlists that grow.
  Lanes: download.

- 📋 [SNAT-0183] **Open Snatch with a link, and pass it to the window already open.**
  Snatch takes no link on its command line, and a second start opens a
  second window. Accept one http or https link, check it as a typed one,
  and hand it to the running window. Never start the download by itself.
  What the running window listens on needs a security look first.
  **Layman:** Other programs can hand Snatch a link, and it appears in the link box ready to go.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — The groundwork for sending a video from the browser.
  Lanes: app, platform.

- 💭 [SNAT-0184] **Send a video from the browser with one click.**
  Downie and Parabolic have browser extensions; MeTube also has a simple
  bookmark button. Needs SNAT-0183. Start with a snatch: link type and a
  bookmark, which need no extension shop.
  **Layman:** Press a button in your web browser and the video opens in Snatch.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — Handy, but copy and paste works; needs SNAT-0183 first.
  Lanes: platform.

- 📋 [SNAT-0185] **Offer a copied link when Snatch comes to the front.**
  Open Video Downloader and Media Downloader watch the clipboard all the
  time. A quieter way: look once, when the window gets focus and the link
  box is empty, and only at text that is a web link. Offer it, never
  start it. Give it an off switch, and never write it to the log.
  **Layman:** Copy a link, switch to Snatch, and it offers to use it, with no pasting.
  Kind: ux.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Removes a step from every download.
  Lanes: ui.

- 📋 [SNAT-0186] **Slow down between videos, and explain a block in plain words.**
  yt-dlp's wiki advises a wait of 5 to 10 seconds between YouTube
  downloads (https://github.com/yt-dlp/yt-dlp/wiki/Extractors) and
  warns that a signed-in account can be banned. The queue waits half a
  second (QUEUE_NEXT_ITEM_DELAY_MS), a playlist not at all. Add
  one for longer runs, and give HTTP 429 a message that says to wait.
  **Layman:** Fewer downloads fail because YouTube thinks you are asking for too much, too fast.
  Kind: enhancement.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — A blocked address stops every download for a while.
  Lanes: download.

- 📋 [SNAT-0187] **Check that Snatch works with a screen reader.**
  Reports about other apps:
  https://github.com/jely2002/youtube-dl-gui/issues/698 and
  https://github.com/ErrorFlynn/ytdlp-interface/issues/175.
  Snatch is built with tkinter, which may tell a screen reader little or
  nothing. Try NVDA on Windows and Orca on Linux, and using every layout
  with the keyboard alone. Write down the result before choosing a fix.
  **Layman:** Find out if blind users can use Snatch, and fix or state plainly what does not work.
  Kind: accessibility.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — Similar apps were reported unusable by blind users.
  Lanes: ui.

- 📋 [SNAT-0188] **Search History, and download again from it.**
  History has Open File, Open Folder and Clear History only. Each entry
  already keeps its link. Add a search box, Download again, and removing
  one entry. Show plainly when the file is no longer there.
  **Layman:** Find an old download by typing part of its name, and fetch it again with one click.
  Kind: ux.
  Source: claude-suggestion-2026-12-26.
  Priority: 3 — A list of 200 is long to scroll through.
  Lanes: history, ui.

- 💭 [SNAT-0189] **More choice in skipping sponsor segments.**
  yt-dlp can mark parts (--sponsorblock-mark) as well as remove them, and
  knows more kinds than sponsor. Marking loses nothing if the public data
  is wrong. Keep sponsor-only cutting as it is by default (SNAT-0117).
  **Layman:** Mark sponsor parts as chapters instead of cutting them, or skip intros and reminders too.
  Kind: enhancement.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — The present choice suits most people.
  Lanes: download, ui.

- 📋 [SNAT-0190] **Warn before a download that will not fit on the disk.**
  The size is often known from the lookup. Compare it with the free space
  in the save folder, allowing room for picture and sound to be joined.
  Warn, never refuse: the size can be a guess or missing.
  **Layman:** Snatch says there is not enough room before it starts, not after an hour.
  Kind: enhancement.
  Source: claude-suggestion-2026-12-26.
  Priority: 4 — A full disk already gives a clear message, only late.
  Lanes: download.

- 📋 [SNAT-0191] **Check that a dubbed video keeps its original voice.**
  Some YouTube videos now carry several spoken languages. 4K Video
  Downloader Plus lets the user keep the original one. Test what each of
  the three choices saves for such a video. If it is always the original,
  close this, or offer a language choice if a user asks for one.
  **Layman:** Make sure you get the real speaker, not a computer-made translation, unless you ask for it.
  Kind: investigate.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 3 — A wrong language makes the download useless.
  Lanes: download.

- 💭 [SNAT-0192] **Record live streams and wait for ones not started yet.**
  First find out what Snatch does today with a live link and with one
  that has not started. yt-dlp has --wait-for-video and --live-from-start;
  the second is called experimental and works on a few sites.
  **Layman:** Save a live show from its beginning, or let Snatch wait until it starts.
  Kind: investigate.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — Few users, and it works on a few sites only.
  Lanes: download.

- 💭 [SNAT-0193] **Follow a channel or playlist.**
  MeTube, VidBee, Tartube and 4K Video Downloader Plus have this; asked
  for at https://github.com/NickvisionApps/Parabolic/issues/681.
  Needs SNAT-0182 first, and a spec. A small first step: a list of
  followed channels, checked when the user presses a button, that shows
  what is new and downloads nothing by itself.
  **Layman:** Snatch shows new videos from channels you choose, ready to download.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — Useful, but a big change to what Snatch is.
  Lanes: app, ui.

- 💭 [SNAT-0194] **Offer Snatch in other languages.**
  Media Downloader, Downie and Parabolic do this. All of Snatch's words
  are written in the code, so the first step is moving them into one
  list. Each new feature then costs translation work as well.
  **Layman:** The words in the window can be in your own language.
  Kind: feature.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — Worth it once someone offers to translate.
  Lanes: ui.

- 💭 [SNAT-0195] **Publish Snatch as a Flatpak.**
  The most-voted request at VidBee
  (https://github.com/nexmoe/VidBee/issues/192). A Flatpak brings
  its own Python, so the AppImage's Python 3.11 need goes away. To settle
  first: Flathub's rules for downloaders, the preview player, and reading
  the browser's sign-in from inside the sandbox. Snatch's own updater
  must be off, as in the openSUSE package (SNAT-0028).
  **Layman:** Linux users could install Snatch from their app store, with updates included.
  Kind: package.
  Source: similar-apps-comparison-2026-12-26.
  Priority: 4 — Reaches more Linux users than one distro's package.
  Lanes: packaging.

- 📋 [SNAT-0196] **Offer 480p for playlists in One box, one list.**
  The list for a single video has 480p and the one for playlists does not.
  No reason was found in the code, its history or the mockups (SNAT-0168).
  A test expects a remembered 480p to become 720p there; change it too.
  **Layman:** The smaller size you can pick for one video is missing when you save a whole playlist.
  Kind: ux.
  Source: claude-suggestion-2026-12-26.
  Priority: 4 — Small, and the other sizes work.
  Lanes: ui.

## Review fixes (2026-12-23)

- ✅ [SNAT-0145] **Download what was chosen, and say so when nothing was.**
  - A format picked from the full list is not kept on its queue row.
  - A format with only a height loses it, so Plays anywhere can take 4K.
  - A file already there under that name is reported as a finished download.
  - A silent file is chosen when only a joined one has sound.
  - Ctrl+D in the link box deletes the link; Ctrl+Q ignores playlist ticks
    and can queue an MP3 nobody asked for.
  - Clearing the queue mid-run hides a failure; skipped subtitles on a queued
    video are never mentioned.
  - Classic can file a download under another video's name.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_review_2026_12.py,
  test_layouts.py, test_quality.py and test_theme_contrast.py.
  **Layman:** Sometimes you get a different video file than the one you picked, or are told it finished when nothing was saved.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 1 — Data loss, a wrong download, a hang or a safety hole.
  Lanes: downloader, layouts.

- ✅ [SNAT-0146] **Snatch must open: no hang, crash or false "another window" at start-up.**
  - Windows, folder not writable: mkstemp retries almost for ever.
  - A full disk or a broken drag-and-drop library stops the start.
  - A crash leaves a lock that a different program can seem to hold.
  - A crash at start-up, or in a button, is not written to the log.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_review_2026_12.py,
  test_layouts.py, test_quality.py and test_theme_contrast.py.
  **Layman:** On some computers Snatch may not open at all, or may wrongly say it is already open.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 1 — Data loss, a wrong download, a hang or a safety hole.
  Lanes: app, platform.

- ✅ [SNAT-0147] **Keep download history and settings when a file is damaged or two windows are open.**
  - A damaged or unreadable file is overwritten by the next save.
  - A second window erases the first one's history entries.
  - A history that cannot be saved is not mentioned.
  - Open folder fails once the video has been moved.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_review_2026_12.py,
  test_layouts.py, test_quality.py and test_theme_contrast.py.
  **Layman:** Your list of past downloads could be wiped by a damaged file or a second open window.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 1 — Data loss, a wrong download, a hang or a safety hole.
  Lanes: history.

- ✅ [SNAT-0148] **Open only ordinary picture types as thumbnails.**
  - Pillow hands an EPS file to Ghostscript, with no time limit.
  - A huge playlist page is read whole into memory.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_review_2026_12.py,
  test_layouts.py, test_quality.py and test_theme_contrast.py.
  **Layman:** A website could send a picture that gets handed to another program on your computer. Only normal pictures should be opened.
  Kind: security.
  Source: review-code-2026-12-23.
  Priority: 1 — Data loss, a wrong download, a hang or a safety hole.
  Lanes: downloader.

- ✅ [SNAT-0149] **Make selected rows and buttons readable in every theme.**
  - Selected rows: 1.56 to 1 in Dracula and 1.86 to 1 in Gruvbox.
  - Button words under the mouse in Nord, Monokai, Dark and Solarized, and
    YouTube's main button.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_review_2026_12.py,
  test_layouts.py, test_quality.py and test_theme_contrast.py.
  **Layman:** In some colour themes the selected row and some buttons are very hard to read.
  Kind: accessibility.
  Source: review-code-2026-12-23.
  Priority: 1 — Data loss, a wrong download, a hang or a safety hole.
  Lanes: theme.

- ✅ [SNAT-0150] **Say the real reason when a lookup or search fails.**
  - A sign-in or age-limited video says only that nothing was found.
  - One odd answer turns the chosen sign-in off until Snatch restarts, and a
    new cookies file is not tried.
  - A failed search shows a Python error, and does not retry without cookies.
  - When both tries fail, the wrong error is shown.
  - ffprobe and yt-dlp text is read with the PC's own codec.
  - The yt-dlp button says Up to date when the check failed.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed in aa5713c.
  **Layman:** When a video cannot be found, Snatch often hides the reason, such as needing to sign in.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: downloader, search.

- ✅ [SNAT-0151] **Stopping a download or a preview stops everything it started.**
  - ffmpeg outlives Cancel by many seconds.
  - Stopping a preview while it loads leaves its yt-dlp running.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed in aa5713c.
  **Layman:** After you press Cancel or Stop, a helper program can keep working in the background.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: downloader, player.

- ✅ [SNAT-0152] **Player: Escape, the end of a video, and what the notes say.**
  - Escape and double-click do nothing over the video.
  - After the end, the Pause button needs two clicks.
  - Snatch says it opened a browser when it did not.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed in aa5713c.
  **Layman:** Escape does not leave full screen when the mouse is over the video, and a few player messages are wrong.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: player.

- ✅ [SNAT-0153] **File picker, search and status line faults in the window.**
  - Cancel in the Linux picker opens a second picker, and the window freezes
    while the first is open.
  - Enter in Channel ignores the words in the box (One box, one list).
  - A long note runs off Classic's status line.
  - A theme change during a search leaves search refusing to run.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed in aa5713c.
  **Layman:** Pressing Cancel in the file picker opens a second one, and a few other small window faults.
  Kind: ux.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: layouts, search.

- ✅ [SNAT-0154] **Long titles, old QuickJS, shared cookies and the 1000-row queue.**
  - A long title makes a file name the disk refuses.
  - An old QuickJS on the PC replaces the good one Snatch ships.
  - A lookup during a download can put old cookies back.
  - More than 1000 queued videos are lost at the next start. Raise the limit
    and say when it is reached.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed in aa5713c.
  **Layman:** Videos with very long titles, mostly in Japanese or Chinese, cannot be saved.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: downloader.

- ✅ [SNAT-0155] **Updates and releases: check the tag, keep the newer yt-dlp, test the bundle fully.**
  - The release tag is never compared with the program's version.
  - A failed Windows update can leave no snatch.exe and say it is there.
  - A user's own .old copy is deleted.
  - An older fetched yt-dlp hides a newer bundled one.
  - The self-test passes without Pillow or drag and drop.
  - The local gate hands its container the podman socket.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: fixed; tests in tests/test_release_gate.py,
  test_update_installer.py and test_selftest.py.
  **Layman:** A few gaps in how new versions of Snatch are checked, installed and released.
  Kind: fix.
  Source: review-code-2026-12-23.
  Priority: 2 — A fault a user will meet.
  Lanes: updates, ci.

- ✅ [SNAT-0156] **Smaller faults from the 2026-12-23 code review.**
  - Fixed on 2026-12-24: two batches (0ccbf60, 0ce822f) and the documents
    (969f84f).
  - A third batch the same day: A9 A22 A30 A56 C23 C38 C41.
  - Left in the app, each rare: A33 A50 A51 A52 A58 A59 B33.
  - Left in scripts and packaging: C20 C30 C31 C32 C33 C35 C36 C42 C43 C49 C50
    C53 C55. C18 and C19 were mended with SNAT-0157.
  - Need a Windows run: A7 A29 B22 C13 C24 C25 C26 C52 C54. Need a Mac: A36 A37
    B12 C51.
  - The codes are rows of checked-A, checked-B and checked-C, counted from 0.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-26: the rows still left moved to SNAT-0172.
  **Layman:** A long list of small faults, each rare or minor.
  Kind: review-fix.
  Source: review-code-2026-12-23.
  Priority: 4 — Small, or rare.
  Lanes: app.

- ✅ [SNAT-0157] **Decide: release signing against a stolen GitHub account.**
  - sign-release.py checks builds only against a list from the same draft.
    Recommended: compare them with the CI log, ask before signing, and soften
    the promise in the SNAT-0038 spec. It narrows the hole and cannot close it.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Waiting-on: user (how strongly should signing check a release, 2026-12-23)
  2026-12-26: the user chose the checks. a292e76. A build changed inside
  GitHub itself is not caught.
  **Layman:** Decide how strongly releases should be checked before they are signed.
  Kind: security.
  Source: review-code-2026-12-23.
  Priority: 3 — Small, or rare.
  Lanes: release.

- ✅ [SNAT-0158] **Decide: the Linux download needs Python 3, and README says it does not.**
  - Recommended: say so in README. yt-dlp's standalone build is larger and
    unpacks itself on every run.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Waiting-on: user (bundle Python or say it is needed, 2026-12-23)
  2026-12-26: the user chose README. 5a1466e. The bundled yt-dlp now
  needs Python 3.11, so Ubuntu 22.04 (3.10) is too old.
  **Layman:** Decide whether the Linux download brings its own Python or the instructions say it is needed.
  Kind: doc-fix.
  Source: review-code-2026-12-23.
  Priority: 3 — Small, or rare.
  Lanes: packaging.

- ✅ [SNAT-0159] **Decide: what to do when a file with that name is already there.**
  - Recommended: save it with the quality in its name. Until then Snatch says
    the file is already there and downloads nothing.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Waiting-on: user (save a second quality beside the first, 2026-12-23)
  2026-12-26: the user chose to save both. da23515.
  **Layman:** Decide whether a second quality of the same video is saved beside the first.
  Kind: ux.
  Source: review-code-2026-12-23.
  Priority: 3 — Small, or rare.
  Lanes: downloader.

- ✅ [SNAT-0160] **Decide: remove Refresh Cookies from Classic.**
  - It has no effect while Firefox stays chosen, since Snatch then reads
    Firefox directly. Recommended: remove it.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Waiting-on: user (remove Refresh Cookies, 2026-12-23)
  2026-12-26: the user chose to remove it. 0a2814e. Firefox cookie
  copying went with it.
  **Layman:** Decide whether to drop a button that has no effect.
  Kind: ux.
  Source: review-code-2026-12-23.
  Priority: 4 — Small, or rare.
  Lanes: layouts.

- ✅ [SNAT-0161] **Run the window tests on GitHub, and fail if they skip.**
  - CI starts no display and tests/conftest.py skips without one, so most of
    tests/test_layouts.py never runs there. Start Xvfb in ci.yml, and make a
    skip for want of a display fail when CI is set.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: ci.yml runs the tests under Xvfb, and conftest.py fails a
  window test that finds no display on CI.
  **Layman:** Most tests of the window are skipped on GitHub, so a broken window could be released.
  Kind: test.
  Source: review-tests-2026-12-23.
  Priority: 1 — The window is checked only on this PC.
  Lanes: ci.

- ✅ [SNAT-0162] **Make the tests that cannot fail able to fail.**
  - Proven by breaking the code: the player socket in a private folder,
    stopping the player without freezing, a second copy leaving the queue
    alone, the wait before fetching dates, version endings, and an update
    that installs nothing.
  - The other rows are in tests-return.md and tests-findings.md.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: 820a690. 48 of 52 rows seen to fail on the named break;
  the other four guard timing or Windows.
  **Layman:** Some tests pass even when the thing they check is broken.
  Kind: test.
  Source: review-tests-2026-12-23.
  Priority: 3 — Weak tests, not faults in the app.
  Lanes: tests.

- ✅ [SNAT-0163] **Finish the December review: readability, and a second look at the fixes.**
  - The second look at the fixes is done, 2026-12-24: SNAT-0164 to SNAT-0166. Left: review-readability.
  - What was left out: not-reviewed.md in the folder below.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: both reviews ran in full. Fixes: SNAT-0164, SNAT-0167.
  Left: SNAT-0165, SNAT-0168.
  **Layman:** Have fresh eyes check that the code is easy to follow, and that the December repairs broke nothing.
  Kind: chore.
  Source: review-code-2026-12-23.
  Priority: 3 — Small, or rare.
  Lanes: app.

- ✅ [SNAT-0164] **Faults the second review found in the December repairs.**
  - Cookies: a copy left behind at close, sign-in turned off by one link, a link forgotten after a download.
  - Data files that fail to open once stay in place. A playlist is judged by all its files. mpv is waited for (rows A48 and A49).
  - Rows and checks: docs/reviews/local/review-code-2026-12-24/ (this PC only).
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: tests in test_review_2026_12d.py seen red on 63deca2.
  **Layman:** A second look at the repairs found some that caused a new fault or did only half the job. Those are mended.
  Kind: fix.
  Source: review-code-2026-12-24.
  Priority: 2 — A fault a user will meet.
  Lanes: app.

- ✅ [SNAT-0165] **Rare faults left from the 2026-12-24 review.**
  - On Windows with Python 3.10 or 3.11, run from source, programs are still looked up in the current folder.
  - An older Snatch open beside a newer one can save the same queue. Two windows finishing at once can drop a History entry.
  - History rows of the wrong kind are dropped without a .bad copy. A file set aside after start-up is not announced.
  - The file picker stays open after Snatch closes, and an odd folder name can stop it or be altered.
  - An unreadable cookies file is dropped for a lookup without a word.
  - A second try after a stranded Windows update gives the wrong message. A backup named snatch.exe.old is still deleted. The AppImage deletes a yt-dlp the distro package shares.
  - A channel link without @ or /c/ is not understood. "Nothing was downloaded" is said even when subtitles were.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Closed 2026-12-26. Each fault was checked again in today's code; those
  worth it were fixed, some found on the way too: a second update try on
  Windows could delete the only copy of Snatch, and a cookies file that
  may only be read made good downloads count as failed.
  Left alone, the fix risks more than the fault: Python 3.10 or 3.11 from
  source on Windows; two versions open at once; two windows saving
  History in the same moment; hand-edited History rows; no message when
  History is damaged while Snatch is open; spaces at the end of a folder
  name; the older yt-dlp shared with a distro package.
  **Layman:** Small things from the second review that few people will ever meet.
  Kind: fix.
  Source: review-code-2026-12-24.
  Priority: 3 — Small, or rare.
  Lanes: app.

- ✅ [SNAT-0166] **Decide: how readable words on coloured buttons and rows must be.**
  - Waiting-on: user (Should every word on a coloured button or selected row reach a contrast of 4.5 to 1?, 2026-12-24).
  - Recommendation: yes. The floor is 3 to 1 now, meant for large words. In the Dark theme the red buttons and selected rows measure 3.83.
  - The change is LEAST_CONTRAST in theme.py, used for plain buttons too. White words on the red buttons would turn black in Dark, and other themes change alike. Show a picture first.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-26: the user chose deeper button colours and light words, from
  a picture. 6822314.
  **Layman:** Some words on coloured buttons are readable but not strong. Making them stronger changes how the buttons look.
  Kind: chore.
  Source: review-code-2026-12-24.
  Priority: 3 — Small, or rare.
  Lanes: app.

- ✅ [SNAT-0167] **Faults the readability review found.**
  - Download selected, and the format remembered for the queue, now ask for the marked row. The rule is in one place.
  - Side by side gives the reason on a stopped row. One step hides its buttons in full screen. Two start-up warnings are both shown.
  - Rows: docs/reviews/local/review-readability-2026-12-24/ (this PC only).
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  2026-12-24: tests in test_review_2026_12d.py seen red on 5341d11.
  **Layman:** Someone reading the code afresh found a few real faults. Those are mended.
  Kind: fix.
  Source: review-readability-2026-12-24.
  Priority: 2 — A fault a user will meet.
  Lanes: app.

- ✅ [SNAT-0168] **Make the code easier for a stranger to change.**
  - The false and missing comments were corrected on 2026-12-24. No reason was found for one: why One list has no 480p for playlists.
  - Split _fetch_formats_thread and _run_download in downloader.py.
  - One copy each of: the download-and-check loop, the page names, the Full HD limit, the web-link test, the theme menu.
  - Move the seek bar's press handler to player.py. Remove the unused Dark.TCheckbutton style (STANDARDS.md 3.3 names it).
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Shipped 2026-12-26. The yt-dlp commands of 1260 made-up downloads and
  64 screenshots are the same before and after. No reason was found for
  the missing 480p in One list, so SNAT-0168 changed nothing there.
  **Layman:** Tidy the code so the next person to change it does not go wrong. Nothing changes on screen.
  Kind: refactor.
  Source: review-readability-2026-12-24.
  Priority: 3 — Small, or rare.
  Lanes: app.

- ✅ [SNAT-0169] **Sound only deleted a video saved from the same link.**
  - yt-dlp's -x deletes the file it converts, also a video saved before; --sponsorblock-remove cut one. Both now ask for the name first.
  - A cancelled quality was continued as another. Unfinished files now wait in .snatch/, per link and format.
  The first fault is in 1.6.0 too. 2026-12-26: tests/test_saved_files_are_safe.py seen red on 5506ee1, and tried with the real yt-dlp.
  Record: docs/reviews/local/review-code-2026-12-26/ (this PC only).
  A second cold reading of this repair found it did not cover playlists,
  saved subtitles, a half-made MP3 or two link forms of one video. Those
  are covered too.
  **Layman:** Asking for only the sound of a video you had already saved deleted the video. Now both are kept.
  Kind: fix.
  Source: review-code-2026-12-26.
  Priority: 1 — It deletes the user's files.
  Lanes: app.

- ✅ [SNAT-0170] **The other faults the 2026-12-26 review found.**
  - Sign-in: Facebook's advice no longer turns it off everywhere, and the player skips a browser that failed.
  - Windows: Classic queue rows, the Solarized quality box, the full-screen line, the saved-data warning, a dropped link, an edited link.
  - sign-release.py compares the published files with the signed ones and refuses a public release.
  2026-12-26: tests seen red on 5506ee1.
  Record: docs/reviews/local/review-code-2026-12-26/ (this PC only).
  **Layman:** Smaller faults the check before 1.7.0 found are mended.
  Kind: fix.
  Source: review-code-2026-12-26.
  Priority: 2 — Faults a user will meet.
  Lanes: app.

- ✅ [SNAT-0171] **Rare faults left from the 2026-12-26 review.**
  Reported by the review and not confirmed, except where it says read.
  - Closing does not wait for the download threads. Clearing a running queue shows "Downloading 0 of 0" (read in part).
  - The player says nothing when the cookies file cannot be copied (read). Copies survive a crash.
  - Closing during an update leaves its temporary file. A second Snatch can install an older build over a newer one. Odd characters from yt-dlp's version check are not caught.
  - local-ci.sh can say a job ran when act never ran it (read in part).
  Record: docs/reviews/local/review-code-2026-12-26/ (this PC only).
  Closed 2026-12-26. Fixed: the count after Clear, the player's silence
  about cookies, odd characters from yt-dlp's version check, and the
  local gate passing when a job never ran. Left alone: closing does not
  wait for the download threads (nothing was left behind in three tries);
  a private cookies copy after a crash; an update's part file, which a
  later start removes; an older build over a newer one, which needs a
  window left open since before the newer one.
  **Layman:** A few small faults that are rare or not yet confirmed.
  Kind: fix.
  Source: review-code-2026-12-26.
  Priority: 4 — Rare.
  Lanes: app.

- ✅ [SNAT-0172] **Smaller faults left from the 2026-12-23 code review.**
  - In the app, each rare: A33 A50 A51 A52 A58 A59 B33.
  - In scripts and packaging: C20 C30 C31 C32 C33 C35 C36 C42 C43 C49 C50 C53 C55.
  - Need a Windows run: A7 A29 B22 C13 C24 C25 C26 C52 C54. Need a Mac: A36 A37 B12 C51.
  - The codes are rows of checked-A, checked-B and checked-C, counted from 0.
  Record: docs/reviews/local/review-code-2026-12-23/ (this PC only).
  Closed 2026-12-26. Fixed: A7 A33 B12 B22 C24 C25 C26 C30 C32 C33 C42
  C43 C52 C53 C54, and yt-dlp's 30 MB folder left behind on Windows after
  each stopped download. A33 was worse than reported: Side by side froze
  over a second at each step with 50 videos waiting.
  Left alone as not worth the risk: A29 A50 A51 A52 A58 A59 B33 C13 C20
  C31 C35 C36 C49 C50 C51 C55. A36 and A37 wait for a Mac: SNAT-0025.
  Record: docs/reviews/local/leftovers-2026-12-26/ (this PC only).
  **Layman:** The rare or minor faults still left from a long list.
  Kind: review-fix.
  Source: review-code-2026-12-23.
  Priority: 4 — Small, or rare.
  Lanes: app.

## Review fixes (2026-11-23)

Findings from the full-codebase review of 2026-11-23 (review-tests,
review-code --performance, verify-delivery --all, review-readability).
Each item names its review type and its findings; the full lane
records are in docs/reviews/local/ (gitignored, never pushed). All of
these are worked before the rest of the roadmap, and nothing is pushed
until the last one ships.

Work order, by batch (each batch ends with the full local gate green):
1. User-facing bugs: SNAT-0091, SNAT-0092, SNAT-0093, SNAT-0106,
   SNAT-0117.
2. Security: SNAT-0098 to SNAT-0103.
3. Engine, player and UI bugs: SNAT-0104, SNAT-0105, SNAT-0107 to
   SNAT-0110.
4. Build, release and gate scripts: SNAT-0111, SNAT-0112.
5. Tests: SNAT-0113, SNAT-0094 to SNAT-0096, SNAT-0114, SNAT-0115.
6. Documents and comments: SNAT-0116, SNAT-0097, SNAT-0118 to
   SNAT-0120.
7. Refactors and dead code: SNAT-0121 to SNAT-0126.
8. Measure, then fix only what measures: SNAT-0127 to SNAT-0129.
9. Checks needing another platform: SNAT-0130.

- ✅ [SNAT-0091] **Refresh Cookies deletes cookies.txt and fails for non-Firefox browsers; add chrome to the browser list; harden cookie reading.**
  Review type: Codebase.
  - snatch/tabs/download.py:378-382 (high, code B2 H1 + read L1 lead +
    read L2 lead): cookies.txt is deleted before extraction, extraction
    returns None for every browser except Firefox, so the user is told
    to log in; os.remove is unguarded; fix: extract to a temp path,
    replace cookies.txt only on success, guard the remove, and for other
    browsers say --cookies-from-browser is used directly (or hide the
    button).
  - snatch/tabs/download.py:111 (medium, code B2 M5 + verify V3): README
    promises Firefox or Chrome cookies but the dropdown has no chrome;
    fix: add chrome to the list (keep chromium).
  - snatch/tabs/download.py:382, snatch/cookies.py:76 (low, code B2 L +
    perf P1 L): the Firefox DB copy and LIKE query run on the Tk main
    thread; fix: run on a worker, pass the browser in, report back with
    root.after.
  - snatch/cookies.py:22-23,110 (low, code B1 L): ConfigParser
    interpolates %, decodes by locale and a malformed profiles.ini
    raises uncaught; an unlink failure in finally turns a good write
    into None; fix: RawConfigParser, encoding utf-8, catch
    configparser.Error and UnicodeDecodeError, guard the unlink.
  - snatch/cookies.py:88-89 (low, read L1 lead): host LIKE
    '%youtube.com' also matches hosts such as notyoutube.com; fix: match
    the exact domain or the dotted suffix.
  - snatch/cookies.py:129-136 (low, read L1 lead): with a browser set,
    get_cookie_args always uses --cookies-from-browser, so the
    cookies.txt Firefox extraction writes is never used; fix: decide and
    document which source wins, or drop the dead extraction.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md;
    docs/reviews/local/verify-delivery-2026-11-23/report.md
    (gitignored).
  Fixed 2026-11-23 in 5776880: Refresh Cookies no longer deletes
  cookies.txt (non-Firefox says yt-dlp reads the browser; failed Firefox
  keeps the file); chrome added; exact-domain match; RawConfigParser and
  guarded unlink. Left: Firefox DB copy still runs on the Tk thread
  (low; the button is rare). Verified by tests/test_review_batch1.py.
  **Layman:** The Refresh Cookies button throws away your saved cookies and then fails for most browsers.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: cookies, tabs.

- ✅ [SNAT-0092] **Fix the audio-only cookie fallback so the download does not reuse cookies that produced audio-only formats.**
  Review type: Codebase.
  - snatch/downloader.py:539-542 (high, code B1 H): the audio-only
    fallback sets cookie_fallback_used and tells the user cookies were
    skipped but, unlike the first fallback at :480, does not set
    failed_cookie_args, so _download_cmd (:965) rebuilds the same cookie
    arguments and the chosen video format fails; fix: set
    self.failed_cookie_args = list(cookie_args) in this branch too, and
    add a test for the audio-only path.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 5776880: the audio-only fallback sets
  failed_cookie_args; verified by
  test_audio_only_cookie_fallback_marks_the_cookies_failed (red then
  green).
  **Layman:** Snatch tells you cookies were skipped, but the download still uses them and can fail.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine, cookies.

- ✅ [SNAT-0093] **Fix how a watch?v=X&list=Y link is probed and downloaded: only that video; add --flat-playlist to the probe.**
  Review type: Codebase.
  Decided by the user 2026-11-23: a watch?v=X&list=Y link
    downloads only that video (--no-playlist); a playlist URL still
    fetches the playlist.
  - snatch/downloader.py:416,967-972 (high, code B1 M + perf P1 H):
    neither the -J probe nor the download passes --flat-playlist or
    --no-playlist, so a watch?v=X&list=Y link probes every video inside
    the 60 s timeout and a Quick download fetches the whole playlist;
    tabs/search.py:422-434 already uses --flat-playlist; analogous
    measure was about 40 s and 11.5 MB without the flag against 3.3 s
    and 23 KB with it; fix: --flat-playlist on the probe, --no-playlist
    on single downloads once the decision is made; check flat entries
    still carry url, title and duration for the extractors used.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 5776880: probe always --flat-playlist; a
  watch?v=X&list=Y or youtu.be/X?list=Y link adds --no-playlist to probe
  and download; playlist page unchanged. Flat entries still carry
  url/title/duration (code reads them with fallbacks). Verified by tests
  in test_review_batch1.py; no live network run.
  **Layman:** Pasting a video link that also names a playlist can fetch every video in the list and time out.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine, playlist.

- ✅ [SNAT-0094] **Add the missing self-update tests: replay check and the 64 KiB manifest size cap each need a test that fails without them.**
  Review type: Test.
  Security-relevant: self-update replay protection (INV-3) and manifest
    size bound.
  - tests/test_self_update.py:147-151 (high, tests c-003 + synthesis
    theme B): no test fails without the replay half of
    self_update._expected_digest (version != offer.version); confirmed
    by mutation, suite stayed 321 green; fix: use a manifest newer than
    the current version but different from the offer, e.g. manifest
    1.4.0 with offer 9.0.0.
  - tests/test_self_update.py:212 (medium, tests c-003 + synthesis theme
    B): the over-64-kib case is rejected by the line-ending check, so
    deleting the size cap keeps it green; confirmed by mutation; fix:
    build an oversize manifest that is otherwise exactly valid.
  - tests/test_log_location.py (medium, tests synthesis theme B): same
    two-part-guard shape found by reading, not mutation-tested; fix:
    mutation-check it and add the missing half.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in a03b237: tests for the replay check, the manifest
  cap in parse_manifest and in _fetch_small, and the log_location
  empty-file wording; verified by mutating a throwaway copy of each
  guard (red), then green.
  **Layman:** The checks that stop a replayed or oversized update list have no test that would notice if they were removed.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests, self-update.

- ✅ [SNAT-0095] **Rewrite the four test_parser_shapes tests that only test their own copy of the guard; assert the dict filter and the cap size.**
  Review type: Test.
  Decided by the user 2026-11-23: rewrite the four _guard tests to
    drive the real parsers.
  - tests/test_parser_shapes.py:27 (tests at 32-49) (high, tests c-002):
    _guard is a local copy of the null-safe comprehension; the four
    tests never touch downloader.py or tabs/search.py; fix: drive the
    real _search_thread and _fetch_formats_thread with entries:null and
    null elements behind a stubbed subprocess, or delete the four.
  - tests/test_parser_shapes.py:64-71 (medium, tests c-002): playlist
    and format sites are checked for 'or []' only, not the isinstance
    dict filter; fix: assert the filter too, better drive the function
    on null-element data.
  - tests/test_parser_shapes.py:110 (low, tests c-002): bound '< cap *
    2' accepts a wrong cap; fix: assert content starts with 'x'*cap and
    the next character is not 'x'.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in dbe1b01 and e9aa5d1: the parser tests drive the
  real _search_thread and _fetch_formats_thread; exact media-info cap
  bound; the gap they found (_has_video_format had no dict filter) is
  fixed in e9aa5d1. Verified by mutating each real isinstance(dict)
  filter: each mutation fails a test.
  **Layman:** Four tests check a copy of the code inside the test file, so they would pass even if the real code broke.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests, download-engine.

- ✅ [SNAT-0096] **Make test_thread_discipline deterministic and honest: Event instead of a 50 ms margin, run the scheduled callback, and state or fix the _var matcher.**
  Review type: Test.
  - tests/test_thread_discipline.py:203 (fake sleep :190) (high, tests
    c-003 (orchestrator grade medium; 0 of 30 loaded runs failed)): 'did
    not block' decided by a 50 ms wall-clock margin that also has to
    cover Thread.start(); fix: make the fake block on a threading.Event
    the test sets after _mpv_command_async returns; no timing assertion.
  - tests/test_thread_discipline.py:218-226 (medium, tests c-003): the
    scheduled callback is never run, so its argument and thread are
    unchecked; fix: run host.root.scheduled[0][2]() from the test thread
    and assert it received {'data': 42} on that thread.
  - tests/test_thread_discipline.py:69 (low, tests c-003): Tk variables
    matched only by the _var name suffix; aliases and getattr slip
    through while the docstring claims any access; fix: state the naming
    convention as what is enforced, or match by assignment from tk.*Var.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in e269063: Events replace sleep margins; the
  scheduled callback runs and its argument is checked; the _var matcher
  is documented; verified by mutations (worker inline, delayed reply)
  and three repeat runs.
  **Layman:** A timing-based test could fail on a slow machine, and another does not check the reply it claims to check.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests, player.

- ✅ [SNAT-0097] **Fix GUI and tab comments that are misplaced, stale or history-only (DISCLAIMER comment placement first).**
  Review type: Debt.
  - snatch/app.py:25 (high, read L2): the two lines about DISCLAIMER sit
    above DONATE_LINKS, so rewording the disclaimer misses the README,
    website and trailer copies; fix: move them above DISCLAIMER (line
    35).
  - snatch/app.py:71 (medium, read L2): comment says project root;
    app_data_dir() is the user-data folder outside source runs; fix: say
    so.
  - snatch/tabs/search.py:426 (medium, read L2): comment about a blank
    Resolution column that was replaced by Uploaded; the test anchor in
    test_search_reentrancy.py:196-197 fails if 'self.search_results'
    appears in the function, comments included; fix: drop the clause
    without adding that text.
  - snatch/tabs/search.py:407 (low, read L2): cites STANDARDS 4.1 rule 2
    which does not ban reads; fix: cite the rule test_thread_discipline
    enforces, or reword.
  - snatch/tabs/download.py:434 (low, read L2): no note that Tk wraps
    dropped text with spaces in braces; fix: one-line comment.
  - snatch/tabs/media_info.py:153 (low, read L2): no reason given for
    dropping ffprobe's Input line; fix: one comment.
  - snatch/tabs/media_info.py:134 (low, read L2): comment is only
    history; fix: state the current rule (install_hint).
  - snatch/tabs/media_info.py:196 (low, read L2): repeats the 30 s value
    of FFPROBE_TIMEOUT_SEC; fix: name the constant.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 6f61e44: DISCLAIMER note moved, app_data_dir,
  search and media_info comments; the search.py 'Resolution' clause was
  dropped (test anchor kept); verified by suite and py_compile.
  **Layman:** Some code comments in the window and tabs point at the wrong thing and could mislead the next editor.
  Kind: doc-fix.
  Source: review-2026-11-23.
  Lanes: gui, tabs.

- ✅ [SNAT-0098] **Copy the Firefox cookie database into a private mkdtemp directory instead of the shared temp folder.**
  Review type: Codebase.
  - snatch/cookies.py:73,76,81 (medium, code B1 M): the cookie DB and
    -wal/-shm copies go into the shared temp directory with names others
    can list, created at the umask before the chmod; breaks STANDARDS
    5.5; fix: make a mkdtemp directory, copy into it, rmtree it in
    finally.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in ae9140c: cookie DB copies go in a mkdtemp folder
  removed in finally; Refresh Cookies reads it on a daemon thread
  (batch-1 leftover); verified by
  test_cookie_copies_go_in_a_private_directory and
  test_firefox_refresh_reads_the_database_off_the_tk_thread (both red on
  the old code).
  **Layman:** Copies of your login cookies are made in a shared temporary folder; they should go in a private one.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: cookies.

- ✅ [SNAT-0099] **Bound decoded thumbnail size (pixels), not only downloaded bytes.**
  Review type: Codebase.
  - snatch/downloader.py:585-586 (medium, code B1 M): the 8 MB cap
    limits compressed bytes, not decoded pixels, so the comment at :173
    is not true and SECURITY.md's bound on what is read into memory is
    not met; fix: after Image.open (header only) reject when
    width*height exceeds a named constant, before thumbnail().
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in b3a5e69: header width x height checked against
  MAX_THUMBNAIL_PIXELS before decoding; verified by
  test_a_thumbnail_claiming_huge_dimensions_is_refused_before_decoding
  (red before the check).
  **Layman:** A huge image from a web server could make Snatch use a lot of memory.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: download-engine.

- ✅ [SNAT-0100] **Cap the yt-dlp release API read and catch the full set of network and parse errors in the version and update checks.**
  Review type: Codebase.
  - snatch/version.py:272 (medium, code B3 M + perf P3 open question +
    read L4 lead): the GitHub API body is read with no size limit,
    unlike every other fetch; fix: read(CAP + 1) with a named constant
    and refuse anything larger.
  - snatch/version.py:180,281-300 (low, code B3 L + read L4 lead):
    handlers miss OSError during read, http.client.IncompleteRead and
    AttributeError from a null tag_name; the daemon thread dies with
    only a stderr trace; fix: catch (OSError, ValueError,
    AttributeError, http.client.HTTPException).
  - snatch/self_update.py:137, snatch/version.py:192 (low, code B3 L):
    RecursionError from deeply nested release-list JSON is uncaught;
    fix: add RecursionError to the caught set.
  - snatch/version.py:276-280 (low, read L4 lead): when either version
    string is empty the button is never updated; fix: set a defined
    state.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 52ea2d6: release read capped at
  YTDLP_RELEASE_API_MAX_BYTES; OSError mid-read, IncompleteRead, bad
  shape, null or empty tag and RecursionError all handled (version.py
  and self_update); verified by
  test_an_oversized_release_reply_is_refused and
  test_a_bad_release_reply_sets_a_defined_state (red on the old code).
  **Layman:** The update checks can read an unlimited reply or quietly crash their background job on a bad reply.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: update, version.

- ✅ [SNAT-0101] **Validate the upstream tag in update-ytdlp-pin.sh and make the pin rewrite all-or-nothing.**
  Review type: Codebase.
  - scripts/update-ytdlp-pin.sh:64,72,87 (medium, code B4 M): the API
    tag_name is written unvalidated into a double-quoted expansion in
    fetch-binaries.sh that every build runs; fix: require the tag to
    match ^[0-9]{4}\.[0-9]{2}\.[0-9]{2}\.[0-9]+$ in the Python block
    before printing.
  - scripts/update-ytdlp-pin.sh:87-96 (low, code B4 L): the version line
    is rewritten before the digests, so a failed digest rewrite leaves
    the pin half-bumped; fix: rewrite a copy and mv it into place after
    all checks pass.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 58f8b7e: tag and digests shape-checked before use;
  rewrites go to copies moved into place only after every check;
  verified by tests/test_update_ytdlp_pin.py (fake curl, copied tree;
  malformed-release and half-bump cases red on the old script) and
  shellcheck.
  **Layman:** The script that bumps the yt-dlp version should check what it writes and not leave a half-edited file.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: build, release.

- ✅ [SNAT-0102] **Atomic writes: fsync before replace, close the fd on fchmod failure, create private files without a permission window.**
  Review type: Codebase.
  - snatch/utils.py:53-55 (medium, code B1 M): no fsync before
    os.replace; a crash can leave an empty history.json or config.json
    that is then overwritten; fix: flush and os.fsync before the
    replace.
  - snatch/utils.py:51-53 (low, code B1 L): fd is never closed if
    os.fchmod raises; fix: close it in that path.
  - snatch/utils.py:102-110 (low, code B1 L): lstat then chmod can
    follow a swapped symlink; fix: open with O_NOFOLLOW and fchmod.
  - snatch/logging_setup.py:59-65 (low, code B1 L): the log file is
    created at the umask before chmod; fix: override _open to create
    with 0600.
  - snatch/version.py:524 (low, code B3 L): yt-dlp promotion is not
    fsynced, so a crash can leave an executable garbage file preferred
    over the bundled copy; fix: fsync the file before replace and the
    folder after.
  - snatch/version.py:493 (low, code B3 L): killed runs leave
    .yt-dlp-new-* temp files that cleanup_stale never sweeps; fix: sweep
    old ones at start.
  - snatch/platform_utils.py:205-208 (low, code B3 L): write probe uses
    the fixed name .snatch-write-probe, following symlinks and racing a
    second copy; fix: tempfile.mkstemp(dir=path) then unlink.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 07a940a: fsync before replace (atomic writes and
  yt-dlp promotion), fd closed on fchmod failure, O_NOFOLLOW+fchmod in
  the permission pass, log created 0o600, stale .yt-dlp-new-* swept,
  mkstemp write probe; verified by six tests in
  tests/test_review_batch2.py red on the old code. The O_NOFOLLOW race
  has a regression test only; the race itself cannot be provoked.
  **Layman:** Settings and log files could be left empty after a crash, or briefly readable by others when created.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: utils, logging, update.

- ✅ [SNAT-0103] **Harden paths and options: % in save folder, cookie-store path in status bar, realpath before ffprobe, relative XDG_DATA_HOME, unused Windows mpv pipe.**
  Review type: Codebase.
  - snatch/downloader.py:969 (low, code B1 L): a % in the save folder
    name is read as output-template syntax; fix: use -P save_path -o
    template.
  - snatch/downloader.py:1037 (low, code B1 L): with
    --cookies-from-browser yt-dlp may print the cookie store path, which
    would reach the status bar (STANDARDS 5.2); wording unverified; fix:
    drop [Cookies] lines from the status.
  - snatch/tabs/media_info.py:102-121 (low, code B2 L): no
    os.path.realpath before the isfile check and ffprobe; a relative
    path with a colon can be read as a protocol prefix; fix: realpath
    before the check and the call.
  - snatch/platform_utils.py:182 (low, code B3 L): a relative
    XDG_DATA_HOME is used instead of ignored per the XDG spec; fix:
    require os.path.isabs.
  - snatch/player.py:136 (medium, code B3 M): --input-ipc-server is
    passed on Windows where Snatch never connects, creating an
    unassessed endpoint; fix: omit the flag when not
    self._ipc_supported().
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 7df34da: -P home:folder with a bare -o template,
  [Cookies] lines kept out of the status bar, realpath before ffprobe,
  relative XDG_DATA_HOME ignored, no mpv IPC flag where Snatch has no
  client; verified by five tests in tests/test_review_batch2.py red on
  the old code. Wording check: the bundled yt-dlp prints the
  cookie-store path only at debug level, under [Cookies].
  **Layman:** Small hardening fixes so odd folder names or paths cannot change what a command does.
  Kind: security.
  Source: review-2026-11-23.
  Lanes: download-engine, media-info, platform, player.

- ✅ [SNAT-0104] **Fix fetch races and stale session state: formats and notes shared between fetches, history title and format read at completion time.**
  Review type: Codebase.
  - snatch/downloader.py:618,459 (medium, code B1 M + read L1 lead): two
    fetch workers reset and append to the same self.formats and
    fetch_notes; last finisher wins the preview; fix: build local lists
    and hand them to the main thread with a fetch-generation token.
  - snatch/downloader.py:1147-1149,882-901 (medium, code B1 M): a download records history title and format from session-wide values
    at completion; Ctrl+D or a Quick button assigns them before the Busy
    refusal; breaks INV-6; fix: snapshot title and format into
    DownloadJob in _start_download; move assignments after the Busy
    check.
  - snatch/downloader.py:1323 (low, read L1 lead): history_format saves
    the whole fallback selector string; fix: record the resolved format
    label.
  - snatch/downloader.py:571 (low, code B1 L): the thumbnail label stays
    at Loading... when no thumbnail is fetched; fix: set No thumbnail on
    those paths.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 57a3659: fetch generation token, history
  title/format snapshot at start, Busy check before assignments,
  readable format label, No thumbnail; verified by
  tests/test_review_batch3.py (red on old code).
  **Layman:** Starting a second fetch or download can mix up titles and formats in the list and in History.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine.

- ✅ [SNAT-0105] **Download process and queue lifecycle: reap yt-dlp after errors, reach ffmpeg children on cancel, keep failure reasons, log failures, protect queue.json.**
  Review type: Codebase.
  - snatch/downloader.py:1069 (medium, code B1 M): an exception after
    Popen reports failure but never terminates or reaps yt-dlp;
    text=True without encoding can raise UnicodeDecodeError; fix: stop
    job.proc in the except; pass encoding='utf-8', errors='replace'.
  - snatch/downloader.py:1201,1000 (medium, code B1 M): terminate and
    kill reach only yt-dlp, not ffmpeg children (INV-8); not confirmed
    that yt-dlp leaves them; fix: start_new_session=True with os.killpg
    on POSIX, job object on Windows.
  - snatch/downloader.py:1011,1060 (low, code B1 L): a cancel before
    job.proc is set gets only terminate(); worker proc.wait() has no
    timeout; fix: add the kill step and a bounded wait.
  - snatch/downloader.py:1173,1094,1332 (low, code B1 L):
    _queue_item_failed drops the message, so an all-failed queue still
    says All queued downloads finished!; fix: keep the reason on the
    row; word the completion by outcome.
  - snatch/downloader.py:1066-1067 (low, code B1 L): a non-zero yt-dlp
    exit is not logged though README promises the log notes what failed;
    fix: log.warning the exit code and last lines.
  - snatch/downloader.py:1233-1235 (low, code B1 L): a corrupt
    queue.json is overwritten by the next save; fix: rename it to .bad
    first.
  - snatch/downloader.py:1241 (low, code B1 L): two running copies: last
    writer of queue.json wins; fix: advisory lock or merge on save.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in ab63e93: own session + killpg on POSIX, reap after
  errors, utf-8/replace, bounded waits, exit logged, failure reasons and
  outcome wording, queue.json.bad; verified by test_review_batch3.py
  incl. a real sh/sleep child. Left: Windows job object; two running
  copies sharing queue.json (needs a lock/merge design).
  Leftovers done 2026-11-23 in 0cf0e08: Windows tree kill (taskkill /T
  /F; wintest showed a grandchild survives proc.kill() and dies with
  taskkill) and a snatch.lock instance lock (a second copy neither loads
  nor saves queue.json); verified by tests/test_review_batch7a.py.
  **Layman:** Cancelling or failing a download can leave helper programs running, and failed queue rows give no reason.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine, queue.

- ✅ [SNAT-0106] **History Open File opens the folder: record the downloaded file's path and merge the identical file and folder branches.**
  Review type: Codebase.
  - snatch/downloader.py (_download_complete) +
    snatch/tabs/history.py:149-152 (medium, verify V1 + read L2):
    _download_complete passes job.save_path (the folder) to
    _add_history_entry, so the file path is never recorded and the file
    and folder branches do the same thing; README promises both buttons;
    fix: record the final file path, then make Open File open it and
    Open Folder its folder; old entries fall back to the folder.
  - snatch/app.py:376,387-392, snatch/tabs/download.py:413-419,
    snatch/tabs/history.py:150-169 (low, code B2 L): open_path OSError
    is handled at one call site only, so a missing xdg-open fails
    silently; fix: one wrapper that shows the error.
  Records: docs/reviews/local/verify-delivery-2026-11-23/report.md;
    docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 5776880: yt-dlp writes the final path via
  --print-to-file after_move:filepath, recorded in history; Open File
  opens the file, old folder entries still open; identical branches
  merged. Left: the open_path error wrapper (low) not done. Verified by
  test_review_batch1.py; not run against live yt-dlp.
  Follow-up 2026-11-23 in addcebc: the open_path error wrapper is done
  as utils.open_or_report (History Open File and Open Folder, Download
  tab Open Folder, donate menu, log-folder offer); verified by
  test_review_batch3.py.
  **Layman:** The Open File button in History opens the folder instead of the file.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: history, download-engine.

- ✅ [SNAT-0107] **Search tab: bound the per-row upload-date fan-out, drop results of a cleared search, and make the date fetch accept bare video ids.**
  Review type: Codebase.
  - snatch/tabs/search.py:537,574 (medium, code B2 M + perf P2 M): every
    selection change starts a full yt-dlp extraction with no concurrency
    limit; up to 50 at 60 s each; fix: start the fetch only after the
    selection holds still about 300-400 ms (one cancellable after id)
    and run one at a time; measure the process count before and after.
  - snatch/tabs/search.py:483-487,516-524 (medium, code B2 M):
    _clear_search bumps _search_generation but _display_search_results
    and _search_error never check it; fix: pass the generation into
    _search_thread and drop stale results.
  - snatch/tabs/search.py:549 vs 596-599 (medium, read L2 + lead):
    _fetch_upload_date drops a bare video id that Play and Download
    accept, so that row never gets a date; fix: build the link through
    the same helper as _get_selected_search_url.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 9a68737: 350 ms debounce, one date extraction at a
  time (latest waits), stale search results dropped, shared _entry_url
  for bare ids; verified by test_review_batch3.py. Process count not
  measured against live yt-dlp.
  **Layman:** Arrowing through search results starts many yt-dlp runs at once, and a cleared search can still fill the list.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: search.

- ✅ [SNAT-0108] **Player: stop duplicate poll loops, match mpv replies by request_id, handle launch errors, quote --script-opts, fix mpv-bundle detection.**
  Review type: Codebase.
  - snatch/player.py:431 (medium, code B3 M): a late poll reply after a
    new player starts schedules a second permanent loop; the docstring
    and comment at :185-187 claim this is fixed; fix: capture proc in
    poll() and return when proc is not self.mpv_process.
  - snatch/player.py:254-265 (low, code B3 L + read L3 lead): an event
    line before the reply ends the read and the first line with data is
    taken as the reply; no request_id match; fix: send request_id and
    read until it matches or the cap is hit.
  - snatch/player.py:337 (low, code B3 L): post-kill wait is 3 s;
    contract says 2 s; fix: separate 2 s constant.
  - snatch/player.py:149 (medium, code B3 M): --script-opts takes a
    comma list so a yt-dlp path with a comma breaks playback; the fix at
    :159-163 was not applied here; fix: use --script-opts-append.
  - snatch/player.py:167-180 (low, read L3 lead): only FileNotFoundError
    is caught; a PermissionError leaves the socket dir behind and the
    button on Pause; fix: catch OSError and undo the UI changes.
  - snatch/player.py:36-37 + snatch/platform_utils.py:41-42 (low, read
    L3 lead): on Windows the message says restart the app twice; fix:
    say it once.
  - snatch/selftest.py:118-119 + snatch/platform_utils.py:377-381 (low,
    code B3 L + read L3 Q1 + L3 Q3 + L3 lead): the bundled-mpv self-test
    passes on a PATH mpv; find_mpv's bundled lookup has drifted from
    _find_bundled_binary and ignores bin/mpv/ on a Windows source run;
    fix: test resource_path directly; route find_mpv through the shared
    lookup (pinned by SNAT-0028 spec and STANDARDS).
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in e2cd27a: poll reply guarded by proc, request_id
  matching, --script-opts-append, any OSError at launch undone, mpv stop
  waits off the Tk thread, own 2 s kill wait, Windows hint once,
  find_mpv via shared lookup (_find_bundled_mpv) and self-test checks
  the bundle only; verified by test_review_batch3.py.
  **Layman:** Switching videos can leave several background pollers running, and some mpv start-up failures are not reported.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: player, platform.

- ✅ [SNAT-0109] **Offer Revert when the fetched yt-dlp will not run or the network check fails.**
  Review type: Codebase.
  - snatch/version.py:245-266,290-300 (medium, code B3 M): Revert is set
    only after both the local probe and the GitHub check succeed; a
    broken fetched copy returns early and offline the button is
    disabled, contradicting the dialog's own promise; fix: on any probe
    or network failure, if updated_ytdlp_path() is set, show the Revert
    action; check update_btn's starting state in app.py.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in ea6bc3b: _check_failed shows Revert on any probe
  or network failure when a fetched yt-dlp is in use; verified by
  test_review_batch3.py.
  **Layman:** If a downloaded yt-dlp breaks, the button to go back to the old one can disappear.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: update, version.

- ✅ [SNAT-0110] **UI state and release-on-close: theme switch during a download, non-numeric toggles in config, history cache, overlapping Media Info runs.**
  Review type: Codebase.
  - snatch/app.py:417-420 (medium, code B2 M + read L2 lead): theme
    rebuild leaves Cancel disabled and Download enabled during a running
    download; fix: re-apply button states after the rebuild when
    is_downloading.
  - snatch/app.py:93,101-102 (medium, code B2 M): a hand-edited
    non-numeric toggle value raises TclError in SnatchApp.__init__; fix:
    coerce each to 0 or 1 on load.
  - snatch/app.py:526 + snatch/tabs/history.py:17,67,77,94 (low, code B2
    L + perf P2 open + read L2): close clears the class attribute while
    instances assign self._history_cache, so the clear-on-close rule
    does nothing; fix: clear self._history_cache; say it is
    per-instance.
  - snatch/tabs/media_info.py:96-110 (low, code B2 L + perf P2 open): no
    guard against a second analysis; a slow earlier ffprobe can
    overwrite newer output; fix: generation token as Search uses.
  - snatch/widgets.py:122 (low, read L2 lead):
    str(widget).startswith(str(self)) also matches a sibling named
    frame2; fix: compare by path boundary or winfo_parent.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 55142ae: buttons re-applied after theme rebuild,
  toggle_value coercion, instance history cache cleared on close, Media
  Info generation token, wheel path-boundary; verified by
  test_review_batch3.py and a headless start with bad toggles.
  **Layman:** Changing theme mid-download loses the Cancel button, and a bad value in the settings file can stop the app starting.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: gui, tabs, memory.

- ✅ [SNAT-0111] **Fix the local-ci.sh gate: honest report under --no-act, visible pytest output, offline fallback, check git-calling tests under act.**
  Review type: Codebase.
  - scripts/local-ci.sh:174-198 (medium, code B4 M + read L5 lead): the
    coverage report is a fixed heredoc: --no-act never runs pytest,
    ruff, pip-audit or zizmor yet prints static-checks ran and LOCAL CI
    PASS; fix: pick the RAN HERE / NOT RUN text by $MODE; decide whether
    --no-act should run them natively.
  - scripts/local-ci.sh:157 (medium, code B4 M): --quiet hides which
    pytest test failed inside act; fix: drop --quiet or log to build/
    and print the tail on failure.
  - scripts/local-ci.sh:132 (low, code B4 L): an offline pull failure
    blocks the gate even with the runner image cached; fix: fall back to
    the cached base with a warning.
  - tests/test_package_install.py, tests/test_release_signing.py (low,
    code B4 INFO): literal git calls; unknown whether they skip, fail or
    pass vacuously under act; fix: run under act and record the result.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in e3893b5: --no-act report and final line honest,
  act output logged with tail on failure, offline fallback to cached
  runner image; git-calling tests already fall back at exit 128
  (verified from a .git-less export), no change needed; verified by a
  full local-ci.sh pass and shellcheck.
  **Layman:** The pre-push check can say it is safe to push after skipping the tests and hides why a test failed.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: build, ci.

- ✅ [SNAT-0112] **Fix release and build script bugs: sign-release publish order, appimage newer-distro timeouts, arch order, dead guard, version-drift regex, key folder mode, wplay.ps1.**
  Review type: Codebase.
  - scripts/check-appimage-newer-distro.sh:28-30,58,73 (medium, code B4
    M): image pull happens in create, which has no timeout; only start
    is bounded; fix: timeout the pull before create.
  - scripts/check-appimage-newer-distro.sh:62,79 (low, code B4 L):
    zypper output discarded; container-runtime errors 125-127 reported
    as self-test failure; fix: drop >/dev/null; add a case for 125-127.
  - scripts/sign-release.py:143-150 (low, code B4 L): release is
    published before verify-back, so a verify failure leaves a bad
    release public (matches SNAT-0038 4.8); fix: on failure after
    publishing, set --draft=true before fail().
  - scripts/build-linux.sh:26-40,66 (low, read L5 lead): the arch case
    runs before the Linux check, so macOS arm64 gets a misleading
    checksum error; fix: check the OS first.
  - scripts/fetch-binaries.sh:249-251 (low, read L5 Q4 + lead):
    exe_suffix guard is always true; the described case cannot happen;
    fix: drop the dead clause.
  - scripts/check-version-drift.sh:52,56,62 +
    .github/workflows/ci.yml:293 (low, code B4 L): version dots
    unescaped in grep/awk regexes; fix: escape the dots.
  - scripts/gen-signing-key.py:36 (low, read L5 lead): mkdir(mode=0o700,
    exist_ok=True) does not tighten an existing looser key folder; fix:
    chmod 0700 after mkdir.
  - scripts/wplay.ps1:4,9,12-14 (low, code B4 L + read L5 lead): exits 0
    after EXITED; a null $mei carries on; deletes every _MEI* folder in
    %TEMP%; fix: exit 1, stop on null, delete only its own folder.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 7cfe8e2: sign-release returns to draft on
  post-publish failure, appimage check pulls under timeout plus 125-127
  cases and zypper output, OS check before arch, dead exe_suffix guard
  removed, version dots escaped in the drift script and ci.yml, key
  folder chmod 0700, wplay.ps1 exit codes and own _MEI folder only;
  verified by shellcheck, a mock sign-release run, fake-podman runs, a
  drift mutation and a full local-ci.sh pass. wplay.ps1 and the ci.yml
  awk change are not exercised locally (SNAT-0130 covers the Windows
  run).
  **Layman:** Several build and release scripts can hang, publish a bad release, or give a wrong error message.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: build, release.

- ✅ [SNAT-0113] **Tests reach real places: add an autouse conftest fixture and block unused pytest plugins.**
  Review type: Test.
  One autouse fixture in tests/conftest.py fixes the first four per the
    synthesis.
  - tests/test_mpv_socket.py:164 (medium, tests c-002): leaks one
    snatch-mpv-* folder per run into the real runtime dir (29 to 30
    confirmed); fix: XDG_RUNTIME_DIR to tmp_path in the host fixture;
    remove the saved folder.
  - tests/test_binary_resolution.py:27,38 (medium, tests c-001):
    user_bin_dir() creates bin/updated inside the checkout; fix:
    monkeypatch app_data_dir to tmp_path.
  - tests/test_selftest.py:24,33,44 (medium, tests c-003): reads an
    exported SNATCH_SELFTEST_HTTPS_URL; with it set and no network
    test_a_source_run_passes fails; fix: delenv in an autouse fixture.
  - tests/test_logging_setup.py:70 (low, tests c-001): snatch logger
    level left at WARNING (latent); fix: save and restore logger.level.
  - tests/test_release_signing.py:61 (low, tests c-002 open question):
    git-less fallback scans every file under the repo root, including
    real data files and untracked trees; only prints names; fix:
    restrict to tracked or known paths; run in that case.
  - pyproject.toml addopts or scripts/local-ci.sh (low, tests synthesis
    dim 12): autoloaded xvfb, pytest-qt, anyio and asyncio plugins slow
    the suite (2.26 s to 1.61 s, 125 MB to 73 MB when off) and write a
    Mesa cache; fix: -p no:xvfb -p no:pytestqt -p no:anyio -p
    no:asyncio, keep pytest-randomly.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in dfb9f4e: autouse conftest fixture isolates
  XDG_RUNTIME_DIR, the app-data dir, SNATCH_* env and the logger level;
  pyproject addopts drop the xvfb, pytestqt, anyio and asyncio plugins;
  verified by no new snatch-mpv-* folders and no bin/updated after a
  run, and a pass with SNATCH_LOG and SNATCH_SELFTEST_HTTPS_URL
  exported. The leftover empty snatch-mpv-* folders were removed with
  rmdir. The test_release_signing git-less fallback scan moves to
  SNAT-0126.
  **Layman:** Some tests leave folders in the real runtime directory and depend on your environment.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests.

- ✅ [SNAT-0114] **Strengthen weak test assertions: log_location, binary_resolution PATH step, https_only coverage, unremovable mpv folder.**
  Review type: Test.
  - tests/test_log_location.py:49-51,61 (medium, tests c-001): the
    written and empty answers both contain the path, so swapped or
    merged answers pass; fix: assert 'Nothing has been recorded' present
    or absent.
  - tests/test_binary_resolution.py:112 (low, tests c-001 (orchestrator
    re-ranked; PATH step covered in test_package_install)): assert
    pu.find_ytdlp() cannot fail; fix: monkeypatch shutil.which and
    assert equality.
  - tests/test_https_only.py:43 (medium, tests c-001): only urlopen and
    OPENER.open spellings, inside function bodies, are flagged; fix:
    flag imports of urllib.request, http.client or requests outside
    version.py, or narrow the docstring.
  - tests/test_mpv_socket.py:164 (low, tests c-002): covers a missing
    folder, not one that cannot be removed (PermissionError); fix: use a
    child of a 0o500 folder in tmp_path; skip as root.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in c854fe4 (log_location part in a03b237): PATH-step
  assertion, https_only import scan, unremovable-folder mpv test;
  verified by mutations.
  **Layman:** A few tests pass even when the thing they claim to check is broken.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests.

- ✅ [SNAT-0115] **Add tests for the untested code the review named: cookies.py first, then update_dialog, media_info, history, widgets, app.**
  Review type: Test.
  - snatch/cookies.py (medium, tests synthesis coverage): 18% line
    coverage; the next gap after the two security tests; fix: tests for
    profile discovery, DB copy and failure paths.
  - tabs/download.py, widgets.py, update_dialog.py, tabs/media_info.py,
    tabs/history.py, app.py (low, tests synthesis coverage): 8%, 17%,
    21%, 24%, 25%, 27% (48% overall); mostly GUI code pyproject.toml
    puts out of scope; fix: pick the logic that can be tested headless.
  - 45 spec invariants (low, verify delivery unverified): only run at
    rung 1; assertions not read; fix: read each assertion against its
    invariant.
  Records: docs/reviews/local/review-tests-2026-11-23/message-1.md;
    docs/reviews/local/verify-delivery-2026-11-23/report.md
    (gitignored).
  Fixed 2026-11-23 in 10edf72 and 6956733: cookies.py 53% to 97%
  line+branch coverage, tabs/history.py 40% to 64%, tabs/media_info.py
  27% to 61%. Not added: tests that drive the Tk window itself (widgets,
  update_dialog, app, tabs/download), which pyproject.toml places out of
  the suite's scope.
  **Layman:** Large parts of the program have no automatic tests.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: tests.

- ✅ [SNAT-0116] **Fix README and docs that promise what the code does not: Check version, progress bar, drag-and-drop, STANDARDS callers, building.md and spec docstring.**
  Review type: Document.
  - README.md (Something's not working) (medium, verify V4): 'Click
    Check version' matches no control; the check runs at startup and the
    button reads Up to date or Update to; fix: reword to the real
    labels.
  - README.md (queue) (medium, verify V5): 'progress bar for each' but
    there is one shared bar and rows show Status text; fix: reword, or
    add per-row progress.
  - README.md (Tumbleweed section) (medium, verify V6): HAS_DND is False
    without tkinterdnd2; no caveat; only the URL box is a drop target,
    not the window; fix: add the caveat and correct 'window'.
  - STANDARDS.md:425 (low, code B2 L): says _save_config has two
    callers; there are four; fix: update the statement.
  - docs/building.md:9, pyinstaller.spec docstring (low, code B4 L):
    fetch-binaries.sh is said to fetch only yt-dlp, ffmpeg and ffprobe;
    it also fetches qjs and, on Windows, mpv; fix: list all.
  Records: docs/reviews/local/verify-delivery-2026-11-23/report.md;
    docs/reviews/local/review-code-2026-11-23/message-1.md (gitignored).
  Fixed 2026-11-23 in a293765: README update-button labels, shared
  progress bar, Tumbleweed drag-and-drop caveat; STANDARDS 7.3 callers;
  building.md and spec docstring list qjs/mpv; verified by check-doc.py
  and local-ci --lint.
  **Layman:** The README describes a button, a progress bar and drag-and-drop that do not work the way it says.
  Kind: doc-fix.
  Source: review-2026-11-23.
  Lanes: docs, readme.

- ✅ [SNAT-0117] **SponsorBlock: cut only sponsor reads, as the README promises.**
  Review type: Codebase.
  Decided by the user 2026-11-23: cut only sponsor reads
    (--sponsorblock-remove sponsor); README wording stays.
  - snatch/downloader.py (_download_cmd) (medium, verify V2):
    --sponsorblock-remove all cuts intros, outros, self-promotion,
    reminders, previews and off-topic music, not only sponsor reads;
    fix: pass --sponsorblock-remove sponsor, or reword the README and
    the toggle.
  Records: docs/reviews/local/verify-delivery-2026-11-23/report.md
    (gitignored).
  Fixed 2026-11-23 in 5776880: --sponsorblock-remove sponsor; verified
  by test_sponsorblock_cuts_only_sponsor_reads; README says only sponsor
  reads are cut.
  **Layman:** The README says sponsor reads are cut, but the download also cuts intros, outros and more.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine, readme.

- ✅ [SNAT-0118] **Fix stale or history-only comments in the download engine, cookies and utils.**
  Review type: Debt.
  - snatch/downloader.py:283-285 (medium, read L1): says
    _download_thread takes eight parameters; it takes job; fix: point
    the reason at DownloadJob's constructor or drop it.
  - snatch/cookies.py:125 and docstring 60-61 (low, read L1): 'falls
    back' but the function returns None, which the docstring calls
    failure; fix: document that only Firefox is extracted and None also
    means unsupported.
  - snatch/downloader.py:1039,1113 (low, read L1): repeat the 150 ms
    value of PROGRESS_THROTTLE_SEC; fix: name the constant.
  - snatch/downloader.py:650-659,467-473,491-496,546-552,346-348,
    cookies.py:120-121, utils.py:21-41 (low, read L1): comments bury
    today's rule under how code used to fail; fix: state the rule in one
    line, move history to the commit or ticket.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 771a484: downloader, cookies, utils comments state
  the rule; verified by suite and py_compile.
  **Layman:** Comments in the download code describe old behaviour and could mislead the next editor.
  Kind: doc-fix.
  Source: review-2026-11-23.
  Lanes: download-engine, cookies, utils.

- ✅ [SNAT-0119] **Fix stale comments in player, platform_utils and the update modules.**
  Review type: Debt.
  - snatch/player.py:117-118 (medium, read L3): history comment calls
    the st_uid check moot but lines 124-126 still run it; fix: say why
    the fallback checks ownership.
  - snatch/player.py:235 (medium, read L3): docstring says it returns
    the response; it returns the first reply with data, else None; fix:
    document that.
  - snatch/player.py:24 (medium, read L3): says mpv is never bundled;
    the Windows build bundles it; fix: say bundled on Windows only.
  - snatch/player.py:226 (low, read L3): 'swallows everything' is false;
    controls are disabled in tabs/search.py:317; fix: fix and point
    there.
  - snatch/player.py:64 (low, read L3): host list omits browser_var,
    cancel_download, _play_search_result, fullscreen_btn; fix: complete
    it.
  - snatch/platform_utils.py:231-242 (low, read L3): rule buried under
    history; fix: keep rule and one reason clause.
  - snatch/version.py:1,158-161 (medium, read L4): docstring says yt-dlp
    only; mixin also does Snatch update and _open_https; host list
    incomplete; fix: widen and complete.
  - snatch/version.py:528,388,333-336,359-366,445-447,470-472 (low, read
    L4): comments refer to handlers or calls that no longer exist; fix:
    keep the current must-agree rule, drop history.
  - snatch/self_update.py:81 (low, read L4): notes comment says every
    version since ours but find_offer sets the raw body; fix: say raw
    until with_notes runs.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in e571f77: player, platform_utils, version,
  self_update comments; verified by suite and py_compile.
  **Layman:** Comments in the player and update code are out of date and could mislead.
  Kind: doc-fix.
  Source: review-2026-11-23.
  Lanes: player, platform, update.

- ✅ [SNAT-0120] **Fix stale comments in build scripts, ci.yml and spec files; add pointers between hand-kept lists.**
  Review type: Debt.
  - scripts/fetch-binaries.sh:38 (medium, read L5): says mpv name
    resolved at fetch time; it is pinned; fix: delete the clause.
  - scripts/verify_platform_utils.py:6,34,57-59 (medium, read L5):
    docstring says it runs post-PyInstaller (it does not); line cites
    rot; fix: say it runs before PyInstaller; name scripts not lines.
  - .github/workflows/ci.yml:152,3 (medium, code B4 L + read L5): says
    CI never executes the AppImage (build-linux.sh:158 does); header
    says every job delegates to scripts; fix: correct both.
  - pyinstaller.spec:39,28,136,5; fetch-binaries.sh:2,26,66,144,252;
    ci.yml:315, sign-release.py:41; lock-requirements.sh:22 vs ci.yml
    python-version (low, read L5): hand-kept binary, release-file and
    Python-version lists with one-way pointers; header omits qjs and
    mpv; says workflow downloads; date on digests stale; history
    paragraph; update-ytdlp-pin edits lines by pattern; fix: add
    reciprocal comments, fix wording, drop history.
  - scripts/apt-install.sh:17, check-version-drift.sh:31,62,
    verify_permissions.py:46-52,72-90 (low, read L5): says Both call
    sites (three); check() args misdescribed; hard-coded cookies.txt and
    config.json against a comment saying no registration is needed; fix:
    fix the wording; state or derive the names.
  - scripts/wplay.ps1:1,19 (medium, read L5): no header; purpose, setup
    and the kill of running copies unstated; duplicate yt-dlp and mpv
    branches; fix: add a header.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in f2b5f5e: build/CI/check script comments,
  reciprocal pointers, wplay.ps1 header; verified by running both verify
  scripts, bash -n, YAML parse, local-ci --lint.
  **Layman:** Comments in the build scripts say things that are no longer true and lists that must match do not point at each other.
  Kind: doc-fix.
  Source: review-2026-11-23.
  Lanes: build, ci, packaging.

- ✅ [SNAT-0121] **Replace hand-kept numbers and lists with names: tab indices, toggle list, treeview columns, wrap width, misleading constant and default names.**
  Review type: Debt.
  - snatch/app.py:465-468,472,478,341-359 + tabs/search.py:610,621
    (medium, read L2): tab positions typed as numbers; last_tab also a
    number; fix: keep each tab frame and select by frame.
  - snatch/app.py:363 (medium, read L2): hand-kept toggle name list must
    match download.py:324-342; stale watcher after theme switch; fix:
    record each ToggleSwitch when created and clean up from that record.
  - snatch/downloader.py:819-820,870,1396-1397 + tabs/history.py:147,163
    (low, read L1 + L2): tree columns read by position; '[x]'/'[ ]'
    repeated five times; fix: read by column name or name the positions
    once.
  - snatch/app.py:48,54,281 (medium, read L2): DISCLAIMER_WRAP_PX worked
    out by hand from minsize and padding; fix: derive from named
    constants.
  - snatch/tabs/search.py:25 (low, read L2): LONG_MIN_SEC means the
    longest Medium video (20:00 is Medium); fix: rename.
  - snatch/widgets.py:138 (low, read L2): ToggleSwitch default labels
    belong to one switch; fix: make labels required.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in f5d3c02: tab frames, recorded toggles (labels
  required), trees read by column name, derived wrap width,
  MEDIUM_MAX_SEC. last_tab stays a number in config.json by design (file
  format); verified by tests/test_tree_columns.py, suite, local-ci
  --lint.
  **Layman:** Tab positions and column numbers are typed by hand in many places, so adding one can quietly break others.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: gui, tabs.

- ✅ [SNAT-0122] **Remove duplicated helpers: URL check, nothing-selected guard, queue-row builder, playlist test, Escape binding, JSON loaders, version parsing, path expressions.**
  Review type: Debt.
  - snatch/downloader.py:377,918-923,1214-1219 (low, read L1):
    empty/invalid URL check written three times with different wording;
    message says HTTP/HTTPS though ytsearch: passes; fix: one
    main-thread helper.
  - snatch/tabs/search.py:605-629 (low, read L2): nothing-selected guard
    three times; fix: have the lookup show the message.
  - snatch/downloader.py:104,1221,1415 (medium, read L1): three
    queue-row builders; one hard-codes [:60] instead of
    QUEUE_TITLE_CHARS; fix: one helper using the constant.
  - snatch/downloader.py:526-527,553,598 (low, read L1): is-playlist
    test written three times; fix: one predicate.
  - snatch/player.py:215 + snatch/app.py:184 (medium, read L3): two
    hand-kept Escape bindings; app.py has no pointer; fix: one method
    called from both.
  - snatch/app.py:223-236, tabs/history.py:68-72,
    downloader.py:1228-1236 (medium, read L2): three JSON readers that
    log differently; fix: one shared reader in utils; keep method names
    (tests call _load_config).
  - snatch/version.py:71-72, self_update.py:85,151,154 (+
    platform_utils.updated_ytdlp_path vs version.py:476-477 filename,
    unchecked) (medium, read L4): version-to-tuple parsing written four
    times; with_notes repeats the regex; fix: one shared tag/version
    parser (SNAT-0038 names newer_app_version, keep it).
  - snatch/platform_utils.py:178,269,296,291,313,378 (low, read L3
    (tool)): dirname chain and .exe suffix repeated; fix: two small
    helpers.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 1cbc4c3: shared URL check, queue_row,
  is_playlist_data, _bind_escape, read_json_file,
  version_tuple/tag_version, project_root/exe_name, search
  nothing-selected message; verified by tests/test_shared_helpers.py,
  suite, local-ci --lint. Left: the message still says HTTP/HTTPS where
  ytsearch: also passes (text kept so behaviour does not change;
  SNAT-0123 renames the check).
  **Layman:** The same small logic is written several times and has already drifted apart in places.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: download-engine, gui, update, platform.

- ✅ [SNAT-0123] **Rename misleading names: script_dir, check_nodejs, _is_valid_url, the two _expected_digest functions, yt-dlp version names, and merge the two probe timeouts.**
  Review type: Debt.
  - snatch/app.py:72, downloader.py:336, app.py:86, tabs/download.py:378
    (medium, read L1 Q3 + L2 Q3): script_dir holds the user-data folder;
    cookies.txt path built in three places (pinned by
    test_package_install.py:303, SNAT-0001 plan); fix: rename to
    data_dir; build the cookies path once.
  - snatch/downloader.py:342 (low, read L1): check_nodejs checks any JS
    runtime (caller app.py:177); fix: rename.
  - snatch/downloader.py:244 (low, read L1): _is_valid_url also passes
    ytsearch: strings; fix: rename or add a URL-only check.
  - snatch/self_update.py:206 vs snatch/version.py:114 (low, read L4):
    two different _expected_digest functions; fix: rename
    (test_update_promotion.py:84-111 calls version's).
  - snatch/version.py:233 (low, read L4): check_version,
    current_version, latest_version, update_btn mean yt-dlp in a module
    that also checks Snatch; fix: put ytdlp in the names; host sets them
    in app.py.
  - snatch/version.py:24,44,244,453 (medium, read L4):
    VERSION_PROBE_TIMEOUT_SEC 10 and YTDLP_PROBE_TIMEOUT 30 time the
    same --version command; fix: merge, or comment why a fresh download
    needs longer.
  - snatch/self_update.py:244 (low, read L4): Snatch's 150 MB download
    reuses YTDLP_CHUNK_BYTES and UPDATE_CHECK_TIMEOUT_SEC (pinned by
    SNAT-0038 spec); fix: give self_update its own constants.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 102fbe8: script_dir->data_dir (cookies path once),
  check_js_runtime, two digest functions renamed, ytdlp-prefixed version
  names, probe timeout comment (kept 30 s vs 10 s, reason now stated);
  verified by suite and local-ci --lint. Deliberately left:
  _is_valid_url name (named in CLAUDE.md, STANDARDS 5.1, SNAT-0069 spec,
  many tests; docstring says search queries pass) and self_update's own
  chunk/timeout constants (SNAT-0038 spec pins YTDLP_CHUNK_BYTES and
  UPDATE_CHECK_TIMEOUT_SEC; needs a spec amendment, a user call).
  **Layman:** Several names say something other than what the code does, which invites mistakes.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: download-engine, update.

- ✅ [SNAT-0124] **Share the build self-test block, curl policy and changelog check across scripts; rename the ci.yml import step; split local-ci.sh.**
  Review type: Debt.
  - scripts/build-linux.sh:152-163, build-macos.sh:35-46,
    build-windows.sh:29-40 (medium, read L5): self-test block copied
    three times; comments drifted; fix: one shared script taking binary
    and label.
  - scripts/build-linux.sh:47, fetch-binaries.sh:182-184,
    update-ytdlp-pin.sh:55-56 (low, read L5): HTTPS-only curl policy
    three times; retry-delay differs; fix: comment each with STANDARDS
    5.2 and the others, or share one function (ADR-0001 names
    digest_for).
  - scripts/check-version-drift.sh:62 and
    .github/workflows/ci.yml:292-296 (low, read L5): changelog section
    found two different ways; fix: comment at each naming the other, or
    share.
  - .github/workflows/ci.yml:172 (low, read L5): step imports 9 modules
    but is named Import every module; selftest MODULES lists more; fix:
    rename.
  - scripts/local-ci.sh:18-162 (medium, read L5 Q2): one if-act branch
    spans 80 lines and three nesting levels; fix: move version check,
    socket setup and prepare_runner_image to top-level functions.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in 56f656b and fcfee89: scripts/selftest-binary.sh,
  https-curl.sh and changelog-section.sh shared by the build scripts,
  drift check and ci.yml release job; ci.yml import step renamed;
  local-ci.sh act branch split into named functions. Verified by
  shellcheck, check-version-drift.sh, suite, local-ci --lint and a
  native local-ci --no-act run (real AppImage build with the shared
  self-test passed). The act run of the real workflow stopped at
  static-checks on test_stopping_a_download_reaches_its_ffmpeg_child
  (the sleep child is not reaped inside the act container); 515 other
  tests passed there and the test passes in the normal suite, so
  build-linux did not run under act.
  **Layman:** The same build checks are copied across several scripts and have started to differ.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: build, ci.

- ✅ [SNAT-0125] **Split _fetch_formats_thread (thumbnail fetch, format-row building) and the other long functions.**
  Review type: Debt.
  - snatch/downloader.py:456-697 (medium, read L1 Q2): does seven jobs;
    data replaced in two places; test_parser_shapes.py:66-81 and the
    thread-discipline walker read its source text; fix: extract
    thumbnail fetch and row building, move the source-text asserts with
    them (see the parser_shapes item).
  - snatch/app.py:79-166 (medium, read L2 Q2): saved settings read at
    scattered points; browser_var set twice; STANDARDS:53 says all init
    is in __init__; fix: gather reads into one block beside
    _save_config's list (unsure it satisfies STANDARDS).
  - snatch/player.py:107-129,177-180,350-354 (low, read L3 Q2): 12-line
    history comment inside _play_in_mpv and socket teardown written
    twice; fix: one pair of create and teardown helpers.
  Records: docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in c4ab012: _fetch_formats_thread split
  (_fetch_thumbnail, _parse_format_rows; source-text assert moved),
  player socket-folder create/teardown helpers; verified by suite and
  tests/test_shared_helpers.py. Left: gathering the saved-settings reads
  in SnatchApp.__init__ (the review was unsure it fits STANDARDS' rule
  that init stays in __init__; a user call).
  **Layman:** A very long function that does seven jobs is hard to change safely.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: download-engine, gui, player.

- ✅ [SNAT-0126] **Dead code and style leftovers: unused imports and variable, E302, unreferenced icons, default-bound lambdas per STANDARDS 4.1 rule 5.**
  Review type: Debt.
  Not placed as findings: cookie_fallback_used and is_playlist were not
    reported dead by any review (see the excluded file note).
  - snatch/__init__.py:6 (low, read L2 (tool: unused import)): DND_TEXT
    and TkinterDnD imported only to test presence; fix: keep as a
    labelled probe or use importlib.
  - snatch/__main__.py:31 (low, read L2 (tool)): app = SnatchApp(root)
    is unused; fix: drop the name.
  - snatch/utils.py:116 (low, read L1 (tool)): E302 missing blank lines;
    fix: fix.
  - pyinstaller.spec icon_48.png, icon_64.png (low, code B4 INFO):
    bundled but nothing under snatch/ references them; fix: remove or
    document.
  - snatch/downloader.py:567-569,609,612,1030,1065,1067,1072;
    tabs/search.py:443,449,463,475; tabs/media_info.py:131;
    update_dialog.py:123,128,133,135 (low, code B1 L + code B2 L): bare
    lambdas breach STANDARDS 4.1 rule 5 (no current bug); fix:
    default-bind each value read.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  - snatch/app.py:97,125, downloader.py:458/483/539/1338/1360
    (low, readability pre-pass vulture; grep 2026-11-23 found no read):
    cookie_fallback_used and is_playlist are written, never read; fix:
    remove both, or read them where intended.
  Added 2026-11-23 from SNAT-0113: tests/test_release_signing.py's
  git-less fallback (_tracked_files) scans every file under the tree, so
  an untracked third-party PEM under build/, .venv or archive/ could
  fail it; fix: skip gitignored and virtual-env trees in the fallback.
  Fixed 2026-11-23 in HEAD commit "SNAT-0126": unused app name, DND
  probe labelled, E302, icons dropped from pyinstaller datas (still used
  by distro packages), all root.after lambdas default-bound,
  cookie_fallback_used and is_playlist removed, test_release_signing
  fallback skips build/venv/archive trees; verified by full suite and
  local-ci --lint.
  **Layman:** Small leftovers: unused code, a formatting slip, and callbacks that do not follow the project's own rule.
  Kind: refactor.
  Source: review-2026-11-23.
  Lanes: gui, download-engine, packaging.

- ✅ [SNAT-0127] **Measure before fixing (download engine): progress-line rate, indeterminate bar step, thumbnail ordering, playlist memory, queue redraw, info-json reuse.**
  Review type: Codebase.
  Each entry carries its measure-with line; none is fixed until
    measured.
  - snatch/downloader.py:970 (medium, perf P1 (PQ2)): --newline prints
    every progress line, each decoded and regex-searched on a worker
    holding the GIL; fix: --progress-delta 0.15 if the system yt-dlp has
    it; measure with: pipe argv through pv -l and py-spy top with 1 and
    3 jobs; fix: measure first.
  - snatch/downloader.py:393,1109 (medium, perf P1):
    progress_bar.start(15) redraws about 67 times a second for the whole
    fetch and merge; fix: a named constant near 50 ms; measure with:
    pidstat -u 1 -p PID, 15 vs 50 alternately; fix: measure first.
  - snatch/downloader.py:575 (medium, perf P1 (P4)): thumbnail GET runs
    before the format list is scheduled; fix: schedule UI first or fetch
    on its own thread; measure with: count round trips before
    _update_format_list; fix: measure first.
  - snatch/downloader.py:1339 (medium, perf P1 (P6)): playlist_entries
    keeps whole entry dicts, stdout string kept beside parsed data; fix:
    4-field dict, del result; measure with: tracemalloc or memray, ps -o
    rss over repeated fetches; fix: measure first.
  - snatch/downloader.py:968 (low, perf P1): download re-runs a full
    extraction; fix: --load-info-json (large; cookies may differ);
    measure with: time -v with and without; fix: measure first.
  - snatch/downloader.py:1120,1121,1125,1222 (low, perf P1): redraw does
    Tcl calls and two queue scans per 150 ms; each single add rebuilds
    the tree; fix: skip unchanged rows, insert one row; measure with:
    py-spy on a 1000-row queue, perf_counter around the add; fix:
    measure first.
  - snatch/downloader.py (download_queue) (low, perf P1 open): Done rows
    stay for the whole session, unbounded; fix: measure with: rss after
    a long session.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in eaa12c6: thumbnail fetch moved after the format
  list is scheduled (measured 0.74-0.98 s over 5 real YouTube
  thumbnails, 10 s cap on a stall); verified by
  test_formats_are_shown_before_the_thumbnail_is_fetched, red before,
  green after. Dropped on measure: (a) --newline rate: 200 MB local
  download printed 61 progress lines (about 20/s worst case), so reader
  cost is negligible; no --progress-delta. (b) progress_bar.start(15):
  app CPU 2.0/2.0/2.2 % at 15 ms vs 1.7/1.5/1.7 % at 50 ms, Xvfb 0.5 vs
  0.3-0.5 % (6 s runs, quiet-machine); a 0.4-point gap. (c)
  playlist_entries: 100 flat entries parse to 226 KB (about 2.3 KB
  each), replaced on the next fetch, no growth; SNAT-0093's
  --flat-playlist already cut the payload. (d) --load-info-json: not
  adopted, format URLs expire and cookies may differ, risk outweighs one
  extraction; not timed. (e) queue redraw: full tree rebuild of 1000
  rows 6.4 ms, _show_queue_progress with 3 running and 1000 rows 0.16 ms
  per call (SNAT-0107-era per-row _set_row_status already redraws only
  running rows). (f) Done rows: 1000 queue rows hold 314 KB.
  **Layman:** Possible speed and memory costs in downloading; each must be timed first so only real ones get fixed.
  Kind: perf.
  Source: review-2026-11-23.
  Lanes: download-engine.

- ✅ [SNAT-0128] **Measure before fixing (UI): ffprobe at launch and theme switch, bind_all leak, Donate menu, _layout twice, theme rebuild cost.**
  Review type: Codebase.
  Each entry carries its measure-with line; none is fixed until
    measured.
  - snatch/tabs/media_info.py:76 (medium, perf P2 (P1) + read L2 lead):
    ffprobe runs at every launch and theme switch for a tab usually
    hidden; fix: reuse last output on a switch, probe on first tab
    select; measure with: strace -f -e trace=execve, exec-to-window
    timing as SNAT-0026; fix: measure first.
  - snatch/widgets.py:105 (low, perf P2 (P6)): each theme switch leaves
    three Tcl bind_all commands and keeps dead wrappers; fix: bind once;
    measure with: len(info commands) and RSS over 50 _change_theme();
    fix: measure first.
  - snatch/app.py:371 (low, perf P2 (P6)): each Donate click builds a
    Menu nothing destroys; fix: build once; measure with:
    len(donate_btn.winfo_children()) after N clicks; fix: measure first.
  - snatch/widgets.py:100 (low, perf P2 (P3)): _layout runs twice per
    resize step and repeats packing; fix: return early when unchanged;
    measure with: count _layout calls in a scripted resize; fix: measure
    first.
  - snatch/app.py:419 (low, perf P2 (P5)): theme switch rebuilds every
    widget and refills history twice; fix: only if measured slow,
    restyle in place; measure with: perf_counter around _change_theme,
    py-spy record; fix: measure first.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/review-readability-2026-11-23/message-1.md
    (gitignored).
  Closed 2026-11-23 with no code change; every candidate measured small
  (counts exact, timings under quiet-machine except the theme-switch
  time). ffprobe: one process per launch with a remembered file plus one
  per theme switch (51 execs over launch plus 50 switches by strace), 90
  ms warm / 151 ms cold on a 2 s clip, on a background thread. bind_all:
  +3 Tcl commands per theme switch (457 to 607 over 50), RSS about 1 KB
  per switch. Donate: one Menu per click, +10 KB RSS each (500 clicks
  +4964 KB). _layout: 62 calls over 30 resize steps (2 per step), 12 us
  per call. Theme rebuild: 150 ms median, 232 ms max over 50 switches,
  measured on a loaded machine (not re-timed quiet); one click, not felt
  as a freeze. None justify the change.
  Two small leaks fixed 2026-11-23 despite "dropped, small", since the
  user asked for leaks to be fixed. (1) Theme switch: true source is
  tkinter's bind_all, which registers its command on the root with no
  cleanup, so ScrollableFrame.destroy never freed the 3 _on_wheel
  commands (and each held the dead frame). 2 switches: +6 named Tcl
  commands before, +0 after. Fixed in f083bc1 (ScrollableFrame.destroy
  unbinds if still ours and deletes them). (2) Donate: one tk.Menu per
  click, never destroyed. 20 clicks: 20 children and +60 commands
  before; 1 child and constant after. Fixed in 88bcc31. Tests
  tests/test_widget_leaks.py (headless Tk, skipped with no display) fail
  on old code, pass on new.
  **Layman:** Possible small costs in the window code; each must be measured first.
  Kind: perf.
  Source: review-2026-11-23.
  Lanes: gui, tabs.

- ✅ [SNAT-0129] **Measure before fixing (player and update): poll cost, stop wait, skipped-version fetch, per-launch API calls, cleanup_stale on the GUI thread.**
  Review type: Codebase.
  Each entry carries its measure-with line; none is fixed until
    measured.
  - snatch/player.py:421,445 (medium, perf P3 (P3) + P1 L): every poll
    starts a thread and two socket connects and sets Tk vars unchanged;
    keeps polling while hidden; fix: one connection, skip unchanged
    sets, slower when hidden, or observe_property; measure with: pidstat
    -t -p PID 1 over 10 min, py-spy record --idle; fix: measure first.
  - snatch/player.py:331 (medium, perf P3 (P4)): _stop_player blocks the
    GUI thread up to 3 s then 3 s more; fix: wait on a daemon thread,
    keep synchronous in _shutdown_state; measure with: time.monotonic
    around it under SNATCH_LOG=1; fix: measure first.
  - snatch/version.py:192 (medium, perf P3 (P7)): with_notes fetches the
    30-release list before the skipped-version check on every launch;
    fix: check dismissed_app_version first; measure with: count requests
    per launch in _open_https; fix: measure first.
  - snatch/version.py:270 (medium, perf P3 (P7)): two or three
    unauthenticated GitHub API calls per launch, nothing remembered;
    fix: ETag/If-None-Match or stored last-check time; measure with:
    same request count; fix: measure first.
  - snatch/update_installer.py:207, snatch/app.py:119 (medium, perf P3
    (P4) + P2 info): cleanup_stale lists the AppImage's folder (maybe
    ~/Downloads) on the GUI thread before the window shows; fix: daemon
    thread after startup; measure with: perf_counter in a 10,000-file
    folder, strace -c; fix: measure first.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md
    (gitignored).
  Fixed 2026-11-23 in c4b2874: a dismissed update no longer fetches the
  30-release notes list (requests per launch for the app update check 2
  to 1; yt-dlp check is a separate 1); verified by
  test_dismissed_version_fetches_no_release_notes, red (2 requests)
  before, green after. Already fixed earlier: _stop_player no longer
  blocks the Tk thread (SNAT-0108, e2cd27a). Dropped on measure:
  per-launch API calls beyond that (2 requests, far under the 60/h
  limit; ETag state not worth it); cleanup_stale on a 10,000-file folder
  4.6-5.3 ms; poll cost: 2 polls per second playing, 1 paused, 2 socket
  connects and 1 thread each (SNAT-0108 already slowed the paused poll);
  CPU for the poll not measured (the headless rig could not drive worker
  callbacks without mainloop), the count is small enough to drop.
  **Layman:** Possible idle-CPU and start-up costs in the player and update checks; each must be measured first.
  Kind: perf.
  Source: review-2026-11-23.
  Lanes: player, update.

- ✅ [SNAT-0130] **Run the checks nobody could run: xdg-open --, Windows console flash, Windows temp-file exec, ARM AppImage name, old-client manifest format, and the not-run delivery list.**
  Review type: Codebase.
  Unverified: none of these has been observed to fail; decide which are
    worth a run.
  - snatch/platform_utils.py:413,415 (medium, code B3 open question 1):
    does xdg-open (older xdg-utils) or macOS open accept --; if not
    every open_path fails silently; fix: test on an older xdg-utils.
  - snatch/downloader.py:417,1000 (medium, code B1 M (unverified)): no
    CREATE_NO_WINDOW; Windows may flash a console per probe and
    download; fix: test on the Windows box; add
    creationflags=CREATE_NO_WINDOW if so.
  - snatch/version.py:493,519 (low, code B3 open question 2): Windows
    probe runs a temp file with no .exe extension; fix: verify
    CreateProcess runs it.
  - snatch/update_installer.py:109 (low, code B3 open question 4):
    platform.machine() aarch64 vs the AppImage name on ARM; fix: check
    the build's name.
  - docs/specs/SNAT-0038 dim 17 (low, code B3 open question 3): an old
    client rejects a snatch-update 2 manifest as unverifiable; spec
    silent on fallback to the release page; fix: decide and record.
  - verify-delivery not run list (low, verify delivery): self-update
    install and relaunch, real drag-and-drop, fullscreen, subtitles,
    Firefox and player cookies, playlists, Windows/macOS/AppImage
    builds, zypper steps, QuickJS runtime, SNAT-0028 INV-14/15; fix:
    schedule each as a run.
  Records: docs/reviews/local/review-code-2026-11-23/message-1.md;
    docs/reviews/local/verify-delivery-2026-11-23/report.md
    (gitignored).
  Checks run 2026-11-23. (1) xdg-open rejects `--`: podman runs of
  xdg-utils 1.1.3 on Ubuntu 22.04, Ubuntu 24.04 and Debian 12 each print
  "xdg-open: unexpected option '--'" and exit 1, so
  platform_utils.open_path's Open File / Open Folder fails silently
  there; fix: drop `--` for xdg-open and make a target starting with `-`
  safe (absolute realpath). (2) Windows console windows: a pythonw
  parent on wintest spawning a console program got a ConsoleWindowClass
  window without CREATE_NO_WINDOW and none with it; no subprocess call
  in snatch/ passes it (downloader probe and download, version,
  selftest, media_info, search, player); fix: one no_window_kwargs()
  helper in platform_utils spread into each call. (3) wplay.ps1 not run:
  needs a release snatch.exe staged at C:\snatch-test. (4) Not yet run:
  whether the extensionless yt-dlp temp file in version.py executes on
  Windows. The aarch64 AppImage name was already confirmed by the
  review-code run.
  Fixed 2026-11-23 in 0cf0e08: xdg-open gets an absolute path, no `--`
  (podman ubuntu:22.04 xdg-utils 1.1.3: `--` rejected, absolute path
  accepted); no_window_kwargs() on every console subprocess call (AST
  scan test); extensionless exe temp file runs on wintest (copy of
  python.exe, no suffix), so version.py is unchanged; SNAT-0038
  old-client case now offers the release page and the spec records it;
  ARM AppImage name was already confirmed. The not-run delivery list is
  covered by the final pre-push live check. Verified by
  tests/test_review_batch7a.py and the podman and wintest runs above.
  **Layman:** Several things were never tried on the real system, so we do not know if they work.
  Kind: audit-fix.
  Source: review-2026-11-23.
  Lanes: platform, release, tests.

- ✅ [SNAT-0131] **A subtitle that fails to download must not cost the user the video.**
  Review type: Codebase.
  Found 2026-11-23 by the final live check: a download of a Blender
  Studio video with subtitles on ended in "Error" with no file; yt-dlp
  had printed "Unable to download video subtitles for 'en': HTTP Error
  429: Too Many Requests".
  - snatch/downloader.py _download_cmd: with --write-sub/--write-auto-sub
    and no --ignore-errors, yt-dlp raises DownloadError on a subtitle
    failure and drops the video (YoutubeDL._write_subtitles: "if
    self.params.get('ignoreerrors') is not True: ... raise
    DownloadError(msg)"; with ignoreerrors True it is a warning).
    fix: pass --ignore-errors when subtitles are on, keep treating a
    non-zero exit as a failure (report_error still sets exit 1 for a real
    video failure), and tell the user when a "Unable to download video
    subtitles" warning was seen.
  Fixed 2026-11-23 in e251e99: --ignore-errors added when subtitles are
  on; the "Unable to download video subtitles" warning sets a note shown
  on completion; verified by tests/test_subtitle_failure.py (red before,
  green after) and the full suite.
  **Layman:** With subtitles switched on, a hiccup fetching the subtitle file (for example YouTube saying "too many requests") made the whole download fail; the video should still download and Snatch should say the subtitles were skipped.
  Kind: fix.
  Source: review-2026-11-23.
  Lanes: download-engine.
