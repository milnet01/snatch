#!/usr/bin/env python3
"""Sign a draft Snatch release and publish it (SNAT-0038).

Usage:
    python3 scripts/sign-release.py vX.Y.Z

CI publishes each tagged release as a draft. This runs on the maintainer's
PC, where the key is: it checks the draft's assets against its SHA256SUMS and
against what GitHub's build of this PC's own tag logged, asks before signing,
writes and signs SNATCH-UPDATE, verifies the signature with the public key
committed in snatch/update_key.py, uploads both files, publishes, and then
downloads them back and verifies them again.

The key is read from $SNATCH_SIGNING_KEY, by default
~/.config/snatch-release/signing.key. Needs `gh`, signed in.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from snatch.self_update import (MANIFEST_ASSET, MANIFEST_HEADER,
                                SIGNATURE_ASSET, parse_manifest)
from snatch.update_key import public_key
from snatch.version import SNATCH_TAG_RE

REPO = "milnet01/snatch"
DEFAULT_KEY = Path("~/.config/snatch-release/signing.key").expanduser()
SUMS = "SHA256SUMS"
# One of each, as the release job in .github/workflows/ci.yml attaches them.
# Its SHA256SUMS step and its files: list name the same set; change all three
# together.
PLATFORM_ASSETS = (re.compile(r"Snatch-[A-Za-z0-9_]+\.AppImage"),
                   re.compile(r"snatch\.exe"),
                   re.compile(r"Snatch-[A-Za-z0-9_]+\.dmg"))
SUMS_LINE_RE = re.compile(r"([0-9a-f]{64})  (\S+)")
WORKFLOW = "ci.yml"
RELEASE_JOB = "release"
# A line of that job's log ends with the time and what the step printed.
LOGGED_SUM_RE = re.compile(r"Z ([0-9a-f]{64})  (\S+)$", re.MULTILINE)
GIT_TIMEOUT_SEC = 30
# The three builds are some 150 MB each.
GH_DOWNLOAD_TIMEOUT_SEC = 1800
GH_TIMEOUT_SEC = 120
HASH_CHUNK_BYTES = 1024 * 1024


def fail(message):
    sys.exit(f"sign-release: {message}")


def gh(*args, timeout=GH_TIMEOUT_SEC):
    try:
        subprocess.run(["gh", *args, "--repo", REPO], check=True,
                       timeout=timeout)
    except subprocess.CalledProcessError as exc:
        fail(f"gh {' '.join(args[:2])} failed with status {exc.returncode}")
    except subprocess.TimeoutExpired:
        fail(f"gh {' '.join(args[:2])} did not finish in {timeout}s")


def gh_reads(*args):
    """What a gh command that changes nothing prints."""
    try:
        return subprocess.run(["gh", *args, "--repo", REPO], check=True,
                              capture_output=True, encoding="utf-8",
                              timeout=GH_TIMEOUT_SEC).stdout
    except subprocess.CalledProcessError as exc:
        fail(f"gh {' '.join(args[:2])} failed: {exc.stderr.strip()}")
    except subprocess.TimeoutExpired:
        fail(f"gh {' '.join(args[:2])} did not finish in {GH_TIMEOUT_SEC}s")


def tagged_commit(tag):
    """The commit `tag` names in this PC's own copy of the repository."""
    done = subprocess.run(["git", "rev-parse", "--verify", "--quiet",
                           f"refs/tags/{tag}^{{commit}}"], cwd=ROOT,
                          check=False, capture_output=True, text=True,
                          timeout=GIT_TIMEOUT_SEC)
    if done.returncode != 0:
        fail(f"this PC has no tag {tag}, so the build cannot be checked "
             "against it")
    return done.stdout.strip()


def built_sums(tag, commit):
    """The checksums the release job logged when it built `commit`."""
    runs = json.loads(gh_reads(
        "run", "list", "--workflow", WORKFLOW, "--branch", tag, "--event",
        "push", "--json", "databaseId,headSha,conclusion"))
    runs = [run for run in runs if run["headSha"] == commit
            and run["conclusion"] == "success"]
    if len(runs) != 1:
        fail(f"found {len(runs)} finished builds of {tag} at {commit[:12]}, "
             "the commit it names on this PC; expected one")
    run_id = str(runs[0]["databaseId"])
    jobs = json.loads(gh_reads("run", "view", run_id, "--json", "jobs"))["jobs"]
    ids = [str(job["databaseId"]) for job in jobs
           if job["name"] == RELEASE_JOB]
    if len(ids) != 1:
        fail(f"build {run_id} has no single {RELEASE_JOB!r} job")
    log = gh_reads("run", "view", "--job", ids[0], "--log")
    return set(LOGGED_SUM_RE.findall(log.replace("\r", "")))


def check_asset_names(tag, sums):
    """Stop if the draft holds a file nobody has checked."""
    assets = json.loads(gh_reads("release", "view", tag, "--json",
                                 "assets"))["assets"]
    known = {name for _digest, name in sums} | {SUMS, MANIFEST_ASSET,
                                                SIGNATURE_ASSET}
    extra = sorted({asset["name"] for asset in assets} - known)
    if extra:
        fail(f"the draft holds files this script does not know: "
             f"{', '.join(extra)}")


def confirm(tag, commit, sums):
    print(f"{tag} was built by GitHub from {commit[:12]}, and its files match "
          "the build's log:")
    for digest, name in sums:
        print(f"  {digest}  {name}")
    try:
        answer = input(f"Type {tag} to sign and publish it: ")
    except EOFError:
        answer = ""
    if answer.strip() != tag:
        fail("not confirmed, so nothing was signed")


def download(tag, folder, *names):
    patterns = [arg for name in names for arg in ("--pattern", name)]
    gh("release", "download", tag, *patterns, "--dir", str(folder),
       timeout=GH_DOWNLOAD_TIMEOUT_SEC)


def read_key():
    path = Path(os.environ.get("SNATCH_SIGNING_KEY") or DEFAULT_KEY)
    if not path.is_file():
        fail(f"no signing key at {path}. Restore it from your backup. Do not "
             "make a new one: installed copies only accept the old key.")
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        fail(f"{path} is not an Ed25519 key")
    return key


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def checked_sums(folder):
    """SHA256SUMS's lines, once it names exactly the platform assets."""
    lines = (folder / SUMS).read_text(encoding="ascii").splitlines()
    entries = [SUMS_LINE_RE.fullmatch(line) for line in lines]
    if None in entries or len(entries) != len(PLATFORM_ASSETS):
        fail(f"{SUMS} is not exactly {len(PLATFORM_ASSETS)} checksum lines")
    names = [entry.group(2) for entry in entries]
    for pattern in PLATFORM_ASSETS:
        if sum(1 for name in names if pattern.fullmatch(name)) != 1:
            fail(f"{SUMS} does not list exactly one {pattern.pattern}")
    return [(entry.group(1), entry.group(2)) for entry in entries]


def verify(manifest, signature, version):
    try:
        public_key().verify(signature, manifest)
    except InvalidSignature:
        fail("the signature does not match the public key committed in "
             "snatch/update_key.py. Is SNATCH_SIGNING_KEY the release key?")
    if parse_manifest(manifest)[0] != version:
        fail(f"{MANIFEST_ASSET} does not name {version}")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tag = sys.argv[1]
    match = SNATCH_TAG_RE.match(tag)
    if match is None:
        fail(f"{tag!r} is not a vX.Y.Z tag")
    version = ".".join(match.groups())
    key = read_key()
    commit = tagged_commit(tag)

    with tempfile.TemporaryDirectory(prefix="snatch-sign-") as work:
        work = Path(work)
        download(tag, work, SUMS)
        sums = checked_sums(work)
        check_asset_names(tag, sums)
        if built_sums(tag, commit) != set(sums):
            fail(f"{SUMS} is not what GitHub's build of {tag} logged. The "
                 "draft may have been changed since it was built. Nothing "
                 "was signed.")
        download(tag, work, *(name for _digest, name in sums))
        for digest, name in sums:
            if sha256_file(work / name) != digest:
                fail(f"{name} does not match {SUMS}")
        confirm(tag, commit, sums)

        lines = [MANIFEST_HEADER, f"version {version}"]
        lines += [f"{digest}  {name}" for digest, name in sums]
        manifest = ("\n".join(lines) + "\n").encode("ascii")
        signature = key.sign(manifest)
        verify(manifest, signature, version)

        (work / MANIFEST_ASSET).write_bytes(manifest)
        (work / SIGNATURE_ASSET).write_bytes(signature)
        gh("release", "upload", tag, str(work / MANIFEST_ASSET),
           str(work / SIGNATURE_ASSET), "--clobber")
        gh("release", "edit", tag, "--draft=false")

        # Published already: a failure from here on must not leave a release
        # people can download with a manifest that does not verify.
        try:
            back = work / "published"
            download(tag, back, MANIFEST_ASSET, SIGNATURE_ASSET)
            published = (back / MANIFEST_ASSET).read_bytes()
            if published != manifest:
                fail(f"the published {MANIFEST_ASSET} differs from what was "
                     "signed")
            verify(published, (back / SIGNATURE_ASSET).read_bytes(), version)
        except BaseException:
            print(f"sign-release: verify-back failed; returning {tag} to "
                  "draft", file=sys.stderr)
            gh("release", "edit", tag, "--draft=true")
            raise

    print(f"Signed and published {tag}; the published files verify.")


if __name__ == "__main__":
    main()
