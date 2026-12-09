import os
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "tests/harness.py").read_text()

assert 'def _soffice_executable():' in SOURCE
assert 'os.environ.get("LO_EXECUTABLE")' in SOURCE
assert '"soffice.exe" if os.name == "nt" else "soffice"' in SOURCE
assert 'soffice = _soffice_executable()' in SOURCE
assert 'def _require_linux_display():' in SOURCE
assert 'os.environ.get("DISPLAY")' in SOURCE
assert 'Linux panel tests need an X11 or XWayland session.' in SOURCE
assert '_require_linux_display()' in SOURCE

with (
    patch.dict(os.environ, LO_PROGRAM=str(ROOT / "tests"), PLUGINHOST_PORT="2202",
               PLUGINHOST_PROFILE_DIR="profile %41 # café"),
    patch.dict(sys.modules, uno=ModuleType("uno")),
    patch.object(sys, "path", sys.path.copy()),
):
    sys.path.insert(0, str(ROOT / "tests"))  # The source gate runs with python3 -I.
    from harness import profile_arg

    cwd_uri = Path.cwd().as_uri().rstrip("/")
    assert profile_arg() == f"-env:UserInstallation={cwd_uri}/profile%20%2541%20%23%20caf%C3%A9"

print("check_linux_harness: PASS")
