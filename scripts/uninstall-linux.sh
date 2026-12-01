#!/usr/bin/env bash
set -eu
PROFILE=""
while [ "$#" -gt 0 ]; do case "$1" in --profile) PROFILE="$2"; shift 2;; -h|--help) echo "usage: $0 [--profile DIR]"; exit 0;; *) echo "unknown option: $1" >&2; exit 2;; esac; done
TEST_UNOPKG="${PLUGINHOST_TEST_UNOPKG:-}"
UNOPKG="${UNOPKG:-unopkg}"
if [ -n "$TEST_UNOPKG" ]; then
  UNOPKG="$TEST_UNOPKG"
fi
if [ -z "$PROFILE" ]; then PROFILE="$(mktemp -d)"; CLEANUP=1; else mkdir -p "$PROFILE"; CLEANUP=0; fi
PROFILE_URL="file://$(cd "$PROFILE" && pwd)"; trap '[ "$CLEANUP" -eq 1 ] && rm -rf "$PROFILE"' EXIT
"$UNOPKG" -env:UserInstallation="$PROFILE_URL" remove org.example.pluginhost
