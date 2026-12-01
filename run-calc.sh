#!/usr/bin/env bash
# Start LibreOffice Calc with the Linux Plugin Host extension.
#
# Override defaults when using another LibreOffice/profile, for example:
#   LO_PROGRAM=/usr/lib/libreoffice/program ./run-calc.sh
#   PH_PROFILE_DIR="$HOME/.config/libreoffice-pluginhost" ./run-calc.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LO_PROGRAM="${LO_PROGRAM:-}"
if [ -z "${LO_PROGRAM}" ]; then
    if [ -x "/tmp/lo25fullroot/opt/libreoffice25.2/program/soffice" ]; then
        LO_PROGRAM="/tmp/lo25fullroot/opt/libreoffice25.2/program"
    else
        LO_PROGRAM="/usr/lib/libreoffice/program"
    fi
fi
SOFFICE="${LO_PROGRAM}/soffice"
[ -x "${SOFFICE}" ] || { echo "ERROR: soffice not found: ${SOFFICE}" >&2; exit 1; }

# The bundled component links against LibreOffice-private libraries that are not
# installed in the system loader path. Put the selected LO program directory
# first while preserving any caller-provided paths.
if [ -n "${LD_LIBRARY_PATH:-}" ]; then
    export LD_LIBRARY_PATH="${LO_PROGRAM}:${LD_LIBRARY_PATH}"
else
    export LD_LIBRARY_PATH="${LO_PROGRAM}"
fi

OXT="${PH_OXT:-${ROOT}/dist/pluginhost-linux_x86_64.oxt}"
[ -f "${OXT}" ] || { echo "ERROR: extension package not found: ${OXT}" >&2; exit 1; }

PROFILE_DIR="${PH_PROFILE_DIR:-/tmp/lo-pluginhost-run-visible}"
mkdir -p "${PROFILE_DIR}"
PROFILE_ABS="$(cd "${PROFILE_DIR}" && pwd)"

export DISPLAY="${DISPLAY:-:0}"
# XWayland auth cookie names are random per session; take the newest mutter cookie we can see.
if [ -z "${XAUTHORITY:-}" ]; then
    RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
    COOKIE="$(ls -t "$RUNTIME_DIR"/.mutter-Xwaylandauth.* 2>/dev/null | head -n 1)"
    if [ -n "$COOKIE" ] && [ -r "$COOKIE" ]; then
        export XAUTHORITY="$COOKIE"
    fi
fi
export SAL_USE_VCLPLUGIN="${SAL_USE_VCLPLUGIN:-gtk3}"
export GDK_BACKEND="${GDK_BACKEND:-x11}"
export PLUGINHOST_PLUGINS_DIR="${PLUGINHOST_PLUGINS_DIR:-/tmp/lo-pluginhost-plugins-current}"
export PLUGINHOST_DATA_DIR="${PLUGINHOST_DATA_DIR:-/tmp/lo-pluginhost-data-current}"
export PLUGINHOST_LOG="${PLUGINHOST_LOG:-/tmp/pluginhost-live.log}"

# Install the bundled extension by default so a fresh profile is immediately usable.
# Set PH_INSTALL=0 to reuse an already-installed copy without touching the profile.
if [ "${PH_INSTALL:-1}" = "1" ]; then
    UNOPKG="${LO_PROGRAM}/unopkg"
    [ -x "${UNOPKG}" ] || { echo "ERROR: unopkg not found: ${UNOPKG}" >&2; exit 1; }
    "${UNOPKG}" add --force "-env:UserInstallation=file://${PROFILE_ABS}" "${OXT}"
fi

exec "${SOFFICE}" \
    "-env:UserInstallation=file://${PROFILE_ABS}" \
    --calc --norestore --nolockcheck --nofirststartwizard "$@"
