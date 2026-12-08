#!/usr/bin/env bash
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; PROFILE=""; OXT="$ROOT/dist/pluginhost-linux_x86_64.oxt"
while [ "$#" -gt 0 ]; do case "$1" in --profile) PROFILE="$2"; shift 2;; --oxt) OXT="$2"; shift 2;; -h|--help) echo "usage: $0 [--profile DIR] [--oxt FILE]"; exit 0;; *) echo "unknown option: $1" >&2; exit 2;; esac; done
[ -f "$OXT" ] || { echo "package not found: $OXT" >&2; exit 1; }
TEST_UNOPKG="${PLUGINHOST_TEST_UNOPKG:-}"
UNOPKG="${UNOPKG:-unopkg}"
if [ -n "$TEST_UNOPKG" ]; then
  UNOPKG="$TEST_UNOPKG"
fi
if [ -z "$PROFILE" ]; then PROFILE="$(mktemp -d)"; CLEANUP=1; else mkdir -p -- "$PROFILE"; CLEANUP=0; fi
trap '[ "$CLEANUP" -eq 1 ] && rm -rf -- "$PROFILE"' EXIT
PROFILE_URL="$(python3 "$ROOT/scripts/profile-uri.py" "$PROFILE")"
MIN_LO_MAJOR=7; MIN_LO_MINOR=6
LIBREOFFICE_BIN="${LIBREOFFICE:-soffice}"
if [ -n "$TEST_UNOPKG" ]; then
  LIBREOFFICE_BIN=""
  VERSION_OUTPUT=""
else
  if ! command -v "$LIBREOFFICE_BIN" >/dev/null 2>&1 && [ -z "${LIBREOFFICE:-}" ] && command -v libreoffice >/dev/null 2>&1; then LIBREOFFICE_BIN="libreoffice"; fi
  VERSION_OUTPUT=""
  if command -v "$LIBREOFFICE_BIN" >/dev/null 2>&1; then VERSION_OUTPUT="$("$LIBREOFFICE_BIN" --version 2>&1 || true)"; fi
fi
VERSION_PARTS="$(printf '%s\n' "$VERSION_OUTPUT" | sed -n 's/[^0-9]*\([0-9][0-9]*\)\.\([0-9][0-9]*\).*/\1 \2/p' | sed -n '1p')"
if [ -z "$VERSION_PARTS" ] && [ -z "$TEST_UNOPKG" ]; then
  echo "unable to determine LibreOffice version from $LIBREOFFICE_BIN; install LibreOffice >= 7.6 or set LIBREOFFICE to its executable" >&2
  exit 1
fi
if [ -n "$VERSION_PARTS" ]; then
  set -- $VERSION_PARTS
  if [ "$1" -lt "$MIN_LO_MAJOR" ] || { [ "$1" -eq "$MIN_LO_MAJOR" ] && [ "$2" -lt "$MIN_LO_MINOR" ]; }; then
    echo "LibreOffice $1.$2 is too old; install LibreOffice >= 7.6 before running this installer." >&2
    exit 1
  fi
fi
"$UNOPKG" -env:UserInstallation="$PROFILE_URL" add --force "$OXT"
"$UNOPKG" -env:UserInstallation="$PROFILE_URL" list
