#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE=""
URL=""
SHA256=""
SKIP_PACK=0
TEMP=""

die() { echo "ERROR: $*" >&2; exit 1; }
cleanup() { [ -z "$TEMP" ] || rm -f "$TEMP"; }
trap cleanup EXIT

while [ "$#" -gt 0 ]; do
    case "$1" in
        --local-path) [ "$#" -ge 2 ] || die "--local-path requires a value"; SOURCE="$2"; shift 2 ;;
        --url) [ "$#" -ge 2 ] || die "--url requires a value"; URL="$2"; shift 2 ;;
        --sha256) [ "$#" -ge 2 ] || die "--sha256 requires a value"; SHA256="$2"; shift 2 ;;
        --skip-pack) SKIP_PACK=1; shift ;;
        -h|--help) echo "usage: $0 (--local-path FILE [--sha256 HEX] | --url HTTPS_URL --sha256 HEX) [--skip-pack]"; exit 0 ;;
        *) die "unknown option: $1" ;;
    esac
done

[ -n "$SOURCE" ] || [ -n "$URL" ] || die "provide exactly one of --local-path or --url"
[ -z "$SOURCE" ] || [ -z "$URL" ] || die "provide exactly one of --local-path or --url"

if [ -n "$URL" ]; then
    case "$URL" in https://*) ;; *) die "--url must use HTTPS" ;; esac
    [ -n "$SHA256" ] || die "--sha256 is required with --url"
    command -v curl >/dev/null 2>&1 || die "required tool not found: curl"
    TEMP="$(mktemp --suffix=.so)"
    curl -fsSL "$URL" -o "$TEMP"
    SOURCE="$TEMP"
fi

case "$SOURCE" in *.so) ;; *) die "prebuilt library must have a .so extension" ;; esac
[ -f "$SOURCE" ] || die "prebuilt library not found: $SOURCE"
if [ -n "$SHA256" ]; then
    [[ "$SHA256" =~ ^[A-Fa-f0-9]{64}$ ]] || die "--sha256 must be 64 hexadecimal characters"
    ACTUAL="$(sha256sum "$SOURCE" | awk '{print $1}')"
    [ "${ACTUAL,,}" = "${SHA256,,}" ] || die "SHA256 mismatch for $SOURCE"
fi

DEST="$ROOT/build/bin/pluginhost.so"
mkdir -p "$(dirname "$DEST")"
if [ "$(readlink -f "$SOURCE")" != "$(readlink -f "$DEST")" ]; then
    cp -f "$SOURCE" "$DEST"
fi
if [ "$SKIP_PACK" -eq 0 ]; then
    "$ROOT/scripts/pack.sh"
fi
echo "staged $DEST"
