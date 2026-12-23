#!/usr/bin/env bash
# Start a freshly built bundle and read its self-test report (SNAT-0024).
#
# Usage: scripts/selftest-binary.sh <label> <executable>
#
# Shared by build-linux.sh, build-macos.sh and build-windows.sh, so the three
# platforms are held to the same check. A bundle can build cleanly and still
# die on launch -- a lost import, a binary left out, a platform call the frozen
# Python lacks -- and until this ran, nothing started one. --selftest opens no
# window; the report goes to a file because a Windows .exe has no console for
# stdout, and the same file carries the detail on every platform.
#
# Run from the repository root. Writes dist/selftest.txt, and exits 1 (after
# printing whatever report exists) when the bundle fails its self-test.
set -euo pipefail

label="$1"
binary="$2"

echo "=== smoke-test $label ==="
report="dist/selftest.txt"
rm -f "$report"  # an older run's report must not stand in for this one
if ! "$binary" --selftest "$report" >/dev/null; then
    cat "$report" 2>/dev/null || echo "(no report written)"
    echo "$label failed its self-test" >&2
    exit 1
fi
cat "$report"
