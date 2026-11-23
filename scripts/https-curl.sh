# shellcheck shell=bash
# Sourced, not run: `source "$(dirname "${BASH_SOURCE[0]}")/https-curl.sh"`.
#
# https_curl: curl that fails on an HTTP error, follows redirects, and never
# leaves HTTPS -- --proto/--proto-redir stop a redirect to http://, which
# curl's defaults permit (STANDARDS.md section 5.2). Every download in these
# scripts goes through it; each caller adds its own --retry, --max-time and
# -o / output handling.
https_curl() {
    curl --fail --location --silent --show-error \
         --proto '=https' --proto-redir '=https' "$@"
}
