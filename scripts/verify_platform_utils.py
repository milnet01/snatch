#!/usr/bin/env python3
"""Prints what platform_utils resolves on the current platform.

Run by scripts/local-ci.sh and by the three scripts/build-*.sh, always as a
plain script and always BEFORE PyInstaller, so it checks path resolution from
source and, with --require-bundled, that fetch-binaries.sh left the binaries
in bin/. It never runs against the packaged app.
"""

import os
import sys

# Allow running from project root without installing the package.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from snatch import platform_utils as pu


def main(require_bundled=False):
    print("platform        :", sys.platform)
    print("is_windows      :", pu.is_windows())
    print("is_macos        :", pu.is_macos())
    print("is_frozen       :", pu.is_frozen())
    print("app_data_dir    :", pu.app_data_dir())
    print("resource_path() :", pu.resource_path("icon.png"))
    print("find_ytdlp      :", pu.find_ytdlp())
    print("find_ffmpeg     :", pu.find_ffmpeg())
    print()

    # Sanity asserts — fail loud if something looks wrong.
    #
    # These run UNCONDITIONALLY, not behind `if pu.is_frozen():`: sys.frozen
    # is set only inside a PyInstaller bundle, and every caller (see the
    # module docstring) runs this as a plain script before PyInstaller.
    # Each build script fetches the bundled binaries before running this;
    # scripts/local-ci.sh does not, so only --require-bundled may demand them.
    assert os.path.isdir(pu.app_data_dir()), \
        f"app_data_dir must exist: {pu.app_data_dir()}"

    ytdlp = pu.find_ytdlp()
    assert ytdlp != "yt-dlp", \
        "find_ytdlp fell through to the bare literal — no bundled copy, none " \
        "in user_bin_dir, and none on PATH"
    assert os.path.isfile(ytdlp), f"find_ytdlp returned a non-file: {ytdlp}"

    # --require-bundled: only the three BUILD scripts pass it.
    #
    # The assert above passes when yt-dlp is merely on PATH, which is a
    # legitimate runtime answer and NOT what a build needs: PyInstaller is
    # about to bundle the copy in bin/.
    #
    # The stronger check holds only where fetch-binaries.sh has already run:
    # the three build scripts fetch first; scripts/local-ci.sh does not,
    # because the pre-push gate runs against a clean temp checkout and a
    # download is not a lint pass. So the flag says which contract is being
    # checked.
    if require_bundled:
        assert pu._find_bundled_binary("yt-dlp") is not None, \
            "no bundled yt-dlp — run scripts/fetch-binaries.sh before building"
        assert pu._find_bundled_binary("ffmpeg") is not None, \
            "no bundled ffmpeg — run scripts/fetch-binaries.sh before building"

    ffmpeg = pu.find_ffmpeg()
    assert ffmpeg is not None, "find_ffmpeg found neither a bundled copy nor one on PATH"
    assert os.path.isfile(ffmpeg), f"find_ffmpeg returned a non-file: {ffmpeg}"

    icon = pu.resource_path("icon.png")
    assert os.path.isfile(icon), f"resource_path could not locate icon.png: {icon}"

    assert os.path.isdir(pu.user_bin_dir()), \
        f"user_bin_dir must exist and be a directory: {pu.user_bin_dir()}"

    print("OK")


if __name__ == "__main__":
    main(require_bundled="--require-bundled" in sys.argv[1:])
