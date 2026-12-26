# Changelog

All notable changes to Snatch are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- **Side by side no longer freezes while a long queue downloads.** (SNAT-0172)
  With 50 videos waiting, the window stopped for over a second at every
  step. Search results also appear faster, in every layout but Classic.

- **On Windows, trying a failed update again no longer risks losing Snatch.** (SNAT-0165)
  If the old file could not be put back, a later try could delete the only
  copy. Snatch now puts it back first, or names the file again.

- **On Windows, a stopped download or preview leaves nothing behind.** (SNAT-0172)
  Each one left about 30 MB in the temporary folder. What older versions
  left there stays; the folders have names starting with _MEI.

- **A cookies file that cannot be read or changed no longer spoils a download.** (SNAT-0165)
  Snatch says when it could not read the file. One that may only be read is
  used, and the finished download no longer counts as failed.

- **Adding subtitles to a video you already have no longer says nothing was downloaded.** (SNAT-0165)

- **The Channel box takes old channel links, such as youtube.com/Name.** (SNAT-0165)
  A link that is not to a channel gets a clear message.

- **The file picker closes when Snatch closes.** (SNAT-0165)

- **Clear during a download no longer shows "Downloading 0 of 0".** (SNAT-0171)

- **On Windows, a stuck lookup ends at its time limit, and a slow PC no longer gives up on the yt-dlp version check.** (SNAT-0172)
  A yt-dlp update blocked by a running download says so.

- **On Windows, Snatch opens again on the second monitor where you left it.** (SNAT-0172)

- **On a Mac, Cmd+Q asks about a running download and saves your settings.** (SNAT-0172)
  Not yet tried on a real Mac.

- **The openSUSE package brings what it needs to open links and folders.** (SNAT-0172)

## [1.7.0] - 2026-12-26

**Theme:** Your saved files stay safe, and many small faults are gone.

### Added

- **Turn the log on from Settings** (SNAT-0143)
  Tick Keep a log, under Help, and Snatch records each search, video and
  download, and why anything failed. It stays on until you clear the box.

- **A second quality of a video is saved beside the first** (SNAT-0159)
  Download a video again in another quality, and the new file has the quality
  in its name, like "Title (720p).mp4". Snatch used to refuse.

### Changed

- **Words on coloured buttons and chosen rows are easier to read** (SNAT-0166)
  The colours behind them are a little deeper in the Dark, Nord, Monokai and
  Solarized themes.

- **README says the Linux AppImage needs Python 3.11 or newer** (SNAT-0158)

### Removed

- **The Refresh Cookies button in the Classic window** (SNAT-0160)
  It changed nothing while Firefox stayed chosen, because Snatch reads
  Firefox's sign-in directly. A cookies file you chose keeps working.

### Fixed

- **Sound only no longer deletes a video you saved from the same link.** (SNAT-0169)
  The sound is saved beside it, like "Title (sound).mp3". Version 1.6.0 has
  this fault. Skipping sponsors no longer cuts a file you saved before.

- **Cancelling a download and choosing another quality no longer gives a broken file.** (SNAT-0169)
  Unfinished parts wait up to a week in a folder named .snatch in your save
  folder.

- **A Facebook or Instagram video that needs a sign-in no longer turns your sign-in off for every other video.** (SNAT-0170)
  Playing a video also skips a browser whose sign-in could not be read.

- **Classic's queue shows the format you picked and why a video stopped.** (SNAT-0170)

- **A problem with your saved settings or history is shown in a box, not only for a moment at the bottom.** (SNAT-0170)

- **A silent format downloads from a site that has no separate sound.** (SNAT-0170)
  If you change the link after making the full list of formats, Snatch asks
  you to look it up again.

- **Side by side says why a download stopped, and One step at a time leaves only the video in full screen.** (SNAT-0167)

- **A format picked by hand, or remembered for the queue, is the one that is downloaded.** (SNAT-0167)

- **One link that needs a sign-in no longer turns your sign-in off for every other video.** (SNAT-0164)

- **A playlist download says when some of its videos were in the folder already.** (SNAT-0164)
  On Windows, this now also works for titles with characters such as Japanese.

- **A history or settings file that cannot be opened for a moment is left alone, and not saved over.** (SNAT-0164)

- **Every window names the format you picked from the full list, and a stopped video says why at once.** (SNAT-0164)

- **Snatch refuses a save folder that yt-dlp would misread, instead of saving elsewhere.** (SNAT-0156)

- **Changing layout or theme during a download keeps showing how far it is.** (SNAT-0156)

- **One box, one list: buttons no longer blink, and Change stays in view beside a long folder name.** (SNAT-0156)

- **Snatch remembers more, and starts with a damaged setting.** (SNAT-0156)
  A window partly off the screen keeps its place, closing in fullscreen
  keeps the normal size, and a cookies file on an unplugged drive is not
  forgotten.

- **Queued videos keep their full title in History.** (SNAT-0156)

- **The Channel box takes a pasted channel link, and a link may start with a capital.** (SNAT-0156)

- **Open lists in menus follow the dark themes.** (SNAT-0156)

- **A newer Snatch uses its own newer yt-dlp, not an older one fetched before.** (SNAT-0155)
  The yt-dlp button no longer says Up to date when the check failed.

- **Updating Snatch no longer deletes a backup copy you made, unless it is named snatch.exe.old.** (SNAT-0155)
  If a Windows update fails and the old file cannot be put back, Snatch
  says which file to rename.

- **Snatch gives the real reason when a lookup or search fails.** (SNAT-0150)
  A video that needs a sign-in says so. One odd answer no longer turns your
  sign-in off until a restart, and a new cookies file is used at once.

- **Cancel and Stop also end the helper programs they started.** (SNAT-0151)

- **Escape leaves full screen when the mouse is over the video.** (SNAT-0152)
  The Pause button is right after a video ends. Without mpv, Snatch no
  longer says it opened a browser before it did. Not on Windows, where the
  player has its own controls.

- **Cancel in the file picker no longer opens a second picker.** (SNAT-0153)
  The window keeps working while the picker is open. In One box, one list,
  Enter in Channel uses your words. Changing the theme during a search no
  longer blocks the next one.

- **Videos with very long titles can be saved.** (SNAT-0154)
  A lookup during a download no longer puts old cookies back. The queue
  holds 10,000 videos and says when it is full.

- **A format picked from the full list stays with its video in the queue.** (SNAT-0145)
  A sound-only pick could download a video, and the last pick was used
  for every waiting video.

- **Snatch says when nothing was downloaded, or something was left out.** (SNAT-0145)
  A file that was already there counted as a finished download. A failure
  was hidden if the queue was cleared, and skipped subtitles in the queue
  were never mentioned.

- **Ctrl+D no longer empties the link box, and Ctrl+Q obeys the playlist ticks.** (SNAT-0145)

- **Plays anywhere no longer takes a 4K or a silent file from some sites.** (SNAT-0145)

- **Snatch opens with a full disk, an odd folder or a broken drag-and-drop library.** (SNAT-0146)
  After a crash it no longer mistakes another program for a second Snatch
  window. A crash at start-up, or in a button, is written to the log.

- **A damaged history, settings or queue file is kept, not overwritten.** (SNAT-0147)
  Snatch moves it to a file ending in .bad and says so. Two open windows no
  longer erase each other's history.

- **Selected rows and highlighted buttons can be read in every theme.** (SNAT-0149)

- **History says "Best quality", not "best"** (SNAT-0144)

- **Starting one waiting video no longer ends with "All queued downloads finished!"** (SNAT-0144)
  It now says how many videos are still in the queue.

- **Side by side: the yt-dlp version stays on one line** (SNAT-0144)

### Security

- **Closing Snatch during a search or lookup no longer leaves a copy of your sign-in cookies behind.** (SNAT-0164)

- **On Windows, Snatch no longer runs a program planted in its current folder in place of a system one.** (SNAT-0156)

- **An error message no longer names the folder your browser keeps its cookies in.** (SNAT-0156)

- **Only JPEG, PNG, WebP and GIF pictures are opened as thumbnails.** (SNAT-0148)
  A website could send an EPS file, which Pillow gives to Ghostscript.
  A playlist lists at most 5000 videos.

## [1.6.0] - 2026-12-23

**Theme:** A simpler window, with other layouts to choose from.

### Added

- **Playlists in search results have pictures** (SNAT-0141)
  They appear a few seconds after the videos' pictures.
- **A new, simpler window: one step at a time** (SNAT-0133)
  Paste a link and click Find video, then choose Best quality, Plays anywhere or Sound only, each with its size. The full list of formats is still there, one click away. Search results now show pictures.
- **A second layout: Side by side** (SNAT-0134)
  Your downloads stay in view down the right-hand side, and each video lists the sizes it comes in, from 4K down. Pick it in Settings, under Layout.
- **A third layout: One box, one list** (SNAT-0135)
  One box takes a link or words to search for. Every video is in one list, whether it is waiting, downloading, stopped or finished, with buttons beside it for what you can do next.
- **A Settings window** (SNAT-0133)
  Layout, colours, download folder, speed limit, private videos, the log and the yt-dlp version are in one place, behind the Settings button.
- **The queue remembers what you chose for each video** (SNAT-0133)
  It shows each video's title and quality, and keeps both when you close Snatch.

### Changed

- **The bundled yt-dlp is newer**
  Downloads of Snatch now come with yt-dlp nightly 2026.12.22.232701.
- **The old window is still available** (SNAT-0133)
  Choose Classic in Settings, under Layout.
- **A download shows its title, percent and time left** (SNAT-0133)
  The new window says this in plain words instead of repeating yt-dlp's own lines.

### Fixed

- **Search results play again when you use your browser sign-in** (SNAT-0139)
  With a browser chosen for private videos, pressing Play on a YouTube result did nothing. It now plays, says "Loading…" while it gets ready, and tells you why when a video cannot be played.
- **Videos no longer stay black in the player on Linux** (SNAT-0142)
  A video that took a moment to start could stay black, or stop with "No video loaded". This happened when Snatch was started from the menu.
- **"Best" now means the best the site has** (SNAT-0136)
  "Best Video+Audio", Download on the Search tab, and a queue started before you ever picked a format all fetched the best file that already had sound in it. On YouTube that is a small 640x360 copy. Snatch now fetches the best picture and the best sound and joins them.
- **A failed download says why** (SNAT-0138)
  Snatch only said "Download failed". It now gives the reason, such as a video that is no longer available, a full disk, or a site that cannot be reached.
- **Formats are no longer hidden on some sites** (SNAT-0137)
  Some sites, such as the Internet Archive, do not say how a video is encoded. Snatch dropped those formats, sometimes leaving nothing to choose.

## [1.5.1] - 2026-12-22

**Theme:** Fixes and hardening from a full code review.

### Changed

- **The bundled yt-dlp is newer**
  Downloads of Snatch now come with yt-dlp nightly 2026.12.18.232715, so a new
  install no longer starts by asking you to update it.
- **The format list appears without waiting for the preview picture** (SNAT-0127)
  Fetching a link used to download the thumbnail first, about 0.8 s on a good connection and up to 10 s when the image host stalls. The formats now show first and the picture follows.
- **A dismissed Snatch update is no longer looked up at start-up** (SNAT-0129)
  Self-updating builds fetched the list of release notes on every launch even after you hid the update. They now skip it.
- **SponsorBlock cuts only sponsor reads** (SNAT-0117)
  It used to cut intros, outros, reminders and more as well.

### Fixed

- **A subtitle that fails to download no longer loses the video** (SNAT-0131)
  With subtitles on, a hiccup fetching them (for example YouTube saying "too many requests") made the whole download fail. The video now downloads and Snatch says the subtitles were skipped.
- **Open File and Open Folder work on Ubuntu 22.04/24.04 and Debian 12** (SNAT-0130)
  Their xdg-open rejects the `--` Snatch passed, so the buttons did nothing. Snatch now passes an absolute path instead.
- **No black console windows flash on Windows** (SNAT-0130)
  Probing, downloading, searching, media info and the player no longer open a console window for each helper program.
- **Cancelling a download on Windows stops ffmpeg too** (SNAT-0105)
  Snatch now ends yt-dlp and everything it started, not yt-dlp alone.
- **A second Snatch window no longer overwrites the saved queue** (SNAT-0105)
  The first window owns queue.json. A second one says so in the status bar and neither loads nor saves the queue.
- **An update that cannot be verified offers the release page** (SNAT-0130)
  Instead of only saying it was not installed, Snatch asks whether to open the release page for a manual download.
- **Refresh Cookies no longer deletes your saved cookies.txt** (SNAT-0091)
  For any browser except Firefox the button now says yt-dlp reads that
  browser directly, and leaves cookies.txt alone. A failed Firefox refresh
  keeps the old file. Chrome is now in the browser list. Cookie reading no
  longer matches look-alike sites such as notyoutube.com, and a damaged
  Firefox profiles.ini no longer crashes it.
- **No more reusing cookies that gave audio only** (SNAT-0092)
  After Snatch said it had skipped cookies that returned audio only, the
  download still used them. It no longer does.
- **A video link that also names a playlist is just that video** (SNAT-0093)
  `watch?v=…&list=…` no longer probes every video in the list, or downloads
  them all. A link to the playlist page still gives the playlist, and is
  listed much faster.
- **History's Open File opens the file** (SNAT-0106)
  Snatch now records where the finished file is. Older history entries still
  open their folder.
- **Starting a second fetch or download no longer mixes up titles and formats** (SNAT-0104)
  A slow earlier fetch can no longer overwrite the format list or the
  preview of a newer one. History now files a download under the title and
  format it started with, in plain words rather than a yt-dlp selector. A
  click refused with "A download is already in progress" no longer changes
  them. The thumbnail box says "No thumbnail" when there is none.
- **Cancelling or failing a download no longer leaves helpers running** (SNAT-0105)
  On Linux and macOS, cancel also stops the ffmpeg that yt-dlp started. An
  error mid-download now stops yt-dlp, a stuck one is forced to exit, and
  odd characters in a title no longer break reading its output. A failed
  queue row keeps its reason, and a queue with failures says "failed"
  instead of "All queued downloads finished!". A failed download's last
  output goes to the log. A damaged queue.json is kept as queue.json.bad.
- **Search: arrowing through results no longer starts a yt-dlp run per row** (SNAT-0107)
  The upload date is fetched for the row you stop on, one at a time. Clear
  now also drops the results of a search still running. A result that is a
  bare video id gets its date too.
- **Player: fewer stuck or silent failures** (SNAT-0108)
  Switching videos no longer leaves extra position pollers running.
  Replies from mpv are matched to their request, so a status event cannot
  be mistaken for an answer. A yt-dlp path containing a comma now works for
  playback. If mpv cannot be started the Play button resets and says why.
  Stopping a video no longer freezes the window while mpv exits. The
  Windows "install mpv" text says "restart" once. The packaged-build
  self-test no longer passes on an mpv found on PATH, and a source run
  finds mpv in bin/mpv/.
- **The Revert yt-dlp button no longer disappears** (SNAT-0109)
  If a downloaded yt-dlp will not run, or you are offline, the button to go
  back to the bundled copy is still offered.
- **Theme switch, settings file and Media Info fixes** (SNAT-0110)
  Changing theme during a download keeps Cancel usable. A hand-edited
  settings value such as "yes" for a toggle no longer stops Snatch starting.
  A slow earlier Media Info analysis can no longer replace a newer result.
  Mouse-wheel scrolling no longer reacts to a similarly named neighbouring
  panel, and closing the app clears the History cache it actually uses.
- **Open File, Open Folder and the donate and log links say when they fail** (SNAT-0106)
  If there is no program to open them with, Snatch now shows an error
  instead of doing nothing.

### Security

- **Firefox cookie copies are made in a private folder** (SNAT-0098)
  Refresh Cookies copies Firefox's cookie database before reading it. The
  copy now goes in a folder only you can open, and is removed with it. The
  window also stays responsive while the copy is read.
- **A thumbnail can no longer make Snatch use a lot of memory** (SNAT-0099)
  A preview image that claims enormous dimensions is now refused before it is
  decoded, and the preview shows "No thumbnail".
- **The yt-dlp update check reads a bounded reply** (SNAT-0100)
  The check now refuses a reply from GitHub that is far larger than a real
  one. A dropped connection or a malformed reply now shows "Check failed" on
  the update button instead of leaving it unchanged.
- **Settings, history and an updated yt-dlp survive a crash intact** (SNAT-0102)
  Snatch now makes sure each file is fully on disk before it replaces the
  old one, so a crash or power cut can no longer leave an empty settings or
  history file. The diagnostic log is created private from the start, and
  leftovers from an interrupted yt-dlp update are cleaned up.
- **Odd folder names and paths can no longer change what a command does** (SNAT-0103)
  A `%` in the save folder's name is now kept as part of the name. Media Info
  resolves a file's full path before reading it. A relative `XDG_DATA_HOME`
  is ignored, as the XDG rules say. Cookie-store messages from yt-dlp no
  longer show in the status bar. On Windows the player no longer opens a
  control channel Snatch never uses.
- **The yt-dlp pin script checks what it writes** (SNAT-0101)
  For packagers: `scripts/update-ytdlp-pin.sh` now refuses a release tag or
  digest of the wrong shape, and changes `fetch-binaries.sh` and
  `docs/building.md` only once every rewrite has succeeded.

## [1.5.0] - 2026-11-16

**Theme:** Snatch as an openSUSE Tumbleweed package.

### Added

- **A package for openSUSE Tumbleweed** (part of SNAT-0028)
  Snatch can now be installed and updated with zypper or Discover. It uses
  Tumbleweed's own Python, ffmpeg and yt-dlp, and keeps your settings in the
  same folder as the AppImage. On first launch it offers once to download
  the current yt-dlp, which YouTube needs.

### Fixed

- **A QuickJS installed on your system is now found** (part of SNAT-0028)
  Snatch looked for a program named `quickjs`, but QuickJS installs as
  `qjs`. YouTube videos that need a JavaScript runtime now work with it.

## [1.4.1] - 2026-11-03

**Theme:** Linux builds tested on a current system.

### Changed

- **Every Linux build is now tried on a current Linux system before release** (SNAT-0089)
  The AppImage is built on an older system, and 1.3.0 broke only on newer
  ones. Each build now also starts on the latest openSUSE Tumbleweed and
  checks it can run yt-dlp and make a secure connection, so a break like
  that stops the release instead of reaching you.

## [1.4.0] - 2026-11-03

**Theme:** Snatch updates itself.

### Added

- **Snatch updates itself on Linux and Windows** (SNAT-0038)
  The "Snatch X available" button now shows what changed in every version
  since yours. Update now downloads the new version, installs it and
  reopens Snatch, keeping your queue and settings. An update is installed
  only if it is signed by the project's own key. On a Mac, or when running
  from source, the button still opens the download page.

- **Your queue is still there after you close Snatch** (SNAT-0023)
  Unfinished videos come back as Pending. They never start by themselves:
  press Download Queue to run them, or Clear Queue to drop them.

- **Snatch tells you when a newer version exists** (SNAT-0021)
  A button appears beside the theme menu and opens the download page. If
  you say no, it stays hidden until a newer version than that one comes
  out. If you are offline, nothing happens.

- **A Donate button** (SNAT-0015)
  It offers the same donation pages as the project's GitHub page.

## [1.3.1] - 2026-10-30

**Theme:** Linux fixes for newer systems.

### Changed

- **Bundled yt-dlp updated to 2026.10.29.232701**
  A new download no longer asks to update it on first launch.

### Fixed

- **The Linux download works again on newer systems** (SNAT-0087)
  On systems with a newer OpenSSL, such as openSUSE Tumbleweed, the
  AppImage could not run its download tool, so fetching and downloading
  failed. Snatch's own libraries were leaking into the programs it starts.

- **Thumbnails and the update check work on more Linux systems** (SNAT-0088)
  Where a system keeps its security certificates somewhere other than
  Ubuntu's folder, Snatch showed no thumbnail and "No connection" on the
  update button. It now finds them.

## [1.3.0] - 2026-10-30

**Theme:** Security fix, faster start and queued downloads at the same time.

### Added

- **Queued videos can download at the same time** (SNAT-0069)
  A new At once menu beside the queue runs up to three together. It
  starts at 1, so nothing changes until you raise it. Above 1, filenames
  gain the video's id, so two videos with one title cannot overwrite
  each other. A speed limit or a cookies file keeps it to one at a
  time. Each row shows its own progress, and the bar shows the queue.

- **A Parallel parts setting beside Speed Limit** (SNAT-0040)
  Fetches several pieces of one video at once, which can help on a
  slow connection. It starts at 1, so downloads behave as before until
  you change it. A speed limit, when set, takes priority.

- **A disclaimer along the bottom of the window** (SNAT-0084)
  It asks you to download only videos you have the right to, and says
  Snatch is not affiliated with YouTube, Google or yt-dlp. The README
  says the same.

- **Ctrl+A selects all the text in any box** (Cmd+A on a Mac)
  On Linux it used to jump to the start of the line instead.

### Changed

- **Snatch starts about a second sooner on Linux** (SNAT-0026)
  It used to unpack itself to a temporary folder on every launch. It
  now runs in place, and the download is a little smaller. The Mac app
  gets the same change. The Windows .exe is unchanged, so it stays a
  single portable file.

### Fixed

- **The Download button is no longer cut off** (SNAT-0085)
  At the default window size the bottom of the Download tab was clipped,
  and in a shorter window the queue, progress bar and buttons were
  hidden. Those now always show, and the format or playlist list shrinks
  instead. If the window is too short even for that, the tab gets a
  scrollbar, and the mouse wheel scrolls it (SNAT-0086).

- **Starting the queue again no longer re-downloads finished videos**
  It now runs only the rows that are not Done. The queue also no longer
  overwrites what is in the URL box, and a missing save folder marks
  rows Failed where the queue used to hang.

- **Playlists and searches with untitled videos no longer crash**
  A video with no title stopped the playlist from queueing, or the
  search result from being selected, and showed "None" in the list.

- **Only real web links from a playlist are queued**
  The "Added N videos" message now counts only the videos actually
  added.

- **Switching videos quickly no longer leaves stray player updates**
  Starting another video within a second of the first kept two update
  loops going for the rest of the session.

- **The player clock reads 0:00 at the start, not "?"**

- **A history entry that failed to save no longer appears in History**

### Security

- **Updated the bundled image library to close new advisories** (SNAT-0037)
  The Pillow version in 1.2.0 has published security advisories against
  it, all fixed in the version now bundled. Pillow is what opens the
  picture previews Snatch fetches.

- **Every build now checks for known advisories** (SNAT-0037)
  A build fails if any package Snatch ships or builds with has a
  published security advisory. Before, nothing would have noticed.

## [1.2.0] - 2026-10-08

**Theme:** Search by upload date.

### Added

- **Search can keep only recent videos** (SNAT-0072)
  A new Uploaded filter beside Duration: last hour, today, this week,
  this month or this year. It uses YouTube's own filter, so searches
  are no slower and still return a full page of results.

- **Search results show when a video was uploaded** (SNAT-0071)
  Click a result and its upload date appears in the new Uploaded
  column a few seconds later. Searching stays as fast as before. The
  Resolution column, which never showed anything, is gone.

- **Every build now starts the app it built and checks it works** (SNAT-0024)
  A build could pass and still produce an app that fails when started,
  which is how the Windows save bug reached 1.1.0. Each build now runs
  the finished app with a new `--selftest` flag. It checks the app's
  parts load, the bundled yt-dlp, ffmpeg and JavaScript runtime all
  run, and a settings file can be saved, then fails the build if not.

- **A Log button shows where Snatch's diagnostic log is** (SNAT-0022)
  It sits at the top of the window. With logging off, the default, it
  says how to turn logging on and where the file would go; with it on,
  it shows the file's location and offers to open its folder. Handy
  when attaching a log to a bug report.

### Fixed

- **Audio formats no longer show "None" in the FPS column** (SNAT-0076)
  An audio stream has no frame rate, and the format list printed the
  word None there. The cell is now blank.

- **Playlists in search results no longer show question marks** (SNAT-0077)
  A playlist row now reads "Playlist" instead of "?" in three columns.

### Security

- **Releases include a SHA256SUMS file so a download can be checked** (SNAT-0036)
  Each release now carries a fingerprint of every download. The README
  explains how to check yours on Windows, Mac and Linux, so you can
  tell the file you got is the one this project published.

## [1.1.1] - 2026-09-25

### Fixed

- **The video player uses your selected browser's cookies, like downloads do** (SNAT-0075)
  With a browser selected, the player still used the saved cookies.txt
  whenever one existed, so a video could play with an old copy of your
  login while downloads used the browser's current one. The player
  now follows the same order as downloads.

- **Windows: settings, download history and Firefox cookies save again** (SNAT-0073)
  Since 1.1.0 the Windows build could not save any of the three. The
  save code used a file-permission call that Windows' Python 3.12
  does not have, and the error stopped every save. The call is now
  skipped where it does not exist; Linux and macOS still write these
  files owner-only.

- **Bumping the bundled yt-dlp now updates its checksums too** (SNAT-0067)
  `scripts/update-ytdlp-pin.sh` moved the version only. On a machine
  that already had the old binary, the build reused it and passed.
  The script now writes the version and all three yt-dlp checksums
  from the same GitHub release.

### Security

- **Every Python package the build installs is checked against a recorded hash** (SNAT-0066)
  The build installed PyInstaller, the app's libraries and the check
  tools by version number only. It now installs them from lock files
  that record each file's checksum, so a substituted package on PyPI
  stops the build. `scripts/lock-requirements.sh` regenerates them.

- **Thumbnails and the update check refuse to be redirected off HTTPS** (SNAT-0074)
  Both checked that the address they asked for was secure, but not
  where a redirect took them. They now use the same checked download
  path as the yt-dlp updater, and a test fails if any new download
  skips it.

- **Every build step's outside code is pinned to an exact commit, and CI checks it stays that way** (SNAT-0070)
  The GitHub-provided build steps pointed at version labels their owner
  can move. Each one now points at a fixed commit. A new zizmor check
  in the static-checks job fails the build if a step is ever pinned
  to a label again.

- **The Windows build re-checks its cached copy of mpv by checksum** (SNAT-0065)
  A cached `mpv.exe` was reused when its label matched, with no
  checksum compared. The build now keeps the downloaded archive,
  checks it like every other file, and rebuilds `bin/mpv/` from it
  on every run. A changed or added file there does not reach a build.

## [1.1.0] - 2026-09-03

### Added

- **A private way to report a security problem, and a written statement of what Snatch defends against** (SNAT-0054)
  If you find a security problem you can now report it privately through
  GitHub's Security tab, instead of having to open an issue everyone can
  read. A new SECURITY.md also writes down, for the first time, who
  Snatch is defending against and what counts as in scope -- so a report
  gets a consistent answer rather than one that depends on who reads it.

- **Snatch can now record why something failed** (SNAT-0045)
  Snatch now has somewhere to write down what went wrong. It stays
  silent unless you ask for it: start it with SNATCH_LOG=1 and it
  writes snatch.log beside your settings, then behaves exactly as
  before in every other respect. Failures that used to leave no trace
  at all -- a download that died, a thumbnail that would not decode,
  cleanup that quietly failed -- now say so in that file. The log is
  readable only by you and is capped in size.

- **Automated tests now run on every change** (SNAT-0020)
  Nothing checked automatically that Snatch still worked after an edit,
  so a mistake could reach you unnoticed. There is now a test suite
  covering version comparison, link checking, how Snatch finds its helper
  programs, and the update path — and it runs on every change.

- **The build now catches a whole class of crash before it ships** (SNAT-0044)
  A missing import used to reach users: the old check only proved each
  file could be read, never that the app could actually load. The build
  now refuses code that calls something which does not exist, which is
  the exact bug that stopped Snatch launching in an earlier version.

- **Right-click to paste, copy or cut in any box (SNAT-0041)**
  Every text box in Snatch — the URL bar, the search boxes, the
  cookies and save-location fields — now has a right-click menu with
  Cut, Copy, Paste and Select All. Pasting a link no longer means
  reaching for the Paste button or Ctrl+V.

  The media information panel is read-only, so it offers Copy and
  Select All only.

- **Snatch can now update its own downloader (SNAT-0016)**
  When YouTube changes something, yt-dlp — the tool Snatch uses to
  fetch videos — has to be updated to keep up. Until now that meant
  waiting for a whole new version of Snatch on all three platforms.

  Snatch now checks on startup and offers to fetch a newer yt-dlp for
  itself. It saves it inside Snatch's own folder, so it survives
  restarts and works in the packaged Windows, Linux and macOS builds
  alike. Nothing downloads without you saying yes.

  The copy that shipped with Snatch is always kept. A download that
  arrives broken is thrown away rather than installed, and if a newer
  one ever misbehaves the button offers "Revert to bundled yt-dlp" to
  put things back.

### Fixed

- **Install instructions now match the computer you are actually on** (SNAT-0053)
  When ffmpeg or a JavaScript runtime was missing, Snatch told everyone
  who was not on Windows to run an Ubuntu command -- wrong on a Mac, and
  wrong on Fedora, Arch and openSUSE. Each message now gives the right
  command for your system. Snatch is also clearer about why a check
  failed: a yt-dlp that is installed but will not run no longer reports
  as missing, and a version check blocked by GitHub's hourly limit now
  says so instead of just "failed".

- **The window no longer freezes while talking to the video player** (SNAT-0048)
  Dragging the volume slider, pressing play or pause, or simply having
  a video open made Snatch wait on the player before it could redraw --
  up to half a second each time, and the position readout asked twice
  every half-second. If the player stopped responding, the whole window
  locked up. Those conversations now happen in the background, and a
  volume drag sends once when you let go instead of on every step.

- **Playlists containing deleted or private videos no longer break the results list** (SNAT-0050)
  A playlist with nothing listable in it, or one containing videos that
  have since been deleted, made private or blocked in your region, could
  end Snatch's search or format list in a raw error -- sometimes with the
  results table left half filled in. Those entries are now skipped and
  the rest are shown. Snatch also no longer loads an unlimited amount of
  a thumbnail image or media report into memory.

- **A damaged settings file no longer stops Snatch opening** (SNAT-0051)
  If config.json was corrupted -- half-written by a crash, edited by
  hand, or left unreadable -- Snatch could fail to start with a raw
  error and no window, and nothing told you which file was at fault.
  It now falls back to defaults, notes what it could not read in the
  log, and opens. A theme name it does not recognise is corrected
  instead of being saved back forever, and a window position saved on
  a monitor you no longer have no longer reopens the window off the
  edge of the screen.

- **Searching twice no longer leaves the box stuck on "Searching..."** (SNAT-0049)
  Clicking Search while a search was already running started a second
  one on top of the first. The status line then said "Searching..."
  for good, two searches ran at once, and -- the reason this mattered
  most -- the results list could end up out of step with the rows on
  screen, so Play or Download acted on a different video from the one
  you had highlighted. Snatch now tells you a search is already
  running instead, and the results and the rows are always filled in
  together.

- **Windows builds failed intermittently on a GitHub API rate limit.** (SNAT-0064)
  Windows builds sometimes failed for no reason anyone could see; they no longer make the call that was failing.

- **A history entry with an odd filename no longer crashes the open action** (SNAT-0020)
  Opening a history entry whose stored path contained an invalid
  character raised an error instead of simply reporting the file was not
  found. Found by the new tests on their first run.

- **The player's controls say when they cannot work**
  On Windows the play/pause, volume and seek controls could never do
  anything, because Snatch talks to the video player in a way Windows
  does not provide. They looked normal and silently ignored every
  click. They are now greyed out with a note saying so. Stop and
  Fullscreen are unaffected and still work.

- **Reverting to the bundled yt-dlp works when running from source**
  Running Snatch from source rather than a packaged build, downloading a
  newer yt-dlp overwrote the copy that shipped with it — so the promise
  in the update dialog, that you could always go back, was not true
  there. Downloaded copies are now kept separately, and the Revert
  button is offered in that mode too.

- **Changing theme no longer hides a waiting update**
  If a yt-dlp update was available and you changed the colour theme, the
  Update button reset itself to "Up to date" and greyed out, while the
  version label still said an update was there. The only way back was
  restarting.

- **Escape cancels downloads again after using fullscreen**
  Leaving fullscreen in the video player silently removed the Escape
  shortcut for cancelling a download, for the rest of the session.

- **The format list no longer offers thumbnail sheets as video**
  YouTube returns a few entries that are neither video nor audio — they
  are contact sheets of preview thumbnails. Snatch was listing them as
  though they were normal video, including in the resolution filters,
  and downloading one reported success. On a typical video that was 6
  entries out of 53. They are no longer listed.

- **Queued downloads are recorded under their own name**
  Every download started from the queue was saved to your history with
  the title and quality of a different video — whichever one you had
  looked at last. The queue already knew the right name; it just was
  not being used.

- **Two downloads at once no longer interfere with each other**
  The Download button greys out while a download runs, but the keyboard
  shortcut and the Quick Select buttons did not, so a second download
  could still be started. The two then tripped over each other and one
  would fail with a confusing error. Starting a second download now
  tells you one is already running.

  Cancelling is cleaner too: pressing Escape no longer pops an error
  message of its own, and the progress bar no longer flickers back to a
  stale percentage afterwards.

- **A damaged history file no longer stops Snatch opening**
  If history.json was unreadable or its contents were not what Snatch
  expected, the app failed to start at all, and there was no way to fix
  it from inside the app. It now starts with an empty history instead.

- **Your settings, cookies and history are now really kept private**
  All three files were meant to be readable only by you. That was true
  when they were first created and quietly stopped being true for any
  file that already existed — from an older version, a backup or a
  copy. It now holds in every case.

  The same change makes saving safe to interrupt. Previously a save
  that failed part-way (a full disk, for instance) could leave a
  half-written file behind; for the history that then looked like an
  empty history and got overwritten. Nothing is replaced now until the
  new version is complete.

- **Snatch starts again** (SNAT-0041)
  The right-click menu added in this same unreleased batch was wired into
  the Download tab but not the Search or Media Info tabs, and Snatch
  builds all four tabs the moment it opens. The window never appeared at
  all. Both tabs now have what they were missing, and all six text boxes
  the right-click feature promised really do have it.

- **An empty playlist no longer breaks the fetch**
  Pasting a link to a playlist with nothing in it crashed the format
  fetch partway through, so you got an unhelpful error instead of being
  told the playlist was empty.

- **Error messages appear instead of vanishing**
  Five places that report a problem — fetching formats, downloading,
  searching, and reading media info — were losing the message on the way
  to the screen and failing silently instead. If a download failed, you
  saw nothing. The message now reaches the dialog it was written for.

  STANDARDS.md's own worked example was teaching this mistake, and
  contradicted the rule three lines above it. The example is corrected,
  so the next person copying it gets a working version.

- **Snatch was never using its bundled JavaScript helper, so YouTube hid most video qualities (SNAT-0043)**
  YouTube makes downloaders solve a small puzzle before it will hand
  over the picture qualities, and Snatch ships a helper program to
  solve it. Snatch had been naming that helper in a way yt-dlp could
  not read, so it was never used — on every release, on every platform.
  The result was videos that appeared to have sound-only versions, or
  that failed outright with "Requested format is not available".

  Snatch now names it correctly. On the reported video that is the
  difference between 4 sound-only entries and 37 with 25 picture
  qualities.

- **Queued downloads now use the quality you chose (SNAT-0039)**
  Anything added to the queue was downloaded at whatever quality
  yt-dlp picked, ignoring the resolution and format Snatch had saved
  from your last choice. Queued items now follow that preference, and
  fall back to the best available if it cannot be matched.

- **A video that YouTube served as sound-only no longer empties the format list (SNAT-0042)**
  For some videos, the saved cookies made YouTube hand back only
  sound-only versions. Snatch then showed either "Requested format is
  not available" and nothing else, or a list with no picture qualities
  in it at all.

  Snatch now tries again without the cookies and keeps whichever answer
  actually has picture in it, telling you in the status line when it
  has skipped them. On the reported video that is the difference
  between 4 sound-only entries and 53 with 37 picture qualities.

- **Updating no longer asks for your password or touches system files**
  The old path installed yt-dlp system-wide via a password prompt.
  The new one writes only inside Snatch's own folder, so nothing
  outside the app is changed and no admin rights are needed.

- **The update button no longer offers a version that cannot play YouTube**
  It checked yt-dlp's *stable* releases and offered to install one.
  Stable is the channel that does not play YouTube — the exact problem
  fixed in 1.0.1 — so taking that offer would have broken playback.
  It now tracks the same nightly channel Snatch bundles.

### Security

- **Release downloads are no longer built from a shared package cache** (SNAT-0047)
  The files attached to a release are built on GitHub, and the build
  reused a store of downloaded packages that a proposed change from
  anyone could also write to. Release builds now start from a clean
  download instead.

- **The built-in player can no longer be reached by other users on a shared computer** (SNAT-0052)
  Snatch talks to its video player through a small control channel. On
  a computer shared with other people that channel could sit in a public
  folder under a name anyone could work out, and the player accepts any
  command sent to it. It now lives in a private folder only you can
  open, and is removed when playback stops. Separately, a cookie file
  whose name contains a comma is now passed to the player correctly
  instead of being silently ignored.

- **Every bundled helper program is now checked against a known fingerprint** (SNAT-0031)
  Snatch ships five helper programs it downloads at build time. It
  checked they came from the right website, but not that they were the
  same files we had reviewed — so if one had been swapped out at the
  source, the change would have reached you unnoticed. Each is now
  recorded by fingerprint and the build stops if one does not match.

- **Write user data files with 0600 permissions.** (SNAT-0006)
  Settings, history and cookie files are now tightened to owner-only
  at startup, not just when they are saved. A file left loose by an
  older build, or copied in from one, is fixed on the next launch.

- **The Linux build no longer trusts whatever it downloads**
  The AppImage build pulled two pieces of tooling from a moving target,
  with nothing checking what arrived — including the small program that
  becomes the first thing your computer runs when you open Snatch. Both
  are now locked to a specific version with a recorded fingerprint, and
  the build stops if what arrives does not match.

- **Updates to yt-dlp are now checked before they are run**
  When Snatch downloads a newer yt-dlp for itself, it now compares the
  file against the checksum yt-dlp publishes with that release, before
  making it runnable and before running it. Previously the only check
  was running the downloaded file to see whether it worked — which
  means it had already run.

  Snatch also refuses a download that gets redirected off a secure
  connection, and refuses a release name that looks like it is trying
  to point somewhere else.

- **The build pipeline now gets only the access it needs** (SNAT-0035)
  The automated build had permission to write to the whole project, for
  every job, when only the release step ever publishes anything. That is
  now read-only by default, with write access granted to the release step
  alone. The five checkout steps no longer leave a login token behind in
  the build workspace, and the third-party action that publishes releases
  is locked to an exact version rather than a label its author can move.

  Nothing here was being exploited. It shrinks what a problem elsewhere
  could reach. The remaining thirteen version labels are still to do.

- **Updated the bundled image library to close 12 known advisories (SNAT-0030)**
  Snatch ships Pillow, which is what opens the picture previews it
  fetches from whatever site you are downloading from. The version in
  v1.0.0 and v1.0.1 had 12 published security advisories against it;
  all 12 are fixed in the version now bundled. Confirmed with
  pip-audit, which reports none remaining.

## [1.0.1] - 2026-08-20

### Fixed

- **Videos play again** (SNAT-0014)
  Most YouTube videos refused to play. The copy of yt-dlp inside Snatch was
  five months old and YouTube had changed how it serves video since. Updating
  it fixed every video we tested — 1 in 5 played before, 5 in 5 now.

  Worth knowing: this is pinned to yt-dlp's *nightly* channel rather than its
  stable releases. The current stable release does not fix the problem.
  YouTube changes faster than the stable channel ships, so a stable pin would
  mean a player that doesn't play.

- **Video plays inside the app again on Linux** (SNAT-0018)
  On a Wayland desktop the video opened in its own separate window instead of
  playing inside Snatch. mpv is now told to use XWayland, where embedding
  works. Windows was never affected.

- **Fullscreen** — double-click the video, use the Fullscreen button, or press
  Escape to come back. There was previously no way to do this.

- **In-app player on Windows** (SNAT-0013, partial)
  Windows builds now carry mpv, so the video player works without installing
  anything. Previously the Play button quietly opened a browser.

### Changed

- **The window title shows the version**, e.g. "Snatch v1.0.1".

## [1.0.0] - 2026-08-19

First public release. Snatch is a desktop app for downloading videos with
yt-dlp, and this is the first version published as a ready-to-run download
rather than something you clone and run from source.

### Added

- **Self-contained Windows build** (`snatch.exe`) (SNAT-0001)
  One file with Python, yt-dlp and ffmpeg inside it. Nothing to install.
- **Self-contained Linux build** (`Snatch-x86_64.AppImage`) (SNAT-0003)
  Download, mark it executable, run it.
- **Self-contained macOS build** (`Snatch-<arch>.dmg`) (SNAT-0004)
  A normal Mac app. It is not signed by Apple, so the first launch needs a
  right-click and Open — the README explains this.
- **Per-platform build scripts** in `scripts/`, called by both the local
  gate and GitHub Actions, so a local pass and a CI pass cannot drift apart.
- **Local CI gate** (`scripts/local-ci.sh`) that executes the real workflow
  through `act` instead of imitating it, and states plainly which jobs it
  could not run.
- **Seven-theme picker**: Dark, Nord, Monokai, YouTube, Dracula, Gruvbox
  and Solarized.

### Fixed

- **YouTube works without installing anything else** (SNAT-0010)
  Snatch now includes the small JavaScript engine yt-dlp needs to unscramble
  YouTube downloads. Previously it told you to go and install Node.js, which
  rather defeated the point of a one-file download.
- **The Play button no longer pretends to play** (SNAT-0012)
  On Windows there is no in-app player unless you install mpv, and Snatch was
  quietly opening the video in a browser instead. The button now says "Open in
  Browser" when that is what it will do, and the advice on how to get in-app
  playback is written for the system you are actually on — it used to say
  "sudo apt install mpv" on Windows and Mac.
- **The window title now shows the version**
  It said just "Snatch"; it now reads "Snatch v1.0.0".
- **Search returns in seconds, not most of a minute** (SNAT-0011)
  Searching looked like it did nothing. It was working — it just fetched full
  details for every result before showing any of them. A 20-result search went
  from about 40 seconds to a little over 3. The Resolution column in search
  results is blank as a result; everything else is unchanged.

### Changed

- **Renamed from YT-DLP GUI to Snatch** (SNAT-0002)
  Package, entry point, main class, window title, desktop entry, built
  artefact and the GitHub repository. The old repository address still
  redirects.
- **User data now goes to the right place on each platform.**
  Windows keeps data next to the .exe so the app stays portable. macOS uses
  `~/Library/Application Support/Snatch`, because writing inside a .app
  bundle breaks on upgrade. Linux uses the XDG data directory, because an
  AppImage's executable lives in a temporary directory that is deleted on
  exit.
- **One pinned source for bundled ffmpeg and ffprobe** across all three
  platforms, so there is a single version to bump.

[Unreleased]: https://github.com/milnet01/snatch/compare/v1.0.1...HEAD
[1.0.1]: https://github.com/milnet01/snatch/releases/tag/v1.0.1
[1.0.0]: https://github.com/milnet01/snatch/releases/tag/v1.0.0
