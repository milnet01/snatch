#!/usr/bin/env bash
# Print the body of CHANGELOG.md's "## [<version>]" section, without the
# heading; exit 1 when the section does not exist.
#
# Usage: scripts/changelog-section.sh <version>      (e.g. 1.5.0, no leading v)
#
# One reader for both users of a release's notes: check-version-drift.sh
# (is there a dated section with entries?) and the release job in ci.yml (the
# text that becomes the release notes). Run from the repository root.
set -euo pipefail

version="$1"
awk -v v="$version" '
    index($0, "## [" v "]") == 1 { found = 1; inside = 1; next }
    inside && /^## \[/           { inside = 0 }
    inside                        { print }
    END                           { exit !found }
' CHANGELOG.md
