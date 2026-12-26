#!/usr/bin/env bash
# Run a built AppImage's self-test on a current distro (SNAT-0089).
#
# Usage: scripts/check-appimage-newer-distro.sh dist/Snatch-x86_64.AppImage
#
# The AppImage is built on Ubuntu 22.04, the oldest base it supports, and
# that is where build-linux.sh's own smoke test runs it. 1.3.0 broke only on
# newer systems: the bundle's OpenSSL leaked into yt-dlp (SNAT-0087) and HTTPS
# looked for certificates where Ubuntu keeps them (SNAT-0088). This runs the
# same self-test inside openSUSE Tumbleweed, which is always current, with its
# HTTPS check switched on.
#
# The container gets what any desktop has: the X libraries and a python3,
# which the bundled yt-dlp runs on. It never gets a display.
#
# The image is not pinned on purpose: "current" is the point. It only runs
# the finished AppImage; nothing from it is shipped.
#
# On GitHub Actions a missing container runtime fails the build. Anywhere
# else -- a desktop without one, or act's job container -- it says the check
# was skipped and why, because nothing else would.
set -euo pipefail

IMAGE="docker.io/opensuse/tumbleweed:latest"
# Any HTTPS address that always answers. The update check talks to GitHub,
# so this is the TLS the app really depends on.
HTTPS_URL="https://github.com/"
# openSUSE's server is broken for some minutes while its repository is being
# replaced; one such spell on 2026-12-26 lasted over five (SNAT-0173). So a
# failed install is tried again, over about ten minutes.
INSTALL_TRIES=6
RETRY_PAUSE_SEC=120
# The two together stay under build-linux's timeout-minutes in ci.yml.
PULL_TIMEOUT_SEC=300
RUN_TIMEOUT_SEC=1080
PACKAGES="python3 libX11-6 libxcb1 libXft2 libXss1 libXcursor1 libXrandr2 libXinerama1 libXi6 fontconfig"

appimage="${1:?usage: $0 path/to/Snatch.AppImage}"
[ -f "$appimage" ] || { echo "no AppImage at $appimage" >&2; exit 1; }

skip_or_fail() {
    if [ "${GITHUB_ACTIONS:-}" = true ] && [ -z "${ACT:-}" ]; then
        echo "newer-distro check cannot run: $1" >&2
        exit 1
    fi
    echo "    SKIPPED newer-distro check: $1"
    echo "    Run it by hand on a machine with podman or docker:"
    echo "      scripts/check-appimage-newer-distro.sh $appimage"
    exit 0
}

runtime=""
for candidate in podman docker; do
    if command -v "$candidate" >/dev/null && "$candidate" info >/dev/null 2>&1; then
        runtime="$candidate"
        break
    fi
done
[ -n "$runtime" ] || skip_or_fail "no working podman or docker here"

# Pull first, under the timeout: `create` pulls a missing image itself, with
# no bound, so a stalled network would hang here for ever.
timeout "$PULL_TIMEOUT_SEC" "$runtime" pull -q "$IMAGE" >/dev/null || {
    echo "pulling $IMAGE failed or took over ${PULL_TIMEOUT_SEC}s" >&2
    exit 1
}

# create + cp + start, not a bind mount: the daemon may be on another
# machine or outside this container, where this path does not exist.
#
# A failed self-test leaves the container as status 1 whatever it exited with:
# 3, 124 and 125 to 127 have other meanings in the `case` at the end, and an
# AppImage that lacks a library exits 127.
container="$("$runtime" create \
    -e APPIMAGE_EXTRACT_AND_RUN=1 \
    -e SNATCH_SELFTEST_HTTPS_URL="$HTTPS_URL" \
    "$IMAGE" sh -c "
        try=1
        until zypper -nq install --no-recommends $PACKAGES; do
            [ \$try -lt $INSTALL_TRIES ] || exit 3
            echo \"    install try \$try of $INSTALL_TRIES failed; next in ${RETRY_PAUSE_SEC}s\"
            sleep $RETRY_PAUSE_SEC
            try=\$((try + 1))
            zypper -nq refresh --force || true
        done
        chmod +x /snatch.AppImage
        /snatch.AppImage --selftest /tmp/report.txt >/dev/null
        status=\$?
        [ \$status -eq 0 ] || status=1
        cat /tmp/report.txt 2>/dev/null || echo '(no report written)'
        exit \$status")"
trap '"$runtime" rm -f "$container" >/dev/null 2>&1 || true' EXIT

"$runtime" cp "$appimage" "$container:/snatch.AppImage"
echo "    $runtime, $IMAGE, HTTPS check against $HTTPS_URL"
status=0
timeout "$RUN_TIMEOUT_SEC" "$runtime" start -a "$container" || status=$?

case "$status" in
    0) echo "    the AppImage passes its self-test on a current distro" ;;
    3) echo "installing the desktop packages in $IMAGE failed" >&2; exit 1 ;;
    125|126|127)
        echo "$runtime could not run the container (status $status); that is not a self-test failure" >&2
        exit 1 ;;
    124) echo "the newer-distro check did not finish in ${RUN_TIMEOUT_SEC}s" >&2; exit 1 ;;
    *) echo "the AppImage failed its self-test on $IMAGE" >&2; exit 1 ;;
esac
