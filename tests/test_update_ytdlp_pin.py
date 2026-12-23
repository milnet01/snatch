"""scripts/update-ytdlp-pin.sh checks what it writes and writes all or nothing.

SNAT-0101. The script runs against a copy of the files it edits, with a fake
curl on PATH serving a made-up release, so nothing reaches the network.
"""

import json
import os
import pathlib
import shutil
import stat
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT_TIMEOUT_SEC = 30
GOOD_TAG = "2099.01.02.123456"
ASSETS = ("yt-dlp", "yt-dlp_macos", "yt-dlp.exe")


def _release(tag=GOOD_TAG, digest="ab" * 32):
    return {"tag_name": tag,
            "assets": [{"name": n, "digest": f"sha256:{digest}"}
                       for n in ASSETS]}


@pytest.fixture
def tree(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "docs").mkdir()
    for rel in ("scripts/update-ytdlp-pin.sh", "scripts/fetch-binaries.sh",
                "scripts/https-curl.sh", "docs/building.md"):
        shutil.copy2(ROOT / rel, tmp_path / rel)
    fakebin = tmp_path / "fakebin"
    fakebin.mkdir()
    curl = fakebin / "curl"
    curl.write_text('#!/bin/sh\ncat "$FAKE_RELEASE"\n')
    curl.chmod(0o755)
    return tmp_path


def _run(tree, release):
    served = tree / "release.json"
    served.write_text(json.dumps(release))
    env = dict(os.environ, FAKE_RELEASE=str(served),
               PATH=f"{tree / 'fakebin'}{os.pathsep}{os.environ['PATH']}")
    env.pop("YTDLP_REPO", None)
    return subprocess.run(["bash", str(tree / "scripts/update-ytdlp-pin.sh")],
                          cwd=tree, env=env, capture_output=True, text=True,
                          timeout=SCRIPT_TIMEOUT_SEC)


def _snapshot(tree):
    return {rel: (tree / rel).read_bytes()
            for rel in ("scripts/fetch-binaries.sh", "docs/building.md")}


@pytest.mark.parametrize("release", [
    _release(tag='2099.01.02.1"; touch pwned; "'),
    _release(tag="../../evil"),
    _release(tag="v2099.01.02.1"),
    _release(digest="zz" * 32),
    _release(digest="ab" * 32 + "/e"),
], ids=["quote-in-tag", "path-in-tag", "prefixed-tag", "non-hex-digest",
        "digest-with-sed-syntax"])
def test_a_malformed_release_changes_nothing(tree, release):
    before = _snapshot(tree)
    result = _run(tree, release)
    assert result.returncode != 0, result.stdout
    assert _snapshot(tree) == before
    assert not (tree / "pwned").exists()


def test_a_failed_digest_rewrite_leaves_the_version_alone(tree):
    pin = tree / "scripts/fetch-binaries.sh"
    pin.write_text("".join(line for line in pin.read_text().splitlines(True)
                           if not line.lstrip().startswith("yt-dlp.exe)")))
    before = _snapshot(tree)
    result = _run(tree, _release())
    assert result.returncode != 0, result.stdout
    assert _snapshot(tree) == before


def test_a_good_release_bumps_version_digests_and_docs(tree):
    pin = tree / "scripts/fetch-binaries.sh"
    mode = stat.S_IMODE(pin.stat().st_mode)
    result = _run(tree, _release())
    assert result.returncode == 0, result.stderr
    text = pin.read_text()
    assert f'YTDLP_VERSION="${{YTDLP_VERSION:-{GOOD_TAG}}}"' in text
    assert text.count("echo " + "ab" * 32 + " ;;") == len(ASSETS)
    assert f"nightly `{GOOD_TAG}`" in (tree / "docs/building.md").read_text()
    assert stat.S_IMODE(pin.stat().st_mode) == mode
    assert sorted(p.name for p in (tree / "scripts").iterdir()) == [
        "fetch-binaries.sh", "https-curl.sh", "update-ytdlp-pin.sh"]
