"""yt-dlp version checking and update logic, plus the Snatch self-update check"""

import os
import re
import json
import hashlib
import http.client
import subprocess
import threading
import time
import tkinter as tk
from tkinter import messagebox
import tempfile
import urllib.error
import urllib.request

from . import __version__
from .platform_utils import (_find_bundled_binary, exe_name, find_ytdlp, is_macos,
                             is_package_install, is_windows,
                             updated_ytdlp_path, user_bin_dir)
from .logging_setup import get_logger
from .utils import fsync_directory, open_or_report, retried, run_captured

log = get_logger(__name__)

# One HTTPS round-trip to the GitHub releases API, on a background thread.
# Also the per-read timeout of Snatch's own update downloads.
UPDATE_CHECK_TIMEOUT_SEC = 10

# yt-dlp's NIGHTLY channel, matching scripts/fetch-binaries.sh.
#
# The stable channel does NOT play YouTube (SNAT-0014): 1 in 5 videos played
# on the then-current stable, 5 in 5 on the nightly. So a self-update that
# pulled stable would be a downgrade wearing an upgrade's clothes.
#
# Keep the repo and the asset names in step with fetch-binaries.sh, which
# pins the copy each release bundles. The two cannot share a definition
# across a shell script and a Python module, so they are kept honest by this
# comment and by the version check running against the same repo it downloads
# from.
YTDLP_NIGHTLY_REPO = "yt-dlp/yt-dlp-nightly-builds"
YTDLP_RELEASE_API = (
    f"https://api.github.com/repos/{YTDLP_NIGHTLY_REPO}/releases/latest")
# The release API's JSON for one release: its metadata and asset list.
# 2 MB leaves wide room; anything past it is refused rather than read into
# memory.
YTDLP_RELEASE_API_MAX_BYTES = 2 * 1024 * 1024
YTDLP_DOWNLOAD_TIMEOUT = 180
# An update writes under this prefix and renames into place. A run that was
# killed leaves its temp file; one older than this is not a run in progress.
YTDLP_TEMP_PREFIX = ".yt-dlp-new-"
YTDLP_STALE_TEMP_AGE_SEC = 3600
# Bound on `yt-dlp --version`. yt-dlp.exe unpacks itself on every run and
# waits for any virus scanner: up to 13 s measured on a busy Windows PC.
YTDLP_PROBE_TIMEOUT = 30
YTDLP_CHUNK_BYTES = 256 * 1024
# yt-dlp's own binaries run ~30 MB. The cap only has to stop a redirect to
# something enormous from filling the user's disk.
YTDLP_MAX_BYTES = 128 * 1024 * 1024
# The checksum manifest every nightly release publishes alongside the binaries.
# Lines are "<64 hex>  <asset name>".
YTDLP_SUMS_ASSET = "SHA2-256SUMS"
YTDLP_SUMS_MAX_BYTES = 64 * 1024
# A release tag is a yt-dlp nightly datestamp such as 2026.08.30.232658. It
# arrives from the GitHub API and is interpolated into a download path, so a
# value containing "/" or ".." would re-point that path within github.com.
YTDLP_TAG_RE = re.compile(r"\A[0-9][0-9.]{0,31}\Z")


# What a release-API fetch and parse can raise besides the cases named in
# _check_version_thread: a connection dropped mid-read (OSError), a short
# body (http.client.IncompleteRead), a reply that is not an object or has a
# null tag_name (AttributeError), and JSON nested past Python's recursion
# limit (RecursionError).
_RELEASE_CHECK_ERRORS = (OSError, ValueError, AttributeError,
                         RecursionError, http.client.HTTPException)


# Snatch's own releases, which have nothing to do with yt-dlp's version line.
SNATCH_RELEASE_API = "https://api.github.com/repos/milnet01/snatch/releases/latest"
SNATCH_RELEASE_PAGE = "https://github.com/milnet01/snatch/releases/latest"
SNATCH_RELEASE_MAX_BYTES = 1024 * 1024
SNATCH_TAG_RE = re.compile(r"\Av([0-9]+)\.([0-9]+)\.([0-9]+)\Z")


def version_tuple(version):
    """"1.4.0" as (1, 4, 0), for comparing versions."""
    return tuple(int(part) for part in version.split("."))


def tag_version(tag):
    """The version text in a Snatch release tag ("v1.4.0" -> "1.4.0"), else None."""
    match = SNATCH_TAG_RE.match(tag) if isinstance(tag, str) else None
    return ".".join(match.groups()) if match else None


def newer_app_version(tag, current):
    """The version in a release `tag` if it is newer than `current`, else None."""
    latest = tag_version(tag)
    if latest is None or version_tuple(latest) <= version_tuple(current):
        return None
    return latest


class _HttpsOnlyRedirects(urllib.request.HTTPRedirectHandler):
    """Refuse each redirect hop off HTTPS before following it (SNAT-0038).

    Checking only the final URL passes https -> http -> https, whose middle
    hop anyone on the path could read and rewrite (FIBR-0167).
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            fp.close()
            raise ValueError("refusing a redirect off HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# Our own opener, not install_opener(): replacing the process-wide one would
# change every other urllib caller in the process.
_HTTPS_OPENER = urllib.request.build_opener(_HttpsOnlyRedirects)


def _open_https(url, timeout):
    """Open an HTTPS URL, refusing any redirect hop that leaves HTTPS.

    urllib follows redirects, and its stock HTTPRedirectHandler permits an
    https -> http downgrade, so _HTTPS_OPENER checks every hop. The response
    URL is checked as well, so nothing past the opener can hand back a
    non-HTTPS answer unnoticed.
    """
    if not url.startswith("https://"):
        raise ValueError("refusing a request that is not HTTPS")
    req = urllib.request.Request(url, headers={"User-Agent": "Snatch"})
    resp = _HTTPS_OPENER.open(req, timeout=timeout)
    if not resp.geturl().startswith("https://"):
        resp.close()
        raise ValueError("refusing a download redirected off HTTPS")
    return resp


def save_and_hash(resp, out, max_bytes, too_large, on_chunk=None):
    """Write a response to `out`: (how many bytes came, their SHA-256 hex).

    Raises `too_large`, an exception, past `max_bytes`. `on_chunk`, if given,
    is told the bytes so far after each piece, and may raise to stop. Whether
    it all came, and is the right file, the caller judges.
    """
    digest = hashlib.sha256()
    written = 0
    while chunk := resp.read(YTDLP_CHUNK_BYTES):
        written += len(chunk)
        if written > max_bytes:
            raise too_large
        digest.update(chunk)
        out.write(chunk)
        if on_chunk:
            on_chunk(written)
    return written, digest.hexdigest()


def _ytdlp_expected_digest(tag, asset):
    """Return the published SHA-256 for one release asset, else raise.

    This is the only thing standing between the update and running whatever
    the network returned. Fetched from the same release as the binary, so it
    is not a defence against a compromised release -- it is a defence against
    anything that can alter bytes in transit or serve a substitute.
    """
    url = (f"https://github.com/{YTDLP_NIGHTLY_REPO}/releases/download/"
           f"{tag}/{YTDLP_SUMS_ASSET}")
    with _open_https(url, YTDLP_DOWNLOAD_TIMEOUT) as resp:
        body = resp.read(YTDLP_SUMS_MAX_BYTES).decode("utf-8", "replace")
    for line in body.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1] == asset:
            digest = parts[0].lower()
            if len(digest) != 64 or not all(c in "0123456789abcdef" for c in digest):
                raise ValueError(f"{YTDLP_SUMS_ASSET} gave a malformed digest")
            return digest
    raise ValueError(f"{YTDLP_SUMS_ASSET} does not list {asset}")


def _sweep_stale_ytdlp_temps(folder):
    """Delete update temp files a killed run left in `folder`. Never raises."""
    now = time.time()
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return
    for entry in entries:
        if not entry.name.startswith(YTDLP_TEMP_PREFIX):
            continue
        try:
            if not entry.is_file(follow_symlinks=False):
                continue
            if now - entry.stat(follow_symlinks=False).st_mtime < YTDLP_STALE_TEMP_AGE_SEC:
                continue
            os.unlink(entry.path)
        except OSError:
            log.debug("Left %s for next time", entry.path, exc_info=True)


def _fallback_words():
    """(button word, sentence phrase) for the copy Revert returns to.

    A distro package ships no yt-dlp of its own: Revert returns to the
    system's (SNAT-0028). One helper, so the button and the three messages
    cannot disagree.
    """
    if is_package_install():
        return ("system", "your system's yt-dlp")
    return ("bundled", "the copy that came with Snatch")


def _ytdlp_asset_name():
    """Release asset for this platform, mirroring scripts/fetch-binaries.sh."""
    if is_windows():
        return "yt-dlp.exe"
    if is_macos():
        return "yt-dlp_macos"
    return "yt-dlp"


class VersionMixin:
    """Mixin providing the yt-dlp version check and update, and the check
    for a newer Snatch (button, offer and update dialog).
    Expects the host class to have: root, version_var, status_var,
    ytdlp_update_btn, app_update_btn, ytdlp_current_version, ytdlp_latest_version,
    available_app_version, dismissed_app_version, app_update_offer,
    update_installer, ytdlp_offer_shown, layout, _update_dialog and
    _save_config().
    """

    def check_app_update(self):
        """Look once, in the background, for a newer Snatch.

        Never on a distro package: zypper updates it (SNAT-0028).
        """
        if is_package_install():
            return
        thread = threading.Thread(target=self._check_app_update_thread)
        thread.daemon = True
        thread.start()

    def _check_app_update_thread(self):
        # Silent on any failure. Being offline is not worth telling anyone.
        try:
            with _open_https(SNATCH_RELEASE_API, UPDATE_CHECK_TIMEOUT_SEC) as resp:
                data = json.loads(resp.read(SNATCH_RELEASE_MAX_BYTES))
            latest = newer_app_version(data.get("tag_name"), __version__)
        except _RELEASE_CHECK_ERRORS:
            log.debug("Could not check for a newer Snatch", exc_info=True)
            return
        if not latest:
            return
        offer = None
        # A version the user dismissed shows nothing, so its notes are not
        # fetched either (SNAT-0129).
        if latest == self.dismissed_app_version:
            return
        if self.update_installer is not None:
            # Imported here: self_update imports this module.
            from .self_update import find_offer, with_notes
            offer = find_offer(data, __version__,
                               self.update_installer.asset_name)
            if offer is not None:
                offer = with_notes(offer, __version__)
        del data
        self.root.after(0, lambda: self._show_app_update(latest, offer))

    def _show_app_update(self, latest, offer=None):
        if latest == self.dismissed_app_version:
            return
        self.available_app_version = latest
        self.app_update_offer = offer
        self.app_update_btn.config(
            text=self.layout.UPDATE_TEXT.format(latest))
        self.app_update_btn.pack(side=tk.LEFT, padx=(0, 12))

    def _on_app_update_click(self):
        # A signed offer and a build that can replace itself: show the notes
        # and offer to install (SNAT-0038). Anything else: the release page.
        if self.app_update_offer is not None and self.update_installer is not None:
            from .update_dialog import UpdateDialog
            if self._update_dialog is not None and self._update_dialog.winfo_exists():
                self._update_dialog.lift()
                return
            self._update_dialog = UpdateDialog(
                self, self.app_update_offer, self.update_installer)
            return
        latest = self.available_app_version
        if messagebox.askyesno(
                "New Version of Snatch",
                f"Snatch {latest} is available.\n\n"
                "Open its download page?\n\n"
                "Choosing No hides this until a newer version comes out."):
            open_or_report(SNATCH_RELEASE_PAGE, "the release page")
            return
        self._dismiss_app_update()

    def _dismiss_app_update(self):
        """Hide the button until a newer version than this one comes out."""
        self.dismissed_app_version = self.available_app_version
        self.available_app_version = None
        self.app_update_offer = None
        self.app_update_btn.pack_forget()
        self._save_config()

    def check_ytdlp_version(self):
        """Check current yt-dlp version and compare with latest"""
        thread = threading.Thread(target=self._check_version_thread)
        thread.daemon = True
        thread.start()

    def _drop_outdated_ytdlp(self):
        """Delete a fetched yt-dlp that is no newer than the bundled one.

        A new release of Snatch can bundle a newer yt-dlp than the one fetched
        months ago, which would go on being used.
        """
        fetched = updated_ytdlp_path()
        bundled = _find_bundled_binary("yt-dlp")
        if not fetched or not bundled:
            return
        ours, theirs = self._probe_version(fetched), self._probe_version(bundled)
        if ours and theirs and self._version_compare(ours, theirs) <= 0:
            log.info("Removing yt-dlp %s: the bundled one is %s", ours, theirs)
            try:
                os.unlink(fetched)
            except OSError:
                log.warning("Could not remove %s", fetched, exc_info=True)

    def _check_version_thread(self):
        self._drop_outdated_ytdlp()
        # Get current installed version
        try:
            result = run_captured([find_ytdlp(), "--version"],
                                  YTDLP_PROBE_TIMEOUT)
            if result.returncode == 0:
                self.ytdlp_current_version = result.stdout.strip()
                self.root.after(0, lambda: self.version_var.set(f"v{self.ytdlp_current_version}"))
            else:
                log.warning("yt-dlp --version exited with %s: %s",
                            result.returncode, (result.stderr or "")[-300:])
                self.root.after(0, lambda: self.version_var.set("Version unknown"))
                self.root.after(0, self._check_failed)
                return
        except FileNotFoundError:
            log.warning("yt-dlp binary not found", exc_info=True)
            self.root.after(0, lambda: self.version_var.set("yt-dlp not found"))
            self.root.after(0, self._check_failed)
            return
        except subprocess.TimeoutExpired:
            log.warning("yt-dlp --version did not answer in %ss",
                        YTDLP_PROBE_TIMEOUT)
            self.root.after(0, lambda: self.version_var.set("Version check timed out"))
            self.root.after(0, self._check_failed)
            return
        except OSError:
            # A binary that exists but cannot be executed: wrong architecture,
            # missing exec bit, a truncated download. Reporting that as "not
            # found" sent people looking for a file that is right there.
            log.warning("yt-dlp is present but would not run", exc_info=True)
            self.root.after(0, lambda: self.version_var.set("yt-dlp will not run"))
            self.root.after(0, self._check_failed)
            return

        # Check latest version from GitHub
        try:
            with _open_https(YTDLP_RELEASE_API,
                             UPDATE_CHECK_TIMEOUT_SEC) as response:
                raw = response.read(YTDLP_RELEASE_API_MAX_BYTES + 1)
            if len(raw) > YTDLP_RELEASE_API_MAX_BYTES:
                raise ValueError("release reply larger than expected")
            data = json.loads(raw.decode())
            del raw
            self.ytdlp_latest_version = (data.get("tag_name") or "").lstrip("v")
            del data  # Free API response JSON

            if not (self.ytdlp_latest_version and self.ytdlp_current_version):
                raise ValueError("no version to compare")
            if self._version_compare(self.ytdlp_latest_version, self.ytdlp_current_version) > 0:
                self.root.after(0, self._show_update_available)
            else:
                self.root.after(0, self._is_up_to_date)
        except urllib.error.HTTPError as exc:
            # 403 and 429 here are GitHub's unauthenticated rate limit, not a
            # broken app -- observed on this machine 2026-09-02. Saying so
            # stops the user chasing a fault that will clear on its own.
            rate_limited = exc.code in (403, 429)
            log.warning("Update check got HTTP %s from GitHub", exc.code)
            label = "Rate limited" if rate_limited else "Check failed"
            self.root.after(0, lambda: self._check_failed(label))
        except (urllib.error.URLError, TimeoutError):
            log.warning("Update check could not reach GitHub", exc_info=True)
            self.root.after(0, lambda: self._check_failed("No connection"))
        except ValueError:
            # json.JSONDecodeError and UnicodeDecodeError are both ValueError:
            # something answered, but not the JSON this expects. So is
            # _open_https refusing a redirect off HTTPS (SNAT-0074), a reply
            # over the size cap, and a reply with no version in it.
            log.warning("Update check got an unreadable response", exc_info=True)
            self.root.after(0, lambda: self._check_failed("Check failed"))
        except _RELEASE_CHECK_ERRORS:
            # The rest: a dropped connection mid-read, a short body, a reply
            # of the wrong shape, JSON nested too deep. Each leaves the button
            # in a defined state instead of ending the thread with a trace.
            log.warning("Update check failed", exc_info=True)
            self.root.after(0, lambda: self._check_failed("Check failed"))

    @staticmethod
    def _version_compare(v1, v2):
        """Compare version strings. Returns >0 if v1>v2, <0 if v1<v2, 0 if equal"""
        def normalize(v):
            return [int(x) for x in re.sub(r'[^\d.]', '', v).split('.')]

        try:
            parts1 = normalize(v1)
            parts2 = normalize(v2)

            for i in range(max(len(parts1), len(parts2))):
                p1 = parts1[i] if i < len(parts1) else 0
                p2 = parts2[i] if i < len(parts2) else 0
                if p1 > p2:
                    return 1
                elif p1 < p2:
                    return -1
            return 0
        except (ValueError, TypeError):
            # normalize() strips to digits and dots and then int()s each part,
            # so a version with no digits at all yields '' -> ValueError, and a
            # non-string argument fails in re.sub -> TypeError. Both mean "this
            # is not a dotted numeric version", which is what the string
            # comparison below is for.
            log.debug("Falling back to string comparison for %r vs %r",
                      v1, v2, exc_info=True)
            return (v1 > v2) - (v1 < v2)

    def _show_update_available(self):
        """Offer the newer nightly. Every platform can take it (SNAT-0016).

        The download goes to user_bin_dir(), which is writable and outlives
        the process, so a packaged build can replace its bundled yt-dlp.
        """
        self._set_ytdlp_button(f"Update to {self.ytdlp_latest_version}", tk.NORMAL)
        self.status_var.set(
            f"Update available: {self.ytdlp_current_version} -> {self.ytdlp_latest_version}")
        # A distro package asks once ever while it runs the system's copy; the
        # button stays the way to the download (SNAT-0028). Set only here, so
        # an offline or rate-limited launch does not use the offer up.
        if is_package_install() and not updated_ytdlp_path():
            if self.ytdlp_offer_shown:
                return
            self.ytdlp_offer_shown = True
            self._save_config()
        self._prompt_update()

    # The open Settings window, which shows the same button; None when closed.
    _settings_window = None

    def _set_ytdlp_button(self, text, state):
        """What the yt-dlp button says and whether it can be pressed."""
        self.ytdlp_update_btn.config(text=text, state=state)
        if self._settings_window is not None:
            self._settings_window.refresh()

    # What the button says while there is no update and nothing to revert.
    ytdlp_idle_text = "Checking…"
    _ytdlp_updating = False

    def _check_failed(self, label="Check failed"):
        """A version probe or the GitHub check failed. Main thread.

        A fetched yt-dlp in use keeps its way back: the Revert button is
        shown whatever failed, because it needs neither a working probe nor a
        network, and a fetched copy that will not run is exactly when it is
        wanted (SNAT-0109). Otherwise `label` is shown disabled.
        """
        self.ytdlp_idle_text = label
        if updated_ytdlp_path():
            self._refresh_idle_button()
        else:
            self._set_ytdlp_button(label, tk.DISABLED)

    def _is_up_to_date(self):
        """The check found nothing newer. Main thread."""
        self.ytdlp_idle_text = "Up to date"
        self._refresh_idle_button()

    def _refresh_idle_button(self):
        """Set the button for the nothing-to-update case.

        Offers the way back to the bundled copy (on a distro package, the
        system's) whenever a fetched one is in use -- the escape hatch for a
        nightly that misbehaves.

        Offered on every path, source included: user_bin_dir() keeps fetched
        copies apart from the bundled bin/ (under bin/updated/ from source),
        so there is always a bundled copy to revert to.
        """
        if updated_ytdlp_path():
            word, _ = _fallback_words()
            self._set_ytdlp_button(f"Revert to {word} yt-dlp", tk.NORMAL)
        else:
            self._set_ytdlp_button(self.ytdlp_idle_text, tk.DISABLED)

    def update_ytdlp(self):
        """Button action: fetch the newer nightly, or go back to the bundled copy.

        One button with two jobs, because which one is available is never
        ambiguous -- there is either something newer to fetch, or a fetched
        copy in use, and _refresh_idle_button() has already said which.
        """
        newer = (self.ytdlp_latest_version and self.ytdlp_current_version and
                 self._version_compare(self.ytdlp_latest_version,
                                       self.ytdlp_current_version) > 0)
        if newer:
            self._prompt_update()
        elif updated_ytdlp_path():
            # Must match the guard in _refresh_idle_button: that one decides
            # whether the button is offered, this one what a click does.
            self._prompt_revert()

    def _prompt_update(self):
        if not self.ytdlp_latest_version:
            return
        _, fallback = _fallback_words()
        if messagebox.askyesno(
                "Update yt-dlp",
                f"Download yt-dlp {self.ytdlp_latest_version}?\n\n"
                f"It is saved inside Snatch's own folder.\n"
                f"{fallback[0].upper()}{fallback[1:]} is kept, so you can go "
                f"back to it at any time."):
            self._do_update()

    def _prompt_revert(self):
        """Delete the fetched copy so find_ytdlp() falls back to the floor."""
        path = updated_ytdlp_path()
        if not path:
            return
        _, fallback = _fallback_words()
        if not messagebox.askyesno(
                "Revert yt-dlp",
                f"Go back to {fallback}?\n\n"
                "Use this if a downloaded version stops working. You can\n"
                "download the newest one again afterwards."):
            return
        try:
            os.unlink(path)
        except OSError as e:
            messagebox.showerror(
                "Error", f"Could not remove the downloaded yt-dlp:\n{e}")
            return
        self.status_var.set(f"Reverted to {fallback}")
        self.check_ytdlp_version()

    def _do_update(self):
        """Perform the actual update"""
        if self._ytdlp_updating:
            return
        self._ytdlp_updating = True
        self.status_var.set("Updating yt-dlp...")
        self._set_ytdlp_button("Updating...", tk.DISABLED)
        thread = threading.Thread(target=self._update_ytdlp_thread)
        thread.daemon = True
        thread.start()

    @staticmethod
    def _probe_version(path):
        """Run a candidate binary and return the version it reports, else None.

        Detects a truncated file, an HTML error page saved under a binary's
        name, or a build for the wrong architecture; the caller then keeps the
        working copy.

        This is NOT what makes promoting a download safe: it runs the
        candidate, so by the time it can report anything the file has already
        executed as the user. What makes the promotion safe is the SHA-256
        comparison the caller performs BEFORE calling this.
        """
        try:
            result = run_captured([path, "--version"], YTDLP_PROBE_TIMEOUT)
        except (OSError, subprocess.SubprocessError):
            log.warning("%s did not run", path, exc_info=True)
            return None
        if result.returncode != 0:
            log.warning("%s --version exited with %s: %s", path,
                        result.returncode, (result.stderr or "")[-300:])
            return None
        return result.stdout.strip() or None

    def _update_ytdlp_thread(self):
        """Download the current nightly yt-dlp into user_bin_dir().

        Written under a temp name in the SAME directory and renamed into
        place only once the downloaded bytes have matched the digest the
        release publishes AND the file has reported a version, so a truncated
        download or a crash mid-write leaves the previous state intact.
        os.replace is atomic within one filesystem, which is why the temp file
        cannot live in /tmp.

        It pulls the nightly channel, not stable (SNAT-0014).
        """
        target_dir = user_bin_dir()
        asset = _ytdlp_asset_name()
        final_path = os.path.join(
            target_dir, exe_name("yt-dlp"))
        tag = self.ytdlp_latest_version or ""
        tmp_path = None
        try:
            # The tag comes from the GitHub API response and is interpolated
            # into a download path, so its shape is checked before it can
            # re-point that path with a "/" or a "..".
            if not YTDLP_TAG_RE.match(tag):
                raise ValueError(f"refusing an implausible release tag: {tag!r}")

            # Fetched first: with no expected digest there is nothing to verify
            # against, and a download nobody can verify should not be written.
            expected = _ytdlp_expected_digest(tag, asset)

            url = (f"https://github.com/{YTDLP_NIGHTLY_REPO}/releases/download/"
                   f"{tag}/{asset}")
            _sweep_stale_ytdlp_temps(target_dir)
            fd, tmp_path = tempfile.mkstemp(prefix=YTDLP_TEMP_PREFIX,
                                            dir=target_dir)
            with os.fdopen(fd, "wb") as out:
                with _open_https(url, YTDLP_DOWNLOAD_TIMEOUT) as resp:
                    written, actual = save_and_hash(
                        resp, out, YTDLP_MAX_BYTES,
                        ValueError("download far larger than expected"))
                # On disk before the replace: a crash after it must not leave
                # a truncated file preferred over the bundled copy.
                out.flush()
                os.fsync(out.fileno())
            if not written:
                raise ValueError("the download was empty")

            if actual != expected:
                raise ValueError(
                    "the download does not match the checksum this release "
                    f"publishes (expected {expected[:16]}..., "
                    f"got {actual[:16]}...), so it was discarded")

            # Only now is it safe to make the file executable and run it.
            os.chmod(tmp_path, 0o700)
            new_version = self._probe_version(tmp_path)
            if not new_version:
                raise ValueError(
                    "the downloaded file does not run, so it was discarded")

            try:
                retried(lambda: os.replace(tmp_path, final_path))
            except PermissionError as exc:
                if not is_windows():
                    raise
                # Windows refuses to replace a program while it runs.
                raise PermissionError(
                    "The yt-dlp in use now could not be replaced. Let running "
                    "downloads finish, then try again.") from exc
            tmp_path = None
            fsync_directory(target_dir)
            self.root.after(0, lambda: self._update_complete(new_version))
        except Exception as e:
            # Deliberately broad (SNAT-0053).
            # This wraps download, checksum, chmod, probe and replace, and
            # every one of them failing means the same thing: do not install
            # this file, keep the copy we have, tell the user why. Narrowing
            # it would let an unnamed failure escape into a daemon thread,
            # where nothing reports it and the temp file is never cleaned up.
            # The exception text is shown to the user, not discarded.
            log.exception("yt-dlp self-update failed")
            detail = str(e) or e.__class__.__name__
            self.root.after(0, lambda: self._update_failed(
                f"Could not update yt-dlp.\n\n{detail}\n\n"
                f"Snatch is still using the copy it had before."))
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    def _update_complete(self, new_version):
        """Handle successful update - verify and update display"""
        self._ytdlp_updating = False
        old_version = self.ytdlp_current_version

        if new_version:
            self.ytdlp_current_version = new_version
            self.version_var.set(f"v{new_version}")

        # Check if we're now up to date
        if new_version and self.ytdlp_latest_version and self._version_compare(self.ytdlp_latest_version, new_version) <= 0:
            self._is_up_to_date()
            self.status_var.set(f"Updated from {old_version} to {new_version}")
            messagebox.showinfo("Success", f"yt-dlp updated successfully!\n\n{old_version} -> {new_version}")
        elif new_version and new_version != old_version:
            self._set_ytdlp_button(f"Update to {self.ytdlp_latest_version}", tk.NORMAL)
            self.status_var.set(f"Updated to {new_version}, but {self.ytdlp_latest_version} is available")
            messagebox.showinfo("Partial Update",
                                f"yt-dlp updated from {old_version} to {new_version},\n"
                                f"but version {self.ytdlp_latest_version} is still newer.")
        else:
            self._set_ytdlp_button(f"Update to {self.ytdlp_latest_version}", tk.NORMAL)
            self.status_var.set("Update may not have applied")
            messagebox.showwarning("Update Warning",
                                   "The download finished, but yt-dlp is still version "
                                   f"{old_version}.\n\nIt still works. The newer one may "
                                   "not be out yet, so try again later.")

    def _update_failed(self, message):
        """Handle failed update"""
        self._ytdlp_updating = False
        self.status_var.set("Update failed")
        self._set_ytdlp_button(f"Update to {self.ytdlp_latest_version}", tk.NORMAL)
        messagebox.showerror("Error", message)
