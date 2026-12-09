#!/usr/bin/env python3
"""Run: python3 tests/test_linux_attach_dispatch.py (Linux, C++17 and public LibreOffice SDK).

Optional: LO_SDK, LO_PROGRAM, PH_GEN_DIR (existing generated headers), CXX.
No Office process, GUI, private VCL headers, or installed OXT is used.
The test covers Task delivery/identity, not GTK attachment, disposal or SolarMutex ownership.
"""
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def main():
    sdk = Path(os.environ.get("LO_SDK", "/usr/lib/libreoffice/sdk"))
    office = Path(os.environ.get("LO_PROGRAM", "/usr/lib/libreoffice/program"))
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = os.pathsep.join(
        [str(office), str(sdk / "lib")] + ([env["LD_LIBRARY_PATH"]] if env.get("LD_LIBRARY_PATH") else [])
    )
    with tempfile.TemporaryDirectory(prefix="ph-attach-dispatch-") as tmp:
        work = Path(tmp)
        gen = Path(os.environ.get("PH_GEN_DIR", ROOT / "build/gen"))
        header = "com/sun/star/awt/XRequestCallback.hpp"
        if not (gen / header).is_file() and not (sdk / "include" / header).is_file():
            gen = work / "gen"
            subprocess.run(["bash", ROOT / "scripts/gen_uno_headers.sh"], env={**env, "PH_GEN_DIR": str(gen)},
                           check=True, timeout=120)
        exe = work / "dispatch"
        # Drop unrelated mainthread.cxx sections (service discovery and wait) instead of mocking HostService.
        subprocess.run([
            env.get("CXX", "c++"), "-std=c++17", "-pthread", "-DUNX", "-DGCC", "-DLINUX", "-DCPPU_ENV=gcc3",
            "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections", f"-I{gen}", f"-I{sdk / 'include'}",
            ROOT / "tests/linux_attach_dispatch.cxx", ROOT / "src/log.cxx", f"-L{sdk / 'lib'}",
            "-luno_cppuhelpergcc3", "-luno_cppu", "-luno_sal", "-o", exe,
        ], check=True, env=env, timeout=60)
        # Independent processes: onMainThread's cached identity must start cold for each order.
        results = [subprocess.run([exe, order], env=env, timeout=10).returncode
                   for order in ("worker-first", "ui-first")]
        return int(any(results))


if __name__ == "__main__":
    raise SystemExit(main())
