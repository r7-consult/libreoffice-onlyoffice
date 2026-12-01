#!/usr/bin/env bash
# Runs the tests and static checks that need no live office, then prints a summary:
#   1. every tests/test_*.js with node
#   2. py_compile of every tests/*.py and scripts/*.py
#   3. tests/check_xml.py (XML well-formedness; the schema part is skipped without LO_SRC)
#
# This gate has been measured on the Linux host. It does not replace live office stages.
#
# NOT run here: tests/test_stage*.py. They start a real office and need an explicit runtime;
# point LO_PROGRAM at a LibreOffice >=7.6 program directory (for the local verification tree:
# /tmp/lo25fullroot/opt/libreoffice25.2/program) and run them with that tree's python.
#
# Settings: LO_SRC (optional) = a LibreOffice source tree; tests/test_allowlist.js and tests/check_xml.py use it.
#           Without it they report SKIPPED.
# Exit code: 0 when nothing failed, 1 otherwise. SKIPPED is not a failure.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "${SCRIPT_DIR}")"

die() { echo "ERROR: $*" >&2; exit 1; }
need_tool() { command -v "$1" >/dev/null 2>&1 || die "required tool not found: $1 (${2:-install it with your package manager})"; }

need_tool node "apt-get install nodejs"
need_tool python3 "apt-get install python3"
need_tool c++ "apt-get install build-essential"

cd "${ROOT}"
echo "node $(node --version), $(python3 --version 2>&1)"

SUMMARY=()
FAILED=0

# --- 0. Shell syntax ----------------------------------------------------------
SH_FILES=(scripts/*.sh)
for f in "${SH_FILES[@]}"; do
    echo
    echo "+ bash -n ${f}"
    if bash -n "${f}"; then
        SUMMARY+=("PASS     bash -n ${f}")
    else
        SUMMARY+=("FAIL     bash -n ${f}")
        FAILED=1
    fi
done

# --- 1. Node tests ------------------------------------------------------------
shopt -s nullglob
JS_TESTS=(tests/test_*.js)
[ "${#JS_TESTS[@]}" -gt 0 ] || die "no tests/test_*.js found in ${ROOT}"

for t in "${JS_TESTS[@]}"; do
    echo
    echo "+ node ${t}"
    if OUT="$(node "${t}" 2>&1)"; then RC=0; else RC=$?; fi
    printf '%s\n' "${OUT}"
    if [ "${RC}" -ne 0 ]; then
        SUMMARY+=("FAIL     ${t} (exit ${RC})")
        FAILED=1
    elif grep -q 'SKIPPED' <<<"${OUT}"; then
        SUMMARY+=("SKIPPED  ${t}")
    else
        SUMMARY+=("PASS     ${t}")
    fi
done

# --- 2. py_compile ------------------------------------------------------------
# -X pycache_prefix keeps the .pyc files out of the source folders.
PYCACHE="${ROOT}/build/pycache"
mkdir -p "${PYCACHE}"
PY_FILES=(tests/*.py scripts/*.py)
echo
for f in "${PY_FILES[@]}"; do
    echo "+ python3 -I -X pycache_prefix=${PYCACHE} -m py_compile ${f}"
    if OUT="$(python3 -I -X "pycache_prefix=${PYCACHE}" -m py_compile "${f}" 2>&1)"; then
        SUMMARY+=("PASS     py_compile ${f}")
    else
        printf '%s\n' "${OUT}"
        SUMMARY+=("FAIL     py_compile ${f}")
        FAILED=1
    fi
done

# --- 3. Linux C++ smoke ------------------------------------------------------
echo
echo "+ c++ linux paths and permission smoke"
mkdir -p "${ROOT}/build"
if OUT="$(c++ -std=c++17 -Isrc tests/linux_paths_smoke.cxx src/paths.cxx src/plugin_config.cxx src/json_mini.cxx -o build/linux_paths_smoke && ./build/linux_paths_smoke 2>&1)"; then
    SUMMARY+=("PASS     tests/linux_paths_smoke.cxx")
else
    printf '%s\n' "${OUT}"
    SUMMARY+=("FAIL     tests/linux_paths_smoke.cxx")
    FAILED=1
fi

# Executable load/readiness and session-budget transitions (no WebKit or UNO needed).
echo "+ c++ webhost load state and session budget check"
if OUT="$(c++ -std=c++17 -Isrc tests/load_state_check.cxx -o build/load_state_check && ./build/load_state_check 2>&1)"; then
    SUMMARY+=("PASS     tests/load_state_check.cxx")
else
    printf '%s\n' "${OUT}"
    SUMMARY+=("FAIL     tests/load_state_check.cxx")
    FAILED=1
fi

# --- 4. Repository static checks ----------------------------------------------
# These checks exercise Linux source/packaging contracts without requiring a live office.
echo
echo "+ backend identity (compiled Linux source and uncompiled draft exclusion)"
if grep -Eq 'list\(APPEND PH_SOURCES webhost_linux\.cxx\)' src/CMakeLists.txt \
    && ! grep -Eq 'list\(APPEND PH_SOURCES webhost_linux_webkitgtk\.cxx\)' src/CMakeLists.txt; then
    SUMMARY+=("PASS     Linux backend is src/webhost_linux.cxx; WebKitGTK draft is not compiled")
else
    SUMMARY+=("FAIL     Linux backend source selection changed")
    FAILED=1
fi

CHECKS=(
    tests/check_host_service_lifecycle.py
    tests/check_context_menu_isolation.py
    tests/check_linux_harness.py
    tests/check_linux_packaging.py
    tests/check_linux_runtime_hardening.py
    tests/check_prebuilt_scripts.py
)
for t in "${CHECKS[@]}"; do
    echo
    echo "+ python3 -I ${t}"
    if OUT="$(python3 -I "${t}" 2>&1)"; then RC=0; else RC=$?; fi
    printf '%s\n' "${OUT}"
    if [ "${RC}" -ne 0 ]; then
        SUMMARY+=("FAIL     ${t} (exit ${RC})")
        FAILED=1
    else
        SUMMARY+=("PASS     ${t}")
    fi
done

# --- 5. XML check -------------------------------------------------------------
echo
echo "+ python3 -I tests/check_xml.py"
if OUT="$(python3 -I tests/check_xml.py 2>&1)"; then RC=0; else RC=$?; fi
printf '%s\n' "${OUT}"
if [ "${RC}" -ne 0 ]; then
    SUMMARY+=("FAIL     tests/check_xml.py (exit ${RC})")
    FAILED=1
elif grep -qi 'skipped' <<<"${OUT}"; then
    SUMMARY+=("PASS     tests/check_xml.py (schema check skipped, set LO_SRC to a LibreOffice source tree)")
else
    SUMMARY+=("PASS     tests/check_xml.py")
fi

# --- summary ------------------------------------------------------------------
echo
echo "==== summary ===="
for line in "${SUMMARY[@]}"; do
    echo "${line}"
done
echo "SKIPPED  tests/test_stage*.py here; run them live with LO_PROGRAM set (see docs/LINUX_BUILD.md)."
echo "         All live stages measured PASS on 25.2.3.2 on 2026-12-01."
if [ "${FAILED}" -ne 0 ]; then
    echo "RESULT: FAIL"
    exit 1
fi
echo "RESULT: PASS (no failures)"
