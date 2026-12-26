# CLAUDE.md — Snatch

A tkinter window for yt-dlp. Entry point: `snatch.py`. Package: `snatch/`, where `SnatchApp`
(`app.py`) is built from mixins. [STANDARDS.md](STANDARDS.md) has the architecture and every
coding rule. `.claude/rules/python.md` is the short form and loads with any `.py` file; read
it before writing a new one.

## Before pushing

The pre-push hook runs `scripts/local-ci.sh`, which executes the real `ci.yml` through `act`.

- **Documentation only:** `scripts/local-ci.sh --lint` is enough. Anything else runs in full.
- **It cannot run the Windows or macOS jobs.** A green local run says nothing about them; push
  and read CI.
- **To change how a platform builds, edit its `scripts/build-*.sh`**, never the workflow step
  that calls it. The local gate and CI share those scripts.

## Data files

`config.json`, `history.json` and `queue.json` live in `platform_utils.app_data_dir()`. From
source that is the repository root, so **the root holds the user's real history and settings**.
A packaged build or distro package (marked by `snatch/INSTALLED_BY_PACKAGE`) keeps them
elsewhere: STANDARDS.md § 14. A restored queue is Pending and never starts by itself.
`snatch.log` is in the same folder, turned on in Settings or with `SNATCH_LOG=1`.

## Releasing

Follow `docs/building.md` § Releasing. CI makes a **draft**; `scripts/sign-release.py vX.Y.Z`
signs and publishes it. Claude runs that script for the user: show the version and the
checksums, get the user's yes for that release, then
`echo vX.Y.Z | python3 scripts/sign-release.py vX.Y.Z` (user, 2026-12-26). The key is `~/.config/snatch-release/signing.key` (or
`$SNATCH_SIGNING_KEY`), never in the repository. **Never make a new key**: installed copies
accept only this one.

## Dependabot pull requests

Claude handles these without asking (user, 2026-12-26). Check that the diff is only the bump,
that the pinned commit is the one the upstream tag points to, and that CI is green. Then
approve from the user's account (`main` requires one approving review), squash-merge, and read
CI on `main`. If a check fails, leave the PR open and tell the user why. This covers Dependabot
PRs only: never `--admin`, and a release still needs the user's yes.

## Roadmap

`ROADMAP.md` is rendered from the store (project `snatch`). **Never predict the next id**:
allocation leaves gaps. To make new bullets cite each other, write the batch, read the returned
`ids`, then patch the references with `roadmap_log op:amend_body`.
