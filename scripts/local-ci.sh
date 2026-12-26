#!/usr/bin/env bash
# Local CI gate — run this before every push.
#
# It lints, then EXECUTES .github/workflows/ci.yml itself via `act`, so that
# part cannot drift away from what GitHub will run. A hand-written mirror of a
# pipeline goes green on a pipeline that will fail.
#
# The lint steps are such a mirror, kept by hand and covering only part of the
# static-checks job: ruff, pip-audit, zizmor and the tests are among what
# --lint leaves out.
#
# What it can and cannot do is stated plainly at the end. `act` runs Linux
# containers, so the Windows and macOS jobs are NOT executed here — no tool on
# this machine can run them, and the report says so rather than implying a
# pass. Those two are covered by pushing to a branch and reading CI.
#
# Usage:
#   scripts/local-ci.sh            # lint + run the linux jobs through act
#   scripts/local-ci.sh --lint     # lint only (fast; use for a docs-only push)
#   scripts/local-ci.sh --no-act   # lint + native build, skip the container
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

WORKFLOW=".github/workflows/ci.yml"
MODE="full"
case "${1:-}" in
    --lint)   MODE="lint"   ;;
    --no-act) MODE="no-act" ;;
    "")       ;;
    *) echo "usage: $0 [--lint|--no-act]" >&2; exit 2 ;;
esac

red()   { printf '\033[31m%s\033[0m\n' "$*"; }
green() { printf '\033[32m%s\033[0m\n' "$*"; }
bold()  { printf '\033[1m%s\033[0m\n'  "$*"; }

# Tells `quiet-machine queue`, on the maintainer's PC, how far this run is.
progress() {
    if command -v quiet-machine >/dev/null 2>&1; then
        quiet-machine tasks "$1" || true
    fi
}
# One task per `step` below: six static checks, then two more unless --lint.
if [ "$MODE" = "lint" ]; then progress 6; else progress 8; fi

FAILED=0
step() {
    local label="$1"; shift
    printf '\n'; bold "── $label"
    if "$@"; then
        green "   ok"
    else
        red "   FAILED: $label"
        FAILED=1
    fi
    progress +1
}

need() {
    command -v "$1" >/dev/null 2>&1 || {
        red "missing required tool: $1"
        FAILED=1
        return 1
    }
}

bold "Snatch local CI — mirrors $WORKFLOW by executing it"

# ── Static checks ─────────────────────────────────────────────────────
if need actionlint; then step "actionlint (workflow syntax; NOT action pinning — see SNAT-0035)" \
    actionlint "$WORKFLOW"; fi
if need yamllint; then step "yamllint (workflow YAML)" \
    yamllint -d "{extends: relaxed, rules: {line-length: disable}}" "$WORKFLOW"; fi
if need shellcheck; then step "shellcheck (build scripts)" \
    shellcheck scripts/*.sh; fi
step "python byte-compile (every module)" \
    python3 -m compileall -q snatch.py snatch scripts
step "platform_utils smoke-test" \
    python3 scripts/verify_platform_utils.py
step "user-data permission pass (SNAT-0006)" \
    python3 scripts/verify_permissions.py

if [ "$MODE" = "lint" ]; then
    printf '\n'; bold "lint-only mode — no build was run."
    if [ "$FAILED" -eq 0 ]; then green "LINT PASS"; else red "LINT FAIL"; fi
    exit "$FAILED"
fi

# ── Execute the real workflow ─────────────────────────────────────────

# Stops the gate when act is older than the CVE floor.
#
# act below 0.2.86 is vulnerable to CVE-2026-34041 and CVE-2026-34042, and act
# prints that warning itself. This is a hard failure rather than a warning:
# the gate runs untrusted workflow code in a container on this machine, and a
# warning printed 60 lines up a passing run is one nobody reads. openSUSE
# ships 0.2.84 and calls it current, so `zypper up` does NOT fix this --
# install the upstream binary into ~/.local/bin, which precedes /usr/bin on
# PATH:
#   curl -fsSLO https://github.com/nektos/act/releases/download/v0.2.89/act_Linux_x86_64.tar.gz
#   # verify against the published checksums.txt, then:
#   tar -xzf act_Linux_x86_64.tar.gz act && install -m0755 act ~/.local/bin/act
check_act_version() {
    local act_ver act_min="0.2.86"
    act_ver="$(act --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1 || true)"
    if [ -n "$act_ver" ] && \
       [ "$(printf '%s\n%s\n' "$act_min" "$act_ver" | sort -V | head -1)" != "$act_min" ]; then
        red "act $act_ver is below $act_min (CVE-2026-34041, CVE-2026-34042)"
        echo "   see the comment above check_act_version in $0 for the upgrade"
        exit 1
    elif [ -z "$act_ver" ]; then
        # Not a silent pass: say the check did not run, rather than
        # letting an unreadable version look like a cleared floor.
        echo "   WARNING: could not read act's version; CVE floor unchecked"
    fi
}

# act talks to a Docker-compatible socket; podman provides one.
setup_container_socket() {
    local sock
    if [ -z "${DOCKER_HOST:-}" ] && command -v podman >/dev/null 2>&1; then
        sock="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/podman/podman.sock"
        if [ -S "$sock" ]; then
            export DOCKER_HOST="unix://$sock"
        else
            echo "   starting podman socket service"
            systemctl --user start podman.socket 2>/dev/null || true
            [ -S "$sock" ] && export DOCKER_HOST="unix://$sock"
        fi
    fi
    return 0
}

# The runner image, with one change: /var/run -> ../run instead of
# -> /run. podman 5.8.7 and later refuse to copy an archive through
# an ABSOLUTE symlink, and act copies every action to /var/run/act,
# so every job failed at "Set up Python" with "path escapes from
# parent" (podman issue #29805, fix proposed in buildah PR #7129).
# Both links reach the same directory, so nothing else differs.
# Drop this once the installed podman carries the fix (SNAT-0081).
#
# The base is pinned, as ADR-0001 pins what the build fetches: it is another
# party's image, run on the maintainer's own PC. To move it, pull the tag
# act-22.04 and put the digest that `podman image inspect` gives here.
# The derived tag is keyed on the base's image ID, so a new base builds a new
# image rather than reusing a stale one.
RUNNER_BASE="docker.io/catthehacker/ubuntu@sha256:25e5c0ad3e9e55e9e033dc2f6404cce867f52b1421bf7b8a23232607663608f8"
RUNNER_IMAGE=""
# shellcheck disable=SC2329  # called through step, below
prepare_runner_image() {
    local ctr base_id tag
    ctr="$(command -v podman || command -v docker)" || return 1
    if ! "$ctr" pull -q "$RUNNER_BASE" >/dev/null; then
        # Offline, or the registry is down: a cached base still
        # runs the workflow, so say so and use it rather than block.
        "$ctr" image inspect "$RUNNER_BASE" >/dev/null 2>&1 || return 1
        echo "   WARNING: could not pull $RUNNER_BASE; using the cached copy, which may be out of date"
    fi
    base_id="$("$ctr" image inspect --format '{{.Id}}' "$RUNNER_BASE")" || return 1
    base_id="${base_id#sha256:}"
    tag="localhost/snatch-act-runner:22.04-${base_id:0:12}"
    if ! "$ctr" image inspect "$tag" >/dev/null 2>&1; then
        # An empty context: the build needs no files, and "." would
        # send the whole repository to the builder.
        mkdir -p build/runner-image
        printf 'FROM %s\nRUN rm /var/run && ln -s ../run /var/run\n' "$RUNNER_BASE" |
            "$ctr" build -q -t "$tag" -f - build/runner-image >/dev/null || return 1
    fi
    RUNNER_IMAGE="$tag"
    echo "   runner image: $RUNNER_IMAGE"
}

# Without --quiet act prints each step's output, so a failing pytest
# test is named. The output goes to a log and its tail is printed on
# failure, so a green run stays short and a red one says why.
ACT_LOG="build/local-ci-act.log"
# The jobs act finished, passed or failed, for the report at the end.
JOBS_RAN=""

# True when act itself says job $1 ended as $2 (a regex). A step's own output
# follows a "|", so a test that prints the same words does not count.
# shellcheck disable=SC2329  # called from run_act, below
act_job_ended() {
    grep -aqE "^\[ci/$1 *\] [^|]*Job ($2)$" "$ACT_LOG"
}

# No daemon socket: act would mount podman's, and with it any step could start
# containers on this PC. No job here needs one.
# shellcheck disable=SC2329  # called through step, below
run_act() {
    local job status=0
    mkdir -p build
    act push --workflows "$WORKFLOW" --job build-linux \
            -P "ubuntu-22.04=$RUNNER_IMAGE" --pull=false \
            --container-daemon-socket - \
            --container-architecture linux/amd64 >"$ACT_LOG" 2>&1 || status=1
    # act exits 0 after skipping a job, as it does when no -P image matches the
    # job's runs-on, so its exit status alone does not show that a job ran.
    for job in static-checks build-linux; do
        if act_job_ended "$job" "succeeded|failed"; then
            JOBS_RAN="${JOBS_RAN:+$JOBS_RAN, }$job"
        fi
        if ! act_job_ended "$job" succeeded; then
            echo "   act did not finish $job successfully" >&2
            status=1
        fi
    done
    if [ "$status" -ne 0 ]; then
        echo "   last lines of $ACT_LOG:" >&2
        tail -n 80 "$ACT_LOG" >&2
        return 1
    fi
    echo "   full act output: $ACT_LOG"
}

# The default mode: the real workflow, in containers.
run_workflow_in_act() {
    if ! command -v act >/dev/null 2>&1; then
        red "act not installed — cannot execute the workflow locally."
        echo "   install it, or run with --no-act for a native build instead."
        FAILED=1
        return
    fi
    check_act_version
    setup_container_socket
    step "runner image (CI's, with a relative /var/run link)" prepare_runner_image
    if [ -n "$RUNNER_IMAGE" ]; then
        # ONE call. build-linux `needs: static-checks`, so act runs
        # static-checks first and stops there if it fails, as CI does.
        # A separate static-checks call ran that job twice, about 80 s
        # of a 280 s gate, and a failure in the repeat was reported
        # under the build-linux label (SNAT-0078). act prefixes every
        # line with its job, so a failure still names the right one.
        step "act: static-checks, then build-linux (the real workflow, in containers)" \
            run_act
    else
        red "   no runner image, so neither act job ran"
    fi
}

# --no-act: ci.yml's static-checks job also runs the tests; act does that in
# the default mode, so this path runs them itself.
run_native() {
    step "pytest (the suite static-checks runs)" \
        env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest -q tests
    step "native Linux build (scripts/build-linux.sh — same script CI runs)" \
        scripts/build-linux.sh
}

if [ "$MODE" = "full" ]; then
    run_workflow_in_act
else
    run_native
fi

# ── Report ────────────────────────────────────────────────────────────
printf '\n'
bold "── Coverage of this run"
if [ "$MODE" = "full" ]; then
    echo "   RAN HERE : ${JOBS_RAN:-nothing}  (executed from ci.yml itself)"
else
    cat <<'REPORT'
   RAN HERE : the lint steps above, pytest, and scripts/build-linux.sh
              natively. This is NOT the workflow: no container, no job.
   NOT RUN  : static-checks as CI runs it -- pip-audit, ruff and zizmor
              did not run here. Run without --no-act for the real job.
REPORT
fi
cat <<'REPORT'
   NOT RUN  : build-windows, build-macos
              act runs Linux containers only, and this machine is Linux.
              Nothing local can execute those two jobs. They are verified by
              pushing and reading the CI result -- a green local run is NOT
              evidence about them.
   NOT RUN  : release  (fires on a v* tag only)
REPORT
if [ "$MODE" = "full" ]; then
    cat <<'REPORT'
   NOT RUN  : build-linux's current-distro check (SNAT-0089), under act
              act's job container has no podman or docker, so the build
              skips it. --no-act runs it, or run it by hand on an AppImage:
              scripts/check-appimage-newer-distro.sh <AppImage>
REPORT
fi
cat <<'REPORT'

   CAVEAT   : even build-linux is not an exact mirror. act runs
              catthehacker/ubuntu, not GitHub's runner image, so the two
              differ in installed packages. A real case, 2026-08-19: apt-get
              hung for 7 minutes on GitHub against 17 seconds here, because
              the runner has needrestart and this container does not. Green
              here means the BUILD is sound, not that the runner environment
              is.
REPORT

printf '\n'
if [ "$FAILED" -eq 0 ]; then
    if [ "$MODE" = "full" ]; then
        green "LOCAL CI PASS — safe to push (Windows/macOS still unverified)"
    else
        green "NO-ACT PASS — partial: pip-audit, ruff, zizmor and the real workflow did NOT run; run without --no-act before pushing"
    fi
else
    red "LOCAL CI FAIL — do not push"
fi
exit "$FAILED"
