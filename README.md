# Snatch

**Save videos from the web to your computer.**

Snatch is a simple window with buttons that does the hard part for you. Paste a
link, choose what to save, click Download. It handles YouTube and around a thousand
other sites.

It's a friendly face on a powerful tool called
[yt-dlp](https://github.com/yt-dlp/yt-dlp) — Snatch does the clicking so you
never have to type a command.

![Snatch's Download page with a video found: its picture, title and length, three choices (Best quality, Plays anywhere, Sound only) with their sizes, and the Download button](docs/screenshots/snatch-download.png)

*Shown: Big Buck Bunny, © Blender Foundation, [CC-BY 3.0](https://creativecommons.org/licenses/by/3.0/).*

---

## Download

Grab the file for your computer from the
**[Releases page](https://github.com/milnet01/snatch/releases/latest)**.
yt-dlp and ffmpeg are inside that one file, so you do **not** need to install
them. On Windows and Mac you need nothing else.

**On Linux, the AppImage also needs Python 3.11 or newer**, because yt-dlp runs
on it. Most Linux systems from 2023 on have it. To check, type
`python3 --version` in a terminal. Ubuntu 22.04 and Linux Mint 21 come with
3.10, which is too old.

| Your computer | File to download | How to open it |
|---|---|---|
| **Windows** | `snatch.exe` | Double-click it. |
| **Mac** | `Snatch-arm64.dmg` | Open it, drag Snatch to Applications. **First time only:** your Mac will block it until you allow it (see below). |
| **Linux** | `Snatch-x86_64.AppImage` | Right-click → Properties → tick "allow executing as program", then double-click. |

**The Mac version is the least tested.** It needs a Mac with an Apple chip (M1
or newer). Each release is checked to start on GitHub's Mac build machines, but
no one has used it on a real Mac yet. If it doesn't work for you, please
[open an issue](https://github.com/milnet01/snatch/issues).

### openSUSE Tumbleweed

On Tumbleweed you can install Snatch as a package instead of the AppImage. It
uses your system's yt-dlp and ffmpeg, and updates with the rest of your system.
In a terminal:

```bash
sudo zypper ar -f https://download.opensuse.org/repositories/home:/milnet:/snatch/openSUSE_Tumbleweed/home:milnet:snatch.repo
sudo zypper ref home_milnet_snatch
sudo zypper in snatch
```

The second command asks whether to trust the repository's signing key. Type
`a` (trust always). Then start Snatch from your applications menu.

This package does not include drag and drop, because the tool it needs
(tkinterdnd2) is not packaged for Tumbleweed. Paste links into the link box
instead.

<details>
<summary><b>Windows says "Windows protected your PC"</b></summary>

That's SmartScreen. It shows this for any program it hasn't seen many people
run yet — it is not a virus warning. Click **More info**, then **Run anyway**.
</details>

<details>
<summary><b>Mac says "Snatch cannot be opened because the developer cannot be verified"</b></summary>

Apple charges a yearly fee to sign apps, and Snatch isn't signed. The app is
fine; macOS is just being cautious about software it can't trace to a paid
developer account.

To allow it: try to open Snatch once and close the warning. Then open **System
Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to
the message about Snatch. You only do this once — after that it opens normally.
</details>

<details>
<summary><b>Linux: the AppImage won't run</b></summary>

The file needs permission to run. In a terminal:

```bash
chmod +x Snatch-x86_64.AppImage
./Snatch-x86_64.AppImage
```
</details>

<details>
<summary><b>Checking the download is the one we published</b></summary>

Releases after 1.1.1 include a `SHA256SUMS` file: a fingerprint of each
download. Save it beside your download, then compare. If the fingerprints
differ, the file is not the one this project released. Don't run it.

- **Linux:** `sha256sum -c --ignore-missing SHA256SUMS` prints `OK` next to
  the file.
- **Mac:** run `shasum -a 256 Snatch-arm64.dmg` in Terminal, and check the long
  code matches the `Snatch-arm64.dmg` line in `SHA256SUMS`.
- **Windows:** run `Get-FileHash snatch.exe` in PowerShell, and check the
  `Hash` matches the `snatch.exe` line in `SHA256SUMS` (upper or lower case
  does not matter).
</details>

---

## What you can do with it

**Download page** — Paste a link (or drag one onto the link box) and click
**Find video**. Then choose what to save and click **Download**:

- **Best quality** — the best picture and sound the site has. For a big screen.
- **Plays anywhere** — an MP4 no larger than Full HD, for phones, TVs and older
  computers.
- **Sound only** — an MP3, for music and podcasts. If you saved the video too,
  the sound goes beside it as `Title (sound).mp3`.

To pick an exact format instead, open **Choose from all formats** under the
three choices. **Add to queue** saves videos up to download together. The strip
along the bottom shows how the download is going, and **Show queue** lists each
queued video with its status.

**Search page** — Search YouTube without opening a browser. Preview a result to
check it's the right video before you download it. Use **Uploaded** to keep only
recent videos (last hour, today, this week, this month or this year), and click
a result to see the date it was uploaded. On Windows the preview player is built
in. On Linux and Mac it uses a free player called [mpv](https://mpv.io/) if you
have it installed; without it, the preview opens in your web browser.

**Media info page** — Point it at a video file already on your computer and it
tells you what's inside: how long it is, the quality, the file type.

**History page** — Everything you've downloaded, with a button to open the file
or the folder it went to.

**Settings** — The button at the top right: the layout, colours, the download
folder, the speed limit, sign-in for private videos, the log, and the yt-dlp
version.

**Layouts** — The pages above are the layout called One step at a time. Settings
has three more. **Side by side** keeps your downloads in view beside the video.
**One box, one list** has one box for links and searches, and every video in a
single list. **Classic** is the window Snatch had before.

**Other things it does**

- **Seven colour themes** — Dark, Nord, Monokai, YouTube, Dracula, Gruvbox and
  Solarized.
- **Skip sponsor segments** — optionally cuts sponsor reads out of YouTube
  videos automatically (SponsorBlock). Only sponsor reads are cut, not intros,
  outros or reminders.
- **Two qualities of one video** — download a video again in another quality and
  it is saved beside the first, with the quality in its name:
  `Title (720p).mp4`.
- **Subtitles** — download them alongside the video.
- **Speed limit** — stop Snatch from eating your whole connection.
- **Several at once** — download up to three queued videos together. It starts
  at 1. Above 1, filenames gain the video's id, and a speed limit or a cookies
  file keeps it to one at a time.
- **Parallel parts** — fetch several pieces of one video at once. It can help
  on a slow or distant connection; on a fast one it made little difference in
  testing, so it starts at 1. A speed limit, when set, takes priority.
- **Playlist links** — a video link that also names a playlist
  (`watch?v=…&list=…`) fetches and downloads that one video. A link to the
  playlist page itself lists the playlist so you can pick videos.
- **Private videos** — let Snatch use your web browser's sign-in (its "cookies")
  to reach age-restricted or members-only videos you already have access to. On
  Windows this works with Firefox only. On Linux and Mac you can also pick
  Chrome and similar browsers.
- **Updates itself** — on Linux (the AppImage) and Windows, when a newer
  Snatch is out it shows what changed since your version. Click **Update now** and
  it installs the update and reopens, with your queue and settings intact. It
  refuses any update not signed by this project's own key. On a Mac, or
  when running from source, the button opens the download page instead.

---

## Where Snatch keeps your files

Downloads go wherever you choose in the app. Snatch also keeps a few small
files of its own — your settings, your download history and your queue:

| Your computer | Where |
|---|---|
| **Windows** | Next to `snatch.exe`. Move the .exe and your settings move with it. |
| **Mac** | `~/Library/Application Support/Snatch` |
| **Linux** | `~/.local/share/snatch` |

These stay on your computer. Nothing is uploaded anywhere.

---

## Something's not working

**"No video formats found"** — the site may have changed. Snatch checks for
a newer yt-dlp when it starts. Open **Settings** and look at the button next
to the yt-dlp version. If it reads **Update to** and a version number, click it;
a newer yt-dlp usually fixes this. If it reads **Up to date**, there is no
newer one.

**Download stops partway** — check the disk isn't full, then try again. Snatch
resumes where it left off, if you choose the same quality within a week. The
unfinished part waits in a folder named `.snatch` in your save folder.

**The video and audio are separate files** — Snatch normally joins them for
you using a bundled tool. If you built Snatch yourself rather than downloading
it, you may be missing `ffmpeg`.

**Something else** — please [open an
issue](https://github.com/milnet01/snatch/issues) and say what you clicked and
what happened.

**Getting a log to attach.** Snatch normally records nothing. Open **Settings** and
tick **Keep a log: Record what Snatch does**, then do again what went wrong.
Snatch writes `snatch.log` next to your settings (the same folder as
`config.json` — see *Where Snatch keeps your files*), noting each search,
video and download, and what failed and why. **Settings → Show the log** shows
exactly where the file is and opens its folder. The box stays ticked until you
clear it.

If Snatch will not open at all, start it with the log already on:

```
SNATCH_LOG=1 ./Snatch-x86_64.AppImage      # Linux
set SNATCH_LOG=1 && Snatch.exe             # Windows, from a cmd window
```

The file is readable only by you and is capped in size, but it does contain
the links you used, private ones included, the words you searched for, and
folder names, which can hold your user name. Read it before attaching it to an issue.

---

## Running from source

Only needed if you want to change the code — the downloads above are complete
on their own.

**You'll need:** Python 3.10 or newer, Tkinter (`python3-tk` on Debian and
Ubuntu), and `yt-dlp` available on your `PATH`.

```bash
git clone https://github.com/milnet01/snatch.git
cd snatch
pip install -r requirements.txt
python3 snatch.py
```

Optional extras: `mpv` for the preview player, `ffmpeg`/`ffprobe` for merging
and Media Info, `zenity` for a nicer file picker on GNOME and KDE.

`Snatch.desktop` is a Linux launcher entry. Its `Exec=`, `Path=` and `Icon=`
lines point at `/mnt/Games/Scripts/Linux/Snatch`; edit them to match wherever
you cloned the repo, then copy it into `~/.local/share/applications/`.

### Building the downloadable files yourself

Each platform has one script, and GitHub Actions runs those same scripts — so
what you build locally is what CI builds.

```bash
scripts/build-linux.sh      # -> dist/Snatch-x86_64.AppImage   (run on Linux)
scripts/build-windows.sh    # -> dist/snatch.exe               (run on Windows)
scripts/build-macos.sh      # -> dist/Snatch-<arch>.dmg        (run on macOS)
```

Before pushing, run the local gate. It executes the real
`.github/workflows/ci.yml` through [`act`](https://github.com/nektos/act)
rather than imitating it, and tells you which jobs it could not run:

```bash
scripts/local-ci.sh          # lint + execute the Linux jobs in a container
scripts/local-ci.sh --lint   # lint only — enough for a docs-only change
```

### How the code is laid out

`SnatchApp` in `snatch/app.py` is assembled from seven mixins — one per tab,
plus the player, version checks and the download engine. The window itself is
built by a layout in `snatch/layouts/`. Anything slow runs on
a background thread and posts results back to the UI via `root.after(0, ...)`.

See [docs/building.md](docs/building.md) for how the downloads are produced
and where every version is pinned, [STANDARDS.md](STANDARDS.md) for the
architecture, theme system, security rules and coding conventions,
[ROADMAP.md](ROADMAP.md) for what's planned, and
[CHANGELOG.md](CHANGELOG.md) for what changed.

---

## Disclaimer

Only download videos you have the right to download. Respect copyright and
each site's terms of service. Snatch is not affiliated with or endorsed by
YouTube, Google, any other site it works with, or the yt-dlp project it is
built on.

## Licence

See [LICENSE](LICENSE). Snatch bundles [yt-dlp](https://github.com/yt-dlp/yt-dlp)
(Unlicense) and [ffmpeg](https://ffmpeg.org/) (LGPL/GPL), each under its own
licence.
