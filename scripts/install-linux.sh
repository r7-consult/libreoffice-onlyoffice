#!/usr/bin/env bash
set -eu
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; PROFILE=""; OXT="$ROOT/dist/pluginhost-linux_x86_64.oxt"
while [ "$#" -gt 0 ]; do case "$1" in --profile) PROFILE="$2"; shift 2;; --oxt) OXT="$2"; shift 2;; -h|--help) echo "usage: $0 [--profile DIR] [--oxt FILE]"; exit 0;; *) echo "unknown option: $1" >&2; exit 2;; esac; done
[ -f "$OXT" ] || { echo "package not found: $OXT" >&2; exit 1; }
TEST_UNOPKG="${PLUGINHOST_TEST_UNOPKG:-}"
pkg_env=()
product=LibreOffice
if [ -n "${LO_EXECUTABLE:-}${LIBREOFFICE:-}${LO_PROGRAM:-}" ] && [ -z "$TEST_UNOPKG" ]; then
  paths=$(python3 "$ROOT/scripts/office_paths.py")
  eval "$paths"
  LIBREOFFICE=$LO_EXECUTABLE
  product=$LO_PRODUCT
  pkg_env=("LD_LIBRARY_PATH=$LO_LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}")
fi
UNOPKG="${UNOPKG:-unopkg}"
if [ -n "$TEST_UNOPKG" ]; then
  UNOPKG="$TEST_UNOPKG"
fi
if [ -z "$PROFILE" ]; then PROFILE="$(mktemp -d)"; CLEANUP=1; else mkdir -p -- "$PROFILE"; CLEANUP=0; fi
trap '[ "$CLEANUP" -eq 1 ] && rm -rf -- "$PROFILE"' EXIT
PROFILE_URL="$(python3 "$ROOT/scripts/profile-uri.py" "$PROFILE")"
MIN_LO=7.5.3.2
LIBREOFFICE_BIN="${LIBREOFFICE:-soffice}"
if [ -n "$TEST_UNOPKG" ]; then
  LIBREOFFICE_BIN=""
  VERSION_OUTPUT=""
else
  if ! command -v "$LIBREOFFICE_BIN" >/dev/null 2>&1 && [ -z "${LIBREOFFICE:-}" ] && command -v libreoffice >/dev/null 2>&1; then LIBREOFFICE_BIN="libreoffice"; fi
  VERSION_OUTPUT=""
  if command -v "$LIBREOFFICE_BIN" >/dev/null 2>&1; then VERSION_OUTPUT="$("$LIBREOFFICE_BIN" --version 2>&1 || true)"; fi
fi
if [ -z "$TEST_UNOPKG" ]; then
  version=$(sed -nE "s/^${product}[[:space:]]+([0-9]+(\\.[0-9]+){1,3})([[:space:]].*)?$/\\1/p" <<<"$VERSION_OUTPUT" | head -n 1)
  if [ -z "$version" ]; then
    echo "unable to determine $product version from $LIBREOFFICE_BIN: $VERSION_OUTPUT" >&2
    exit 1
  fi
  if [ "$product" = LibreOffice ] && [ "$(printf '%s\n' "$MIN_LO" "$version" | sort -V | head -n 1)" != "$MIN_LO" ]; then
    echo "LibreOffice $version is too old; install LibreOffice >= $MIN_LO before running this installer." >&2
    exit 1
  fi
fi
env "${pkg_env[@]}" "$UNOPKG" -env:UserInstallation="$PROFILE_URL" add --force "$OXT"
env "${pkg_env[@]}" "$UNOPKG" -env:UserInstallation="$PROFILE_URL" list
